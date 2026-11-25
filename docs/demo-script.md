# Demo script

1. Run `docker compose up --build` and wait for healthy services.
2. Securely provide `SEED_ACCESS_TOKEN` with a valid Keycloak bearer token for an admin user. Do not commit or print the token.
3. Run `python db/seed/load_seed.py`.
4. Run `python scripts/smoke_test.py` and confirm its JSON status is `ok`.
5. Open `http://localhost:8080`; explain that Kong is the public entry point and show the seeded case list.
6. Open `http://localhost:8005/docs` and check `/auth/me`.
7. Select **New case**, enter a title, description, and priority, and submit.
8. Open the created case and explain the diagnosis approval and timeline areas.
9. Select **Knowledge**, search for `database latency`, and show ranked past-case/runbook results.
10. Open `http://localhost:8002/docs` and run `POST /diagnose` to demonstrate the local fallback or configured provider.
