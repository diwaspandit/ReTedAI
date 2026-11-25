# AWS Foundation Inventory

This document records the live AWS foundation for the ReTedAI demo. The
infrastructure is managed by `infra/cloudformation/foundation.yaml` and is
intended to be short-lived so the project remains within its AWS Free plan
credits.

## Deployment status

| Field | Value |
| --- | --- |
| AWS console project | `reTedAi` |
| AWS account | `371892040181` |
| Region | `us-east-2` |
| Environment | `demo` |
| Stack name | `retedai-foundation` |
| Stack status | `CREATE_COMPLETE` |
| Stack created | `2026-11-12T08:06:00.798000+00:00` |
| Stack ARN | `arn:aws:cloudformation:us-east-2:371892040181:stack/retedai-foundation/e6017f70-de6f-11f1-82d5-021f87148f33` |
| Current environment state | `ACTIVE` |

## Account and Free plan

The account plan was checked through the AWS Free Tier API on November 12,
2026.

| Field | Verified value |
| --- | --- |
| Account plan type | `FREE` |
| Account plan status | `ACTIVE` |
| Expiration | `2027-04-25T08:47:56.710000+00:00` |
| Credits before budget reward | USD 93.17 |
| Budget activity reward | USD 20.00, confirmed received |
| Credits immediately after reward | Approximately USD 113.17 before foundation usage |
| Sprint demo cutoff used for comparison | November 20, 2026 |

The account expires after the current demo date. The balance and expiration
must still be checked before each deployment because the Free plan ends when
either its expiration date arrives or its credits are exhausted.

Verification command:

```bash
aws freetier get-account-plan-state \
  --region us-east-1 \
  --query '{plan:accountPlanType,status:accountPlanStatus,credits:accountPlanRemainingCredits,expires:accountPlanExpirationDate}' \
  --output table
```

## Cost budget

The budget was created through the **Explore AWS: Set up a cost budget using
AWS Budgets** activity. The activity completed successfully and awarded an
additional USD 20 in Free Tier credits.

| Field | Value |
| --- | --- |
| Budget name | `retedai-credit-budget 2.` |
| Budget ARN | `arn:aws:budgets::371892040181:budget/retedai-credit-budget 2.` |
| Type | Cost budget |
| Period | Monthly |
| Amount | USD 100.00 |
| Start date | November 1, 2026 |
| End date | None |
| Health | Healthy |
| Subscriber | One daily-read email address; value intentionally omitted |
| Email verification | 1 of 1 verified |

The active notification thresholds are:

| Threshold | Basis | Purpose |
| ---: | --- | --- |
| 10% / USD 10 | Actual cost | Early warning |
| 20% / USD 20 | Actual cost | Teardown/action warning |
| 85% / USD 85 | Actual cost | Template warning |
| 100% / USD 100 | Actual cost | Budget exhausted |
| 100% / USD 100 | Forecasted cost | Forecast warning |

AWS Budgets is a delayed monitoring control, not an immediate hard stop. The
environment must be torn down promptly when it is idle.

## Infrastructure decision

**Decision:** AWS CloudFormation.

ReTedAI uses AWS-only infrastructure that must be created and destroyed
repeatedly. CloudFormation provides a reviewable change set, reproducible
deployment, dependency ordering, automatic rollback, and stack outputs without
requiring external Terraform state. The account-level budget remains outside
the ephemeral foundation stack so deleting the stack does not delete the cost
alerts.

Template:

```text
infra/cloudformation/foundation.yaml
```

## Internet-egress decision

The current local architecture contains nine non-database containers. Pricing
was compared using current US East rates on November 12, 2026.

| Option | Approximate base cost | Decision |
| --- | ---: | --- |
| One NAT gateway and one public IPv4 address | USD 0.050/hour plus USD 0.045/GB processed | Selected |
| Nine public task IPv4 addresses | USD 0.045/hour | Rejected because tasks should remain private and cost increases with scaling |
| ECR API, ECR DKR, and CloudWatch Logs interface endpoints in two AZs | About USD 0.060/hour plus data | Rejected because external AI calls would still require internet egress |
| NAT plus those interface endpoints | About USD 0.110/hour plus data | Rejected for the demo budget |

One NAT gateway is shared by both application subnets. This preserves private
task placement at a fixed base price. It is an explicit demo compromise: the
second availability zone crosses to the NAT in the first zone, and the NAT is a
single-AZ egress dependency. A production environment should normally use one
NAT gateway per availability zone.

## Resource inventory

### VPC and gateways

