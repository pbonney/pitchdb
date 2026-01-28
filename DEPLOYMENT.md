# AWS Deployment Guide

This guide covers deploying pitchdb to AWS using ECS Fargate and RDS PostgreSQL.

## Architecture

```
                    ┌─────────────┐
  Internet ────────►│ ECS Fargate │◄──── APScheduler (in-process)
   :8000            │  pitchdb    │
                    └──────┬──────┘
                           │ asyncpg
                    ┌──────▼──────┐
                    │ RDS Postgres│
                    │  db.t4g.micro│
                    └─────────────┘
```

## AWS Services Created

The CloudFormation stack (`deploy/aws/stack.yml`) creates:

| Service | Resource | Purpose |
|---------|----------|---------|
| **ECR** | `pitchdb` repository | Private Docker image registry |
| **ECS** | Fargate cluster + service | Runs the API container (0.5 vCPU, 1GB RAM) |
| **RDS** | PostgreSQL 16 (db.t4g.micro) | Database (20GB gp3 storage, single-AZ) |
| **Secrets Manager** | `pitchdb/db-password` | Auto-generated database password |
| **Secrets Manager** | `pitchdb/database-url` | Full connection string for the app |
| **CloudWatch Logs** | `/ecs/pitchdb` | Container logs |
| **EC2** | Security groups | App SG (inbound 8000), DB SG (inbound 5432 from app only) |
| **IAM** | Task execution role | Allows ECS to pull images and read secrets |
| **IAM** | Task role | Allows ECS Exec for shell access |

**Estimated cost**: ~$30-40/month (Fargate ~$15, RDS ~$15, ECR/secrets negligible)

## Prerequisites

1. **AWS CLI** installed and configured:
   ```bash
   aws configure
   # Set your access key, secret key, and region (e.g., us-east-1)
   ```

2. **Docker** running locally

3. **IAM permissions** — your AWS user/role needs permissions for CloudFormation, ECS, ECR, RDS, IAM, Secrets Manager, EC2, and CloudWatch Logs. `AdministratorAccess` works for initial setup.

4. **Default VPC** — the deploy script uses your region's default VPC. Most AWS accounts have one.

## Deploy

```bash
./deploy/aws/deploy.sh --create
```

This will:
1. Build the Docker image (cross-compiled for linux/amd64)
2. Create an ECR repository and push the image
3. Create the CloudFormation stack (RDS takes ~7 minutes)
4. Start the ECS service
5. Print the public IP and helpful commands

On success, you'll see:

```
════════════════════════════════════════════════════════════
  pitchdb is running!

  Public IP:  <ip-address>
  Health:     http://<ip-address>:8000/health
  API docs:   http://<ip-address>:8000/docs
  ...
════════════════════════════════════════════════════════════
```

## Post-Deployment

### Create an API Key

```bash
TASK=$(aws ecs list-tasks --cluster pitchdb --service-name pitchdb --desired-status RUNNING --query 'taskArns[0]' --output text)

aws ecs execute-command --cluster pitchdb --task $TASK \
  --container pitchdb --interactive \
  --command "pitchdb create-key --label my-key"
```

Save the key — it cannot be retrieved again.

### Backfill Historical Data

Run backfills by year to avoid session timeouts (each year takes 1-2 hours):

```bash
aws ecs execute-command --cluster pitchdb --task $TASK \
  --container pitchdb --interactive \
  --command "pitchdb backfill --start-date 2024-04-01 --end-date 2024-10-31"
```

The backfill is idempotent — if a session drops, re-run the same command and it skips already-ingested games.

### View Logs

```bash
aws logs tail /ecs/pitchdb --follow
```

### Get Current Public IP

The IP changes whenever the task restarts. To get the current IP:

```bash
TASK=$(aws ecs list-tasks --cluster pitchdb --service-name pitchdb --desired-status RUNNING --query 'taskArns[0]' --output text)
ENI=$(aws ecs describe-tasks --cluster pitchdb --tasks "$TASK" --query 'tasks[0].attachments[0].details[?name==`networkInterfaceId`].value' --output text)
aws ec2 describe-network-interfaces --network-interface-ids "$ENI" --query 'NetworkInterfaces[0].Association.PublicIp' --output text
```

## Update Deployment

After code changes:

```bash
./deploy/aws/deploy.sh --update
```

This rebuilds the image, pushes to ECR, and triggers a new ECS deployment.

## Teardown

To delete all AWS resources:

```bash
./deploy/aws/teardown.sh
```

This deletes the CloudFormation stack, RDS database (and all data), ECR repository, Secrets Manager secrets, and CloudWatch logs. You'll be prompted to confirm.

## Troubleshooting

### Tasks failing to start

Check stopped task reason:
```bash
TASK=$(aws ecs list-tasks --cluster pitchdb --service-name pitchdb --desired-status STOPPED --query 'taskArns[0]' --output text)
aws ecs describe-tasks --cluster pitchdb --tasks "$TASK" --query 'tasks[0].{reason:stoppedReason,container:containers[0].reason}' --output yaml
```

Common issues:
- **"image Manifest does not contain descriptor matching platform"** — image built for wrong architecture. The deploy script uses `--platform linux/amd64` to fix this.
- **"CannotPullContainerError"** — ECR permissions or image doesn't exist.
- **"ResourceInitializationError: unable to pull secrets"** — IAM role missing Secrets Manager permissions.

### Can't connect to public IP

The public IP changes on every task restart. Get the current IP (see above) or check:
```bash
aws ecs describe-services --cluster pitchdb --services pitchdb --query 'services[0].events[:5]'
```

### Database connection errors

Check RDS is running:
```bash
aws rds describe-db-instances --db-instance-identifier pitchdb --query 'DBInstances[0].DBInstanceStatus'
```

### ECS Exec not working

Ensure the task role has SSM permissions and the task is running:
```bash
aws ecs describe-tasks --cluster pitchdb --tasks $TASK --query 'tasks[0].enableExecuteCommand'
```

## Limitations

- **No HTTPS** — traffic is unencrypted HTTP on port 8000. Add an ALB with ACM certificate for HTTPS.
- **No stable domain** — public IP changes on restarts. Add an ALB or Route 53 for a stable endpoint.
- **Single-AZ database** — RDS runs in one availability zone. Enable Multi-AZ for production.
- **No autoscaling** — runs exactly one Fargate task. Add target tracking scaling for variable load.
