#!/bin/bash
# Set up ALB + Route 53 DNS for app.pitch-db.com
# Prerequisites:
#   - pitchdb stack already deployed
#   - Domain hosted in Route 53
#   - ACM certificate validated
#
# Usage: ./deploy/aws/setup-dns.sh

set -e

DOMAIN="app.pitch-db.com"
HOSTED_ZONE_NAME="pitch-db.com"
STACK_NAME="pitchdb"
ALB_STACK_NAME="pitchdb-alb"

echo "=== Setting up DNS for $DOMAIN ==="
echo ""

# Get required values from existing stack
echo "Fetching existing stack outputs..."
VPC_ID=$(aws ec2 describe-vpcs --filters "Name=isDefault,Values=true" --query 'Vpcs[0].VpcId' --output text)
SUBNETS=$(aws ec2 describe-subnets --filters "Name=vpc-id,Values=$VPC_ID" --query 'Subnets[*].SubnetId' --output text | tr '\t' ',')
APP_SG=$(aws cloudformation describe-stacks --stack-name $STACK_NAME \
  --query "Stacks[0].Outputs[?OutputKey=='AppSecurityGroupId'].OutputValue" --output text 2>/dev/null || echo "")

# If AppSecurityGroupId not exported, find it
if [ -z "$APP_SG" ] || [ "$APP_SG" = "None" ]; then
  APP_SG=$(aws ec2 describe-security-groups \
    --filters "Name=group-name,Values=*pitchdb*" "Name=description,Values=*ECS*" \
    --query 'SecurityGroups[0].GroupId' --output text)
fi

echo "VPC: $VPC_ID"
echo "Subnets: $SUBNETS"
echo "App Security Group: $APP_SG"

# Get hosted zone ID
HOSTED_ZONE_ID=$(aws route53 list-hosted-zones-by-name \
  --dns-name "$HOSTED_ZONE_NAME" \
  --query 'HostedZones[0].Id' --output text | sed 's|/hostedzone/||')

if [ -z "$HOSTED_ZONE_ID" ] || [ "$HOSTED_ZONE_ID" = "None" ]; then
  echo "Error: Hosted zone for $HOSTED_ZONE_NAME not found in Route 53"
  echo "Create it first: aws route53 create-hosted-zone --name $HOSTED_ZONE_NAME --caller-reference pitchdb-\$(date +%s)"
  exit 1
fi
echo "Hosted Zone ID: $HOSTED_ZONE_ID"

# Get ACM certificate ARN
CERT_ARN=$(aws acm list-certificates \
  --query "CertificateSummaryList[?DomainName=='$DOMAIN'].CertificateArn" \
  --output text)

if [ -z "$CERT_ARN" ] || [ "$CERT_ARN" = "None" ]; then
  echo ""
  echo "Error: No ACM certificate found for $DOMAIN"
  echo ""
  echo "Create one with:"
  echo "  aws acm request-certificate --domain-name $DOMAIN --validation-method DNS"
  echo ""
  echo "Then validate it by adding the CNAME record to Route 53."
  exit 1
fi
echo "Certificate ARN: $CERT_ARN"

# Check certificate is validated
CERT_STATUS=$(aws acm describe-certificate --certificate-arn "$CERT_ARN" \
  --query 'Certificate.Status' --output text)

if [ "$CERT_STATUS" != "ISSUED" ]; then
  echo ""
  echo "Error: Certificate status is $CERT_STATUS (must be ISSUED)"
  echo ""
  echo "Get validation CNAME with:"
  echo "  aws acm describe-certificate --certificate-arn $CERT_ARN --query 'Certificate.DomainValidationOptions[0].ResourceRecord'"
  echo ""
  echo "Add that CNAME to Route 53, then wait for validation."
  exit 1
fi

echo ""
echo "All prerequisites met. Creating ALB stack..."
echo ""

# Create CloudFormation template for ALB
cat > /tmp/alb-stack.yml << 'EOF'
AWSTemplateFormatVersion: '2010-09-09'
Description: ALB for pitchdb with HTTPS

Parameters:
  VpcId:
    Type: AWS::EC2::VPC::Id
  SubnetIds:
    Type: List<AWS::EC2::Subnet::Id>
  CertificateArn:
    Type: String
  AppSecurityGroupId:
    Type: AWS::EC2::SecurityGroup::Id
  HostedZoneId:
    Type: String
  DomainName:
    Type: String