| Resource | Name | ID | ARN |
| --- | --- | --- | --- |
| VPC | `retedai-demo-vpc` | `vpc-0a0f0b5caeadaa751` | `arn:aws:ec2:us-east-2:371892040181:vpc/vpc-0a0f0b5caeadaa751` |
| Internet gateway | `retedai-demo-igw` | `igw-0e2d37ed3a4e70b95` | `arn:aws:ec2:us-east-2:371892040181:internet-gateway/igw-0e2d37ed3a4e70b95` |
| NAT gateway | `retedai-demo-nat` | `nat-0d79b1f01c3ea4015` | `arn:aws:ec2:us-east-2:371892040181:natgateway/nat-0d79b1f01c3ea4015` |
| NAT Elastic IP allocation | `retedai-demo-nat-eip` | `eipalloc-0b7d643cffcc754e7` | `arn:aws:ec2:us-east-2:371892040181:elastic-ip/eipalloc-0b7d643cffcc754e7` |

The VPC CIDR is `10.42.0.0/16`. DNS support and DNS hostnames are enabled. No
IPv6 CIDR is assigned.

### Subnets

| Tier | Name | ID | Availability zone | CIDR | ARN |
| --- | --- | --- | --- | --- | --- |
| Public | `retedai-demo-public-a` | `subnet-0f88d3b1ee96d6b83` | `us-east-2a` | `10.42.0.0/24` | `arn:aws:ec2:us-east-2:371892040181:subnet/subnet-0f88d3b1ee96d6b83` |
| Public | `retedai-demo-public-b` | `subnet-04c5b3ffd72729f2c` | `us-east-2b` | `10.42.1.0/24` | `arn:aws:ec2:us-east-2:371892040181:subnet/subnet-04c5b3ffd72729f2c` |
| Application | `retedai-demo-application-a` | `subnet-0e1fc819720438307` | `us-east-2a` | `10.42.10.0/24` | `arn:aws:ec2:us-east-2:371892040181:subnet/subnet-0e1fc819720438307` |
| Application | `retedai-demo-application-b` | `subnet-0a4b3e5b9cc02fdf2` | `us-east-2b` | `10.42.11.0/24` | `arn:aws:ec2:us-east-2:371892040181:subnet/subnet-0a4b3e5b9cc02fdf2` |
| Database | `retedai-demo-database-a` | `subnet-0a86b22b8f2624c61` | `us-east-2a` | `10.42.20.0/24` | `arn:aws:ec2:us-east-2:371892040181:subnet/subnet-0a86b22b8f2624c61` |
| Database | `retedai-demo-database-b` | `subnet-08ecf9ca4621f20d7` | `us-east-2b` | `10.42.21.0/24` | `arn:aws:ec2:us-east-2:371892040181:subnet/subnet-08ecf9ca4621f20d7` |

Automatic public IPv4 assignment is disabled on all six subnets.

### Route tables

| Name | ID | Associated tier | Default route | ARN |
| --- | --- | --- | --- | --- |
| `retedai-demo-public-rt` | `rtb-0f1d9f620dd48c5d3` | Public A and B | Internet gateway `igw-0e2d37ed3a4e70b95` | `arn:aws:ec2:us-east-2:371892040181:route-table/rtb-0f1d9f620dd48c5d3` |
| `retedai-demo-application-a-rt` | `rtb-000d3902e0bc8af38` | Application A | NAT gateway `nat-0d79b1f01c3ea4015` | `arn:aws:ec2:us-east-2:371892040181:route-table/rtb-000d3902e0bc8af38` |
| `retedai-demo-application-b-rt` | `rtb-0efdfe59d950232ed` | Application B | NAT gateway `nat-0d79b1f01c3ea4015` | `arn:aws:ec2:us-east-2:371892040181:route-table/rtb-0efdfe59d950232ed` |
| `retedai-demo-database-a-rt` | `rtb-09cad80c48dabf91b` | Database A | None | `arn:aws:ec2:us-east-2:371892040181:route-table/rtb-09cad80c48dabf91b` |
| `retedai-demo-database-b-rt` | `rtb-044302ef54fa33ab4` | Database B | None | `arn:aws:ec2:us-east-2:371892040181:route-table/rtb-044302ef54fa33ab4` |
| AWS-created main route table | `rtb-07584f25280ccec51` | No explicit subnet association | None | `arn:aws:ec2:us-east-2:371892040181:route-table/rtb-07584f25280ccec51` |

All route tables also contain the automatic `10.42.0.0/16 -> local` route.
The database route tables have no `0.0.0.0/0` route.

### Security groups

