#!/usr/bin/env python3
"""Apply the production realm through additive Admin API updates (SCRUM-85).

Run explicitly from an authorized environment with AWS CLI credentials and
private connectivity to Keycloak. Secrets and tokens stay in memory.
Admin requests bypass proxies. Applied Secrets Manager versions are recorded as
admin-only, non-secret metadata alongside the password in one transaction, so
unchanged versions and interrupted runs do not repeat credential resets.
"""

import argparse
from copy import deepcopy
import hashlib
import ipaddress
import json
from pathlib import Path
import socket
import subprocess
import sys
from urllib import error, parse, request


TEMPLATE = Path(__file__).resolve().parents[1] / "db/keycloak/production/retedai-realm.json"
USERNAMES = ("analyst", "approver", "admin")
SYNC_CLIENT = "retedai-case-sync"
# Opaque secret ARN/version metadata, never a password or password hash.
CREDENTIAL_REVISION = "retedaiSecretRevision"


class ProvisionError(Exception):
    """A message safe to show without credentials or remote response bodies."""


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # Never forward an administrator token to a redirect target.


def validate_url(url, allow_private_http=False):
    parts = parse.urlsplit(url)
    if (parts.scheme not in ("https", "http") or not parts.hostname
            or parts.username or parts.password or parts.query or parts.fragment
            or parts.path not in ("", "/")):
        raise ProvisionError("Provide a Keycloak HTTP(S) origin without credentials or a path.")
    if parts.scheme == "http":
        if not allow_private_http:
            raise ProvisionError("HTTP requires --allow-private-http on a trusted private network.")
        addresses = socket.getaddrinfo(parts.hostname, parts.port or 80, type=socket.SOCK_STREAM)
        if not addresses or any(not ipaddress.ip_address(item[4][0]).is_private for item in addresses):
            raise ProvisionError("Plain HTTP is restricted to private or loopback addresses.")
    return url.rstrip("/")


def aws_json(region, *args):
    try:
        result = subprocess.run(
            ["aws", *args, "--region", region, "--output", "json", "--no-cli-pager"],
            capture_output=True, text=True, check=False,
        )
        if result.returncode:
            raise ProvisionError("AWS lookup failed; response details suppressed.")
        return json.loads(result.stdout)
    except (OSError, ValueError):
        raise ProvisionError("AWS lookup failed; response details suppressed.") from None


def load_credentials(region, stack, admin_secret_arn=None):
    outputs = aws_json(region, "cloudformation", "describe-stacks", "--stack-name", stack)
    values = {item["OutputKey"]: item["OutputValue"] for item in outputs["Stacks"][0]["Outputs"]}

    def secret(arn):
        value = aws_json(region, "secretsmanager", "get-secret-value", "--secret-id", arn)
        revision = hashlib.sha256(f"{arn}:{value['VersionId']}".encode()).hexdigest()
        return json.loads(value["SecretString"]), revision

    admin, _ = secret(admin_secret_arn or values["KeycloakBootstrapAdminSecretArn"])
    if not all(isinstance(admin.get(key), str) and admin[key] for key in ("username", "password")):
        raise ProvisionError("The master-realm administrator secret must contain username and password.")
    passwords, revisions = {}, {}
    for username in USERNAMES:
        value, revisions[username] = secret(values[f"Keycloak{username.capitalize()}SecretArn"])
        if value.get("username") != username:
            raise ProvisionError("An application credential secret has the wrong username.")
        passwords[username] = value["password"]
    value, revisions[SYNC_CLIENT] = secret(values["KeycloakCaseSyncSecretArn"])
    if value.get("clientId") != SYNC_CLIENT:
        raise ProvisionError("The case-sync credential secret has the wrong clientId.")
    passwords[SYNC_CLIENT] = value["secret"]
    return admin, passwords, revisions


