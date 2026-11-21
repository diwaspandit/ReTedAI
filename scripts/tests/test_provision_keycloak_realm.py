"""Local safety checks; the Keycloak/AWS interfaces are mocked."""

from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
import io
import json
import subprocess
import unittest
from unittest.mock import Mock, patch
from urllib import error, parse, request, response

from scripts import provision_keycloak_realm as provisioning


class MemoryAPI:
    def __init__(self):
        self.realm = None
        self.roles, self.clients, self.users, self.grants = {}, {}, {}, {}
        self.writes = []
        self.sequence = 0
        self.profile = {"attributes": [{"name": "username"}], "groups": [{"name": "keep-group"}]}
        self.reject_password_reuse = False

    def create(self, collection, key, value):
        self.sequence += 1
        collection[key] = {**deepcopy(value), "id": str(self.sequence)}
        return collection[key]

    def call(self, method, path, payload=None, **kwargs):
        if method != "GET":
            assert method in ("POST", "PUT")
            self.writes.append((method, path, deepcopy(payload)))
        parts = parse.urlsplit(path)
        query = parse.parse_qs(parts.query)
        route = parts.path.removeprefix("/admin/realms").strip("/").split("/")
        if route == [""]:
            self.realm = deepcopy(payload)
            return
        if route == ["retedai"]:
            if method == "GET":
                return deepcopy(self.realm)
            self.realm.update(payload)
            return
        kind = route[1]
        if kind == "users" and route[2:] == ["profile"]:
            if method == "GET":
                return deepcopy(self.profile)
            self.profile = deepcopy(payload)
            return
        if kind == "roles":
            if method == "POST":
                self.create(self.roles, payload["name"], payload)
                return
            return deepcopy(self.roles.get(parse.unquote(route[2])))
        if kind == "clients":
            if len(route) == 2:
                if method == "GET":
                    return [deepcopy(value) for key, value in self.clients.items() if key == query["clientId"][0]]
                client = self.create(self.clients, payload["clientId"], payload)
                client["mappers"] = []
                if payload.get("serviceAccountsEnabled"):
                    name = "service-account-" + payload["clientId"]
                    self.create(self.users, name, {"username": name, "serviceAccountClientId": payload["clientId"]})
                return
            client = next(value for value in self.clients.values() if value["id"] == route[2])
            if len(route) == 3:
                if method == "GET":
                    return deepcopy({key: value for key, value in client.items() if key != "mappers"})
                client.update(deepcopy(payload))
            elif route[3] == "service-account-user":
                return deepcopy(self.users["service-account-" + client["clientId"]])
            elif method == "GET":
                return deepcopy(client["mappers"])
            elif method == "POST":
                self.sequence += 1
                client["mappers"].append({**deepcopy(payload), "id": str(self.sequence)})
            else:
                mapper = next(value for value in client["mappers"] if value["id"] == route[5])
                mapper.update(deepcopy(payload))
            return
        if kind == "users":
            if len(route) == 2:
                if method == "GET":
                    return [deepcopy({name: value for name, value in user.items() if name != "test_password"})
                            for key, user in self.users.items() if key == query["username"][0]]
                user = self.create(self.users, payload["username"], payload)
                user["test_password"] = user.pop("credentials")[0]["value"]
                return
            user = next(value for value in self.users.values() if value["id"] == route[2])
            if len(route) == 3:
                if method == "GET":
                    return deepcopy({key: value for key, value in user.items() if key != "test_password"})
                if payload.get("credentials"):
                    password = payload["credentials"][0]["value"]
                    if self.reject_password_reuse and password == user["test_password"]:
                        raise provisioning.ProvisionError("Keycloak request failed (HTTP 400); details suppressed.")
                    user["test_password"] = password
                    payload = {key: value for key, value in payload.items() if key != "credentials"}
                user.update(deepcopy(payload))
            elif route[3] == "reset-password":
                user["test_password"] = payload["value"]
            elif method == "GET":
                return [{"name": role} for role in self.grants.get(user["id"], set())]
            else:
                self.grants.setdefault(user["id"], set()).update(role["name"] for role in payload)
            return
        raise AssertionError("Unexpected API operation")


