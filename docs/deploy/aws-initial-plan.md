# AWS Initial Foundation Plan

This document describes how to complete the account, cost budget, network, and
service-discovery foundation for hosting ReTedAI's microservices on the AWS Free
plan.

The task is complete only when both the repository changes and the live AWS
resources have been created and verified.

## 1. Confirm the AWS Free plan

Run the following command from AWS CloudShell:

```bash
aws freetier get-account-plan-state \
  --region us-east-1 \
  --query '{
    plan:accountPlanType,
    status:accountPlanStatus,
    credits:accountPlanRemainingCredits,
    expires:accountPlanExpirationDate
  }'
```

Confirm that:

- The plan is `FREE`.
- The status is `ACTIVE`.
- The expiration date falls after the ReTedAI demo.
- The remaining credits are sufficient for the planned deployment window.

Record the result and the date it was checked in `docs/aws/foundation.md`.
Do not record credentials or access keys.

The AWS Free plan ends after six months or when its credits are exhausted,
whichever happens first. The account should therefore be treated as a
short-lived demo environment rather than permanent hosting.

## 2. Create the cost budget first

From the AWS Console Home page, open **Explore AWS**, then choose **Set up a
cost budget**. Starting from this activity is the safest way to claim the
additional USD 20 Free Tier credit associated with creating a budget.

Configure the budget as follows:

| Setting | Value |
| --- | --- |
| Name | `retedai-credit-budget` |
| Type | Cost budget |
| Period | Monthly |
| Amount | USD 100, or the account's current total credit balance |
| Subscriber | An email address checked daily |
| Early-warning alert | USD 10 actual cost |
| Teardown/action alert | USD 20 actual cost |

After creating the budget:

1. Confirm that both alerts are listed and point to the intended subscriber.
2. Wait up to ten minutes for the activity credit to be processed.
3. Open **Billing and Cost Management > Credits** and confirm the additional
   USD 20 credit.
4. Record the budget name, thresholds, recipient role, and credit confirmation
   in `docs/aws/foundation.md`.

Do not commit a personal email address if the repository is public. Record a
team alias or the subscriber's role instead.

Budgets are delayed monitoring controls rather than immediate hard stops. The
AWS Free plan is the final protection against a bill, but exhausting the
credits would suspend the demo environment.

## 3. Record the infrastructure decision

Use AWS CloudFormation for the network and service-discovery infrastructure.

Record the following decision in `docs/aws/foundation.md`:

```text
Infrastructure choice: AWS CloudFormation
Reason: The AWS-only environment must be recreated and destroyed frequently,
and CloudFormation avoids manual configuration and external Terraform state.
```

The budget can remain an account-level bootstrap resource created through the
AWS console. It must remain active when the application infrastructure is
deleted.

## 4. Create the foundation CloudFormation template

Create the following file during implementation:

```text
infra/cloudformation/foundation.yaml
```

The template should create:

- One VPC using CIDR `10.42.0.0/16`.
- One internet gateway.
- Two public subnets.
- Two private application subnets.
- Two isolated database subnets.
- One Elastic IP and one NAT gateway.
- Route tables and routes for each subnet tier.
- Security groups for the ALB, ECS tasks, and RDS.
- A Cloud Map private DNS namespace.
- CloudFormation outputs for every resource needed by later deployment tasks.

Use the following subnet layout:

| Subnet | CIDR | Route |
| --- | --- | --- |
| Public A | `10.42.0.0/24` | Internet gateway |
| Public B | `10.42.1.0/24` | Internet gateway |
| Application A | `10.42.10.0/24` | NAT gateway |
| Application B | `10.42.11.0/24` | NAT gateway |
| Database A | `10.42.20.0/24` | No internet default route |
| Database B | `10.42.21.0/24` | No internet default route |

Use `Fn::GetAZs` so CloudFormation selects two availability zones in the Free
plan project's assigned Region instead of hard-coding zone letters.

Configure the VPC and subnets with these constraints:

- Enable DNS support.
- Enable DNS hostnames.
- Set `MapPublicIpOnLaunch` to `false`.
- Do not assign an IPv6 CIDR for this demo environment.
- Tag resources with `Project=ReTedAI`, `Environment=demo`, and
  `ManagedBy=CloudFormation`.

## 5. Configure the security groups

Create three security groups:

| Security group | Inbound access |
| --- | --- |
| `retedai-alb-sg` | TCP 443 from `0.0.0.0/0` only |
| `retedai-task-sg` | TCP 8000 from the ALB security group; required service ports from itself |
| `retedai-rds-sg` | TCP 5432 from the task security group only |

The task security group currently needs self-referencing access for these
service ports:

```text
3000
5672
8000-8005
8080
```

The following ports must never be open to either `0.0.0.0/0` or `::/0`:

```text
22
5432
5672
15672
```

The ALB security group should send traffic only to the Kong target on task port
8000. Do not add ALB port 80 unless the later ALB task explicitly implements an
HTTP-to-HTTPS redirect.

## 6. Create the Cloud Map namespace

Add the private namespace to the foundation template:

```yaml
ServiceNamespace:
  Type: AWS::ServiceDiscovery::PrivateDnsNamespace
  Properties:
    Name: retedai.local
    Vpc: !Ref Vpc
    Description: Private service discovery namespace for ReTedAI
```

The template should output:

- Namespace ID.
- Namespace ARN.
- Private hosted-zone ID.

The later ECS task can create names such as `case.retedai.local` and
`knowledge.retedai.local` inside this namespace.

## 7. Record the internet-egress decision

The current local deployment contains nine non-database containers: Kong, web,
auth, case, AI, knowledge, automation, Keycloak, and RabbitMQ.

