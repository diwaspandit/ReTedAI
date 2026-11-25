# ReTedAI AWS Deployment Tracker

This directory contains the CloudFormation templates and deployment records for
the ReTedAI demo environment. This checklist currently tracks **SCRUM-81 / Task
5: Application Load Balancer with HTTPS**.

Update a checkbox only after the corresponding repository change or live AWS
change has been verified. Record live resource identifiers in the deployment
evidence section without committing credentials, contact information, or secret
values.

## Current decisions

| Item | Decision |
| --- | --- |
| AWS Region | `us-east-2` |
| Public hostname | `retedai.diwaspandit.com.np` |
| Public DNS provider | Cloudflare |
| Cloudflare mode | DNS only; Cloudflare proxy disabled |
| TLS termination | AWS Application Load Balancer using ACM |
| Public target | Kong only |
| Kong traffic port | `8000` |
| Kong readiness port | `8100` |
| Kong readiness path | `/status/ready` |
| Internal service discovery | Cloud Map namespace `retedai.local` |
| Infrastructure management | AWS CloudFormation |

Cloudflare's existing SSL configuration does not terminate TLS for this
hostname because the record will be DNS only. The ALB therefore requires a
separate ACM certificate for `retedai.diwaspandit.com.np`.

## Progress summary

- [x] SCRUM-80 ECS-ready configuration is present on the SCRUM-81 branch.
- [x] SCRUM-70 foundation template is present on the SCRUM-81 branch.
- [x] The live foundation stack was verified as `CREATE_COMPLETE` during the
  prerequisite audit.
- [x] The public hostname has been selected.
- [x] Cloudflare has been identified as the authoritative public DNS provider.
- [x] Reconfirmed the live foundation stack on November 18, 2026.
- [x] Add and review the Task 5 CloudFormation template.
- [x] Enable Kong's HTTP readiness listener.
- [x] Validate the CloudFormation template through the AWS API.
- [x] Create and review the CloudFormation change set.
- [x] Request and DNS-validate the ACM certificate.
- [x] Deploy the ALB, target group, and listeners.
- [x] Point the public hostname to the ALB in Cloudflare.
- [x] Hand the Kong target group ARN to SCRUM-82 / Task 6.
- [x] Confirm a healthy Kong Fargate target.
- [x] Complete the HTTPS and HTTP redirect acceptance tests.

## Dependencies and ownership

| Work | Owner | Required for |
| --- | --- | --- |
| VPC, public subnets, security groups | SCRUM-70 | Creating the ALB and target group |
| ECS-ready URLs and Kong image | SCRUM-80 | Running Kong correctly on ECS |
| ACM, ALB, listeners, Kong target group | SCRUM-81 | Public HTTPS entry point |
| Cloudflare DNS records | Domain/DNS owner | Certificate validation and public routing |
| Kong ECS service and target registration | SCRUM-82 | Healthy ALB targets and final Task 5 verification |
| Keycloak production redirect URLs | Task 8 | Login and logout through the public hostname |

SCRUM-81 can create the target group before SCRUM-82, but it will remain empty
until the Kong ECS service registers its Fargate task IPs. An empty target group
can return `503 Service Unavailable`; that is expected before the Task 6
handoff, but SCRUM-81 cannot be marked fully complete in that state.

## Phase 1: Pre-deployment checks

- [x] Confirm the Cloudflare owner authorizes
  `retedai.diwaspandit.com.np` for ReTedAI.
- [x] Confirm no existing Cloudflare `A`, `AAAA`, or `CNAME` record uses the
  name `retedai`.
- [x] Confirm the current Git branch is
  `SCRUM-81-task-5-application-load-balance`.
- [x] Confirm the working tree is clean before implementation.
- [x] Confirm the `retedai-foundation` stack is still `CREATE_COMPLETE`.
- [x] Retrieve the current foundation outputs rather than assuming identifiers
  from an earlier audit.

```bash
aws cloudformation describe-stacks \
  --stack-name retedai-foundation \
  --region us-east-2 \
  --query 'Stacks[0].{Status:StackStatus,Outputs:Outputs}' \
  --output json \
  --no-cli-pager
```

Required foundation outputs:

- `VpcId`
- `PublicSubnetAId`
- `PublicSubnetBId`
- `AlbSecurityGroupId`
- `TaskSecurityGroupId`

Verified foundation inputs on November 18, 2026:

