# ReTedAI cost control and teardown runbook

SCRUM-90 / Task 13. This document keeps the AWS Free plan credits alive long
enough to reach the demo. It records what the environment costs, how to remove
the billable pieces, how to rebuild them, who watches the budget, and how much
runway is left.

Every dollar figure below is either **measured** from the account or an
**estimate** from published `us-east-2` list prices. The two are labelled
separately throughout and must not be conflated.

## 1. Measured position

Read from the AWS Billing and Cost Management console on **November 20, 2026**.

| Field | Value | Source |
| --- | --- | --- |
| Credits remaining | **USD 108.53** | Billing console, Cost and usage |
| Free period ends | **2027-04-25** | Billing console; matches the Free Tier API |
| Days remaining in free period | **157** | Billing console |
| November 2026 cost to date | USD 21.95 | Billing console, current month |
| Forecasted month end | Data unavailable | Billing console |
| Credits on 2026-11-12 | USD 113.17 | [`aws-foundation.md`](aws-foundation.md) |
| Credit drawdown, Nov 12 to Nov 20 | USD 4.64 over 8 days | Difference of the two readings |

Re-read the credit balance and expiry with:

```bash
aws freetier get-account-plan-state \
  --region us-east-1 \
  --query '{plan:accountPlanType,status:accountPlanStatus,credits:accountPlanRemainingCredits,expires:accountPlanExpirationDate}' \
  --output table
```

**Access to the account ends when credits are depleted or the free period ends,
whichever comes first.** Both must be tracked; neither alone is sufficient.

## 2. What the environment costs

List prices for `us-east-2`, Linux/x86, on demand. Fargate is billed at
USD 0.04048 per vCPU-hour and USD 0.004445 per GB-hour. Re-check these rates
before relying on them for a decision; they are not measured values.

### Per-service Fargate cost

| Service | vCPU | GiB | Min tasks | Max tasks | USD/task-hour |
| --- | ---: | ---: | ---: | ---: | ---: |
| Kong | 0.25 | 0.5 | 1 | 3 | 0.0123 |
| Web | 0.5 | 1 | 1 | 4 | 0.0247 |
| Auth | 0.25 | 0.5 | 1 | 3 | 0.0123 |
| Case | 0.25 | 0.5 | 1 | 3 | 0.0123 |
| AI | 1.0 | 2 | 1 | 2 | 0.0494 |
| Knowledge | 0.5 | 1 | 1 | 3 | 0.0247 |
| Keycloak | 0.5 | 2 | 1 | 1 | 0.0291 |
| **Total at minimum** | 3.25 | 7.5 | **7** | | **0.1649** |
| **Total at maximum** | 8.25 | 17.5 | | **19** | **0.4118** |