class ProvisioningTests(unittest.TestCase):
    def setUp(self):
        self.spec = json.loads(provisioning.TEMPLATE.read_text())
        self.passwords = {name: "x" * 40 for name in (*provisioning.USERNAMES, provisioning.SYNC_CLIENT)}
        self.revisions = {name: "version-1-" + name for name in self.passwords}

    def test_new_realm_and_repeat_preserve_identifiers(self):
        api = MemoryAPI()
        provisioning.provision(api, self.spec, self.passwords, self.revisions)
        before = deepcopy((api.realm, api.roles, api.clients, api.users, api.grants))
        provisioning.provision(api, self.spec, self.passwords, self.revisions)
        self.assertEqual(before, (api.realm, api.roles, api.clients, api.users, api.grants))

    def test_existing_realm_preserves_unmanaged_data_and_rotates_managed_credentials(self):
        api = MemoryAPI()
        provisioning.provision(api, self.spec, self.passwords, self.revisions)
        api.realm["smtpServer"] = {"host": "mail.internal"}
        api.realm["attributes"] = {"team-setting": "keep"}
        api.create(api.roles, "custom", {"name": "custom", "composite": True})
        api.create(api.clients, "other-app", {"clientId": "other-app"})
        api.create(api.users, "other-user", {"username": "other-user", "attributes": {"keep": ["yes"]}})
        api.roles["analyst"]["attributes"] = {"keep": ["yes"]}
        api.clients["retedai-web"]["attributes"]["keep"] = "yes"
        api.clients["retedai-web"]["mappers"].append({"id": "custom", "name": "custom-mapper", "config": {"keep": "yes"}})
        api.clients["retedai-web"]["rootUrl"] = "http://localhost:8080"
        api.users["analyst"].update(email="preserve@example.test", enabled=False, attributes={"keep": ["yes"]}, requiredActions=["CONFIGURE_TOTP"])
        api.grants[api.users["analyst"]["id"]].add("custom")
        unmanaged = deepcopy((api.roles["custom"], api.roles["analyst"], api.clients["other-app"], api.users["other-user"], api.users["analyst"]))
        rotated = {name: "y" * 40 for name in self.passwords}
        revisions = {name: "version-2-" + name for name in self.passwords}
        provisioning.provision(api, self.spec, rotated, revisions)
        self.assertEqual(api.realm["smtpServer"], {"host": "mail.internal"})
        self.assertEqual(api.realm["attributes"], {"team-setting": "keep"})
        self.assertEqual(unmanaged[:4], (api.roles["custom"], api.roles["analyst"], api.clients["other-app"], api.users["other-user"]))
        expected_user = {**unmanaged[4], "test_password": rotated["analyst"]}
        expected_user["attributes"] = {**expected_user["attributes"], provisioning.CREDENTIAL_REVISION: [revisions["analyst"]]}
        self.assertEqual(expected_user, api.users["analyst"])
        self.assertIn("custom", api.grants[api.users["analyst"]["id"]])
        self.assertEqual(api.clients["retedai-web"]["attributes"]["keep"], "yes")
        self.assertTrue(any(mapper["id"] == "custom" for mapper in api.clients["retedai-web"]["mappers"]))
        self.assertEqual(api.clients["retedai-case-sync"]["secret"], rotated["retedai-case-sync"])
        self.assertEqual(api.clients["retedai-web"]["rootUrl"], "https://retedai.diwaspandit.com.np")

    def test_bad_credentials_and_wrong_realm_do_not_mutate_anything(self):
        api = Mock()
        for value in ("", "analyst", "${UNRESOLVED_PASSWORD}" * 3):
            with self.subTest(value=value), self.assertRaises(provisioning.ProvisionError):
                provisioning.provision(api, self.spec, {**self.passwords, "analyst": value}, self.revisions)
        wrong = {**self.spec, "realm": "master"}
        with self.assertRaises(provisioning.ProvisionError):
            provisioning.provision(api, wrong, self.passwords, self.revisions)
        api.call.assert_not_called()

    def test_unchanged_versions_do_not_reset_passwords_with_history_enabled(self):
        api = MemoryAPI()
        provisioning.provision(api, self.spec, self.passwords, self.revisions)
        api.reject_password_reuse = True
        api.writes.clear()
        provisioning.provision(api, self.spec, self.passwords, self.revisions)
        self.assertFalse(any(path.endswith("/reset-password") or "credentials" in payload or "secret" in payload
                             for _, path, payload in api.writes))
        self.assertEqual(api.profile["groups"], [{"name": "keep-group"}])
        field = next(item for item in api.profile["attributes"] if item["name"] == provisioning.CREDENTIAL_REVISION)
        self.assertEqual(field["permissions"], {"view": ["admin"], "edit": ["admin"]})

    def test_retry_after_interrupted_credential_update_before_or_after_commit(self):
        for after_commit in (False, True):
            with self.subTest(after_commit=after_commit):
                api = MemoryAPI()
                provisioning.provision(api, self.spec, self.passwords, self.revisions)
                api.reject_password_reuse = True
                identifiers = {name: user["id"] for name, user in api.users.items()}
                rotated = {name: "y" * 40 for name in self.passwords}
                revisions = {name: "version-2-" + name for name in self.passwords}
                original = api.call
                failed = False

                def interrupted(method, path, payload=None, **kwargs):
                    nonlocal failed
                    if not failed and method == "PUT" and payload and "credentials" in payload:
                        failed = True
                        if after_commit:
                            original(method, path, payload, **kwargs)
                        raise provisioning.ProvisionError("Simulated interrupted request.")
                    return original(method, path, payload, **kwargs)

                with patch.object(api, "call", side_effect=interrupted):
                    with self.assertRaises(provisioning.ProvisionError):
                        provisioning.provision(api, self.spec, rotated, revisions)
                provisioning.provision(api, self.spec, rotated, revisions)
                provisioning.provision(api, self.spec, rotated, revisions)
                self.assertEqual(identifiers, {name: user["id"] for name, user in api.users.items()})
                for name in provisioning.USERNAMES:
                    self.assertEqual(api.users[name]["test_password"], rotated[name])
                    self.assertEqual(api.users[name]["attributes"][provisioning.CREDENTIAL_REVISION], [revisions[name]])

    def test_retry_after_user_creation_response_is_lost(self):
        api = MemoryAPI()
        api.reject_password_reuse = True
        original = api.call

        def interrupted(method, path, payload=None, **kwargs):
            result = original(method, path, payload, **kwargs)
            if method == "POST" and path.endswith("/users"):
                raise provisioning.ProvisionError("Creation response lost after commit.")
            return result

        with patch.object(api, "call", side_effect=interrupted):
            with self.assertRaises(provisioning.ProvisionError):
                provisioning.provision(api, self.spec, self.passwords, self.revisions)
        user_id = api.users["analyst"]["id"]
        provisioning.provision(api, self.spec, self.passwords, self.revisions)
        self.assertEqual(api.users["analyst"]["id"], user_id)
        self.assertIn("analyst", api.grants[user_id])

    def test_retry_after_client_secret_update_response_is_lost(self):
        api = MemoryAPI()
        provisioning.provision(api, self.spec, self.passwords, self.revisions)
        api.reject_password_reuse = True
        rotated = {name: "y" * 40 for name in self.passwords}
        revisions = {name: "version-2-" + name for name in self.passwords}
        original = api.call

        def interrupted(method, path, payload=None, **kwargs):
            result = original(method, path, payload, **kwargs)
            if method == "PUT" and payload and "secret" in payload:
                raise provisioning.ProvisionError("Client update response lost after commit.")
            return result

        with patch.object(api, "call", side_effect=interrupted):
            with self.assertRaises(provisioning.ProvisionError):
                provisioning.provision(api, self.spec, rotated, revisions)
        api.writes.clear()
        provisioning.provision(api, self.spec, rotated, revisions)
        self.assertFalse(any("secret" in payload for _, _, payload in api.writes))
        self.assertEqual(api.clients[provisioning.SYNC_CLIENT]["secret"], rotated[provisioning.SYNC_CLIENT])

    def test_private_requests_bypass_environment_and_system_proxies(self):
        seen = []

        def direct_open(handler, req):
            seen.append(req)
            result = response.addinfourl(io.BytesIO(b'{"access_token":"test-token"}'), {}, req.full_url, 200)
            result.msg = "OK"
            return result

        with patch.object(request, "getproxies", return_value={"http": "http://external-proxy:3128"}) as proxies:
            with patch.object(request, "proxy_bypass", return_value=False):
                with patch.object(request.HTTPHandler, "http_open", direct_open):
                    api = provisioning.AdminAPI("http://10.0.0.8:8080", {"username": "admin", "password": "test-canary"})
                    api.call("PUT", "/admin/realms/retedai", {"realm": "retedai"})
        proxies.assert_not_called()
        self.assertEqual([req.host for req in seen], ["10.0.0.8:8080"] * 2)
        self.assertIn(b"password=test-canary", seen[0].data)
        self.assertEqual(seen[1].get_header("Authorization"), "Bearer test-token")

    def test_private_https_requests_also_bypass_proxies(self):
        def direct_open(handler, req):
            self.assertEqual(req.host, "keycloak.internal")
            result = response.addinfourl(io.BytesIO(b'{"access_token":"test-token"}'), {}, req.full_url, 200)
            result.msg = "OK"
            return result

        with patch.object(request, "getproxies", return_value={"https": "http://external-proxy:3128"}) as proxies:
            with patch.object(request.HTTPSHandler, "https_open", direct_open):
                provisioning.AdminAPI("https://keycloak.internal", {"username": "admin", "password": "test-canary"})
        proxies.assert_not_called()

    def test_secret_revisions_use_only_arn_and_version_metadata(self):
        outputs = {"KeycloakBootstrapAdminSecretArn": "master", "KeycloakCaseSyncSecretArn": "sync",
                   **{f"Keycloak{name.capitalize()}SecretArn": name for name in provisioning.USERNAMES}}

        password, version = "x" * 40, "version-1"

        def lookup(region, *args):
            if args[0] == "cloudformation":
                return {"Stacks": [{"Outputs": [{"OutputKey": key, "OutputValue": value} for key, value in outputs.items()]}]}
            key = args[args.index("--secret-id") + 1]
            value = {"clientId": provisioning.SYNC_CLIENT, "secret": password} if key == "sync" else {"username": key, "password": password}
            return {"VersionId": version, "SecretString": json.dumps(value)}

        with patch.object(provisioning, "aws_json", side_effect=lookup):
            _, passwords, revisions = provisioning.load_credentials("us-east-2", "retedai-ecs")
            password = "y" * 40
            _, _, same_metadata = provisioning.load_credentials("us-east-2", "retedai-ecs")
            version = "version-2"
            _, _, changed_metadata = provisioning.load_credentials("us-east-2", "retedai-ecs")
        self.assertEqual(set(passwords), set(revisions))
        self.assertEqual(len(set(revisions.values())), 4)
        self.assertEqual(revisions, same_metadata)
        self.assertNotEqual(revisions, changed_metadata)
        self.assertTrue(all("x" * 40 not in value for value in revisions.values()))

    def test_http_is_explicit_and_private_only(self):
        with self.assertRaises(provisioning.ProvisionError):
            provisioning.validate_url("http://127.0.0.1:8080")
        self.assertEqual(provisioning.validate_url("http://127.0.0.1:8080", True), "http://127.0.0.1:8080")
        with self.assertRaises(provisioning.ProvisionError):
            provisioning.validate_url("http://8.8.8.8", True)
        for url in ("https://user:password@example.test", "https://example.test/admin", "https://example.test/?secret=value"):
            with self.assertRaises(provisioning.ProvisionError):
                provisioning.validate_url(url)

    def test_aws_errors_do_not_expose_output(self):
        canary = "credential-canary-do-not-log"
        result = subprocess.CompletedProcess([], 1, canary, canary)
        with patch.object(provisioning.subprocess, "run", return_value=result):
            with self.assertRaises(provisioning.ProvisionError) as failure:
                provisioning.aws_json("us-east-2", "secretsmanager", "get-secret-value")
        self.assertNotIn(canary, str(failure.exception))

    def test_http_errors_do_not_expose_body_or_token(self):
        api = provisioning.AdminAPI.__new__(provisioning.AdminAPI)
        api.url, api.token, api.opener = "https://example.test", "token-canary", Mock()
        api.opener.open.side_effect = error.HTTPError(api.url, 400, "password-canary", {}, io.BytesIO(b"password-canary"))
        with self.assertRaises(provisioning.ProvisionError) as failure:
            api.call("PUT", "/admin/realms/retedai", {"secret": "password-canary"})
        self.assertNotIn("canary", str(failure.exception))
        self.assertIsNone(provisioning.NoRedirect().redirect_request(None, None, 302, "", {}, "https://other.test"))

    def test_main_suppresses_unexpected_exception_details(self):
        output = io.StringIO()
        with patch.object(provisioning, "load_credentials", side_effect=ValueError("password-canary")):
            with redirect_stdout(output), redirect_stderr(output):
                status = provisioning.main(["--url", "https://example.test"])
        self.assertEqual(status, 1)
        self.assertNotIn("canary", output.getvalue())


if __name__ == "__main__":
    unittest.main()
