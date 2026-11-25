# Testing

How to run the suites and review their acceptance-criteria coverage.

The criteria themselves are stated in the test modules' docstrings, and the
request and response rules live in [api-contracts.md](api-contracts.md). This
file does not restate either, so there is only ever one copy to keep correct.

## SCRUM-46 AI recommendation review

### Frontend and backend

Run each block from the repository root. Use Node.js with npm and Python 3.12
or newer. Install dependencies if they are not already available.

```bash
cd web
npm ci
npm test -- tests/diagnosis-panel-analysis.test.tsx tests/case-detail-analysis.test.tsx tests/proxy-authorization.test.ts tests/authenticated-fetch.test.ts
```

```bash
cd services/ai
python -m pip install -r requirements.txt
python -B -m pytest -q tests/test_case_analysis.py tests/test_api.py
```

These cover recommendation display, navigation, explicit generation, errors,
saved-analysis retrieval, and preservation after failed regeneration.
Frontend requests and backend external AI calls are mocked; no provider key
or paid AI calls are required. Database integration tests call PostgreSQL
directly and do not call an AI provider.

### Separate PostgreSQL database on Windows

Start the local PostgreSQL service and make `createdb` and `psql` available
on PATH. From the repository root, run this PowerShell example. Adjust the
username or port if needed. Never use the regular application database.

Only `db/init/04_ai_svc.sql` is needed: it creates the AI schema, table,
index, constraints, and triggers. No other schema scripts, extensions, seed
data, or migrations are needed for these eight tests.

