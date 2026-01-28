#!/usr/bin/env bash
set -euo pipefail

STACK_NAME="pitchdb"
REPO_NAME="pitchdb"
IMAGE_TAG="latest"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
PROJECT_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"

usage() {
    echo "Usage: $0 --create | --update"
    echo ""
    echo "  --create   Create a new CloudFormation stack"
    echo "  --update   Update an existing stack (build + deploy new image)"
    exit 1
}

[[ $# -lt 1 ]] && usage

ACTION=""
case "$1" in
    --create) ACTION="create" ;;
    --update) ACTION="update" ;;
    *) usage ;;
esac

echo "==> Resolving AWS account info..."
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
REGION=$(aws configure get region || echo "us-east-1")
ECR_URI="${ACCOUNT_ID}.dkr.ecr.${REGION}.amazonaws.com"
IMAGE_URI="${ECR_URI}/${REPO_NAME}:${IMAGE_TAG}"

echo "    Account:  ${ACCOUNT_ID}"
echo "    Region:   ${REGION}"
echo "    Image:    ${IMAGE_URI}"

# ── 1. ECR repository ────────────────────────────────────────────
echo ""
echo "==> Ensuring ECR repository exists..."
if ! aws ecr describe-repositories --repository-names "$REPO_NAME" --region "$REGION" >/dev/null 2>&1; then
    aws ecr create-repository \
        --repository-name "$REPO_NAME" \
        --region "$REGION" \
        --image-scanning-configuration scanOnPush=true \
        --query 'repository.repositoryUri' --output text
    echo "    Created: ${ECR_URI}/${REPO_NAME}"
else
    echo "    Already exists."
fi

# ── 2. Build Docker image ────────────────────────────────────────
echo ""
echo "==> Building Docker image..."
docker build --platform linux/amd64 -t "${REPO_NAME}:${IMAGE_TAG}" "$PROJECT_DIR"

# ── 3. Push to ECR ───────────────────────────────────────────────
echo ""
echo "==> Authenticating Docker to ECR..."
aws ecr get-login-password --region "$REGION" \
    | docker login --username AWS --password-stdin "$ECR_URI"

echo "==> Tagging and pushing image..."
docker tag "${REPO_NAME}:${IMAGE_TAG}" "$IMAGE_URI"
docker push "$IMAGE_URI"

# ── 4. Resolve VPC and subnets ───────────────────────────────────
echo ""
echo "==> Resolving default VPC..."
VPC_ID=$(aws ec2 describe-vpcs \
    --filters Name=isDefault,Values=true \
    --query 'Vpcs[0].VpcId' --output text --region "$REGION")

if [[ "$VPC_ID" == "None" || -z "$VPC_ID" ]]; then
    echo "ERROR: No default VPC found in ${REGION}. Create one or specify a VPC." >&2
    exit 1
fi

SUBNET_IDS=$(aws ec2 describe-subnets \
    --filters Name=vpc-id,Values="$VPC_ID" \
    --query 'Subnets[*].SubnetId' --output text --region "$REGION")
# Convert tab-separated to comma-separated
SUBNET_IDS_CSV=$(echo "$SUBNET_IDS" | tr '\t' ',')

echo "    VPC:      ${VPC_ID}"
echo "    Subnets:  ${SUBNET_IDS_CSV}"

# ── 5. CloudFormation stack ──────────────────────────────────────
echo ""
TEMPLATE_FILE="${SCRIPT_DIR}/stack.yml"

if [[ "$ACTION" == "create" ]]; then
    # Clean up any previous failed stack
    STACK_STATUS=$(aws cloudformation describe-stacks \
        --stack-name "$STACK_NAME" --region "$REGION" \
        --query 'Stacks[0].StackStatus' --output text 2>/dev/null || echo "DOES_NOT_EXIST")

    if [[ "$STACK_STATUS" == "ROLLBACK_COMPLETE" || "$STACK_STATUS" == "DELETE_FAILED" ]]; then
        echo "==> Cleaning up previous failed stack (${STACK_STATUS})..."
        aws cloudformation delete-stack --stack-name "$STACK_NAME" --region "$REGION"
        aws cloudformation wait stack-delete-complete --stack-name "$STACK_NAME" --region "$REGION"
        echo "    Cleaned up."

        # Also force-delete orphaned secrets from the previous attempt
        for secret_name in "pitchdb/db-password" "pitchdb/database-url"; do
            aws secretsmanager delete-secret \
                --secret-id "$secret_name" \
                --force-delete-without-recovery \
                --region "$REGION" 2>/dev/null || true
        done
    fi

    # Delete retained log group from previous deploys (DeletionPolicy: Retain)
    if aws logs describe-log-groups --log-group-name-prefix /ecs/pitchdb --region "$REGION" \
        --query 'logGroups[0].logGroupName' --output text 2>/dev/null | grep -q pitchdb; then
        echo "==> Deleting retained log group from previous deploy..."
        aws logs delete-log-group --log-group-name /ecs/pitchdb --region "$REGION"
    fi

    echo "==> Creating CloudFormation stack: ${STACK_NAME}..."
    aws cloudformation create-stack \
        --stack-name "$STACK_NAME" \
        --template-body "file://${TEMPLATE_FILE}" \
        --parameters \
            ParameterKey=VpcId,ParameterValue="$VPC_ID" \
            ParameterKey=SubnetIds,ParameterValue="\"${SUBNET_IDS_CSV}\"" \
            ParameterKey=ImageTag,ParameterValue="$IMAGE_TAG" \
        --capabilities CAPABILITY_NAMED_IAM \
        --region "$REGION"

    echo "==> Waiting for stack creation (this will take several minutes — RDS is slow)..."
    aws cloudformation wait stack-create-complete \
        --stack-name "$STACK_NAME" --region "$REGION"
    echo "    Stack created."

