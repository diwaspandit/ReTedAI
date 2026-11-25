# ReTedAI image publishing (SCRUM-79)

Publish six images from the repository's Dockerfiles. SCRUM-86 removed Automation.
Kong uses the custom gateway image with its routing template and startup script.
The ECR repositories are defined in `ecr.yaml`.

SCRUM-85 adds a separate production Keycloak repository and an explicit
Keycloak-only publishing mode. The existing six-image command is unchanged.

## Prerequisites

- Docker Desktop is running, and Docker Buildx is available.
- AWS CLI is installed and signed in to the intended account and region.
- The ECR CloudFormation stack exists, with the six repository URI outputs.
- All source and build-configuration changes are committed. The publishing script
  requires a clean working tree and derives its tag from the full current commit SHA.
- The public Keycloak base URL is known. Web embeds it during the image build.

For a fresh environment, deploy `docs/deploy/ecr.yaml` through CloudFormation.
Its defaults create `retedai/demo/<service>` repositories, enable scan-on-push
and immutable tags, and retain the newest ten images. Repositories are retained
if the stack is deleted. After teardown, check for those retained resources
before creating another stack with the same repository names.

### Production Keycloak (SCRUM-85)

Before publishing Keycloak, update the existing `retedai-ecr` stack with the
current `ecr.yaml` when authorized. Review the change set: it should add only
`KeycloakRepository` and its URI output; the six existing repositories are
unchanged. The new repository has the same encryption, immutable tags,
scan-on-push, lifecycle, and retention settings as the others. No repository is
created by the publishing script.

From a clean, committed revision, publish only Keycloak using Git Bash or Bash:

```sh
bash scripts/push-images.sh us-east-2 retedai-ecr --keycloak-only
```

This mode reads `KeycloakRepositoryUri`, builds `db/keycloak/production` for
`linux/amd64`, and publishes the custom optimized image with the full commit SHA
tag. It does not build, pull, inspect, or publish any of the six application
images. It uses the same account/region checks, repository checks, password-stdin
ECR login, existing-image reuse, interrupted-run recovery, and digest reporting
as the application publisher. Use the printed image URI/digest for the ECS
`KeycloakImage` input; publishing does not update ECS.

The image contains the production realm and startup guard. Database, bootstrap,
user, and client credentials are injected by ECS from Secrets Manager at runtime;
none are requested or passed to the build. Keycloak's runtime hostname comes
from the ECS configuration, so this mode needs no public-URL build argument.
RDS initialization can be verified separately before deployment; it is not
required to build the image.

Local publisher tests use fake AWS, Docker, and Git commands and do not publish:
`python -B -m unittest discover -s scripts/tests -p test_push_images.py -v`.
The publisher's LF line endings are enforced by `scripts/.gitattributes`.

## Build and push

### macOS and Linux

From the repository root, confirm the account and commit, then publish. Replace
`retedai-ecr` if your repository stack has another name.

```sh
aws sts get-caller-identity --query Account --output text --region us-east-2
git rev-parse HEAD
bash scripts/push-images.sh us-east-2 retedai-ecr https://retedai.diwaspandit.com.np
```

### Windows