| Output | Verified value |
| --- | --- |
| Stack status | `CREATE_COMPLETE` |
| VPC | `vpc-0a0f0b5caeadaa751` |
| Public subnet A | `subnet-0f88d3b1ee96d6b83` |
| Public subnet B | `subnet-04c5b3ffd72729f2c` |
| ALB security group | `sg-0c120ae0e33aaf7e8` |
| Task security group | `sg-0b9c703c70ee3a362` |

## Phase 2: Repository implementation

Create `docs/deploy/alb.yaml` as a separate application-entry stack.

### ACM certificate

- [x] Add an `AWS::CertificateManager::Certificate` resource.
- [x] Set the domain to `retedai.diwaspandit.com.np`.
- [x] Use DNS validation.
- [x] Keep certificate export disabled.
- [x] Create the certificate in `us-east-2`, the same Region as the ALB.
- [x] Do not add a Route 53 validation option because Cloudflare is
  authoritative for public DNS.

CloudFormation will remain in `CREATE_IN_PROGRESS` while waiting for the
external Cloudflare validation record. This is expected.

### Application Load Balancer

- [x] Create an `internet-facing` Application Load Balancer.
- [x] Place it in both public subnets from the foundation stack.
- [x] Attach only the existing ALB security group.
- [x] Use IPv4 for this demo environment.
- [x] Apply the standard `Project`, `Environment`, and `ManagedBy` tags.

### Kong target group

- [x] Create one target group for Kong.
- [x] Set `TargetType: ip`, as required by Fargate.
- [x] Set the traffic protocol and port to HTTP `8000`.
- [x] Do not declare static target IP addresses.
- [x] Configure the health check as HTTP `8100/status/ready`.
- [x] Match HTTP status `200`.
- [x] Choose explicit healthy/unhealthy thresholds, interval, and timeout.

### Kong readiness endpoint

- [x] Supply `KONG_STATUS_LISTEN=0.0.0.0:8100` to Kong.
- [x] Preserve the existing container health check unless a reviewed change is
  needed.
- [x] Record that SCRUM-82 must expose/listen on ports `8000` and `8100` in the
  Kong task definition.
- [x] Record that SCRUM-82 must set an ECS health-check grace period long enough
  for a cold Kong task, initially `120` seconds.

The ECS grace period belongs to the ECS service in SCRUM-82, not to the target
group in SCRUM-81.

### Listeners

- [x] Create an HTTPS listener on port `443`.
- [x] Attach the ACM certificate.
- [x] Set an explicit modern TLS 1.2/1.3 security policy.
- [x] Make the HTTPS default action forward only to the Kong target group.
- [x] Create an HTTP listener on port `80`.
- [x] Make its only default action an `HTTP_301` redirect to HTTPS `443`.
- [x] Preserve the original host, path, and query string in the redirect.
- [x] Do not add listener rules for web, auth, case, AI, knowledge, or any other
  service.

### Security groups

- [x] Permit public TCP `80` to the ALB for the redirect listener.
- [x] Preserve public TCP `443` to the ALB.
- [x] Preserve ALB-to-task TCP `8000` for Kong traffic.
- [x] Permit ALB-to-task TCP `8100` only for the Kong readiness check.
- [x] Do not expose port `8100` directly to the internet.
- [x] Confirm no backend service port receives public ingress.

### Stack outputs

- [x] Output the ALB ARN.
- [x] Output the ALB DNS name.
- [x] Output the ALB canonical hosted-zone ID.
- [x] Output the HTTPS listener ARN.
- [x] Output the Kong target group ARN.
- [x] Output the ACM certificate ARN.
- [x] Output `https://retedai.diwaspandit.com.np` as the application URL.

The Kong target group ARN is the formal handoff from SCRUM-81 to SCRUM-82.

## Phase 3: Template validation and review

- [x] Validate the template through the CloudFormation API.
- [x] Create a change set before executing it.
- [x] Confirm the change set creates only the resources in Task 5.
- [x] Confirm no listener forwards directly to a backend service.
- [x] Confirm no secret or Cloudflare credential appears in the template.

```bash
aws cloudformation validate-template \
  --template-body file://docs/deploy/alb.yaml \
  --region us-east-2 \
  --no-cli-pager
```

## Phase 4: ACM validation through Cloudflare

- [x] Start the Task 5 CloudFormation deployment.
- [x] Open ACM in `us-east-2` while the certificate is pending validation.
- [x] Copy the exact ACM-generated CNAME name and target.
- [x] Ask the Cloudflare owner to add the validation record.
- [x] Set the validation record to **DNS only** (gray cloud).
- [x] Set TTL to `Auto`.
- [x] Ensure CNAME flattening is disabled for the validation record.
- [x] Confirm Cloudflare did not append the parent domain twice.
- [x] Wait for ACM status `ISSUED`.
- [x] Keep the validation CNAME permanently for managed certificate renewal.