```powershell
$testDatabase = "retedai_ai_test_$([guid]::NewGuid().ToString('N'))"
$credential = Get-Credential -UserName postgres -Message "Local PostgreSQL credentials"
$env:PGPASSWORD = $credential.GetNetworkCredential().Password
try {
    createdb -h 127.0.0.1 -p 5432 -U postgres $testDatabase
    if ($LASTEXITCODE -ne 0) { throw "Test database creation failed" }

    psql -h 127.0.0.1 -p 5432 -U postgres -d $testDatabase `
        -v ON_ERROR_STOP=1 -f .\db\init\04_ai_svc.sql
    if ($LASTEXITCODE -ne 0) { throw "Test schema setup failed" }

    $env:TEST_DATABASE_URL = "postgresql://postgres@127.0.0.1:5432/$testDatabase"
    Push-Location .\services\ai
    try {
        python -B -m pytest -q -rs tests/test_db_integration.py
    }
    finally {
        Pop-Location
    }
}
finally {
    Remove-Item Env:TEST_DATABASE_URL, Env:PGPASSWORD -ErrorAction SilentlyContinue
    $credential = $null
}
```

The fixture temporarily maps `TEST_DATABASE_URL` to `DATABASE_URL`; do not
edit `.env`. Without `TEST_DATABASE_URL`, all eight integration tests skip.
Tests remove their own rows; the separate database remains for inspection.

On Windows, Psycopg's async connections require `SelectorEventLoop` rather
than the default `ProactorEventLoop`. The test-only `run_database` helper
selects the supported loop automatically; no production configuration change
is needed. Run tests from a normal PowerShell terminal if a restricted
environment prevents Python from opening its local event-loop sockets.

### Results and limits

Full suites ran with `npm test` in `web` and `python -B -m pytest -q -rs`
in each backend service directory, with no unexpected failures.

| Suite | Passed | Skipped |
| --- | --- | --- |
| Frontend | 91 | 0 |
| AI | 15 | 5 |
| Auth | 16 | 0 |
| Case | 120 | 33 |
| Knowledge | 1 | 1 |

Frontend also reported **1 expected failure**: the existing case-creation
confirmation test marked `it.fails` in `web/tests/create-case.test.tsx`.
All **39 skips** were database tests because `TEST_DATABASE_URL` was unset
in the agent session; the regular database was not used.

The **5 AI database integration tests passed separately** on Windows using
a dedicated PostgreSQL test database through `TEST_DATABASE_URL`, as reported
by the developer after the Windows event-loop fix.

## SCRUM-51 rebase validation

SCRUM-51 combines its API, proxy, navigation, and failure-path tests with the
SCRUM-46 coverage already on `deploy`. Keep the `TEST_DATABASE_URL` isolation
and Windows event-loop setup described above.

After resolving the overlap on 2026-11-18, `npm test` in `web` reported
**126 passed and 1 expected failure** (the existing `it.fails` case-creation
test). The full AI suite reported **62 passed**, including all **8 PostgreSQL
integration tests**. `tsc --noEmit --incremental false` also passed. AI tests
ran from a temporary current-source copy in the existing container against a
disposable database; both temporary resources were removed. Other backend
suites, the production build, and full-stack smoke checks were not rerun.

## SCRUM-56 authentication and approval coverage

Run each Python test from its service directory so that the service's `app`
package resolves correctly.

### Auth token verification

```bash
cd services/auth
python -m pytest -q tests/test_api.py
```

The 16 tests cover health responses, `/auth/me` with matching and mismatching
RSA signing keys, missing and expired tokens, role filtering, required and
validated claims, access-token markers, and signing-key retrieval failure.
They exercise production token verification without requiring a live Keycloak
server; signing-key retrieval is replaced with a local test key.

### Keycloak token through Kong

Prerequisites: Docker is available, and the local Keycloak realm has been
imported. From the repository root, start Keycloak, PostgreSQL, and Kong's
declared upstream services with:

```powershell
docker compose up --build kong keycloak
```

Wait for Keycloak and Kong to become healthy, then run the interactive check in
PowerShell:

```powershell
.\scripts\test_keycloak_auth.ps1
```

It prompts for the local analyst username and password, obtains a real token
from the `retedai` Keycloak realm, and checks the identity and role through
Kong's `/api/auth/me` route. It also verifies that the same route returns 401
without a bearer token. The script prints only PASS lines and does not print
credentials or tokens. The script was run and produced:

```text
PASS: Keycloak analyst token authenticated through Kong.
PASS: Missing bearer token returned HTTP 401.
```

Use `-Role approver` or `-Role admin` to check the other managed accounts.
`-Role analyst` remains the default. An optional `-Credential` accepts a
`PSCredential` for unattended checks; obtain production credentials from the
matching Secrets Manager ARN and keep them in memory, outside command arguments,
environment variables, and transcripts. Set `KEYCLOAK_BASE_URL` and
`GATEWAY_BASE_URL` to the production HTTPS origin for deployed checks.

The script checks a non-empty user ID, the exact expected email/display name,
and exactly the selected application role. HTTP requests refuse redirects and
have 30-second timeouts. Local mocked checks make no network requests:

```powershell
.\scripts\tests\test_keycloak_auth.ps1
```

This is a command-line token-grant integration check, not browser login,
callback, token storage/refresh, or logout testing.

If Keycloak is unhealthy because its `keycloak` database is missing, check the
PostgreSQL startup logs and database list. An existing PostgreSQL volume causes
the files in `db/init/` (including `00_databases.sql`, which creates the
`keycloak` database) to be skipped on container recreation. Create only the
missing `keycloak` database using the configured PostgreSQL administrator,
then restart Keycloak and wait for it to become healthy. Do not remove the
PostgreSQL volume to rerun initialization.

### Case approval authorization

```bash
cd services/case
python -m pytest -q \
  tests/test_case_list.py::test_approver_and_admin_can_approve_a_case \
  tests/test_case_list.py::test_analyst_cannot_approve_a_case \
  tests/test_case_list.py::test_anonymous_user_cannot_approve_a_case \
  tests/test_case_list.py::test_approve_unknown_case_returns_404_for_approver \
  tests/test_case_list.py::test_approve_forbids_valid_token_with_only_unsupported_role \
  tests/test_case_list.py::test_list_reflects_a_status_change_after_approval
