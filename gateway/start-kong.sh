#!/bin/sh
set -eu

# Compose keeps its existing direct Keycloak URL and needs no new variable.
KEYCLOAK_SERVICE_URL="${KEYCLOAK_SERVICE_URL:-http://keycloak:8080}"
export KEYCLOAK_SERVICE_URL

config_dir=$(mktemp -d /tmp/retedai-kong.XXXXXX)
KONG_DECLARATIVE_CONFIG="$config_dir/kong.yml"
export KONG_DECLARATIVE_CONFIG
awk -f /opt/retedai/render-routes.awk /opt/retedai/kong.yml > "$KONG_DECLARATIVE_CONFIG"

exec /docker-entrypoint.sh "$@"