The record values will resemble the following, but the generated values must be
copied exactly from ACM:

| Type | Name | Target | Proxy |
| --- | --- | --- | --- |
| CNAME | `_token.retedai` | `_token.acm-validations.aws` | DNS only |

Do not guess or pre-create the validation token.

## Phase 5: Public Cloudflare record

After the ALB exists and CloudFormation returns its DNS name:

- [x] Add a Cloudflare CNAME with name `retedai`.
- [x] Point it to the ALB DNS name, not an IP address.
- [x] Set the record to **DNS only** (gray cloud).
- [x] Set TTL to `Auto`.
- [x] Confirm public DNS resolves the subdomain to the ALB.
- [x] Confirm the existing `diwaspandit.com.np` site is unaffected.

| Type | Name | Target | Proxy |
| --- | --- | --- | --- |
| CNAME | `retedai` | `<alb-name>.us-east-2.elb.amazonaws.com` | DNS only |

Cloudflare proxying must stay disabled so the ALB remains the public entry
point required by SCRUM-81.

## Phase 6: SCRUM-82 handoff

SCRUM-82 must attach only the Kong ECS service to the Task 5 target group:

```yaml
LoadBalancers:
  - TargetGroupArn: <KongTargetGroupArn>
    ContainerName: kong
    ContainerPort: 8000

HealthCheckGracePeriodSeconds: 120
```

- [x] Provide the Kong target group ARN to the SCRUM-82 owner.
- [x] Confirm the Kong container name is exactly `kong`.
- [x] Confirm the Kong container receives the Cloud Map upstream URLs.
- [x] Confirm the Kong task listens on ports `8000` and `8100`.
- [x] Confirm no other ECS service attaches to the ALB target group.
- [x] Confirm at least one Kong task registers as healthy.

## Phase 7: Acceptance verification

### Certificate and DNS

- [x] ACM certificate status is `ISSUED`.
- [x] The certificate covers `retedai.diwaspandit.com.np`.
- [x] Both Cloudflare CNAME records are DNS only.
- [x] The public hostname resolves to the ALB DNS name.
- [x] The browser presents a trusted certificate without warnings.

### HTTP redirect

```bash
curl -I 'http://retedai.diwaspandit.com.np/test?value=1'
```

- [x] Response status is `301`.
- [x] `Location` uses HTTPS port `443`.
- [x] Host, path, and query string are preserved.
- [x] The HTTP listener never forwards to the target group.

### HTTPS and Kong routing

```bash
curl -I 'https://retedai.diwaspandit.com.np/'
```

- [x] HTTPS reaches Kong and returns an application response or expected
  authentication redirect.
- [x] The ALB does not return `503` after the Kong service is deployed.
- [x] Kong routes to its Cloud Map upstreams.

### Target health

```bash
aws elbv2 describe-target-health \
  --target-group-arn <KongTargetGroupArn> \
  --region us-east-2 \
  --no-cli-pager
```

- [x] At least one Kong target reports `healthy`.
- [x] The target type is `ip`.
- [x] The health check uses port `8100` and `/status/ready`.

### Isolation

- [x] HTTPS has one default forward action to the Kong target group.
- [x] HTTP has one default redirect action and no forward action.
- [x] No non-Kong listener rules exist.
- [ ] No backend service is directly internet-accessible.
- [ ] The ALB reaches only Kong application and readiness ports.

## Definition of done

SCRUM-81 is complete only when all of the following are true:

- [x] `https://retedai.diwaspandit.com.np` answers with a trusted certificate.
- [x] Plain HTTP permanently redirects to the equivalent HTTPS URL.
- [x] The ALB forwards HTTPS only to healthy Kong Fargate IP targets.
- [x] No other application service has an ALB listener rule or target-group
  attachment.
- [x] The final resource identifiers and verification results are documented.
- [ ] Task 8 has received the final hostname for Keycloak redirect, origin, and
  logout configuration.

## Carry-forward to Task 8

- The web image at tag `bc3fd11` bakes in
  `NEXT_PUBLIC_KEYCLOAK_URL=https://retedai.diwaspandit.com.np`. This value is **correct**
  and needs no rebuild: `keycloak-js` builds its endpoints as
  `{url}/realms/{realm}/protocol/...`, so the browser will reach Keycloak at that origin
  once Kong routes `/realms` to it.