```

The seven selected cases (including the approver/admin parameterization) use
locally signed bearer tokens for role decisions and keep the production
authentication and `require_roles` checks active. They cover successful
approver/admin approval, analyst and anonymous denial, unsupported roles,
not-found behavior, and list state after approval. The repository is an
in-memory test double, so these tests do not require PostgreSQL.

### Frontend authentication controls

Vitest and Testing Library are installed in the web Docker builder stage. From
the `web` directory:

```bash
docker build --file Dockerfile --target builder --tag retedai-web-test .
docker run --rm retedai-web-test npm test -- tests/auth-ui.test.tsx
```

The two tests mock `useAuth` and verify that the sign-in and sign-out controls
call their respective handlers. The production runner image does not include the
builder's complete development dependencies or test source; run Vitest in the
builder image, not the production image.

### Results and limits

The recorded focused results are: auth API tests, **16 passed**; selected
in-memory case approval tests, **7 passed**; frontend auth UI tests in the
Docker builder, **2 passed**; and focused database-backed approval flows,
**2 passed** with one `ConnectionPool` default-change deprecation warning.
The real Keycloak-to-Kong check returned both PASS results shown above. These
are focused results, not evidence that the full case or integration suite
passes.

The following work remains:

- The full case service suite was not verified as part of these results.
- The full database-backed and integration suites were not verified. The
  focused database run used Compose's `db` hostname; a `ConnectionPool`
  default-change deprecation warning remains a follow-up.
- Browser login/callback, token storage or refresh, route protection, and
  Keycloak logout are not implemented. The frontend tests cover disabled
  placeholders only, not browser login or logout.

## Run the case service suite

Docker is the canonical runtime:

```bash
docker compose run --rm --no-deps case python -m pytest -q
```

On the host, run from the service directory so the `app` package resolves.
Running `pytest` from the repository root collects every service at once and
fails during collection, because each service has its own top-level `app`.

```bash
cd services/case
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pytest -q
```

## What a healthy run looks like

```
120 passed, 33 skipped
```

This is the host suite without `TEST_DATABASE_URL`; database integration tests
are skipped. Set `TEST_DATABASE_URL` to a disposable database to run those
tests as well. Use `-rs` to see skip reasons.

The database-backed tests exercise the current `CaseRepository` in
`services/case/app/db.py` and require `TEST_DATABASE_URL`.

Run the tests for one criterion with `-k`:

```bash
python -m pytest -q -k ac2
```

## Acceptance criteria to tests

`api` is `services/case/tests/test_create_case.py`.
`repo` is `services/case/tests/test_repository.py`.

| Criterion | Tests | Status |
| --- | --- | --- |
| **AC1** Engineer can enter a title, summary, priority and the other required information | `api::test_ac1_valid_case_is_created` | passes |
| | `repo::test_ac1_new_fields_are_persisted` | passes |
| **AC2** A case cannot be created when a required field is missing or invalid | `api::test_ac2_missing_required_field_is_rejected` | passes |
| | `api::test_ac2_invalid_field_is_rejected` | passes |
| | `api::test_ac2_empty_body_is_rejected` | passes |
| | `api::test_ac2_server_owned_fields_cannot_be_sent` | passes |
| **AC3** Creating a case generates a unique case ID | `api::test_ac3_each_case_gets_a_unique_uuid` | passes |
| | `repo::test_ac3_two_creates_do_not_collide` | passes |
| **AC4** The case is stored and can be retrieved | `api::test_ac4_created_case_can_be_retrieved` | passes |
| | `api::test_ac4_created_case_appears_in_case_list` | passes |
| | `api::test_ac4_new_case_starts_open_with_timestamps` | passes |
| | `api::test_ac4_unknown_case_returns_404` | passes |
| | `repo::test_ac4_create_then_get_returns_the_same_case` | passes |
| | `repo::test_ac4_unknown_id_returns_none` | passes |
| | `repo::test_ac4_new_case_is_open` | passes |
| | `repo::test_ac4_case_survives_a_new_repository_instance` | integration, SCRUM-60 |
| **AC5** A confirmation is displayed after a successful create | none yet | **not covered** |

AC5 is form behaviour, so it belongs in the web test suite. That work is
tracked separately and User Story 1 is not fully covered until it lands.

CLAUDE.md also requires authorization and not-found tests on new endpoints:

| Requirement | Test |
| --- | --- |
| The signed-in user is recorded as creator on the `case.created` action | `api::test_creator_is_the_authenticated_user` |
| Creating a case without signing in returns 401 | `api::test_create_case_requires_authentication` |
| `emit_case_created` fires once per success and never on a rejection | `api::test_case_created_event_is_emitted_once` |
| Case ordering is newest-first | `repo::test_list_returns_newest_first` |

## Running the PostgreSQL tests

Use a separate throwaway database for integration tests; never point them at
the normal `retedai` application database because these tests write data. All
PostgreSQL tests use `TEST_DATABASE_URL`. Integration fixtures map it to
`DATABASE_URL`, which the current `CaseRepository` in `services/case/app/db.py`
reads. The repository tests use `TEST_DATABASE_URL` directly.

The scripts under `db/init` run automatically only when PostgreSQL first
initializes its data volume. Creating another database does not apply them
there, so create a dedicated database and apply the schema, extension, and Case
table scripts explicitly:

Inside Compose, PostgreSQL is reached as `db`, not `localhost`. This PowerShell
example rebuilds the Case test image, creates a uniquely named database,
applies the schema scripts, and passes `TEST_DATABASE_URL` only to the
one-off test container:

```powershell
docker compose up -d db
docker compose build case
if ($LASTEXITCODE -ne 0) { throw "Case image build failed" }

