"""Exercise the Bash publisher with fake AWS, Docker, and Git; never publish."""

import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest


PUBLISHER = Path(__file__).resolve().parents[1] / "push-images.sh"
GIT_BASH = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Git/bin/bash.exe"
BASH = str(GIT_BASH) if os.name == "nt" and GIT_BASH.exists() else shutil.which("bash")
SHA = "1234567890abcdef1234567890abcdef12345678"
URL = "https://retedai.diwaspandit.com.np"
TOKEN = "FAKE_LOGIN_TOKEN_MUST_NOT_BE_PRINTED"


def shell_path(path):
    value = Path(path).resolve().as_posix()
    return "/" + value[0].lower() + value[2:] if os.name == "nt" else value


FAKE_TOOL = r'''
import json, os, re, sys
from pathlib import Path
root = Path(os.environ["PUBLISHER_TEST_ROOT"])
state = json.loads((root / "state.json").read_text())
tool, *args = sys.argv[1:]
with (root / "calls.jsonl").open("a") as log:
    log.write(json.dumps([tool, *args]) + "\n")
def option(name): return args[args.index(name) + 1]
def fail(message):
    print(message, file=sys.stderr)
    sys.exit(1)
if tool == "git":
    if args[-1] == "--show-toplevel": print(os.environ["PUBLISHER_TEST_SHELL_ROOT"])
    elif args[-1] == "HEAD": print("1234567890abcdef1234567890abcdef12345678")
    elif args == ["status", "--porcelain"]: print(" M file" if state.get("dirty") else "", end="")
    else: fail("Unexpected Git invocation")
elif tool == "aws":
    service, operation = args[:2]
    if (service, operation) == ("sts", "get-caller-identity"): print("111122223333")
    elif (service, operation) == ("cloudformation", "describe-stacks"):
        key = re.search(r"OutputKey=='([^']+)'", option("--query")).group(1)
        name = key.removesuffix("RepositoryUri").lower()
        account = state.get("repository_account", "111122223333")
        print("None" if state.get("missing_output") else account + ".dkr.ecr.us-east-2.amazonaws.com/retedai/demo/" + name)
    elif (service, operation) == ("ecr", "describe-repositories"):
        print(state.get("mutability", "IMMUTABLE") + "\t" + state.get("scanning", "True"))
    elif (service, operation) == ("ecr", "describe-images"):
        if state.get("image_error"): fail("AccessDeniedException: simulated")
        name = option("--repository-name").split("/")[-1]
        if name not in state.get("published", []): fail("ImageNotFoundException: simulated")
        print("sha256:" + "a" * 64)
    elif (service, operation) == ("ecr", "get-login-password"):
        print("FAKE_LOGIN_TOKEN_MUST_NOT_BE_PRINTED")
    else: fail("Unexpected AWS invocation")
elif tool == "docker":
    if args[0] == "login":
        if sys.stdin.read().strip() != "FAKE_LOGIN_TOKEN_MUST_NOT_BE_PRINTED": fail("Login did not use standard input")
    elif args[0] == "push":
        if state.pop("fail_push_once", False):
            (root / "state.json").write_text(json.dumps(state))
            fail("Simulated interrupted push")
        name = args[1].split("/")[-1].split(":")[0]
        state.setdefault("published", []).append(name)
        (root / "state.json").write_text(json.dumps(state))
    elif args[:2] == ["image", "inspect"]: print(state.get("web_url", "https://retedai.diwaspandit.com.np"))
    elif args[0] == "run": print(state.get("test_packages", ""), end="")
    elif args == ["info"] or args[:2] in [["buildx", "version"], ["buildx", "build"]] or args[0] == "pull": pass
    else: fail("Unexpected Docker invocation")
else: fail("Unexpected tool")
'''


