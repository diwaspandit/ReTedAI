"""Explicit Docker integration tests; no AWS, Compose services, or host ports.

Run: python -B gateway/tests/test_keycloak_routes.py
Requires cached kong:3.9 and node:22-alpine images.
"""

import json
from pathlib import Path
import subprocess
import time
import unittest
import uuid


PUBLIC_HOST = "retedai.diwaspandit.com.np"
GATEWAY = Path(__file__).resolve().parents[1]


def docker(*args, check=True):
    return subprocess.run(
        ["docker", *map(str, args)], check=check, capture_output=True,
        text=True, encoding="utf-8", timeout=120,
    )


class KeycloakRoutesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.prefix = "scrum85-routing-" + uuid.uuid4().hex[:10]
        cls.image = cls.prefix + ":test"
        cls.network = cls.prefix + "-network"
        docker("build", "--pull=false", "--network", "none", "-t", cls.image, GATEWAY)
        cls.addClassCleanup(docker, "image", "rm", cls.image, check=False)
        docker("network", "create", "--internal", cls.network)
        cls.addClassCleanup(docker, "network", "rm", cls.network, check=False)

        def run(role, image, env=None, aliases=(), command=()):
            name = cls.prefix + "-" + role
            args = ["run", "--pull=never", "-d", "--network", cls.network, "--name", name]
            for alias in aliases:
                args += ["--network-alias", alias]
            for key, value in (env or {}).items():
                args += ["-e", key + "=" + value]
            docker(*args, image, *command)
            cls.addClassCleanup(docker, "rm", "-f", "-v", name, check=False)
            return name

        echo = """
            const http = require('http');
            for (const port of [8005,8001,8002,8003,3000,8080]) {
              http.createServer((req,res) => {
                res.setHeader('Content-Type','application/json');
                res.end(JSON.stringify({port,path:req.url,headers:req.headers}));
              }).listen(port,'0.0.0.0');
            }
        """
        cls.backend = run("backend", "node:22-alpine", aliases=["backend", "keycloak", "keycloak.retedai.local"], command=["node", "-e", echo])
        cls.alb = run("alb", "node:22-alpine", command=["node", "-e", "setInterval(()=>{},10000)"])
        alb_ip = docker("inspect", "--format", "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}", cls.alb).stdout.strip()
        cls.env = {
            key + "_SERVICE_URL": "http://backend:" + str(port)
            for key, port in [("AUTH", 8005), ("CASE", 8001), ("AI", 8002), ("KNOWLEDGE", 8003), ("WEB", 3000)]
        }
        cls.env.update({
            "KONG_DATABASE": "off", "KONG_ADMIN_LISTEN": "off",
            "KONG_DNS_RESOLVER": "127.0.0.11", "KONG_DNS_ORDER": "A,CNAME,LAST",
            "KONG_NGINX_WORKER_PROCESSES": "1", "KONG_PROXY_ACCESS_LOG": "off",
        })
        cls.production = run("production", cls.image, {
            **cls.env, "KEYCLOAK_SERVICE_URL": "http://keycloak.retedai.local:8080",
            "KEYCLOAK_PUBLIC_URL": "https://" + PUBLIC_HOST,
            "KONG_TRUSTED_IPS": alb_ip + "/32", "KONG_REAL_IP_HEADER": "X-Forwarded-For",
            "KONG_REAL_IP_RECURSIVE": "on",
        })
        # No Keycloak upstream/public URL or trusted-proxy variables: Compose defaults.
        cls.local = run("local", cls.image, cls.env)
        for name in [cls.production, cls.local]:
            deadline = time.monotonic() + 60
            while docker("exec", name, "kong", "health", check=False).returncode:
                if time.monotonic() >= deadline:
                    raise RuntimeError("Test Kong failed to start: " + docker("logs", name).stdout)
                time.sleep(0.5)

    def get(self, path, *, local=False, direct=False, headers=None):
        options = {
            "hostname": self.local if local else self.production, "port": 8000, "path": path,
            "headers": {"Host": PUBLIC_HOST, "X-Forwarded-Proto": "https", "X-Forwarded-Port": "443", "X-Forwarded-For": "203.0.113.8", **(headers or {})},
        }
        js = """
            const req=require('http').request(JSON.parse(process.argv[1]),res=>{
              let body='';res.on('data',data=>body+=data);
              res.on('end',()=>process.stdout.write(JSON.stringify({status:res.statusCode,body})));
            });
            req.setTimeout(10000,()=>req.destroy(new Error('timeout')));
            req.on('error',err=>{console.error(err.message);process.exit(1)});req.end();
        """
        response = json.loads(docker("exec", self.backend if direct else self.alb, "node", "-e", js, json.dumps(options)).stdout)
        self.assertEqual(response["status"], 200)
        return json.loads(response["body"])

    def test_spoofed_host_is_pinned_and_https_is_preserved(self):
        for path in ["/realms/retedai/.well-known/openid-configuration", "/resources/login.css"]:
            for host in ["attacker.invalid", "attacker.invalid:8443"]:
                for forwarded in ["attacker.invalid", ["attacker.invalid", "second.invalid"]]:
                    with self.subTest(path=path, host=host, forwarded=forwarded):
                        result = self.get(path, headers={"Host": host, "X-Forwarded-Host": forwarded})
                        self.assertEqual((result["port"], result["path"]), (8080, path))
                        self.assertEqual(result["headers"]["host"], PUBLIC_HOST)
                        self.assertEqual(result["headers"]["x-forwarded-host"], PUBLIC_HOST)
                        self.assertEqual(result["headers"]["x-forwarded-proto"], "https")
                        self.assertEqual(result["headers"]["x-forwarded-port"], "443")

    def test_existing_application_routes_and_authorization_are_unchanged(self):
        for local in [False, True]:
            for path, upstream, port in [("/api/auth/me", "/auth/me", 8005), ("/api/cases/a", "/cases/a", 8001), ("/api/ai/health", "/health", 8002), ("/api/knowledge/search?q=x", "/search?q=x", 8003), ("/login", "/login", 3000), ("/admin/", "/admin/", 3000)]:
                with self.subTest(local=local, path=path):
                    result = self.get(path, local=local, headers={"X-Forwarded-Host": "original-client.example", "Authorization": "Bearer route-test"})
                    self.assertEqual((result["port"], result["path"]), (port, upstream))
                    self.assertEqual(result["headers"]["authorization"], "Bearer route-test")
                    self.assertEqual(result["headers"]["x-forwarded-proto"], "http" if local else "https")
                    if not local:
                        self.assertEqual(result["headers"]["x-forwarded-host"], "original-client.example")

    def test_untrusted_caller_cannot_spoof_https(self):
        result = self.get("/realms/retedai", direct=True, headers={"X-Forwarded-Host": "attacker.invalid"})
        self.assertEqual(result["headers"]["host"], PUBLIC_HOST)
        self.assertEqual(result["headers"]["x-forwarded-host"], PUBLIC_HOST)
        self.assertEqual(result["headers"]["x-forwarded-proto"], "http")
        self.assertEqual(result["headers"]["x-forwarded-port"], "8000")

    def test_local_defaults_keep_local_host_and_upstream(self):
        result = self.get("/realms/retedai", local=True, headers={"Host": "localhost:8080", "X-Forwarded-Host": "attacker.invalid"})
        self.assertEqual(result["port"], 8080)
        self.assertEqual(result["headers"]["host"], "localhost:8080")
        self.assertEqual(result["headers"]["x-forwarded-host"].split(":")[0], "localhost")
        self.assertEqual(result["headers"]["x-forwarded-proto"], "http")

    def test_invalid_public_origins_fail_before_startup(self):
        for origin in ["http://attacker.invalid", "https://example.com/path", 'https://example.com";error("injection")']:
            with self.subTest(origin=origin):
                result = docker("run", "--pull=never", "--rm", "--network", "none", "-e", "KEYCLOAK_PUBLIC_URL=" + origin, self.image, "/bin/sh", "-c", "exit 0", check=False)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn("KEYCLOAK_PUBLIC_URL must be an HTTPS origin", result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)