$testDatabase = "retedai_case_test_$([guid]::NewGuid().ToString('N'))"
$databaseCreated = $false
try {
    docker compose exec db createdb -U retedai $testDatabase
    if ($LASTEXITCODE -ne 0) { throw "Failed to create $testDatabase" }
    $databaseCreated = $true

    foreach ($script in @("01_schemas.sql", "02_extensions.sql", "03_case_tables.sql")) {
        docker compose exec -T db psql -U retedai -d $testDatabase -v ON_ERROR_STOP=1 -f "/docker-entrypoint-initdb.d/$script"
        if ($LASTEXITCODE -ne 0) { throw "Failed to apply $script" }
    }

    $config = docker compose config --format json | ConvertFrom-Json
    $db = $config.services.db.environment
    $encodedPassword = [System.Uri]::EscapeDataString([string]$db.POSTGRES_PASSWORD)
    $testDatabaseUrl = "postgresql://$($db.POSTGRES_USER):$encodedPassword@db:5432/$testDatabase"

    docker compose run --rm --no-deps -e "TEST_DATABASE_URL=$testDatabaseUrl" case python -m pytest -q
    if ($LASTEXITCODE -ne 0) { throw "Case tests failed" }
}
finally {
    if ($databaseCreated) {
        docker compose exec db dropdb --if-exists -U retedai $testDatabase
    }
}
```

The cleanup runs only when this example successfully created the throwaway
database, and runs even if schema setup or tests fail.

## SCRUM-88 deployment verification

This is the historical pre-SCRUM-85 verification record. The later SCRUM-85
authentication results below supersede its Keycloak authentication blocker;
they do not complete the other SCRUM-88 workflow, seed, or persistence checks.

Verification date: **2026-11-20**. Public checks were run from outside the VPC
against `https://retedai.diwaspandit.com.np`. Do not treat this partial record as
the SCRUM-88 definition-of-done sign-off.

| Check | Result |
| --- | --- |
| Public application page | HTTP 200 |
| Auth, AI, and Knowledge health routes | HTTP 200 each |
| `/api/auth/me` without a bearer token | HTTP 401 |
| Public Keycloak discovery route | HTTP 404; deployed Keycloak routing remains a SCRUM-85 dependency |
| External TCP probe | No TCP response on 5432, 5672, 15672, 3000, 8000, 8001, 8002, 8003, 8005, 8080, or 8100 |
| Seed-loader authorization tests | 3 passed; `git diff --check` passed |

CloudFormation showed the foundation, RDS, ALB, ECR, ECS parent, and six
application-service stacks in successful complete states earlier in this
session. This confirms stack operations, **not** healthy ECS tasks. The ECS and
CloudShell console pages did not render during follow-up, so service task health,
RDS instance status, and connectivity from the VPC runner remain unverified.
The user reports that CloudShell is configured for the VPC. The user also
confirmed that SCRUM-85 has not yet provided deployed Keycloak or an admin-role
account.

The local seed-loader fix requires `SEED_ACCESS_TOKEN` and sends it as a bearer
token. It is not deployed or run against AWS. Do not run the loader until an
admin-role Keycloak token and private-network access to Case and Knowledge are
available; it creates new records on each run.

**Still pending:** `db/aws/init_rds.sh`; deployed seed load and row counts in
`case_svc.cases`, `knowledge_svc.documents`, and `knowledge_svc.chunks`; the
deployed Keycloak auth script; authenticated case assignment, AI analysis
persistence/timestamp, and Knowledge search; verification of the deployed AI
provider secret; ECS task health and deployed image/commit; and screenshots.
The smoke test was not run because it needs a deployed test account and creates,
approves, and resolves a case. No AWS resources or network rules were changed.

