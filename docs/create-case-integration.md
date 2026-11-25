# SCRUM-58: Create Case integration

## How it works

Widyane’s SCRUM-57 form now calls `createCase()` in `web/lib/create-case.ts`.
It sends **title, description, and priority** to the relative `POST /api/cases`
endpoint. Kong forwards the request to FastAPI in Compose; the existing Next.js
API route provides the same connection when running the frontend directly.

FastAPI validates the request. Smith’s SCRUM-60 repository generates a UUID and
saves the case and its creation action in one PostgreSQL transaction. The API
returns the case ID, and the form opens that case’s detail page. Database credentials
remain on the server in `DATABASE_URL`; the browser never connects to PostgreSQL.

## What changed

- Reused Widyane’s form layout and styles and Smith’s existing persistence code.
- Replaced the old `summary` request field with `description` and connected the
  design’s Low/Medium/High choices as **Priority** to match the backend contract.
- Disabled **Issue type** and labeled it “coming soon”: the backend has no matching
  field, so it is not submitted or saved.
- Retained duplicate-submit protection, input preservation on errors, and checks
  for a valid ID before navigating. No automatic retries create additional cases.
- Included Smith’s matching case list/detail, seed, smoke-test, and API-contract
  changes so those consumers use the same field names.

The request accepts title lengths of 3–160, description lengths of 10–5000, and a
priority string of 1–32 characters. The UI offers low, medium, and high; the current
backend validates priority length but does not enforce that set of values.

## Local database setup

Compose already supplies `DATABASE_URL` to the case service. A new PostgreSQL volume
runs `db/init/03_case_tables.sql` automatically. Existing volumes do **not** rerun
initialization scripts: missing tables or an older `summary` schema need an explicit,
data-preserving migration before testing. Do not delete the volume to resolve this.

## Checks

Verified on September 25, 2026: all 12 connection tests and all 6 backend tests
passed, and `npm run build -- --webpack` passed compilation and TypeScript checks.
A browser submission through the Next.js API route saved title, description, and
high priority to an isolated PostgreSQL database; the same case was readable after
restarting the backend. The temporary test services were shut down afterward.
The full Kong stack and an existing-volume migration were not exercised.

From `web/`, run `npm test -- tests/create-case-connection.test.ts` for mocked
connection checks, and `npm run build` for the frontend build.
With Docker running, `docker compose run --rm case python -m pytest -q` exercises
Smith’s API and database tests. For a manual end-to-end check, submit the form,
verify all three fields on the returned case, restart the case service, and retrieve
that same ID again. Mocked checks alone do not prove database persistence.

## Security and remaining integration

Smith’s database queries use bound parameters, preventing submitted values from
being interpreted as SQL. React renders submitted text without raw HTML, and API
failures display controlled messages rather than database exception details.

Authentication is still the existing development setup: the backend trusts identity
headers, the Next.js route uses a demo identity, and Kong injects a demo role. This
must be replaced with verified authentication and authorization before deployment.
The Compose ports also expose development services; deployment network restrictions
remain separate work. No production authentication claim is made by this integration.

The teammate’s Vitest suite is still on its separate branch; its old field names and
expected-failure cases need updating when integrated. This connection test file uses
the existing Node test runner and adds no dependencies.