class AdminAPI:
    def __init__(self, url, admin):
        self.url = url
        self.token = None
        # Do not allow environment or OS proxies to receive private credentials.
        self.opener = request.build_opener(request.ProxyHandler({}), NoRedirect())
        response = self.call("POST", "/realms/master/protocol/openid-connect/token", form={
            "grant_type": "password", "client_id": "admin-cli",
            "username": admin["username"], "password": admin["password"],
        })
        self.token = response["access_token"]

    def call(self, method, path, payload=None, *, form=None, missing_ok=False):
        if method not in ("GET", "POST", "PUT"):
            raise ProvisionError("Provisioning does not support destructive API operations.")
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        body = None
        if payload is not None:
            body = json.dumps(payload).encode()
            headers["Content-Type"] = "application/json"
        elif form is not None:
            body = parse.urlencode(form).encode()
            headers["Content-Type"] = "application/x-www-form-urlencoded"
        req = request.Request(self.url + path, method=method, data=body, headers=headers)
        try:
            with self.opener.open(req, timeout=30) as response:
                content = response.read()
                return json.loads(content) if content else None
        except error.HTTPError as failure:
            status = failure.code
            failure.close()
            if missing_ok and status == 404:
                return None
            raise ProvisionError(f"Keycloak request failed (HTTP {status}); details suppressed.") from None
        except (OSError, ValueError):
            raise ProvisionError("Keycloak request failed; response details suppressed.") from None


def one(items, field, value):
    matches = [item for item in items if item.get(field) == value]
    if len(matches) > 1:
        raise ProvisionError("Multiple matching managed objects found; refusing an ambiguous update.")
    return matches[0] if matches else None