| Purpose | Name | ID | ARN |
| --- | --- | --- | --- |
| Public ALB | `retedai-demo-alb-sg` | `sg-0c120ae0e33aaf7e8` | `arn:aws:ec2:us-east-2:371892040181:security-group/sg-0c120ae0e33aaf7e8` |
| ECS tasks | `retedai-demo-task-sg` | `sg-0b9c703c70ee3a362` | `arn:aws:ec2:us-east-2:371892040181:security-group/sg-0b9c703c70ee3a362` |
| RDS PostgreSQL | `retedai-demo-rds-sg` | `sg-0cac76c849bca2d86` | `arn:aws:ec2:us-east-2:371892040181:security-group/sg-0cac76c849bca2d86` |

Verified ingress rules:

| Destination | Port(s) | Source | Purpose |
| --- | ---: | --- | --- |
| ALB SG | TCP 443 | `0.0.0.0/0` | Public HTTPS |
| Task SG | TCP 8000 | ALB SG | Kong proxy traffic |
| Task SG | TCP 3000 | Task SG | Next.js task traffic |
| Task SG | TCP 5672 | Task SG | Legacy RabbitMQ rule present during the November 12 audit; removed from the template on November 18 and pending stack update |
| Task SG | TCP 8000-8005 | Task SG | ReTedAI service traffic |
| Task SG | TCP 8080 | Task SG | Keycloak traffic |
| RDS SG | TCP 5432 | Task SG | PostgreSQL traffic |

No ingress rule exposes ports 22, 5432, 5672, or 15672 to `0.0.0.0/0` or
`::/0`. There are no IPv6 ingress rules. The task security group permits
outbound IPv4 traffic so tasks can use the NAT gateway for ECR, CloudWatch, and
the external AI provider.

### Service discovery

| Resource | Name | ID | ARN |
| --- | --- | --- | --- |
| Cloud Map private namespace | `retedai.local` | `ns-eac6yi4yx4foldvq` | `arn:aws:servicediscovery:us-east-2:371892040181:namespace/ns-eac6yi4yx4foldvq` |
| Route 53 private hosted zone | `retedai.local.` | `Z05347219101OHESY4QP` | `arn:aws:route53:::hostedzone/Z05347219101OHESY4QP` |

The namespace type is `DNS_PRIVATE`. The hosted zone reports
`PrivateZone=true` and is associated with VPC `vpc-0a0f0b5caeadaa751` in
`us-east-2`.

## Verification summary

The foundation was verified on November 12, 2026.

| Requirement | Evidence | Result |
| --- | --- | --- |
| Free plan active beyond demo | `FREE`, `ACTIVE`, expires April 25, 2027 | Pass |
| Budget and early warning active | Healthy USD 100 budget; verified subscriber; 10% and 20% alerts | Pass |
| Network spans two AZs | Six subnets across `us-east-2a` and `us-east-2b` | Pass |
| Public subnet routing | Both public subnets route through the internet gateway | Pass |
| Private task routing | Both application subnets route through the single NAT gateway | Pass |
| Isolated database routing | Database subnets have only the VPC-local route | Pass |
| Cloud Map namespace | `retedai.local`, type `DNS_PRIVATE` | Pass |
| Database/broker/admin ports private | Security-group audit shows no public sensitive-port ingress | Pass |
| CloudFormation state | Stack status `CREATE_COMPLETE` | Pass |

## Deployment

Validate the template from AWS CloudShell:

```bash
aws cloudformation validate-template \
  --template-body file://foundation.yaml \
  --region us-east-2 \
  --no-cli-pager
```

Deploy or update the stack:

```bash
aws cloudformation deploy \
  --stack-name retedai-foundation \
  --template-file foundation.yaml \
  --region us-east-2 \
  --parameter-overrides ProjectName=retedai EnvironmentName=demo NamespaceName=retedai.local \
  --tags Project=ReTedAI Environment=demo ManagedBy=CloudFormation \
  --no-cli-pager
```

## Teardown

This section covers the foundation stack only. For the whole environment,
including when to tear down, what persists, the rebuild procedure and the
cost figures behind those choices, see
[`cost-and-teardown.md`](cost-and-teardown.md).

Delete consumers before deleting the foundation. The required order is:

1. ECS services and Cloud Map service registrations.
2. Application Load Balancer and target groups.
3. RDS instance and DB subnet group, after taking any required snapshot.
4. The `retedai-foundation` stack.

Delete the foundation stack:

```bash
aws cloudformation delete-stack \
  --stack-name retedai-foundation \
  --region us-east-2 \
  --no-cli-pager
```

Confirm deletion before considering teardown complete:

```bash
aws cloudformation wait stack-delete-complete \
  --stack-name retedai-foundation \
  --region us-east-2
```

The account-level AWS budget must not be deleted during normal application or
foundation teardown.