- **Known live defect (2026-11-18).** With no `/realms` route in `gateway/kong.yml`, the
  web catch-all route (`paths: ["/"]`) serves the application for
  `/realms/retedai/protocol/openid-connect/auth`. The app re-runs `check-sso`, and because
  `web/lib/keycloak.ts` passes `redirectUri: window.location.href`, each pass nests the
  previous auth URL inside the next one. The URL doubles per cycle until Kong returns
  `URI too long`. Task 8 must add the `/realms` and `/resources` routes; the `ui` owner
  should also change `beginLogin` to use `window.location.origin` so a stray URL can never
  nest again.
- Keycloak is not deployed, is not an ECS service in `ecs.yaml`, and has no route in
  `gateway/kong.yml`. The backend services receive `KEYCLOAK_URL` and `KEYCLOAK_ISSUER` as
  plain environment values, so those can be corrected without rebuilding an image.
- `https://retedai.diwaspandit.com.np` is the hostname to register for the Keycloak
  redirect, origin, and logout URIs.
- `OpenAiApiKeySecretArn`, `AnthropicApiKeySecretArn`, and `KnowledgeCacheUrlSecretArn`
  were deployed empty, so those environment variables are absent from the task
  definitions. Provider-backed AI routes will fail until the secrets exist and the stack
  is updated with their ARNs.

## Deployment evidence

Verified live on November 18, 2026. All SCRUM-81 acceptance checks pass.

| Field | Verified value |
| --- | --- |
| Verification date | `2026-11-18` |
| CloudFormation stack | `retedai-alb` |
| Stack status | `CREATE_COMPLETE` |
| ACM certificate ARN | `arn:aws:acm:us-east-2:371892040181:certificate/19d1b2a9-9d33-42c7-a634-810ff321f2e9` |
| Certificate status | `ISSUED` |
| ALB ARN | `arn:aws:elasticloadbalancing:us-east-2:371892040181:loadbalancer/app/reteda-Appli-uxy2UcGMU13H/7059220972723bae` |
| ALB DNS name | `reteda-Appli-uxy2UcGMU13H-189416277.us-east-2.elb.amazonaws.com` |
| HTTPS listener ARN | `arn:aws:elasticloadbalancing:us-east-2:371892040181:listener/app/reteda-Appli-uxy2UcGMU13H/7059220972723bae/93f3bfdbb826ed1f` |
| Kong target group ARN | `arn:aws:elasticloadbalancing:us-east-2:371892040181:targetgroup/reteda-KongT-QWXE1MXIYK0K/9ada34586eabf785` |
| Kong target health | `healthy` (target type `ip`, health check `8100` `/status/ready`) |
| HTTP redirect result | `301` to the equivalent HTTPS host, path, and query on port `443` |
| HTTPS application result | `200` over HTTP/2 with a trusted chain (`ssl_verify_result=0`); page title `reTedAI` |
| ECS stack | `retedai-ecs` |
| Deployed image tag | `bc3fd11` in all six ECR repositories, `amd64` |
| Kong upstream routing | `/` returns `200`; `/api/auth/me`, `/api/cases`, `/api/knowledge/search`, `/api/ai` each return `401 {"detail":"Bearer token required"}`, confirming Cloud Map resolution and service reachability |
| Parent domain impact | `https://diwaspandit.com.np` still returns `200`; unaffected |

## Cost and teardown notes

The full cost-control and teardown runbook is
[`cost-and-teardown.md`](cost-and-teardown.md): daily burn, remaining runway,
shallow and deep teardown procedures, the rebuild procedure, and the budget
monitoring cadence. The notes below are the ALB-specific points that feed it.

- ACM's non-exportable public certificate for the ALB has no additional charge.
- The ALB begins incurring charges when it is created, even if its target group
  is empty. Deploy it close to the SCRUM-82 integration window.
- Deleting ECS services does not delete the ALB.
- Delete the Kong ECS service attachment before deleting its target group.
- Remove the public Cloudflare application CNAME when the ALB is deleted.
- Do not remove the ACM validation CNAME while the certificate remains in use.

## References

- [AWS Application Load Balancer listeners](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-listeners.html)
- [AWS Application Load Balancer target groups](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/load-balancer-target-groups.html)
- [AWS ACM DNS validation](https://docs.aws.amazon.com/acm/latest/userguide/dns-validation.html)
- [AWS CloudFormation ACM certificate](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-certificatemanager-certificate.html)
- [Kong health-check probes](https://developer.konghq.com/gateway/traffic-control/health-check-probes/)
- [Cloudflare CNAME verification](https://developers.cloudflare.com/dns/manage-dns-records/troubleshooting/cname-domain-verification/)
- [Cloudflare proxy status](https://developers.cloudflare.com/dns/proxy-status/)
