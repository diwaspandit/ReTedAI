# Sprint 2 Contributions: Smith Chakradhar

**Sprint:** SCRUM Sprint 2 · **Oct 14 – Oct 30, 2026** · **Demo branch:** `ai`

## What I contributed

Testing and authentication repair work across the AI, knowledge, and authentication services. My Sprint 2 tasks added coverage for saved analyses, retrieval behavior, case-analysis endpoints, knowledge search, authentication controls, and login.

- [services/ai/](./services/ai/) — unit and integration coverage for case analysis, saved analyses, retrieval behavior, provider-facing logic, error handling, and analysis-to-case association.
- [services/knowledge/](./services/knowledge/) — endpoint and integration coverage for knowledge search behavior and query handling.
- [services/auth/](./services/auth/) — tests for token validation, authorization headers, protected endpoints, and authentication error handling.
- [web/](./web/) — authentication and analysis-panel tests, including login-layout behavior and the authentication repair for SCRUM-75.
- [docs/ai-dev-reports/](./docs/ai-dev-reports/) — task-specific curiosity reports and grades documenting implementation, review, and verification work.

## Jira tasks → commits → pull requests

| Jira ID | Title | Branch | Commits | Pull request |
| --- | --- | --- | --- | --- |
| [SCRUM-31](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-31) | Task 5: Unit Test Retrieval and Analysis Association | [`SCRUM-31-task--5-unit-test-association-r`](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-31-task--5-unit-test-association-r) | [`15b5b03`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/15b5b031bc84bb4353b224915259a3acff3743b7) merge · unit and integration tests for retrieval, saved analyses, case isolation, timestamps, and data integrity | [#46](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/46) |
| [SCRUM-36](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-36) | Task 5: Unit Test the Search Endpoint | [`SCRUM-36-task--5-unit-test-the-search-en`](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-36-task--5-unit-test-the-search-en) | [`d93467a`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/d93467af8010514ee71db00ee4fcc84065301fef) merge · knowledge-search unit and integration coverage | [#47](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/47) |
| [SCRUM-41](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-41) | Task 5: Create Unit Tests for AI Case Analysis | [`SCRUM-41-task-5-create-unit-tests-for-ai`](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-41-task-5-create-unit-tests-for-ai) | [`1c2dc79`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/1c2dc79e9cb8d410f3807c0071ed927b911c188a) merge · case-analysis API, provider-facing logic, panel behavior, and error-path coverage | [#42](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/42) |
| [SCRUM-56](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-56) | Task 5: Unit and Integration Testing | [`SCRUM-56-task-5-unit-integration-testing`](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-56-task-5-unit-integration-testing) | [`179eb27`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/179eb276236c221b0a7757acab8178d5888987e2) merge · authentication unit and integration coverage for token and authorization behavior | [#34](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/34) |
| [SCRUM-75](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-75) | Fix Authentication Issue with Login | [`SCRUM-75-fix-auth-issue-with-login`](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-75-fix-auth-issue-with-login) | [`f5b99ae`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/f5b99ae1a6dcb4437a822806bd85f6c227a85cf3) merge · login-layout authentication repair | [#49](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/49) |

## Testing scope

Each testing task stayed within the service it tested and used mocks for external providers and infrastructure:

| Area | Coverage added |
| --- | --- |
| AI service | Saved-analysis retrieval, case association, timestamps, provider behavior, API validation, and failure paths |
| Knowledge service | Search endpoint behavior, integration tests, and pytest configuration |
| Authentication service | Authorization-header handling, token validation, protected endpoint behavior, and error responses |
| Web application | Login-page controls, login layout, diagnosis panel, and case-analysis panel behavior |

## Repository structure

My work is concentrated in [services/ai/](./services/ai/), [services/knowledge/](./services/knowledge/), [services/auth/](./services/auth/), and [web/](./web/). Service boundaries and ownership remained unchanged: the AI service owns case-analysis behavior, knowledge owns search, authentication owns token verification, and the web application owns browser-facing requests and authentication UI.

## Demo branch

`ai` is the Sprint 2 demo branch. The work reported above was merged through pull requests into the shared branch, with SCRUM-75 added as a follow-up authentication repair. All five members' Sprint 2 work is carried on `ai`, which will be promoted toward `dev` and `main` through reviewed pull requests.

## Verification

- AI case-analysis, retrieval, and saved-analysis tests pass in their service test suites.
- Knowledge-search unit and integration tests pass in the knowledge service.
- Authentication unit and integration tests pass in the auth service.
- Web analysis-panel and login tests pass with the reported authentication behavior.
- No live Anthropic, OpenAI, PostgreSQL, or RabbitMQ dependency is required for the normal unit-test run.

## Next steps (Sprint 3)

- Expand authorization and token-validation regression coverage across protected routes.
- Add more focused AI-provider timeout, malformed-response, and retry tests.
- Extend knowledge-search coverage for empty results, invalid parameters, and hybrid-search fallback behavior.
- Add end-to-end smoke coverage for authentication and AI-analysis flows through Kong.