Resources:
  # ALB Security Group - allows 80 and 443 from internet
  AlbSecurityGroup:
    Type: AWS::EC2::SecurityGroup
    Properties:
      GroupDescription: pitchdb ALB - HTTPS from internet
      VpcId: !Ref VpcId
      SecurityGroupIngress:
        - IpProtocol: tcp
          FromPort: 443
          ToPort: 443
          CidrIp: 0.0.0.0/0
        - IpProtocol: tcp
          FromPort: 80
          ToPort: 80
          CidrIp: 0.0.0.0/0

  # Allow ALB to reach ECS on port 8000
  AppFromAlbIngress:
    Type: AWS::EC2::SecurityGroupIngress
    Properties:
      GroupId: !Ref AppSecurityGroupId
      IpProtocol: tcp
      FromPort: 8000
      ToPort: 8000
      SourceSecurityGroupId: !GetAtt AlbSecurityGroup.GroupId

  # Application Load Balancer
  LoadBalancer:
    Type: AWS::ElasticLoadBalancingV2::LoadBalancer
    Properties:
      Name: pitchdb-alb
      Scheme: internet-facing
      Type: application
      SecurityGroups:
        - !GetAtt AlbSecurityGroup.GroupId
      Subnets: !Ref SubnetIds

  # Target Group for ECS
  TargetGroup:
    Type: AWS::ElasticLoadBalancingV2::TargetGroup
    Properties:
      Name: pitchdb-tg
      Port: 8000
      Protocol: HTTP
      VpcId: !Ref VpcId
      TargetType: ip
      HealthCheckPath: /health
      HealthCheckIntervalSeconds: 30
      HealthyThresholdCount: 2
      UnhealthyThresholdCount: 3
      Matcher:
        HttpCode: '200'

  # HTTPS Listener
  HttpsListener:
    Type: AWS::ElasticLoadBalancingV2::Listener
    Properties:
      LoadBalancerArn: !Ref LoadBalancer
      Port: 443
      Protocol: HTTPS
      Certificates:
        - CertificateArn: !Ref CertificateArn
      DefaultActions:
        - Type: forward
          TargetGroupArn: !Ref TargetGroup

  # HTTP Listener - redirect to HTTPS
  HttpListener:
    Type: AWS::ElasticLoadBalancingV2::Listener
    Properties:
      LoadBalancerArn: !Ref LoadBalancer
      Port: 80
      Protocol: HTTP
      DefaultActions:
        - Type: redirect
          RedirectConfig:
            Protocol: HTTPS
            Port: '443'
            StatusCode: HTTP_301

  # DNS Record
  DnsRecord:
    Type: AWS::Route53::RecordSet
    Properties:
      HostedZoneId: !Ref HostedZoneId
      Name: !Ref DomainName
      Type: A
      AliasTarget:
        DNSName: !GetAtt LoadBalancer.DNSName
        HostedZoneId: !GetAtt LoadBalancer.CanonicalHostedZoneID

Outputs:
  LoadBalancerDNS:
    Description: ALB DNS name
    Value: !GetAtt LoadBalancer.DNSName
  TargetGroupArn:
    Description: Target group ARN (use this to update ECS service)
    Value: !Ref TargetGroup
    Export:
      Name: pitchdb-target-group-arn
  Url:
    Description: Application URL
    Value: !Sub 'https://${DomainName}'
EOF

# Deploy ALB stack
aws cloudformation deploy \
  --stack-name "$ALB_STACK_NAME" \
  --template-file /tmp/alb-stack.yml \
  --parameter-overrides \
    VpcId="$VPC_ID" \
    SubnetIds="$SUBNETS" \
    CertificateArn="$CERT_ARN" \
    AppSecurityGroupId="$APP_SG" \
    HostedZoneId="$HOSTED_ZONE_ID" \
    DomainName="$DOMAIN" \
  --capabilities CAPABILITY_IAM

# Get target group ARN
TARGET_GROUP_ARN=$(aws cloudformation describe-stacks \
  --stack-name "$ALB_STACK_NAME" \
  --query "Stacks[0].Outputs[?OutputKey=='TargetGroupArn'].OutputValue" \
  --output text)

echo ""
echo "=========================================="
echo "  ALB created successfully!"
echo ""
echo "  URL: https://$DOMAIN"
echo "  Target Group: $TARGET_GROUP_ARN"
echo ""
echo "  NEXT STEP: Update ECS service to use the ALB"
echo ""
echo "  Run:"
echo "    aws ecs update-service \\"
echo "      --cluster pitchdb \\"
echo "      --service pitchdb \\"
echo "      --load-balancers targetGroupArn=$TARGET_GROUP_ARN,containerName=pitchdb,containerPort=8000"
echo ""
echo "  Or redeploy with the updated stack (see below)"
echo "=========================================="