Task sizes come from [`ecs.yaml`](ecs.yaml) and [`ecs-keycloak.yaml`](ecs-keycloak.yaml).
Scaling bounds come from the same templates and are described in
[`ecs.md`](ecs.md#auto-scaling-policies).

### Daily cost by component

| Component | Rate | USD/day idle | USD/day at scaling ceiling |
| --- | --- | ---: | ---: |
| Fargate tasks | see table above | 3.96 | 9.88 |
| NAT gateway and Elastic IP | USD 0.050/hour plus USD 0.045/GB | 1.20 | 1.20 |
| Application Load Balancer | USD 0.0225/hour plus LCU | 0.54 | 1.04 |
| RDS `db.t4g.micro` | USD 0.016/hour | 0.38 | 0.38 |
| RDS gp3 storage, 20 GiB | USD 0.115/GiB-month | 0.08 | 0.08 |
| Secrets Manager, 11 secrets | USD 0.40/secret-month | 0.14 | 0.14 |
| ECR storage, about 5 GiB | USD 0.10/GiB-month | 0.02 | 0.02 |
| CloudWatch Logs and Cloud Map | ingestion and registrations | 0.06 | 0.11 |
| **Total** | | **about 6.40** | **about 12.85** |

"Idle" means every stack deployed and every service at its minimum of one task,
with no traffic. The environment costs about **USD 6.40 per day simply by
existing**. That is the number the teardown procedure exists to avoid.

The eleven secrets are the six created by [`rds.yaml`](rds.yaml) and the five
created by [`ecs-keycloak.yaml`](ecs-keycloak.yaml). Provider-key secrets from
SCRUM-87 are additional.

### Why the measured drawdown is lower than the estimate

The measured credit drawdown is USD 4.64 over eight days, about USD 0.58 per
day. The list-price estimate for a fully deployed stack is about USD 6.40 per
day. The gap has three causes, and none of them should be treated as a discount
that will continue:

1. The stack was built up progressively during that window. The foundation
   existed from November 12, the ALB from November 18, and the ECS services
   only from November 18 onward. The full stack has not yet run for a clean
   24-hour period.
2. Free plan service allowances absorb part of the usage before credits are
   drawn down.
3. Credit application lags usage. A reading taken today does not reflect the
   last day of consumption.

**Plan against USD 6.40 per day.** Treat USD 0.58 per day as a floor that will
not hold once the stack runs continuously.

### Outstanding measurement

Task 13 asks for the actual daily burn after the stack has run for a day. The
clean 24-hour measurement has **not** been taken, because the stack has not yet
been up for an uninterrupted day with no deployment activity. To close this gap:

```bash
aws ce get-cost-and-usage \
  --time-period Start=2026-11-19,End=2026-11-21 \
  --granularity DAILY \
  --metrics UnblendedCost \
  --group-by Type=DIMENSION,Key=SERVICE \
  --region us-east-1 \
  --output table
```

Record the result in the table in section 1, with the dates covered and whether
the stack was fully deployed for the whole period. Until that is done, the
runway figures below rest on the list-price estimate.

## 3. Runway

Using the measured credit balance and the estimated daily cost:

| Scenario | Cost | Runway from 2026-11-20 |
| --- | ---: | --- |
| Fully torn down, residual only | USD 0.09/day | Outlasts the free period; about USD 14 total to 2027-04-25 |
| Deployed but idle | USD 6.40/day | About **17 days** of continuous uptime |
| Deployed at the scaling ceiling | USD 12.85/day | About **8 days** of continuous uptime |

Accounting for the residual cost across the whole free period leaves about
**USD 94 for active uptime**, which buys roughly **355 stack-hours**: about 15
full days, or about 89 four-hour working sessions.

**The binding constraint depends on usage.** Averaged over the 157 remaining
days, 355 stack-hours is about **2.3 hours of uptime per day**. Below that
average the free period expiry on 2027-04-25 is what ends the account; above
it, the credits run out first. The environment must therefore be torn down
between sessions rather than left running.

## 4. What persists between sessions

**Decision: full teardown and re-seed, with the automatic RDS final snapshot as
the fallback.**

The RDS instance carries `DeletionPolicy: Snapshot` and
`UpdateReplacePolicy: Snapshot` ([`rds.yaml:172`](rds.yaml)), so deleting the
stack produces a final snapshot without any extra step. Full teardown and
snapshot retention are therefore not competing options: the cheap path produces
the insurance for free.

| What | Fate on teardown | Why |
| --- | --- | --- |
| Application data in RDS | Captured in the automatic final snapshot, then re-seeded on rebuild | Re-seeding is cheaper than keeping a database running at USD 0.46/day |
| ECR repositories and images | Retained; `DeletionPolicy: Retain` on all seven repositories ([`ecr.yaml`](ecr.yaml)) | Rebuilding images costs far more time than USD 0.02/day of storage |
| Keycloak secrets | Retained on stack deletion ([`ecs.md`](ecs.md)) | Required to rebuild against the same realm; pass through the `Existing...` parameters |
| RDS secrets | Deleted with the RDS stack | Regenerated on rebuild |
| ACM certificate | **Destroyed** with the `retedai-alb` stack | It has no `DeletionPolicy`; see the warning in section 5 |
| Cost budget | **Never deleted** | It lives outside every stack, by design |

### A caveat on re-seeding

The task description assumes re-seeding is cheap "once the seed loader works."
Per the SCRUM-88 record, `db/seed/load_seed.py` was fixed to require and send
`SEED_ACCESS_TOKEN` and its unit tests pass, but **it has not yet been shown to
populate the deployed AWS stack successfully**. Until one rebuild completes a
verified re-seed:

- Do not delete the final RDS snapshot after a teardown.
- Treat snapshot restore as the primary recovery path and re-seeding as the one
  being proven.
- Record the outcome of the first deployed re-seed in this file and remove this
  caveat once it succeeds.

## 5. Teardown

Two depths. Choose by how long the environment will be idle.

### Before either teardown: record the stack parameters

A rebuild needs the parameter values the stacks were deployed with. Capture
them first, or the rebuild becomes guesswork.

```bash
mkdir -p docs/deploy/evidence/scrum-90
for stack in retedai-foundation retedai-rds retedai-alb retedai-ecs; do
  aws cloudformation describe-stacks \
    --stack-name "$stack" \
    --region us-east-2 \
    --query 'Stacks[0].{Parameters:Parameters,Outputs:Outputs}' \
    --output json \
    --no-cli-pager > "docs/deploy/evidence/scrum-90/${stack}-state.json"
done
```

Record ARNs and parameter names. **Never record a secret value**: the Keycloak
and database passwords stay in Secrets Manager and must not reach this
repository.

### Shallow teardown: idle up to about three days

Removes the Fargate tasks, which are the largest single cost, and leaves the
networking, load balancer, certificate and database in place so the rebuild is
a single stack deployment.

1. Confirm no load test is running. A forgotten k6 process keeps services
   scaled out while you believe the environment is quiet.
2. Delete the ECS stack. This removes all seven services, their scalable
   targets, Cloud Map registrations and log groups. The Keycloak secrets are
   retained.

   ```bash
   aws cloudformation delete-stack --stack-name retedai-ecs --region us-east-2 --no-cli-pager
   aws cloudformation wait stack-delete-complete --stack-name retedai-ecs --region us-east-2
   ```

3. Confirm the stack is gone:

   ```bash
   aws cloudformation describe-stacks --stack-name retedai-ecs --region us-east-2 --no-cli-pager
   ```

   A `ValidationError` stating the stack does not exist is the expected result.

**Remaining cost: about USD 2.25 per day** (NAT gateway, ALB, RDS). Saves about
USD 4.15 per day. Rebuild takes roughly fifteen minutes.

### Deep teardown: idle more than about three days

Removes everything billable. Residual cost falls to about USD 0.09 per day.

1. Complete the shallow teardown above.
2. Delete the ALB stack.

   > **Warning.** The ACM certificate is defined in [`alb.yaml:89`](alb.yaml)
   > with no `DeletionPolicy`, so deleting this stack destroys it. The rebuild
   > then needs a **new DNS validation record in Cloudflare** and a **new
   > application CNAME**, because the replacement ALB gets a different DNS
   > name. Confirm the Cloudflare owner is available before doing this.

   ```bash
   aws cloudformation delete-stack --stack-name retedai-alb --region us-east-2 --no-cli-pager
   aws cloudformation wait stack-delete-complete --stack-name retedai-alb --region us-east-2
   ```

   Then remove the public application CNAME from Cloudflare. Leave any
   unrelated records on the parent domain untouched.

3. Disable RDS deletion protection, then delete the stack. The final snapshot
   is taken automatically.

   ```bash
   aws cloudformation deploy \
     --stack-name retedai-rds \
     --template-file rds.yaml \
     --region us-east-2 \
     --parameter-overrides DeletionProtectionEnabled=false \
     --no-cli-pager

   aws cloudformation delete-stack --stack-name retedai-rds --region us-east-2 --no-cli-pager
   aws cloudformation wait stack-delete-complete --stack-name retedai-rds --region us-east-2
   ```

   Record the snapshot identifier; the rebuild may need it.

   ```bash
   aws rds describe-db-snapshots \
     --snapshot-type manual \
     --region us-east-2 \
     --query 'sort_by(DBSnapshots,&SnapshotCreateTime)[-1].{id:DBSnapshotIdentifier,created:SnapshotCreateTime,gb:AllocatedStorage}' \
     --output table
   ```

4. Delete the foundation stack. This removes the NAT gateway and Elastic IP,
   the single largest fixed cost.

   ```bash
   aws cloudformation delete-stack --stack-name retedai-foundation --region us-east-2 --no-cli-pager
   aws cloudformation wait stack-delete-complete --stack-name retedai-foundation --region us-east-2
   ```

5. Verify nothing billable survived:

   ```bash
   aws cloudformation list-stacks \
     --region us-east-2 \
     --stack-status-filter CREATE_COMPLETE UPDATE_COMPLETE \
     --query 'StackSummaries[].StackName' --output table

   aws ec2 describe-nat-gateways --region us-east-2 \
     --filter Name=state,Values=available \
     --query 'NatGateways[].NatGatewayId' --output table

   aws elbv2 describe-load-balancers --region us-east-2 \
     --query 'LoadBalancers[].LoadBalancerName' --output table

   aws rds describe-db-instances --region us-east-2 \
     --query 'DBInstances[].DBInstanceIdentifier' --output table
   ```

   Only `retedai-ecr` should remain in the stack list. The other three commands
   should return empty tables.

### Never delete

- The cost budget `retedai-credit-budget 2.`. It is deliberately outside every
  stack so that teardown cannot remove the cost alerts.
- The retained Keycloak secrets, until the realm is genuinely finished with.
- The final RDS snapshot, until a rebuild has verified a successful re-seed.
- The seven ECR repositories. They are `Retain` by design and cost about
  USD 0.02 per day.

## 6. Rebuild

Order matters: each stack consumes the previous one's outputs.

1. **Check the account first.** Run the `get-account-plan-state` command from
   section 1. If credits are below about USD 15, a full rebuild plus a working
   session will exhaust them; raise it with the team before deploying.
2. **Foundation.** Creates the VPC, subnets, NAT gateway, security groups and
   Cloud Map namespace.

   ```bash
   aws cloudformation deploy \
     --stack-name retedai-foundation \
     --template-file foundation.yaml \
     --region us-east-2 \
     --parameter-overrides ProjectName=retedai EnvironmentName=demo NamespaceName=retedai.local \
     --tags Project=ReTedAI Environment=demo ManagedBy=CloudFormation \
     --no-cli-pager
   ```

3. **RDS.** Deploy with the subnet and security-group outputs of the foundation
   stack and `DeletionProtectionEnabled=true`. To restore instead of re-seeding,
   supply the recorded snapshot identifier rather than creating an empty
   instance.
4. **Database initialisation.** Creates the `keycloak` database and applies the
   schemas in `db/init`.

   ```bash
   STACK_NAME=retedai-rds AWS_REGION=us-east-2 bash db/aws/init_rds.sh
   ```

   Skip this step if the instance was restored from a snapshot.
5. **ECR.** The repositories are retained, so deploy the stack only if it was
   deleted. Images from the previous session are still present; push new ones
   only if the code changed.

   ```bash
   bash scripts/push-images.sh us-east-2 retedai-ecr https://retedai.diwaspandit.com.np
   ```

6. **ALB.** Deploy the stack, then complete the ACM DNS validation in
   Cloudflare and point the application CNAME at the new ALB DNS name. Follow
   phases 4 and 5 of [`README.md`](README.md). Wait for the certificate to
   reach `ISSUED` before deploying ECS.
7. **ECS.** Deploy with the recorded parameters, the new Kong target group ARN,
   and the retained Keycloak secret ARNs passed through
   `ExistingKeycloakBootstrapAdminSecretArn`,
   `ExistingKeycloakAnalystSecretArn`, `ExistingKeycloakApproverSecretArn`,
   `ExistingKeycloakAdminSecretArn` and `ExistingKeycloakCaseSyncSecretArn`.
   Acknowledge `CAPABILITY_IAM`. See [`ecs.md`](ecs.md#stack-inputs).
8. **Keycloak realm.**

   ```bash
   python scripts/provision_keycloak_realm.py \
     --url https://retedai.diwaspandit.com.np \
     --stack retedai-ecs \
     --region us-east-2
   ```

9. **Seed data**, if the database was not restored from a snapshot. Obtain an
   admin-role bearer token and export it without writing it to disk or shell
   history.

   ```bash
   CASE_SERVICE_URL=https://retedai.diwaspandit.com.np/api \
   KNOWLEDGE_SERVICE_URL=https://retedai.diwaspandit.com.np/api/knowledge \
   python db/seed/load_seed.py
   ```

10. **Verify.**

    ```bash
    python scripts/smoke_test.py
    python scripts/verify_ecs_autoscaling.py
    ```

11. **Record** the new ALB DNS name, certificate ARN and target group ARN in
    [`README.md`](README.md), and note the rebuild date and whether the re-seed
    succeeded in section 4 of this file.

Budget roughly ninety minutes for a deep rebuild, most of it waiting for
certificate validation and RDS creation.

## 7. Scaling ceilings as a cost control

Task 13 requires that a runaway load test cannot empty the account. The
per-service maximums already set in [`ecs.yaml`](ecs.yaml) and documented in
[`ecs.md`](ecs.md#auto-scaling-policies) provide that bound. They were
exercised under real load during SCRUM-89 and are **not** changed by this task;
what follows records the ceiling they impose.

| Bound | Value |
| --- | ---: |
| Maximum tasks across all seven services | 19 |
| Maximum vCPU | 8.25 |
| Maximum memory | 17.5 GiB |
| Maximum total cost per hour, all services pinned at maximum | about USD 0.54 |
| Cost of a load test left running overnight, 12 hours | about **USD 6.45** |
| Cost of a load test left running a full 24 hours | about **USD 12.85** |

A full day of runaway load therefore costs about **12 percent of the remaining
credits**. It is expensive and must be caught, but it cannot empty the account
before the daily budget check finds it. That is the property Task 13 asks for.

Two limits are doing the work:

- **AI is capped at two tasks.** This bounds both Fargate cost and concurrency
  against the external Anthropic and OpenAI APIs, which are billed separately
  from AWS credits and are **not** protected by the AWS budget.
- **Keycloak is capped at one task** for correctness rather than cost; see the
  caching constraint in [`ecs.md`](ecs.md).

Before any deliberate load test:

1. Confirm the service maximums are unchanged.
2. Set an end time and a hard stop for the load generator before starting it.
3. Check the budget and credit balance within 24 hours of finishing, regardless
   of what the test showed.

## 8. Budget monitoring

### Owner and cadence

| When | Who | What |
| --- | --- | --- |
| Each weekday while any stack is deployed | Dipesh Pandit | Credits remaining and current-month cost on the Billing console home page |
| Within 24 hours of any load test | Whoever ran the test | Same two figures, compared against the pre-test reading |
| Mondays while fully torn down | Dipesh Pandit | Credits remaining, and confirmation that no stack has reappeared |
| Before every deploy | Whoever deploys | `get-account-plan-state`, per section 6 step 1 |

The owner is assigned here because they hold console access; change this table
if the team reassigns it.

### A gap in the existing alerts

The budget `retedai-credit-budget 2.` alerts on **monthly cost** at 10, 20, 85
and 100 percent of USD 100, plus a forecast alert
([`aws-foundation.md`](aws-foundation.md#cost-budget)). It does **not** alert on
the credit balance, which is the figure that actually governs how long the
account survives. A month can look healthy against a USD 100 budget while the
credit balance falls toward zero.

The manual credit check in the cadence table above is the only control covering
that balance. Do not skip it on the grounds that no budget alert has fired.

### Responding to an alert

| Trigger | Action |
| --- | --- |
| 10 percent / USD 10 actual | Confirm the spend is explained by planned work. Note it; no action if expected. |
| 20 percent / USD 20 actual | Tear down the same day unless a demo falls within the next 24 hours. |
| 85 percent / USD 85 actual | Deep teardown immediately. No further deploys without a team decision. |
| 100 percent actual or forecast | Deep teardown and escalate. The account is at risk. |
| Credits below USD 20 | Deep teardown. Remaining sessions must be planned and time-boxed in advance. |

AWS Budgets is a delayed monitoring control, not a hard stop. An alert confirms
that money has already been spent.

## 9. End of the free period

The free period ends on **2027-04-25**. On that date AWS closes access to
services regardless of the credit balance. Before then:

- Export anything needed for assessment or demonstration: evidence screenshots,
  cost reports and the final RDS snapshot if its data matters.
- Do not plan any demonstration that depends on the AWS environment after that
  date without first confirming how the account will be funded.

## 10. References

- [AWS Fargate pricing](https://aws.amazon.com/fargate/pricing/)
- [Amazon RDS pricing](https://aws.amazon.com/rds/pricing/)
- [Elastic Load Balancing pricing](https://aws.amazon.com/elasticloadbalancing/pricing/)
- [Amazon VPC pricing, NAT gateway](https://aws.amazon.com/vpc/pricing/)
- [AWS Secrets Manager pricing](https://aws.amazon.com/secrets-manager/pricing/)
- [AWS Budgets](https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-managing-costs.html)
- [CloudFormation DeletionPolicy](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-attribute-deletionpolicy.html)
- [`aws-foundation.md`](aws-foundation.md) for the account, budget and network inventory
- [`ecs.md`](ecs.md) for service sizing and auto-scaling policies
- [`README.md`](README.md) for the ALB, certificate and DNS procedures
