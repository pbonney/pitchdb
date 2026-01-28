#!/usr/bin/env bash
set -euo pipefail

STACK_NAME="pitchdb"
REPO_NAME="pitchdb"

REGION=$(aws configure get region || echo "us-east-1")

echo "╔══════════════════════════════════════════════════════╗"
echo "║  This will PERMANENTLY DELETE all pitchdb resources  ║"
echo "║  including the RDS database and all its data.        ║"
echo "╚══════════════════════════════════════════════════════╝"
echo ""
read -rp "Type 'yes' to confirm: " CONFIRM
if [[ "$CONFIRM" != "yes" ]]; then
    echo "Aborted."
    exit 0
fi

# ── 1. Scale down ECS service before stack deletion ───────────────
echo ""
echo "==> Scaling down ECS service..."
aws ecs update-service \
    --cluster "$STACK_NAME" --service "$STACK_NAME" \
    --desired-count 0 \
    --region "$REGION" >/dev/null 2>&1 || true

# ── 2. Delete CloudFormation stack ────────────────────────────────
echo "==> Deleting CloudFormation stack: ${STACK_NAME}..."
if aws cloudformation describe-stacks --stack-name "$STACK_NAME" --region "$REGION" >/dev/null 2>&1; then
    aws cloudformation delete-stack --stack-name "$STACK_NAME" --region "$REGION"
    echo "==> Waiting for stack deletion (this will take several minutes)..."
    aws cloudformation wait stack-delete-complete --stack-name "$STACK_NAME" --region "$REGION"
    echo "    Stack deleted."
else
    echo "    Stack does not exist, skipping."
fi

# ── 3. Delete Secrets Manager secrets (force, skip recovery) ─────
echo ""
echo "==> Force-deleting Secrets Manager secrets..."
for secret_name in "pitchdb/db-password" "pitchdb/database-url"; do
    if aws secretsmanager describe-secret --secret-id "$secret_name" --region "$REGION" >/dev/null 2>&1; then
        aws secretsmanager delete-secret \
            --secret-id "$secret_name" \
            --force-delete-without-recovery \
            --region "$REGION" >/dev/null
        echo "    Deleted: ${secret_name}"
    fi
done

# ── 4. Delete ECR repository ─────────────────────────────────────
echo ""
echo "==> Deleting ECR repository: ${REPO_NAME}..."
if aws ecr describe-repositories --repository-names "$REPO_NAME" --region "$REGION" >/dev/null 2>&1; then
    aws ecr delete-repository \
        --repository-name "$REPO_NAME" \
        --force \
        --region "$REGION" >/dev/null
    echo "    Repository deleted (including all images)."
else
    echo "    Repository does not exist, skipping."
fi

# ── 5. Delete retained CloudWatch log group ───────────────────────
echo ""
echo "==> Deleting CloudWatch log group: /ecs/pitchdb..."
if aws logs describe-log-groups --log-group-name-prefix /ecs/pitchdb --region "$REGION" --query 'logGroups[0].logGroupName' --output text 2>/dev/null | grep -q pitchdb; then
    aws logs delete-log-group --log-group-name /ecs/pitchdb --region "$REGION"
    echo "    Log group deleted."
else
    echo "    Log group does not exist, skipping."
fi

echo ""
echo "Teardown complete. All pitchdb AWS resources have been removed."