def provision(api, spec, passwords, revisions):
    """Never delete objects or replace a collection of users, roles, or mappers."""
    if (spec.get("realm") != "retedai"
            or {item["clientId"] for item in spec["clients"]} != {"retedai-web", SYNC_CLIENT}
            or {item["username"] for item in spec["users"] if not item.get("serviceAccountClientId")} != set(USERNAMES)):
        raise ProvisionError("Unexpected production realm template; refusing to apply it.")
    if set(passwords) != {*USERNAMES, SYNC_CLIENT} or any(
        not isinstance(value, str) or len(value) < 32 or "${" in value for value in passwords.values()
    ):
        raise ProvisionError("All managed credentials must be resolved values of at least 32 characters.")
    if set(revisions) != set(passwords) or any(not isinstance(value, str) or not value for value in revisions.values()):
        raise ProvisionError("Every managed credential must have a secret version revision.")

    root = "/admin/realms/retedai"
    if api.call("GET", root, missing_ok=True) is None:
        api.call("POST", "/admin/realms", {"realm": "retedai", "enabled": True})
    api.call("PUT", root, {key: value for key, value in spec.items() if key not in ("users", "roles", "clients")})

    # Register only our admin-only metadata field; preserve all other profile settings.
    profile_path = root + "/users/profile"
    profile = api.call("GET", profile_path)
    attribute = one(profile["attributes"], "name", CREDENTIAL_REVISION)
    definition = {**(attribute or {}), "name": CREDENTIAL_REVISION,
                  "permissions": {"view": ["admin"], "edit": ["admin"]}, "multivalued": False}
    if attribute != definition:
        updated = deepcopy(profile)
        updated["attributes"] = [definition if item["name"] == CREDENTIAL_REVISION else item
                                 for item in updated["attributes"]]
        if attribute is None:
            updated["attributes"].append(definition)
        api.call("PUT", profile_path, updated)

    roles = {}
    for desired in spec["roles"]["realm"]:
        path = root + "/roles/" + parse.quote(desired["name"], safe="")
        existing = api.call("GET", path, missing_ok=True)
        if existing is None:
            api.call("POST", root + "/roles", desired)
            existing = api.call("GET", path)
        roles[desired["name"]] = existing  # Existing role metadata/composites stay intact.

    def grant_roles(user_id, names):
        path = root + "/users/" + parse.quote(user_id, safe="") + "/role-mappings/realm"
        assigned = {role["name"] for role in api.call("GET", path)}
        additions = [roles[name] for name in names if name not in assigned]
        if additions:
            api.call("POST", path, additions)

    for desired in spec["clients"]:
        query = root + "/clients?" + parse.urlencode({"clientId": desired["clientId"]})
        existing = one(api.call("GET", query), "clientId", desired["clientId"])
        current = api.call("GET", root + "/clients/" + existing["id"]) if existing else {}
        # Merge only owned settings; never send a bulk mapper replacement or a masked secret.
        payload = {key: value for key, value in current.items() if key not in ("protocolMappers", "access", "secret")}
        payload.update({key: value for key, value in desired.items() if key not in ("protocolMappers", "attributes", "secret")})
        if "attributes" in desired:
            payload["attributes"] = {**current.get("attributes", {}), **desired["attributes"]}
        if desired["clientId"] == SYNC_CLIENT and current.get("attributes", {}).get(CREDENTIAL_REVISION) != revisions[SYNC_CLIENT]:
            payload["secret"] = passwords[SYNC_CLIENT]
            # The client secret and revision are committed in one API operation.
            payload.setdefault("attributes", {})[CREDENTIAL_REVISION] = revisions[SYNC_CLIENT]
        if existing:
            api.call("PUT", root + "/clients/" + existing["id"], payload)
        else:
            api.call("POST", root + "/clients", payload)
            existing = one(api.call("GET", query), "clientId", desired["clientId"])
        path = root + "/clients/" + existing["id"]
        mappers = api.call("GET", path + "/protocol-mappers/models")
        for desired_mapper in desired.get("protocolMappers", []):
            mapper = one(mappers, "name", desired_mapper["name"])
            merged = {**(mapper or {}), **desired_mapper}
            merged["config"] = {**(mapper or {}).get("config", {}), **desired_mapper.get("config", {})}
            suffix = "/protocol-mappers/models" + ("/" + mapper["id"] if mapper else "")
            api.call("PUT" if mapper else "POST", path + suffix, merged)
        if desired.get("serviceAccountsEnabled"):
            account = api.call("GET", path + "/service-account-user")
            managed = next(user for user in spec["users"] if user.get("serviceAccountClientId") == desired["clientId"])
            grant_roles(account["id"], managed["realmRoles"])

    for desired in spec["users"]:
        if desired.get("serviceAccountClientId"):
            continue
        query = root + "/users?" + parse.urlencode({"username": desired["username"], "exact": "true"})
        user = one(api.call("GET", query), "username", desired["username"])
        created = user is None
        if created:
            payload = {key: value for key, value in desired.items() if key not in ("credentials", "realmRoles")}
            # Create with credentials in the same request, so a failed run cannot
            # leave a new account permanently disabled or without its password.
            payload["credentials"] = [{"type": "password", "temporary": False, "value": passwords[desired["username"]]}]
            payload.setdefault("attributes", {})[CREDENTIAL_REVISION] = [revisions[desired["username"]]]
            api.call("POST", root + "/users", payload)
            user = one(api.call("GET", query), "username", desired["username"])
        path = root + "/users/" + user["id"]
        grant_roles(user["id"], desired["realmRoles"])
        if not created:
            current = api.call("GET", path)
            revision = revisions[desired["username"]]
            if current.get("attributes", {}).get(CREDENTIAL_REVISION) != [revision]:
                payload = deepcopy(current)
                payload.pop("access", None)
                payload["attributes"] = {**current.get("attributes", {}), CREDENTIAL_REVISION: [revision]}
                payload["credentials"] = [{"type": "password", "temporary": False, "value": passwords[desired["username"]]}]
                # Keycloak updates credentials and the revision in the same user
                # transaction: lost responses cannot cause a second password reset.
                api.call("PUT", path, payload)
        # Existing profiles, enabled state, groups, MFA, and extra role grants are untouched.


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", required=True, help="Keycloak origin; no credentials in the URL")
    parser.add_argument("--stack", default="retedai-ecs")
    parser.add_argument("--region", default="us-east-2")
    parser.add_argument("--admin-secret-arn", help="Optional permanent master-admin secret with username/password")
    parser.add_argument("--allow-private-http", action="store_true")
    args = parser.parse_args(argv)
    try:
        url = validate_url(args.url, args.allow_private_http)
        spec = json.loads(TEMPLATE.read_text(encoding="utf-8"))
        admin, passwords, revisions = load_credentials(args.region, args.stack, args.admin_secret_arn)
        provision(AdminAPI(url, admin), spec, passwords, revisions)
    except ProvisionError as failure:
        print(str(failure), file=sys.stderr)
        return 1
    except Exception:
        print("Provisioning failed; credential and response details suppressed.", file=sys.stderr)
        return 1
    print("Production realm settings and managed credentials applied successfully.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