## SCRUM-85 production authentication verification

Verified on **2026-11-20**, after deployment and repeatable realm provisioning,
against `https://retedai.diwaspandit.com.np` for both Keycloak and Kong.
`scripts/test_keycloak_auth.ps1` was run once for each role using the deployed
`retedai` realm and `retedai-web` client. The operator verified AWS account
`371892040181` in `us-east-2`, resolved each account's credential secret ARN from
the `retedai-ecs` stack, and passed an in-memory `PSCredential`. Generated
passwords were checked to be at least 32 characters. Credentials and tokens
were not printed or recorded.

| Account | Verified email | Verified name | Exact application role | Authenticated `/api/auth/me` | Anonymous `/api/auth/me` |
| --- | --- | --- | --- | --- | --- |
| analyst | analyst@retedai.local | Test Analyst | analyst | HTTP 200; PASS | HTTP 401; PASS |
| approver | approver@retedai.local | Test Approver | approver | HTTP 200; PASS | HTTP 401; PASS |
| admin | admin@retedai.local | Test Admin | admin | HTTP 200; PASS | HTTP 401; PASS |

All six live assertions passed; no production failures were observed. These
requests exercised real production tokens through Kong and the deployed Auth
service's token verification. No realm, ECS, or other service configuration was
changed by the tests. This does not verify browser login/logout or business
workflow authorization.

Local validation: 13 mocked authentication checks passed, covering all three
roles, identity/role mismatches, anonymous 200/403/network errors, redirect and
timeout settings, caller credential preservation, and error redaction. PowerShell
syntax validation and `git diff --check` passed.

## SCRUM-85 production workflow smoke verification

Run on **2026-11-20** against `https://retedai.diwaspandit.com.np` for both Kong
and Keycloak, using the deployed `retedai` realm and `retedai-web` client.
The existing `scripts/smoke_test.py` was executed without source changes through
an in-memory Python wrapper. The wrapper verified AWS account `371892040181`
and ECS stack `UPDATE_COMPLETE`, fetched the managed approver credential from
the stack's Secrets Manager reference, and supplied it in memory. Passwords and
tokens were not put in command arguments, printed, or saved. HTTP redirects were
disabled for this run, and failure response bodies were suppressed.

**Overall result: partial; the smoke test failed at case resolution (HTTP 422).**

| Check | Result |
| --- | --- |
| Public home page through Kong | PASS; rendered `reTedAI` |
| Keycloak approver password grant | PASS |
| Authenticated `/api/auth/me` | PASS; approver role accepted by the script |
| Authenticated case list | PASS; list returned |
| Create and retrieve disposable case | PASS; created case was open |
| Approve disposable case | PASS; returned approved status |
| Resolve case with confirmed resolution | FAIL; `PATCH /api/cases/{id}` returned HTTP 422 |
| Knowledge publication queue | Not verified; resolution step failed first |
| Authenticated Knowledge search | PASS in a separate read-only follow-up; HTTP 200, empty list |

Read-only ECS inspection showed Case still running task definition revision 1
with image `retedai/demo/case:bc3fd11` (one desired/running task, none pending).
The Case source at that commit forbids extra update fields and has no
`resolution` field. The current smoke test sends that field as required by
SCRUM-78. A read-only GET of the created case also showed that both `resolution`
and `knowledge_sync` were absent. These findings identify a deployed Case version
mismatch with SCRUM-78, rather than a SCRUM-85 Keycloak authentication failure.
No service or smoke-test code was changed to bypass it.

The run created case `2fed8b3e-1026-4309-8671-c041daa95745`, titled
`Docker end-to-end smoke test`. Follow-up GET confirmed it remains **approved**;
it was not deleted or modified further. The full script was not rerun, avoiding
another disposable case. The separate Knowledge search returned zero results;
this passes the script's response-shape assertion but does not verify seed data
or search quality.

Next: coordinate deployment of the SCRUM-78 Case/Knowledge implementation,
including its database migrations and case-sync credential/client settings,
then rerun the smoke test. That application deployment and any remaining
SCRUM-88 seed/data verification need separate follow-up; they were not performed
as part of this SCRUM-85 test. Browser login/logout and AI workflows are not
covered by this script. No commits or pushes were made.
