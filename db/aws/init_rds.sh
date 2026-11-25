#!/usr/bin/env bash

set -Eeuo pipefail

AWS_REGION="${AWS_REGION:-us-east-2}"
STACK_NAME="${STACK_NAME:-retedai-rds}"

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
SQL_DIR="$(cd -- "${SCRIPT_DIR}/../init" && pwd)"

for required_command in aws jq psql; do
  if ! command -v "${required_command}" >/dev/null 2>&1; then
    echo "Required command not found: ${required_command}" >&2
    exit 1
  fi
done

stack_output() {
  local output_key="$1"

  aws cloudformation describe-stacks \
    --stack-name "${STACK_NAME}" \
    --region "${AWS_REGION}" \
    --query "Stacks[0].Outputs[?OutputKey=='${output_key}'].OutputValue | [0]" \
    --output text \
    --no-cli-pager
}

database_host="$(stack_output DatabaseEndpointAddress)"
database_port="$(stack_output DatabaseEndpointPort)"
master_secret_arn="$(stack_output MasterDatabaseSecretArn)"

if [[ -z "${database_host}" || "${database_host}" == "None" ]]; then
  echo "The ${STACK_NAME} stack has no DatabaseEndpointAddress output." >&2
  exit 1
fi

master_secret_json="$(
  aws secretsmanager get-secret-value \
    --secret-id "${master_secret_arn}" \
    --region "${AWS_REGION}" \
    --query SecretString \
    --output text \
    --no-cli-pager
)"

database_user="$(jq -er '.username' <<<"${master_secret_json}")"
export PGPASSWORD
PGPASSWORD="$(jq -er '.password' <<<"${master_secret_json}")"
export PGSSLMODE=require

cleanup() {
  unset PGPASSWORD master_secret_json
}
trap cleanup EXIT

psql_base=(
  psql
  --host "${database_host}"
  --port "${database_port}"
  --username "${database_user}"
  --dbname retedai
  --no-password
  --set=ON_ERROR_STOP=1
)

echo "Initializing PostgreSQL at ${database_host}:${database_port}"

keycloak_exists="$(
  "${psql_base[@]}" \
    --tuples-only \
    --no-align \
    --command "SELECT 1 FROM pg_database WHERE datname = 'keycloak';"
)"

if [[ "${keycloak_exists}" != "1" ]]; then
  echo "Creating the Keycloak database"
  "${psql_base[@]}" --command "CREATE DATABASE keycloak;"
else
  echo "The Keycloak database already exists"
fi

sql_files=(
  01_schemas.sql
  02_extensions.sql
  03_case_tables.sql
  04_ai_svc.sql
  05_knowledge_svc.sql
)

for sql_file in "${sql_files[@]}"; do
  echo "Applying ${sql_file}"
  "${psql_base[@]}" --file "${SQL_DIR}/${sql_file}"
done

echo "Verifying schemas and pgvector"
"${psql_base[@]}" --command \
  "SELECT schema_name FROM information_schema.schemata WHERE schema_name IN ('auth_svc', 'case_svc', 'ai_svc', 'knowledge_svc') ORDER BY schema_name;"
"${psql_base[@]}" --command \
  "SELECT extname, extversion FROM pg_extension WHERE extname = 'vector';"

echo "RDS initialization completed successfully"
