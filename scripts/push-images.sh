#!/usr/bin/env bash
set -euo pipefail

if [[ "${1:-}" == "--help" ]]; then
  echo "Usage: bash scripts/push-images.sh REGION ECR_STACK PUBLIC_KEYCLOAK_URL|--keycloak-only"
  echo "Example: bash scripts/push-images.sh us-east-2 retedai-ecr https://retedai.diwaspandit.com.np"
  echo "Keycloak only: bash scripts/push-images.sh us-east-2 retedai-ecr --keycloak-only"
  exit 0
fi
if [[ $# -ne 3 ]]; then
  echo "Usage: bash scripts/push-images.sh REGION ECR_STACK PUBLIC_KEYCLOAK_URL|--keycloak-only" >&2
  exit 1
fi

region=$1
ecr_stack=$2
keycloak_url=$3
keycloak_only=false
if [[ "$3" == --keycloak-only ]]; then
  keycloak_only=true
fi
repo_root=$(git -C "$(dirname "$0")" rev-parse --show-toplevel)
cd "$repo_root"

command -v aws >/dev/null
command -v docker >/dev/null
docker info >/dev/null
docker buildx version >/dev/null

if [[ -n "$(git status --porcelain)" ]]; then
  echo "Commit or set aside local changes before publishing a SHA-tagged build." >&2
  exit 1
fi
if [[ "$keycloak_only" == false && "$keycloak_url" != https://* ]]; then
  echo "Supply the public HTTPS Keycloak base URL." >&2
  exit 1
fi

image_tag=$(git rev-parse HEAD)
account=$(aws sts get-caller-identity --query Account --output text --region "$region")
echo "AWS account: $account | Region: $region | Commit: $image_tag"

images=(
  'KongRepositoryUri gateway'
  'WebRepositoryUri web'
  'AuthRepositoryUri services/auth'
  'CaseRepositoryUri services/case'
  'AiRepositoryUri services/ai'
  'KnowledgeRepositoryUri services/knowledge'
)
if [[ "$keycloak_only" == true ]]; then
  images=('KeycloakRepositoryUri db/keycloak/production')
fi
image_uris=()
contexts=()
published=()

# Check every destination before starting builds or publishing any images.
for image in "${images[@]}"; do
  read -r output_key context <<< "$image"
  uri=$(aws cloudformation describe-stacks --stack-name "$ecr_stack" \
    --region "$region" --query "Stacks[0].Outputs[?OutputKey=='$output_key'].OutputValue | [0]" --output text)
  if [[ "$uri" == "None" || "$uri" != */* ]]; then
    echo "Missing repository output: $output_key" >&2
    exit 1
  fi
  repository=${uri#*/}
  registry=${uri%%/*}
  if [[ "$registry" != "$account.dkr.ecr.$region.amazonaws.com" ]]; then
    echo "Repository does not match the selected account and region: $uri" >&2
    exit 1
  fi
  settings=$(aws ecr describe-repositories --repository-names "$repository" \
    --region "$region" --query 'repositories[0].[imageTagMutability,imageScanningConfiguration.scanOnPush]' --output text)
  read -r mutability scanning <<< "$settings"
  if [[ "$mutability" != IMMUTABLE || "$scanning" != True ]]; then
    echo "$repository must have immutable tags and scan-on-push enabled." >&2
    exit 1
  fi
  if existing=$(aws ecr describe-images --repository-name "$repository" \
    --image-ids "imageTag=$image_tag" --region "$region" \
    --query 'imageDetails[0].imageDigest' --output text 2>&1); then
    echo "Reusing published image: $uri:$image_tag"
    published+=(true)
  elif [[ "$existing" != *ImageNotFoundException* ]]; then
    printf '%s\n' "$existing" >&2
    exit 1
  else
    published+=(false)
  fi
  image_uris+=("$uri:$image_tag")
  contexts+=("$context")
done

aws ecr get-login-password --region "$region" |
  docker login --username AWS --password-stdin "$registry"

if [[ "$keycloak_only" == false ]]; then
  # A published Web image must have the same baked-in login configuration.
  web_image=${image_uris[1]}
  if [[ "${published[1]}" == true ]]; then
    docker pull --platform linux/amd64 "$web_image"
    stored_url=$(docker image inspect --format '{{ index .Config.Labels "ai.retedai.keycloak-url" }}' "$web_image")
    if [[ "$stored_url" != "$keycloak_url" ]]; then
      echo "Published Web image has different or unrecorded Keycloak settings. Use a new commit tag." >&2
      exit 1
    fi
  fi
fi

for i in "${!image_uris[@]}"; do
  if [[ "${published[$i]}" == true ]]; then
    continue
  fi
  build_args=(--platform linux/amd64 --pull --load --tag "${image_uris[$i]}")
  if [[ "${contexts[$i]}" == web ]]; then
    build_args+=(--build-arg "NEXT_PUBLIC_KEYCLOAK_URL=$keycloak_url"
      --label "ai.retedai.keycloak-url=$keycloak_url")
  fi
  docker buildx build "${build_args[@]}" "${contexts[$i]}"
done

if [[ "$keycloak_only" == false ]]; then
  # Check that the final Web image excludes test dependencies.
  test_packages=$(docker run --rm --platform linux/amd64 --network none --entrypoint sh "$web_image" -c \
    'find /app/node_modules -type d \( -name vitest -o -name @vitest -o -name @testing-library \) -print')
  if [[ -n "$test_packages" ]]; then
    printf 'Web runtime contains test packages:\n%s\n' "$test_packages" >&2
    exit 1
  fi
fi

# Rerun with the same commit and inputs to finish an interrupted publication.
for i in "${!image_uris[@]}"; do
  if [[ "${published[$i]}" == false ]]; then
    docker push "${image_uris[$i]}"
  fi
done

echo "Published images for ECS parameters:"
for image in "${image_uris[@]}"; do
  uri=${image%:*}
  digest=$(aws ecr describe-images --repository-name "${uri#*/}" \
    --image-ids "imageTag=$image_tag" --region "$region" \
    --query 'imageDetails[0].imageDigest' --output text)
  printf '%s | %s\n' "$image" "$digest"
done
