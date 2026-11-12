# Testing

How to run the suites and how they map to User Story 1's acceptance criteria.

The criteria themselves are stated in the test modules' docstrings, and the
request and response rules live in [api-contracts.md](api-contracts.md). This
file does not restate either, so there is only ever one copy to keep correct.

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
25 passed, 7 skipped, 15 xfailed
```

Use `-rxs` to see the reason attached to every skip and xfail.

- **skipped** are the PostgreSQL tests. They need `TEST_DATABASE_URL` set and
  `services/case/app/pg_repository.py` to exist (SCRUM-60). CLAUDE.md forbids
  tests that require a live database unless they are marked `integration`.
- **xfailed** are rules the team agreed but nobody has built yet. They are
  `xfail(strict=True)`, so they pass while the feature is missing and the suite
  turns **red** the moment it lands.

`XPASS(strict)` is not a failure to work around. It means a teammate shipped
the feature, so delete that marker and let the test run for real.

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
| | `api::test_ac1_new_fields_are_saved_and_returned` | xfail, SCRUM-59 |
| | `repo::test_ac1_new_fields_are_persisted` | xfail, SCRUM-59/60 |
| **AC2** A case cannot be created when a required field is missing or invalid | `api::test_ac2_missing_required_field_is_rejected` | passes; new fields xfail |
| | `api::test_ac2_invalid_field_is_rejected` | passes; new rules xfail |
| | `api::test_ac2_empty_body_is_rejected` | passes |
| | `api::test_ac2_server_owned_fields_cannot_be_sent` | xfail, SCRUM-59 |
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
| The creator from `x-user-id` is the actor on the `case.created` action | `api::test_creator_is_recorded_in_case_history` |
| A missing header falls back to `local-user` | `api::test_creator_defaults_to_local_user_without_a_header` |
| `emit_case_created` fires once per success and never on a rejection | `api::test_case_created_event_is_emitted_once` |
| Case ordering is newest-first | `repo::test_list_returns_newest_first` |

## Running the PostgreSQL tests

Use a separate throwaway database for integration tests; never point them at
the normal `retedai` application database because these tests write data.

The case service integration tests in `services/case/tests/test_api.py` and
`test_case_list_integration.py` check `DATABASE_URL`, and the case repository
reads that same variable. By contrast, the optional PostgreSQL repository
tests in `test_repository.py` use `TEST_DATABASE_URL`. These are separate
settings; setting `TEST_DATABASE_URL` alone does not enable the service
integration tests.

Compose's files under `db/init` run automatically only when PostgreSQL first
initializes its data volume. Creating another database with `createdb` does not
apply those scripts to it. For the case integration tests, create a dedicated
database and apply the case schema and table scripts explicitly:

```bash
docker compose up -d db
docker compose exec db createdb -U retedai retedai_test
docker compose exec -T db psql -U retedai -d retedai_test -v ON_ERROR_STOP=1 -f /docker-entrypoint-initdb.d/01_schemas.sql
docker compose exec -T db psql -U retedai -d retedai_test -v ON_ERROR_STOP=1 -f /docker-entrypoint-initdb.d/03_case_tables.sql
```

Run the two database-backed approval flows in the case-service container.
Inside Compose, PostgreSQL is reached as `db`, not `localhost`. This PowerShell
command reads the resolved Compose credentials without displaying the password
and passes the URL only to the one-off test container:

```powershell
$config = docker compose config --format json | ConvertFrom-Json
$db = $config.services.db.environment
$encodedPassword = [System.Uri]::EscapeDataString([string]$db.POSTGRES_PASSWORD)
$testDatabaseUrl = "postgresql://$($db.POSTGRES_USER):$encodedPassword@db:5432/retedai_test"

docker compose run --rm --no-deps -e "DATABASE_URL=$testDatabaseUrl" case python -m pytest -q `
  tests/test_api.py::test_create_get_and_approve_case `
  tests/test_case_list_integration.py::test_approval_moves_a_case_between_status_filters
```

`test_create_get_and_approve_case` deletes only the case it creates during
fixture cleanup. `test_case_list_integration.py` tracks and deletes its created
cases; case-action rows are removed by the database's cascading foreign key.
The repository tests remain opt-in through `TEST_DATABASE_URL`, as shown in
their test module.

The two focused approval flows above were verified with **2 passed** and one
deprecation warning. An earlier attempt skipped because `DATABASE_URL` was
missing from the test process. A host-side connection using `localhost:5432`
failed to authenticate against the intended Compose database; this was resolved
for this test run by connecting through Compose's `db` hostname.

The deprecation warning is separate: `ConnectionPool` currently relies on a
default that is changing in a future release. Updating the pool configuration
to set the relevant option explicitly remains a follow-up; it was not part of
these test changes.

## When a teammate's code lands

1. Rebase on the area branch and rerun the suite.
2. `XPASS(strict)`, or a `it.fails` test that passed: the feature is done.
   Delete the marker and commit that as part of reviewing their PR.
3. A normal failure: their code and the agreed contract disagree. Comment on
   their PR naming the test, rather than changing the test to match the code.

## Known risk

The xfailed assertions encode field names and enum values the team has not
signed off yet: `priority`, `category`, `requester_name`, and lowercase values
matching the existing `status: "open"`. They also assume Smith's class is
`PostgresCaseRepository` in `services/case/app/pg_repository.py`. If the team
chooses differently, these tests are wrong in a quiet way, because a wrong
xfail still reads as a pass. Settle the names in
[api-contracts.md](api-contracts.md) first, then correct the tests to match.
