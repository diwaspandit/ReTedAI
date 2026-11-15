# SCRUM-63: Case-list integration

## Brief description

The Cases page requests cases from the existing FastAPI case service and passes
them to Widyane's SCRUM-62 list design. Each row displays the saved description,
status, title, ID prefix, and date. Users can search, filter by status, sort, and
open an existing case. A failed request displays an error instead of pretending
there are no cases. No backend, database, or dependency changes are needed.

## Detailed explanation

### 1. Requesting cases

`web/app/page.tsx` is a Next.js Server Component. On each page request, it calls
the existing `serviceFetch("case", "/cases")` helper. That helper uses the
server-side `CASE_SERVICE_URL` and disables caching, so the page requests current
data rather than a saved response. No new browser request helper was introduced.

This server-rendered page talks directly to the internal case service. The
existing browser-facing `/api/cases` route is not used by this page. Kong serves
the public application in Compose, but the page's internal service call remains
server-side. Database credentials and internal addresses are not sent to the UI.

### 2. Backend and PostgreSQL

The existing `GET /cases` endpoint calls the case repository, which reads
PostgreSQL and returns a JSON array of case records. The integration does not
change that endpoint, its database queries, or its permissions. The API supports
status and priority query parameters, but this UI does not send them.

### 3. Passing data to the existing design

The page checks that the response is an array and that the fields consumed by
the list have the expected types. Invalid JSON or an incompatible response follows
the same error path as a failed request. A valid empty array shows "No cases yet."

For a nonempty array, the page renders `web/components/CaseList.tsx`, reused from
SCRUM-62. Its old `summary` references were changed to `description` to match the
current API and existing `CaseSummary` type. The list-specific desktop and mobile
styles were added to `web/app/globals.css` without replacing other page styles.

### 4. Search, filtering, sorting, and selection

The design's existing browser controls operate on the cases already loaded:

- Search matches title, description, or full case ID, ignoring case.
- Status tabs show all, open, approved, or resolved cases.
- Sorting changes creation-date order between newest and oldest.
- No matching results show a reset option, distinct from an empty database.
- Checkboxes only track local selection; they do not assign or edit cases.

These interactions do not make further API requests or update the database.
There is no priority filter in the supplied design; none was added. If server-side
filtering, other status tabs, or pagination is required later, coordinate that
separate change rather than duplicating the existing controls now.

### 5. Opening a case and handling failures

Both the title and Open link navigate to `/cases/<id>`, using URL encoding for
the ID. The existing detail page then loads that record. React renders titles and
descriptions as text, not raw HTML. Missing or invalid dates use a fallback label
instead of crashing the list.

Network failures, unsuccessful HTTP responses, and malformed responses show
"Could not load cases" with a Try again link. This link reloads the page to make
another request. Internal exception details are not shown. The page waits for its
server-side request; no new custom loading component or polling loop was added.

### 6. Security boundary

Search and filtering are display controls, not access controls. The existing list
endpoint does not enforce per-user case visibility; that remains a backend
authentication/authorization limitation. This work does not claim to solve it.
No credentials, SQL, new permissions, or raw-HTML rendering were added to the UI.

### 7. Verification

`web/tests/case-list-integration.test.tsx` uses the existing Vitest setup to
check API loading, description mapping/search, status filtering, sorting, links,
empty results, and safe handling of service errors and malformed responses.
Responses are mocked, so these checks do not prove live database connectivity.

Verified on September 28, 2026: all six focused tests passed, and the production
build completed successfully. Live backend/database connectivity was not tested
in this round.

Run from `web/`:

```sh
npm test -- tests/case-list-integration.test.tsx
npm run build -- --webpack
```