Start Docker Desktop in Linux-container mode. Install AWS CLI and Git for
Windows, which includes Git Bash. Open Git Bash in the repository directory
(File Explorer's **Open Git Bash here** option), then run the same three commands
above. The script is written for Bash, so use Git Bash to run it on Windows.
Check that `aws --version`, `docker info`, and `docker buildx version` work in
that shell and complete your team's AWS CLI sign-in before publishing.

WSL is another option. Enable Docker Desktop integration for your WSL
distribution, install and sign in to AWS CLI inside WSL, and run the commands
from the repository directory in the WSL terminal. Windows AWS credentials and
configuration may need to be configured separately inside WSL.

Save `scripts/push-images.sh` with LF line endings. If Git Bash reports an error
containing `\r` or `bash\r`, open the file in your editor, change its line endings
from CRLF to LF, and save it. Include that correction in your commit before
running the publisher, which requires a clean working tree.

The script gets repository URIs from CloudFormation outputs and authenticates
Docker using an ECR login token through standard input. It checks repository
settings, builds missing images for `linux/amd64`, checks Web for Vitest and
Testing Library packages, then pushes the images. It prints each published URI
and digest for the ECS image parameters.

The `--pull` build option refreshes base images for new builds. Source SHA tags
identify the source revision. External base images and build inputs can still
change, so retain the published image and its digest for reproducibility.
Keep credentials and API keys in Secrets Manager, outside Docker build arguments.

## Resume and rollback

After an interrupted run, rerun the same command from the same clean commit with
the same inputs. Completed SHA-tagged images are reused. Missing images are
built and pushed. Web images carry an `ai.retedai.keycloak-url` label, which the
script checks before reusing them. An older image without this label requires a
new committed revision for publication with this script.

Publishing images does not update ECS. To roll back, update the appropriate
parent ECS image parameter to a previously recorded URI and digest and review
the change set. Confirm that the image is still present in ECR first.
The ten-image lifecycle window can expire an older running or rollback image.
Review that window before publishing enough versions to remove needed images.

## Verify the final Web image

The Web runner stage copies Next.js standalone output, static files, and public
assets from the builder. Vitest is a development dependency. The publishing
script checks the actual runtime filesystem before pushing new images.

To inspect an existing image independently, use its exact ECR URI and tag in
place of `WEB_IMAGE_URI` after authenticating Docker to ECR.

```sh
docker pull --platform linux/amd64 WEB_IMAGE_URI
docker run --rm --platform linux/amd64 --network none --entrypoint sh WEB_IMAGE_URI -c \
  'find /app/node_modules -type d \( -name vitest -o -name @vitest -o -name @testing-library \) -print'
```

A successful command with no listed directories confirms the checked test
packages are absent. A command error requires investigation before recording
that check as passed.

### Windows PowerShell image inspection

The publishing script runs in Git Bash or WSL. For the independent image check,
PowerShell can authenticate Docker, pull the image, and inspect it directly.
Replace `PASTE_WEB_IMAGE_URI` with the Web image URI including its SHA tag.
Run each command on its own line.

```powershell
$WebImageUri = 'PASTE_WEB_IMAGE_URI'
$EcrRegistry = ($WebImageUri -split '/')[0]
aws ecr get-login-password --region us-east-2 | docker login --username AWS --password-stdin $EcrRegistry
docker pull --platform linux/amd64 $WebImageUri
docker run --rm --platform linux/amd64 --network none --entrypoint sh $WebImageUri -c 'find /app/node_modules -type d \( -name vitest -o -name @vitest -o -name @testing-library \) -print'
```

The package check should exit successfully and print no matching directories.
If authentication or image download fails, resolve that error before continuing.

## ECR verification and findings

The student reported checking the six repositories in Ohio (`us-east-2`),
SHA-tagged images, immutable tags, scan-on-push for all repositories, and the
ten-image lifecycle rule. A completed scan was reported for Case. Record the
scan status and findings for the other images when checking them.

Case scan findings reported during this task were three High and thirteen
Medium findings. The High findings were identified as follows.

| CVE | Reported installed package |
| --- | --- |
| CVE-2026-85091 | zlib `1.3.dfsg+really1.3.1-1` |
| CVE-2026-19499 | glibc `2.41-12+deb13u4` |
| CVE-2026-5435 | glibc `2.41-12+deb13u4` |

Debian lists a zlib fix at `1:1.3.dfsg+really1.3.1-1+deb13u1`.
Its trackers list the reported glibc package as vulnerable. Check current
Debian 13 package status before choosing an update and rescan the resulting
image. The reported counts apply to the inspected image, not to future builds.

- [Debian zlib tracker](https://security-tracker.debian.org/tracker/CVE-2026-85091)
- [Debian glibc formatting tracker](https://security-tracker.debian.org/tracker/CVE-2026-19499)
- [Debian glibc DNS tracker](https://security-tracker.debian.org/tracker/CVE-2026-5435)

On November 19, 2026, the student reported successfully authenticating Docker,
pulling the SHA-tagged Web image, and inspecting its runtime packages. The check
found no Vitest, @vitest, or @testing-library directories. The exact inspected
image URI and digest were not supplied in the conversation.

Script checks have covered syntax, help output, and simulated reuse, interrupted
publication, and conflicting Web build settings. Live execution of the publishing
script remains pending. Record the final SHA, six image URIs and digests, and
scan statuses after running.
