#!/bin/bash
set -eu

# Never import a literal placeholder or silently fall back to a local password.
for password in "${RETEDAI_ANALYST_PASSWORD:-}" "${RETEDAI_APPROVER_PASSWORD:-}" "${RETEDAI_ADMIN_PASSWORD:-}" "${RETEDAI_CASE_SYNC_CLIENT_SECRET:-}"; do
    if [[ ${#password} -lt 32 || "$password" == *'${'* ]]; then
        echo 'Production realm requires all passwords and client secrets to be resolved and at least 32 characters.' >&2
        exit 1
    fi
done
unset password

exec /opt/keycloak/bin/kc.sh "$@"