Record this cost comparison in `docs/aws/foundation.md`:

| Choice | Approximate base cost | Decision |
| --- | ---: | --- |
| One NAT gateway and public IPv4 | USD 0.050/hour plus data | Selected |
| Nine public task addresses | USD 0.045/hour | Rejected because tasks should remain private |
| ECR and CloudWatch interface endpoints | More expensive and still cannot reach the external AI provider | Rejected |

Use one NAT gateway in a public subnet. Both private application subnets should
use it for outbound access to ECR, CloudWatch, and the external AI provider.

This is an accepted demo-cost tradeoff. A production deployment would normally
use one NAT gateway per availability zone to remove the single-AZ egress
dependency.

## 8. Estimate Free-plan feasibility

The complete ReTedAI stack is expected to consume credits at approximately the
following rate when every service is running:

| Resource | Approximate hourly cost | Approximate daily cost |
| --- | ---: | ---: |
| Nine small Fargate tasks | USD 0.11-0.14 | USD 2.70-3.40 |
| NAT gateway and public IPv4 | USD 0.05 plus data | USD 1.20 |
| ALB and public IPv4 addresses | About USD 0.033 plus light LCU usage | USD 0.80-1.00 |
| Single-AZ `db.t4g.micro` RDS and storage | USD 0.02-0.03 | USD 0.50-0.70 |
| ECR, logs, secrets, and Cloud Map | Small but non-zero | USD 0.10-0.50 |
| **Estimated total** | **USD 0.22-0.27** | **USD 5.30-6.50** |

These are conservative planning estimates. Actual credit consumption depends
on task sizes, network transfer, AI traffic, and applicable Free Tier offers.

At these rates:

- USD 20 supports roughly three to four continuous deployment days.
- USD 120 supports roughly 18 to 22 continuous deployment days.
- USD 200 supports roughly 30 to 38 continuous deployment days.

The stack should not run continuously. Build and test locally, deploy it no
more than 24-48 hours before integration testing or the demo, and delete it
immediately afterward. Scaling ECS tasks to zero is not enough because the NAT
gateway, ALB, and RDS continue consuming credits.

OpenAI or Anthropic charges are external to AWS and are not covered by AWS
Free Tier credits.

## 9. Deploy the foundation

Use AWS CloudShell in the Region assigned to the Free-plan project. The examples
below use `us-east-2`; replace it if the project uses another Region.

Validate the template:

```bash
aws cloudformation validate-template \
  --template-body file://infra/cloudformation/foundation.yaml
```

Deploy the stack:

```bash
aws cloudformation deploy \
  --stack-name retedai-foundation \
  --template-file infra/cloudformation/foundation.yaml \
  --region us-east-2
```

Confirm that the stack reaches `CREATE_COMPLETE`.

## 10. Verify the deployed resources

View the stack outputs:

```bash
aws cloudformation describe-stacks \
  --stack-name retedai-foundation \
  --region us-east-2 \
  --query 'Stacks[0].Outputs'
```

Verify that the subnets span two availability zones:

```bash
aws ec2 describe-subnets \
  --region us-east-2 \
  --filters Name=tag:Project,Values=ReTedAI \
  --query 'Subnets[].{Id:SubnetId,AZ:AvailabilityZone,CIDR:CidrBlock}'
```

Verify the Cloud Map namespace:

```bash
aws servicediscovery list-namespaces \
  --region us-east-2 \
  --query 'Namespaces[?Name==`retedai.local`]'
```

Inspect the security groups:

```bash
aws ec2 describe-security-groups \
  --region us-east-2 \
  --filters Name=tag:Project,Values=ReTedAI
```

Confirm manually or with an automated verification script that no public rule
includes ports 22, 5432, 5672, or 15672.

## 11. Complete the foundation inventory

Create `docs/aws/foundation.md` and record:

- Account plan, remaining credits, and expiration date.
- Demo-date comparison.
- Budget name, ARN, alert thresholds, and subscriber role.
- CloudFormation decision.
- Selected AWS Region.
- NAT, public-IP, and endpoint price comparison.
- Internet-egress decision.
- CloudFormation stack ID and ARN.
- VPC and subnet IDs.
- Internet-gateway, NAT-gateway, Elastic IP allocation, and route-table IDs.
- ALB, task, and RDS security-group IDs.
- Cloud Map namespace ID, ARN, and hosted-zone ID.
- Security-group rule matrix.
- Verification date and results.
- Deployment and teardown instructions.
- Current environment state: `ACTIVE` or `DESTROYED`.

Never record passwords, secret values, access keys, database credentials, or AI
provider keys.

## 12. Completion checklist

- [ ] The Free plan is active and lasts beyond the demo.
- [ ] The USD 20 budget activity credit appears in the account.
- [ ] Budget alerts exist at USD 10 and USD 20.
- [ ] The CloudFormation decision is documented.
- [ ] `infra/cloudformation/foundation.yaml` is committed.
- [ ] The `retedai-foundation` stack is `CREATE_COMPLETE`.
- [ ] The VPC contains public, application, and database subnets in two AZs.
- [ ] The application subnets route through one NAT gateway.
- [ ] The database subnets have no internet default route.
- [ ] The `retedai.local` private namespace exists.
- [ ] No database, broker, management, or SSH port is publicly exposed.
- [ ] Every required ID, name, and ARN is recorded in
      `docs/aws/foundation.md`.
- [ ] The foundation outputs have been handed to the RDS, ALB, and ECS task
      owners.

When every item is checked, the account, cost budget, network, and service
discovery foundation task satisfies its definition of done.