elif [[ "$ACTION" == "update" ]]; then
    echo "==> Updating CloudFormation stack: ${STACK_NAME}..."
    aws cloudformation update-stack \
        --stack-name "$STACK_NAME" \
        --template-body "file://${TEMPLATE_FILE}" \
        --parameters \
            ParameterKey=VpcId,ParameterValue="$VPC_ID" \
            ParameterKey=SubnetIds,ParameterValue="\"${SUBNET_IDS_CSV}\"" \
            ParameterKey=ImageTag,ParameterValue="$IMAGE_TAG" \
        --capabilities CAPABILITY_NAMED_IAM \
        --region "$REGION" 2>&1 || true

    echo "==> Waiting for stack update..."
    aws cloudformation wait stack-update-complete \
        --stack-name "$STACK_NAME" --region "$REGION" 2>/dev/null || true
fi

# ── 6. Print stack outputs ────────────────────────────────────────
echo ""
echo "==> Stack outputs:"
aws cloudformation describe-stacks \
    --stack-name "$STACK_NAME" \
    --query 'Stacks[0].Outputs[*].[OutputKey,OutputValue]' \
    --output table --region "$REGION"

# ── 7. Start the ECS service ─────────────────────────────────────
echo ""
echo "==> Starting ECS service (desired count → 1)..."
aws ecs update-service \
    --cluster "$STACK_NAME" \
    --service "$STACK_NAME" \
    --desired-count 1 \
    --force-new-deployment \
    --region "$REGION" >/dev/null

# ── 8. Wait for a running task ───────────────────────────────────
echo "==> Waiting for ECS task to start..."
TASK_ARN=""
for i in $(seq 1 40); do
    TASK_ARN=$(aws ecs list-tasks \
        --cluster "$STACK_NAME" --service-name "$STACK_NAME" \
        --desired-status RUNNING \
        --query 'taskArns[0]' --output text --region "$REGION" 2>/dev/null || echo "")
    if [[ -n "$TASK_ARN" && "$TASK_ARN" != "None" ]]; then
        break
    fi
    # Check for stopped tasks (crash loops)
    STOPPED=$(aws ecs list-tasks \
        --cluster "$STACK_NAME" --service-name "$STACK_NAME" \
        --desired-status STOPPED \
        --query 'taskArns[0]' --output text --region "$REGION" 2>/dev/null || echo "")
    if [[ -n "$STOPPED" && "$STOPPED" != "None" && $i -gt 6 ]]; then
        echo ""
        echo "WARNING: Tasks are failing to start. Showing stopped task reason:"
        aws ecs describe-tasks \
            --cluster "$STACK_NAME" --tasks "$STOPPED" \
            --query 'tasks[0].{status:lastStatus,reason:stoppedReason,container:containers[0].{exit:exitCode,reason:reason}}' \
            --output yaml --region "$REGION" 2>/dev/null || true
        echo ""
        echo "Recent logs from /ecs/pitchdb:"
        aws logs tail /ecs/pitchdb --since 10m --region "$REGION" 2>/dev/null || echo "  (no logs yet)"
        echo ""
        echo "To keep debugging:"
        echo "  aws logs tail /ecs/pitchdb --follow"
        echo "  aws ecs describe-services --cluster pitchdb --services pitchdb --query 'services[0].events[:5]'"
        exit 1
    fi
    sleep 10
done

if [[ -z "$TASK_ARN" || "$TASK_ARN" == "None" ]]; then
    echo ""
    echo "WARNING: No running task found after waiting. Check logs:"
    echo "  aws logs tail /ecs/pitchdb --follow --region $REGION"
    echo "  aws ecs describe-services --cluster pitchdb --services pitchdb --query 'services[0].events[:5]' --region $REGION"
    exit 1
fi

# ── 9. Get public IP and print summary ────────────────────────────
ENI_ID=$(aws ecs describe-tasks \
    --cluster "$STACK_NAME" --tasks "$TASK_ARN" \
    --query 'tasks[0].attachments[0].details[?name==`networkInterfaceId`].value' \
    --output text --region "$REGION")

PUBLIC_IP=$(aws ec2 describe-network-interfaces \
    --network-interface-ids "$ENI_ID" \
    --query 'NetworkInterfaces[0].Association.PublicIp' \
    --output text --region "$REGION" 2>/dev/null || echo "pending")

echo ""
echo "════════════════════════════════════════════════════════════"
echo "  pitchdb is running!"
echo ""
echo "  Public IP:  ${PUBLIC_IP}"
echo "  Health:     http://${PUBLIC_IP}:8000/health"
echo "  API docs:   http://${PUBLIC_IP}:8000/docs"
echo "  Logs:       aws logs tail /ecs/pitchdb --follow"
echo ""
echo "  Create an API key:"
echo "    aws ecs execute-command --cluster pitchdb --task ${TASK_ARN} \\"
echo "      --container pitchdb --interactive \\"
echo "      --command \"pitchdb create-key --label my-key\""
echo ""
echo "  Run a backfill:"
echo "    aws ecs execute-command --cluster pitchdb --task ${TASK_ARN} \\"
echo "      --container pitchdb --interactive \\"
echo "      --command \"pitchdb backfill --start-date 2024-10-01 --end-date 2024-10-05\""
echo "════════════════════════════════════════════════════════════"