@unittest.skipUnless(BASH, "Bash or Git Bash is required")
class PublisherTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="retedai publisher test ")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.script = self.root / "push-images.sh"
        self.script.write_bytes(PUBLISHER.read_bytes())
        self.fake = self.root / "fake_tool.py"
        self.fake.write_text(FAKE_TOOL, encoding="utf-8")
        self.configure()

    def configure(self, **state):
        (self.root / "state.json").write_text(json.dumps(state))

    def calls(self):
        log = self.root / "calls.jsonl"
        return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []

    def run_publisher(self, mode="--keycloak-only"):
        # Bash functions intercept all three tools, including on Git for Windows.
        # Source the real publisher in that shell so no real AWS/Docker can run.
        invoke = shlex.quote(Path(sys.executable).as_posix()) + " " + shlex.quote(self.fake.as_posix())
        shims = "\n".join(tool + "() { " + invoke + " " + tool + ' "$@"; }' for tool in ["aws", "docker", "git"])
        command = [BASH, "--noprofile", "--norc", "-c", shims + '\nsource "$1" "${@:2}"', "publisher-test", shell_path(self.script), "us-east-2", "retedai-ecr", mode]
        result = subprocess.run(command, env={**os.environ, "PUBLISHER_TEST_ROOT": str(self.root), "PUBLISHER_TEST_SHELL_ROOT": shell_path(self.root)}, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertNotIn(TOKEN, result.stdout + result.stderr)
        return result

    def test_keycloak_only_builds_and_publishes_production_context(self):
        result = self.run_publisher()
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = self.calls()
        builds = [c for c in calls if c[:3] == ["docker", "buildx", "build"]]
        uri = "111122223333.dkr.ecr.us-east-2.amazonaws.com/retedai/demo/keycloak:" + SHA
        self.assertEqual(builds, [["docker", "buildx", "build", "--platform", "linux/amd64", "--pull", "--load", "--tag", uri, "db/keycloak/production"]])
        self.assertEqual([c for c in calls if c[:2] == ["docker", "push"]], [["docker", "push", uri]])
        self.assertFalse(any(c[0] == "docker" and c[1] in ["run", "pull", "image"] for c in calls))
        self.assertTrue(all("KeycloakRepositoryUri" in " ".join(c) for c in calls if c[:3] == ["aws", "cloudformation", "describe-stacks"]))
        self.assertIn(uri + " | sha256:", result.stdout)

    def test_default_six_images_keep_their_contexts_and_web_checks(self):
        result = self.run_publisher(URL)
        self.assertEqual(result.returncode, 0, result.stderr)
        calls = self.calls()
        builds = [c for c in calls if c[:3] == ["docker", "buildx", "build"]]
        self.assertEqual([c[-1] for c in builds], ["gateway", "web", "services/auth", "services/case", "services/ai", "services/knowledge"])
        self.assertIn("NEXT_PUBLIC_KEYCLOAK_URL=" + URL, builds[1])
        self.assertIn("ai.retedai.keycloak-url=" + URL, builds[1])
        self.assertEqual(len([c for c in calls if c[:2] == ["docker", "push"]]), 6)
        self.assertTrue(any(c[:2] == ["docker", "run"] and "/app/node_modules" in c[-1] for c in calls))
        self.assertNotIn("KeycloakRepositoryUri", json.dumps(calls))

    def test_existing_keycloak_image_is_reused(self):
        self.configure(published=["keycloak"])
        result = self.run_publisher()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Reusing published image:", result.stdout)
        self.assertFalse(any(c[:3] == ["docker", "buildx", "build"] or c[:2] == ["docker", "push"] for c in self.calls()))

    def test_interrupted_push_can_be_retried_with_the_same_sha(self):
        self.configure(fail_push_once=True)
        self.assertNotEqual(self.run_publisher().returncode, 0)
        result = self.run_publisher()
        self.assertEqual(result.returncode, 0, result.stderr)
        pushes = [c for c in self.calls() if c[:2] == ["docker", "push"]]
        self.assertEqual(len(pushes), 2)
        self.assertEqual(pushes[0], pushes[1])
        self.assertTrue(pushes[0][-1].endswith(":" + SHA))

    def test_preflight_failures_never_authenticate_or_publish(self):
        for scenario in [{"missing_output": True}, {"repository_account": "999999999999"}, {"mutability": "MUTABLE"}, {"scanning": "False"}, {"image_error": True}, {"dirty": True}]:
            with self.subTest(scenario=scenario):
                self.configure(**scenario)
                (self.root / "calls.jsonl").unlink(missing_ok=True)
                self.assertNotEqual(self.run_publisher().returncode, 0)
                calls = self.calls()
                self.assertFalse(any(c[:3] == ["aws", "ecr", "get-login-password"] for c in calls))
                self.assertFalse(any(c[:2] in [["docker", "login"], ["docker", "push"]] or c[:3] == ["docker", "buildx", "build"] for c in calls))

    def test_reused_web_still_rejects_changed_public_url(self):
        self.configure(published=["kong", "web", "auth", "case", "ai", "knowledge"], web_url="https://other.example")
        result = self.run_publisher(URL)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("different or unrecorded Keycloak settings", result.stderr)
        self.assertFalse(any(c[:2] == ["docker", "push"] for c in self.calls()))

    def test_default_web_runtime_check_still_blocks_test_packages(self):
        self.configure(test_packages="/app/node_modules/vitest")
        result = self.run_publisher(URL)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Web runtime contains test packages", result.stderr)
        self.assertFalse(any(c[:2] == ["docker", "push"] for c in self.calls()))


if __name__ == "__main__":
    unittest.main(verbosity=2)
