# ReTedAI

> ReTedAI is an AI-powered IT support platform that helps IT support engineers manage cases, investigate technical issues, recommend solutions, and safely execute approved troubleshooting actions, making IT support faster, more consistent, and more efficient.

## Table of Contents

* [Description](#description)
* [General Information](#general-information)
* [Technologies Used](#technologies-used)
* [Features](#features)
* [Sprint 1 Review and Demo](#sprint-1-review-and-demo)
  * [Burn-Up Chart](#burn-up-chart)
  * [Contributions](#contributions)
  * [Next Steps (Sprint 2)](#next-steps-sprint-2)
* [Sprint 2 Review and Demo](#sprint-2-review-and-demo)
* [Sprint 3 Review and Demo](#sprint-3-review-and-demo)


## Description

### Who We're Working With

ReTedAI is being developed by:

- Smith Chakradhar
- Widyane Kasbi
- Rubin Luna
- Diwas Pandit
- Dipesh Pandit

### What We're Creating
We are creating ReTedAI, an AI-powered IT support platform that helps engineers manage cases, analyze issues, find solutions, and perform approved troubleshooting actions.

### Who We're Creating It For
ReTedAI is for IT support engineers, help desk technicians, system administrators, and enterprise IT teams.

### Why We're Creating It
We are building ReTedAI to make IT support faster, more consistent, and more efficient by reducing repetitive investigation and troubleshooting work.

## General Information

![ReTedAI Project Icon](./image/ReTedAI.jpg)

ReTedAI is designed to improve the IT support workflow by combining traditional case management with AI-assisted investigation. The platform will provide support engineers with tools for managing cases, analyzing technical issues, searching relevant knowledge, recommending possible fixes, and safely performing approved troubleshooting actions.

A key goal of ReTedAI is to use AI as an assistant rather than replacing human decision-making. Support engineers remain responsible for reviewing recommendations and approving actions, especially when those actions may affect production systems.


## Technologies Used

### First Sprint Technologies

- [React.js](https://react.dev/) - frontend web application
- [FastAPI](https://fastapi.tiangolo.com/) - backend APIs and services
- [Python](https://www.python.org/) - backend development and AI integration
- [PostgreSQL](https://www.postgresql.org/) - application and support-case data storage
- [Docker](https://www.docker.com/) - containerizing and running application services
- [Git](https://git-scm.com/) - version control
- [Bitbucket](https://bitbucket.org/) - repository hosting and team collaboration
- [OpenAI API](https://openai.com/api/) - initial AI case-analysis prototype
- [Keycloak](https://www.keycloak.org/) - authentication and role-based access control

### Planned for Later Sprints

- [Kubernetes](https://kubernetes.io/) - container orchestration
- [Minikube](https://minikube.sigs.k8s.io/) - local Kubernetes testing
- [pgvector](https://github.com/pgvector/pgvector) - vector similarity search
- Retrieval-Augmented Generation (RAG) - knowledge retrieval from documentation and previous support cases
- [Kong](https://konghq.com/) - API gateway, routing, authentication checks, rate limiting, and security
- [Prometheus](https://prometheus.io/) - system monitoring
- [Grafana](https://grafana.com/) - monitoring dashboards
- Loki or the EFK Stack - centralized logging
- Firebase Cloud Messaging (FCM) and an email provider - future notification services


## Features

The following are the initial features planned for Sprint 1:

### 1. Case Management

**What it does:**  
Allows IT support engineers to create, update, assign, and track IT support cases, including status, priority, comments, and case history.

**Who or what uses it:**  
Support engineers use this feature to manage and track support cases throughout their lifecycle.

**User Stories:**

- **Story 1:** As a support engineer, I would like to create a new IT support case so that I can record and begin tracking a customer's technical issue.
- **Story 2:** As a support engineer, I would like to view a list of support cases so that I can track the current state of issues assigned to me or the support team.
- **Story 3:** As a support engineer, I would like to update a support case so that I can keep the case information accurate as I investigate the issue.
- **Story 4:** As a support team member, I would like to assign a support case to an engineer so that responsibility for investigating the issue is clear.


### 2. AI Case Analysis

**What it does:**  
Analyzes a support case and suggests possible causes, troubleshooting steps, and a recommended response.

**Who or what uses it:**  
Support engineers use this feature to investigate technical issues more quickly.

**User Stories:**

- **Story 5:** As a support engineer, I would like to submit a support case for AI analysis so that I can receive possible causes and troubleshooting suggestions more quickly.
- **Story 6:** As a support engineer, I would like to review AI-generated recommendations before taking action so that I can make the final decision about how to troubleshoot a case.
- **Story 7:** As a support engineer, I would like AI analysis to be associated with a support case so that I can review previous analysis during the case lifecycle.


### 3. Knowledge Search

**What it does:**  
Searches documentation and previous support cases for relevant solutions and information.

**Who or what uses it:**  
The ReTedAI AI service and support engineers use this feature to find information that may help resolve a support case.

**User Stories:**

- **Story 8:** As a support engineer, I would like to search technical documentation and previous support cases so that I can find information that may help resolve an issue.
- **Story 9:** As a support engineer, I would like to view the details of a knowledge search result so that I can understand how it may apply to the current support case.


### 4. Authentication and Access Control

**What it does:**

Provides secure login and access to support tools based on assigned permissions.

**Who or what uses it:**

Support engineers use this feature to securely access ReTedAI.

**User Stories:**

- **Story 10:** As a support engineer, I would like to securely log into ReTedAI so that I can access the support tools according to my assigned permissions.


## Sprint 1 Review and Demo

**Sprint duration:** September 21 – October 2, 2026 &nbsp;·&nbsp; **Demo branch:** `dev`

Sprint 1 delivered the Case Management foundation of ReTedAI: creating, listing, updating, and assigning support cases, with automated tests across the stack and CI running on Bitbucket Pipelines. Every task was worked on a branch named after its Jira task, reviewed through a Bitbucket pull request, merged into the `case` area branch, and promoted to the demo branch `dev` through [pull request #26 — SPRINT 1 (Merge) - Team Luna](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/26). All 22 Sprint 1 tasks are marked **Done** in Jira.

### Burn-Up Chart

![Sprint 1 Burn-Up Chart](./image/Sprint_1.png)

The burn-up chart (SCRUM Sprint 1, 57 story points of scope) shows completed work rising in steady increments from September 23 through October 2 rather than in a single late spike, with commits spread across the sprint and tracking close to the ideal burn rate.

### Contributions

Each task below links to its Jira issue and to the Bitbucket pull request where it was reviewed and merged. A few tasks were merged through stacked task branches without a standalone pull request; those link directly to their commit on the demo branch.

#### Smith Chakradhar

> Database and PostgreSQL persistence for the case service, plus the case-assignment data design.

- **SCRUM-26 — Task 1: Design the Case Assignment Workflow and Data Requirements**  
  Jira: [SCRUM-26](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-26) &nbsp;·&nbsp; Pull Request: [#16](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/16)
- **SCRUM-19 — Task 3: Implement PostgreSQL Persistence for Case Updates**  
  Jira: [SCRUM-19](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-19) &nbsp;·&nbsp; Pull Request: [#15](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/15)
- **SCRUM-60 — Task 4: Create the PostgreSQL Database Structure for Support Cases**  
  Jira: [SCRUM-60](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-60) &nbsp;·&nbsp; Pull Request: [#2](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/2)
- **SCRUM-65 — Task 4: Implement PostgreSQL Queries to Retrieve and Filter Cases**  
  Jira: [SCRUM-65](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-65) &nbsp;·&nbsp; Pull Request: [#14](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/14)

#### Widyane Kasbi

> React frontend — UI design and interfaces for creating, listing, updating, and assigning cases.

- **SCRUM-57 — Task 1: Design the Create-Case UI and User Flow (React.js)**  
  Jira: [SCRUM-57](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-57) &nbsp;·&nbsp; Pull Request: [#1](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/1)
- **SCRUM-62 — Task 1: Design the Case-List Interface and Interaction Flow**  
  Jira: [SCRUM-62](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-62) &nbsp;·&nbsp; Pull Request: [#19](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/19)
- **SCRUM-20 — Task 4: Implement the React Case Update Interface**  
  Jira: [SCRUM-20](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-20) &nbsp;·&nbsp; Pull Request: [#20](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/20)
- **SCRUM-29 — Task 4: Implement the React Case Assignment Interface**  
  Jira: [SCRUM-29](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-29) &nbsp;·&nbsp; Pull Request: [#18](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/18)

#### Ruben Luna Tienda

> Case workflow design and the frontend–backend integration for case creation, listing, and assignment storage.

- **SCRUM-17 — Task 1: Re-evaluate the Case Update Workflow and Validation Rules**  
  Jira: [SCRUM-17](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-17) &nbsp;·&nbsp; Pull Request: [#21](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/21)
- **SCRUM-58 — Task 2: Implement the Create Case Form and Connect it to the Backend API**  
  Jira: [SCRUM-58](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-58) &nbsp;·&nbsp; Pull Request: [#4](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/4)
- **SCRUM-63 — Task 2: Implement the Case List and Connect it to the Case-List API**  
  Jira: [SCRUM-63](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-63) &nbsp;·&nbsp; Pull Request: [#17](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/17)
- **SCRUM-28 — Task 3: Implement PostgreSQL Storage for Case Assignment**  
  Jira: [SCRUM-28](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-28) &nbsp;·&nbsp; Pull Request: [#22](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/22)

#### Diwas Pandit

> Automated testing across the React frontend and FastAPI/PostgreSQL backend, plus migrating CI to Bitbucket Pipelines.

- **SCRUM-21 — Task 5: Create Unit Tests for the Case Update Feature**  
  Jira: [SCRUM-21](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-21) &nbsp;·&nbsp; Pull Request: [#23](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/23)
- **SCRUM-30 — Task 5: Create Unit Tests for the Case Assignment Feature**  
  Jira: [SCRUM-30](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-30) &nbsp;·&nbsp; Pull Request: [#24](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/24)
- **SCRUM-61 — Task 5: Create Automated Unit Tests for the Create Case Feature**  
  Jira: [SCRUM-61](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-61) &nbsp;·&nbsp; Pull Request: [#6](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/6)
- **SCRUM-66 — Task 5: Automated Tests for Case Retrieval, Filtering, Permissions, and Case-List UI**  
  Jira: [SCRUM-66](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-66) &nbsp;·&nbsp; Commit: [`57598ad`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/57598ad)
- **SCRUM-67 — Task 6: Add Frontend Unit Tests for the Create Case Form**  
  Jira: [SCRUM-67](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-67) &nbsp;·&nbsp; Pull Request: [#5](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/5)
- **SCRUM-68 — Migrate CI from GitHub Actions to Bitbucket Pipelines**  
  Jira: [SCRUM-68](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-68) &nbsp;·&nbsp; Pull Request: [#25](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/25)

#### Dipesh Pandit

> FastAPI backend endpoints for case update, assignment, creation, and retrieval.

- **SCRUM-18 — Task 2: Implement the FastAPI Case Update Endpoint**  
  Jira: [SCRUM-18](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-18) &nbsp;·&nbsp; Commit: [`c235727`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/c235727)
- **SCRUM-27 — Task 2: Implement the FastAPI Case Assignment Endpoint**  
  Jira: [SCRUM-27](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-27) &nbsp;·&nbsp; Pull Request: [#7](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/7)
- **SCRUM-59 — Task 3: Implement the FastAPI Create-Case Endpoint**  
  Jira: [SCRUM-59](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-59) &nbsp;·&nbsp; Commit: [`a20be5a`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/a20be5a)
- **SCRUM-64 — Task 3: Implement the FastAPI Case-Retrieval Endpoint with Filtering**  
  Jira: [SCRUM-64](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-64) &nbsp;·&nbsp; Pull Request: [#3](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/3)

### Next Steps (Sprint 2)

Building on the Case Management foundation, Sprint 2 moves into AI case analysis, knowledge search, and authentication, and begins replacing the in-memory development repositories with real persistence.

- **Smith Chakradhar:** Replace the in-memory case repository with PostgreSQL persistence behind the existing interfaces, and stand up the knowledge-service schema with pgvector for embeddings.
- **Widyane Kasbi:** Build the React UI for AI case analysis (submitting a case and reviewing recommendations) and for knowledge search, and design the authentication/login flow.
- **Ruben Luna Tienda:** Implement case comments and the action approval workflow, and wire the case views to the knowledge-search results.
- **Diwas Pandit:** Extend automated test coverage to the AI and knowledge services, and add end-to-end smoke tests through the Kong gateway.
- **Dipesh Pandit:** Build the FastAPI endpoints for the AI service (retrieval orchestration and provider calls) and the knowledge service (document ingestion and hybrid search).

## Sprint 2 Review and Demo

**Sprint duration:** October 14–30, 2026 &nbsp;·&nbsp; **Sprint 2 integration branch:** [`ai`](https://bitbucket.org/cs3398-luna-f26/retedai/branch/ai)

Sprint 2 added Keycloak authentication, AI case analysis with saved results, and ranked knowledge search. Jira marks all 20 product tasks **Done**, with four assigned to each team member. The integrated commits below are on `ai`. Promotion to `dev`, the Sprint 1 demo branch, is a Sprint 3 follow-up.

### Burn-Up Chart

![Sprint 2 Burn-Up Chart](./image/Sprint_2.png)

Completed work rose throughout the sprint and reached the 58-point scope on October 30.

### Contributions

Each entry links to the Jira task, its Bitbucket branch and pull request, and the commit that brought the work into `ai`.

#### Smith Chakradhar

> Integration and unit tests for authentication, AI analysis, saved analyses, and knowledge search.

- **SCRUM-31 — Task -5 Unit Test Association, Retrieval, Timestamping, and Isolation**<br>
  [Jira SCRUM-31](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-31) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-31-task--5-unit-test-association-r) &nbsp;·&nbsp; [Commit `15b5b03`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/15b5b031bc84bb4353b224915259a3acff3743b7) &nbsp;·&nbsp; [Pull request #46](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/46)
- **SCRUM-36 — Task -5 Unit Test the Search Endpoint**<br>
  [Jira SCRUM-36](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-36) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-36-task--5-unit-test-the-search-en) &nbsp;·&nbsp; [Commit `d93467a`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/d93467af8010514ee71db00ee4fcc84065301fef) &nbsp;·&nbsp; [Pull request #47](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/47)
- **SCRUM-41 — Task 5: Create Unit Tests for AI Case Analysis**<br>
  [Jira SCRUM-41](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-41) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-41-task-5-create-unit-tests-for-ai) &nbsp;·&nbsp; [Commit `1c2dc79`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/1c2dc79e9cb8d410f3807c0071ed927b911c188a) &nbsp;·&nbsp; [Pull request #42](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/42)
- **SCRUM-56 — Task 5: Unit & Integration Testing for Authentication**<br>
  [Jira SCRUM-56](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-56) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-56-task-5-unit-integration-testing) &nbsp;·&nbsp; [Commit `179eb27`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/179eb276236c221b0a7757acab8178d5888987e2) &nbsp;·&nbsp; [Pull request #34](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/34)

#### Widyane Kasbi

> Keycloak sign-in and protected routes, knowledge search UI, and AI analysis on case details.

- **SCRUM-32 — Task -1 Design Search UI and API Contract**<br>
  [Jira SCRUM-32](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-32) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-32-task--1-design-search-ui-and-ap) &nbsp;·&nbsp; [Commit `858397c`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/858397cfab597268a9d0a03bf5dd3f2002bd516d) &nbsp;·&nbsp; [Pull request #35](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/35)
- **SCRUM-35 — Task -4 Build Search Bar and Results List, Including Empty State**<br>
  [Jira SCRUM-35](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-35) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-35-task--4-build-search-bar-and-re) &nbsp;·&nbsp; [Commit `09d6ac4`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/09d6ac41ecfa21957daa9314367acf88cc0ae0ec) &nbsp;·&nbsp; [Pull request #45](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/45)
- **SCRUM-39 — Task 3: Implement AI Analysis on the Case Details Page**<br>
  [Jira SCRUM-39](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-39) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-39-task-3-implement-ai-analysis-on) &nbsp;·&nbsp; [Commit `475840a`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/475840af7d1fd1490ff8f9d8f1cc49e8df842554) &nbsp;·&nbsp; [Pull request #41](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/41)
- **SCRUM-55 — Task 4: Frontend Authentication Implementation (React)**<br>
  [Jira SCRUM-55](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-55) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-55-task-4-frontend-authentication-) &nbsp;·&nbsp; [Commit `f5e9fa0`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/f5e9fa0913d604d6a5a63df74522a61883872f32) &nbsp;·&nbsp; [Pull request #33](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/33)

#### Ruben Luna Tienda

> AI analysis flow and failure handling, saved-analysis timestamps on case details, and Keycloak integration design.

- **SCRUM-25 — Task -4 Display Stored Analysis with Timestamp on Case Detail View**<br>
  [Jira SCRUM-25](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-25) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-25-task--4-display-stored-analysis-timestamp-case-detail-view) &nbsp;·&nbsp; [Commit `345fac9`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/345fac9b2b154678f7ebbb4bc64b90059b3625df) &nbsp;·&nbsp; [Pull request #44](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/44)
- **SCRUM-37 — Task 1: Design the AI Case Analysis Flow**<br>
  [Jira SCRUM-37](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-37) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-37-task-1-design-ai-case-analysis-flow) &nbsp;·&nbsp; [Commit `2cdb038`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/2cdb03841adbc4fcaa6f59e877830af73a39f0fe) &nbsp;·&nbsp; [Pull request #31](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/31)
- **SCRUM-40 — Task 4: Implement AI Analysis Failure and Error Handling(No AI)**<br>
  [Jira SCRUM-40](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-40) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-40-task-4-implement-ai-failure-and-error-handling) &nbsp;·&nbsp; [Commit `a846518`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/a84651842718a28029229ed277d205da9c52d4a1) &nbsp;·&nbsp; [Pull request #39](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/39)
- **SCRUM-52 — Task 1: Authentication Flow Design (Keycloak Integration)**<br>
  [Jira SCRUM-52](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-52) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-52-task-1-authentication-flow-design) &nbsp;·&nbsp; [Commit `a1f6420`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/a1f6420c78580e67103046c9259aa8591497e404) &nbsp;·&nbsp; [Pull request #32](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/32)

#### Diwas Pandit

> AI analysis endpoints and retrieval, knowledge search ranking, and backend authentication middleware.

- **SCRUM-24 — Task -3 Implement Retrieval Endpoint Scoped to One Case**<br>
  [Jira SCRUM-24](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-24) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-24-task--3-implement-retrieval-end) &nbsp;·&nbsp; [Commit `0351b67`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/0351b67ef52070b33d897bc8bd2a5ac299372959) &nbsp;·&nbsp; [Pull request #40](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/40)
- **SCRUM-34 — Task -3 Implement Relevance Ranking and Keyword-Highlighted Snippets**<br>
  [Jira SCRUM-34](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-34) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-34-task--3-implement-relevance-ran) &nbsp;·&nbsp; [Commit `c03f029`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/c03f029f9cea2a798ddf8ef2fe0d6c9097e0b121) &nbsp;·&nbsp; [Pull request #43](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/43)
- **SCRUM-38 — Task 2: Implement the Backend AI Analysis Endpoint**<br>
  [Jira SCRUM-38](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-38) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-38-task-2-implement-the-backend-ai) &nbsp;·&nbsp; [Commit `4555082`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/4555082309b5531f9f8fc90ff3a907e2b3ea7dda) &nbsp;·&nbsp; [Pull request #29](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/29)
- **SCRUM-53 — Task 2: Backend Authentication Middleware & Protected APIs**<br>
  [Jira SCRUM-53](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-53) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-53-task-2-backend-authentication-m) &nbsp;·&nbsp; [Commit `5ea084f`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/5ea084f50862c30d13914f1d99f75785eb6c6c59) &nbsp;·&nbsp; [Pull request #30](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/30)

#### Dipesh Pandit

> PostgreSQL schemas for saved analyses and knowledge search, plus Keycloak configuration and user setup.

- **SCRUM-22 — Task -1 Design AI Analysis Schema Linked to Case**<br>
  [Jira SCRUM-22](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-22) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-22-task--1-design-ai-analysis-sche) &nbsp;·&nbsp; [Commit `150046c`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/150046c9289d289a1072b09229df7c8efcb6e939) &nbsp;·&nbsp; [Pull request #27](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/27) (declined)
- **SCRUM-23 — Task -2 Persist Analysis on Save with Case Link and Timestamp**<br>
  [Jira SCRUM-23](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-23) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-23-task--2-persist-analysis-on-sav) &nbsp;·&nbsp; [Commit `d0f2a49`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/d0f2a4918e1ca918c7ab38337a69b24cc935e7f2) &nbsp;·&nbsp; [Pull request #38](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/38)
- **SCRUM-33 — Task -2 Implement Full-Text Search Endpoint in PostgreSQL**<br>
  [Jira SCRUM-33](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-33) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-33-task--2-implement-full-text-sea) &nbsp;·&nbsp; [Commit `f918e42`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/f918e42966c38c8cf951c75079e138bc1105b527) &nbsp;·&nbsp; [Pull request #37](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/37)
- **SCRUM-54 — Task 3: Keycloak Configuration & User Setup**<br>
  [Jira SCRUM-54](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-54) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-54-task-3-keycloak-configuration-u) &nbsp;·&nbsp; [Commit `29b298e`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/29b298e3ebd4bcdfb521d099c29978aa235add47) &nbsp;·&nbsp; [Pull request #28](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/28)

### Exceptions and Follow-up

- **SCRUM-22** reached `ai` through the squash commit linked above. Bitbucket records its pull request as declined.
- Jira also marks three unassigned course setup tasks **Done** in Sprint 2. These cover team work setup and Jira tooling. No corresponding product branches, commits, or pull requests were identified. [SCRUM-1 — Start here: Add your team's wor](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-1) · [SCRUM-2 — Connect your coding agent to Jira](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-2) · [SCRUM-3 — Connect Atlassian Rovo MCP to your local coding tools](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-3)
- The authentication follow-ups below are outside the Sprint 2 Jira filter. Both changes reached `ai`, and their Jira statuses still differ from Bitbucket's merge status. PR #49 uses SCRUM-72 in its title and commit message, while its source branch uses SCRUM-75.

- **SCRUM-72 — Restore the Keycloak login, route guard, and token forwarding in the web app**<br>
  [Jira SCRUM-72](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-72) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-72-restore-the-keycloak-login-route-guard-token-forwarding-webApp) &nbsp;·&nbsp; [Commit `4c4c0b1`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/4c4c0b12355109ee2572c15466791b446f467c16) &nbsp;·&nbsp; [Pull request #48](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/48)
  Jira status **In Progress**. Ruben Luna Tienda restored the frontend authentication flow.
- **SCRUM-75 — Fix: Auth issue with login**<br>
  [Jira SCRUM-75](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-75) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-75-fix-auth-issue-with-login) &nbsp;·&nbsp; [Commit `f5b99ae`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/f5b99ae1a6dcb4437a822806bd85f6c227a85cf3) &nbsp;·&nbsp; [Pull request #49](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/49)
  Jira status **To Do** and unassigned. Smith Chakradhar corrected the layout and token header format.

### Next Steps (Sprint 3)

- **Smith Chakradhar** will expand regression coverage for authorization, AI provider failures, and knowledge-search fallbacks, and add end-to-end checks through Kong.
- **Widyane Kasbi** will consolidate frontend session and API helpers and reuse result cards, loading states, and empty states across AI and search views.
- **Ruben Luna Tienda** will verify sign-in, protected routes, and saved-analysis timestamps through the demo gateway, and document schema updates for existing local database volumes.
- **Diwas Pandit** will add semantic search with production embeddings and cache repeated lookups with Redis.
- **Dipesh Pandit** will add versioned database migrations, improve retrieval traceability, and help promote `ai` to `dev`.

## Sprint 3 Review and Demo

**Sprint duration:** November 9–20, 2026 &nbsp;·&nbsp; **Sprint 3 integration/demo branch:** [`deploy`](https://bitbucket.org/cs3398-luna-f26/retedai/branch/deploy)

Sprint 3 added AWS deployment, production authentication, semantic knowledge retrieval, confirmed-resolution synchronization, and improvements to AI review and search. Jira's completed Sprint 3 report lists **33 completed tasks and 211 story points**, with no incomplete items. All 33 tasks have a corresponding task branch, pull request, and integrated commit on `deploy`. [Sprint 3 Jira report](https://cs3398-luna-f26.atlassian.net/jira/software/projects/SCRUM/boards/1/reports/burndown)

### Burn-Up Chart

The Jira report records the November 9–20 sprint window and completed scope. Use the [Sprint 3 burn-up report](https://cs3398-luna-f26.atlassian.net/jira/software/projects/SCRUM/boards/1/reports/burnup) to review progress and scope over time.

### Contributions

Each entry links the Jira ID and title to its Bitbucket task branch, pull request, and integrated commit. Titles and assignments follow Jira; descriptions summarize the merged changes.

#### Smith Chakradhar

> Authentication, analysis, and knowledge regression coverage, pagination, and production Keycloak.

**9 tasks · 42 story points.**

- **SCRUM-47 — Task1: UI/UX Design for Knowledge Result View**<br>
  [Jira SCRUM-47](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-47) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-47-task1-ui-ux-design-for-knowledg) &nbsp;·&nbsp; [Commit `ce2fb64`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/ce2fb64584f1d1e92e7993d1c4fd18c3e734dc64) &nbsp;·&nbsp; [Pull request #51](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/51)<br>
  Design the knowledge result view and navigation.
- **SCRUM-46 — Task 5: Test AI recommendation review, navigation, and explicit actions**<br>
  [Jira SCRUM-46](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-46) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-46-task-5-test-ai-recommendation-r) &nbsp;·&nbsp; [Commit `81c0ea8`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/81c0ea8cd62cd13b13f694ef6b2e12edde2517d8) &nbsp;·&nbsp; [Pull request #75](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/75)<br>
  Test recommendation display, case navigation, stale responses, and regeneration errors.
- **SCRUM-51 — Task 5: Unit & Integration Testing**<br>
  [Jira SCRUM-51](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-51) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-51-task-5-unit-integration-testing) &nbsp;·&nbsp; [Commit `80b0053`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/80b00538e170c16b2134ea6343e2689034b67724) &nbsp;·&nbsp; [Pull request #76](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/76)<br>
  Cover saved analyses, access control, proxy errors, and database persistence.
- **SCRUM-73 — Test the restored login flow and authentication token forwarding**<br>
  [Jira SCRUM-73](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-73) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-73-test-the-restored-login-flow-an) &nbsp;·&nbsp; [Commit `a1bfd5a`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/a1bfd5a757cd4286bd7ca7b0f558bc657d75b434) &nbsp;·&nbsp; [Pull request #67](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/67)<br>
  Test login controls, authenticated requests, and proxy token forwarding.
- **SCRUM-74 — Standardize test directories and documentation structure**<br>
  [Jira SCRUM-74](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-74) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-74-standardize-test-directories-an) &nbsp;·&nbsp; [Commit `6f8331b`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/6f8331b212f257fe663bcb0a65dcc870936a0bb6) &nbsp;·&nbsp; [Pull request #56](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/56)<br>
  Consolidate frontend tests and update authentication and database fixtures.
- **SCRUM-85 — Task 8: Keycloak on ECS in production mode**<br>
  [Jira SCRUM-85](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-85) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-85-task-8-keycloak-on-ecs-in-produ) &nbsp;·&nbsp; [Commit `2de64f4`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/2de64f4e28bef002c10d0960723c6d0e0f4621e1) &nbsp;·&nbsp; [Pull request #84](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/84)<br>
  Add production Keycloak deployment, realm provisioning, secret injection, and authentication verification.
- **SCRUM-93 — Tast 10: Re-define user privileges and access levels from keycloak**<br>
  [Jira SCRUM-93](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-93) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-93-tast-10-re-define-user-privileg) &nbsp;·&nbsp; [Commit `858056f`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/858056f483e45c3f698bab81b50fddee5e405a28) &nbsp;·&nbsp; [Pull request #70](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/70)<br>
  Document privileges and test document creation, cross-user case access, and assignment.
- **SCRUM-91 — Add Pagination**<br>
  [Jira SCRUM-91](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-91) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-91-add-pagination) &nbsp;·&nbsp; [Commit `d41354c`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/d41354c763a4a70261e44f566edbe0096035c87e) &nbsp;·&nbsp; [Pull request #71](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/71)<br>
  Add case-list pagination.
- **SCRUM-92 — Add Pagination for knowledge list**<br>
  [Jira SCRUM-92](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-92) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-92-add-pagination-for-knowledge-li) &nbsp;·&nbsp; [Commit `bbac90d`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/bbac90df7dfd81f516d727debe815f22eb10e54a) &nbsp;·&nbsp; [Pull request #72](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/72)<br>
  Add knowledge-search pagination and continuation metadata.

#### Widyane Kasbi

> Knowledge result retrieval and display, AI review behavior, autocomplete, and secure seeding.

**9 tasks · 43 story points.**

- **SCRUM-48 — Task2: Backend API for Knowledge Result Retrieval**<br>
  [Jira SCRUM-48](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-48) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-48-task2-backend-api-for-knowledge) &nbsp;·&nbsp; [Commit `1577799`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/1577799d977945478028054d2a26497f489a09e5) &nbsp;·&nbsp; [Pull request #68](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/68)<br>
  Add role-filtered knowledge result retrieval and API coverage.
- **SCRUM-49 — Task 3: Database Schema & Query Implementation**<br>
  [Jira SCRUM-49](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-49) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-49-task-3-database-schema-query-im) &nbsp;·&nbsp; [Commit `f93da12`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/f93da1216df78728a1b354e999995f1447809145) &nbsp;·&nbsp; [Pull request #62](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/62)<br>
  Display detailed knowledge search results in the frontend.
- **SCRUM-50 — Task 4: Frontend Implementation for Result View**<br>
  [Jira SCRUM-50](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-50) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-50-task-4-frontend-implementation-) &nbsp;·&nbsp; [Commit `243b5b9`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/243b5b9789ff05758d73703d90e68ada479a8698) &nbsp;·&nbsp; [Pull request #69](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/69)<br>
  Load selected result details with loading, error, and return-to-results states.
- **SCRUM-42 — Task 1: Refine the AI recommendation review experience**<br>
  [Jira SCRUM-42](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-42) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-42-task-1-refine-the-ai-recommenda) &nbsp;·&nbsp; [Commit `04a6382`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/04a6382084ecefbe1f91117fbba2ff9361772f8f) &nbsp;·&nbsp; [Pull request #58](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/58)<br>
  Refine the documented AI recommendation review workflow.
- **SCRUM-44 — Task 3: Complete and clarify the AI recommendation review panel**<br>
  [Jira SCRUM-44](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-44) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-44-task-3-complete-and-clarify-the) &nbsp;·&nbsp; [Commit `ef6daa9`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/ef6daa94aeda65af1801e9707ba509e20b970638) &nbsp;·&nbsp; [Pull request #60](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/60)<br>
  Clarify recommendation review states and the scope of case diagnosis approval.
- **SCRUM-45 — Task 4: Preserve saved analysis across navigation and handle outdated responses**<br>
  [Jira SCRUM-45](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-45) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-45-task-4-preserve-saved-analysis-) &nbsp;·&nbsp; [Commit `2efc140`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/2efc1402e0aee9aeb13f3d6551d392b8a5faa44b) &nbsp;·&nbsp; [Pull request #61](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/61)<br>
  Cancel outdated analysis requests and preserve saved-analysis behavior across navigation.
- **SCRUM-77 — Task 7: Frontend - Display knowledge-based search results on Case Details**<br>
  [Jira SCRUM-77](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-77) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-77-task-7-frontend---display-knowl) &nbsp;·&nbsp; [Commit `7173819`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/71738198a2e88dd6c6e9b514d5e1979c7c3bc696) &nbsp;·&nbsp; [Pull request #82](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/82)<br>
  Reuse knowledge result components and show related knowledge on case details.
- **SCRUM-88 — Task 11: Deploy, load data, verify**<br>
  [Jira SCRUM-88](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-88) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-88-task-11-deploy-load-data-verify) &nbsp;·&nbsp; [Commit `58c2a8c`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/58c2a8c861055f755a7d2027b2b897ae4a58e4ab) &nbsp;·&nbsp; [Pull request #83](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/83)<br>
  Require an admin bearer token for seeding and document deployment checks and Keycloak handoff.
- **SCRUM-94 — Implement Search Autocomplete / Typeahead Suggestions**<br>
  [Jira SCRUM-94](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-94) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-94-implement-search-autocomplete--) &nbsp;·&nbsp; [Commit `9200aa7`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/9200aa78cbddc8c5de446637f7dfd1be1753ea27) &nbsp;·&nbsp; [Pull request #59](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/59)<br>
  Suggest matching titles in case and knowledge search.

#### Ruben Luna Tienda

> ECS-ready configuration, reusable Fargate services, image publishing, deployment secrets, and retired-service cleanup.

**5 tasks · 42 story points.**

- **SCRUM-79 — Task 3: ECR repositories and image builds**<br>
  [Jira SCRUM-79](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-79) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-79-task-3-ecr-repositories-and-images-builds) &nbsp;·&nbsp; [Commit `a0707bb`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/a0707bb34e4ae01a3096b6302b41a70423004983) &nbsp;·&nbsp; [Pull request #81](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/81)<br>
  Add repeatable image publishing with full commit-SHA tags, immutable-tag checks, and interrupted-run recovery.
- **SCRUM-80 — Task 4: Make the stack ECS-ready**<br>
  [Jira SCRUM-80](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-80) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-80-task-4-make-the-stack-ecs-ready) &nbsp;·&nbsp; [Commit `f42190b`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/f42190b8d3dd015d9b7547bedc3f490c1aa18634) &nbsp;·&nbsp; [Pull request #65](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/65)<br>
  Parameterize service addresses and Kong DNS, render gateway routes at startup, and add a production port override.
- **SCRUM-82 — Task 6: ECS cluster and service definitions**<br>
  [Jira SCRUM-82](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-82) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-82-task-6-ecs-cluster-and-service-definitions) &nbsp;·&nbsp; [Commit `c610c08`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/c610c08d551c3bd11dbe3f346e35ba0fbdfeaefb) &nbsp;·&nbsp; [Pull request #73](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/73)<br>
  Define the cluster and six services using a shared nested Fargate template with per-service configuration.
- **SCRUM-86 — Task 9: Remove the automation service and RabbitMQ from the project**<br>
  [Jira SCRUM-86](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-86) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-86-task-9-remove-the-automation/rabbitmq-files--components) &nbsp;·&nbsp; [Commit `85951b9`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/85951b9ee8b69397c0a460c472f814be83494958) &nbsp;·&nbsp; [Pull request #64](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/64)<br>
  Remove retired services, dependencies, routes, UI entries, and configuration references.
- **SCRUM-87 — Task 10: Secrets and the AI provider**<br>
  [Jira SCRUM-87](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-87) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-87-task-10-secrets-and-the-ai-provider) &nbsp;·&nbsp; [Commit `c6a42b8`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/c6a42b8b1640b3878e5c83d5ce87e1cebb7d711e) &nbsp;·&nbsp; [Pull request #80](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/80)<br>
  Configure Keycloak issuer and browser build settings, require deployment secret inputs, and document AI provider configuration.

#### Diwas Pandit

> Semantic retrieval, shared ranked-result caching, and confirmed-resolution synchronization into knowledge.

**3 tasks · 42 story points.**

- **SCRUM-76 — Task 6: Backend - Get semantic knowledge-based search results for a case**<br>
  [Jira SCRUM-76](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-76) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-76-task-6-backend---get-semantic-k) &nbsp;·&nbsp; [Commit `7a39e6c`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/7a39e6cf41a82bbd34ae4b5d4dfd473b43d13116) &nbsp;·&nbsp; [Pull request #53](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/53)<br>
  Add real embeddings, redaction, chunking, case-specific hybrid retrieval, query caching, and keyword fallback.
- **SCRUM-78 — Task 8: Capture confirmed solutions and automatically sync resolved cases to the knowledge base.**<br>
  [Jira SCRUM-78](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-78) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-78-task-8-capture-confirmed-soluti) &nbsp;·&nbsp; [Commit `45426c9`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/45426c9978d93a5e3ddaff21203c12770674ca14) &nbsp;·&nbsp; [Pull request #77](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/77)<br>
  Require confirmed resolutions, queue retryable knowledge synchronization, support withdrawal on reopening, and share token verification.
- **SCRUM-83 — Task 9: Backend - Cache ranked knowledge search results for a case**<br>
  [Jira SCRUM-83](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-83) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-83-task-9-backend---cache-ranked-k) &nbsp;·&nbsp; [Commit `9ce7976`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/9ce7976afd0b9eea17ed4d8a8ea8c12001de30c9) &nbsp;·&nbsp; [Pull request #63](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/63)<br>
  Cache ranked case-search results in Valkey with invalidation and fail-open behavior.

#### Dipesh Pandit

> AWS networking, PostgreSQL, HTTPS ingress, autoscaling, load evidence, and cost control.

**7 tasks · 42 story points.**

- **SCRUM-43 — Task 2: Verify existing AI analysis persistence and retrieval**<br>
  [Jira SCRUM-43](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-43) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-43-task-2-verify-existing-ai-analy) &nbsp;·&nbsp; [Commit `120fa2c`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/120fa2ca405a49f756f2aa5e8b9c82cbb0d43c3f) &nbsp;·&nbsp; [Pull request #54](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/54)<br>
  Return an analysis failure when the provider is unavailable.
- **SCRUM-70 — Task 1: Account, cost budget, network and service discovery**<br>
  [Jira SCRUM-70](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-70) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-70-task-1-account-cost-budget-netw) &nbsp;·&nbsp; [Commit `75a0b23`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/75a0b2372acb0486f1feee04b06d5c60a588188c) &nbsp;·&nbsp; [Pull request #55](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/55)<br>
  Define the AWS network, security groups, budget, and Cloud Map foundation.
- **SCRUM-71 — Task 2: RDS Postgres with pgvector**<br>
  [Jira SCRUM-71](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-71) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-71-task-2-rds-postgres-with-pgvect) &nbsp;·&nbsp; [Commit `9f0816b`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/9f0816baacb60a62c36c9abae2b8cbe895c6530c) &nbsp;·&nbsp; [Pull request #57](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/57)<br>
  Provision private PostgreSQL storage with pgvector and database secret configuration.
- **SCRUM-81 — Task 5: Application Load Balancer with HTTPS**<br>
  [Jira SCRUM-81](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-81) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-81-task-5-application-load-balance) &nbsp;·&nbsp; [Commit `00258d4`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/00258d4bfab8c4e723d50029c2a55cb70e331a45) &nbsp;·&nbsp; [Pull request #74](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/74)<br>
  Add ACM-backed HTTPS, HTTP redirects, Kong target registration, readiness checks, and private RDS initialization.
- **SCRUM-84 — Task 7: Per-service auto-scaling policies**<br>
  [Jira SCRUM-84](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-84) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-84-task-7-per-service-auto-scaling) &nbsp;·&nbsp; [Commit `e6e8e07`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/e6e8e07f8d3da98df60bcc321cbf61ded432d9a5) &nbsp;·&nbsp; [Pull request #79](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/79)<br>
  Add independent ECS scaling policies and verification tooling.
- **SCRUM-89 — Task 12: Demonstrate auto-scaling under load**<br>
  [Jira SCRUM-89](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-89) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-89-task-12-demonstrate-auto-scalin) &nbsp;·&nbsp; [Commit `003047c`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/003047ce1019c6112c8722cca3a417d98f5ca300) &nbsp;·&nbsp; [Pull request #85](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/85)<br>
  Add a Case load test and record autoscaling evidence.
- **SCRUM-90 — Task 13: Cost control and teardown runbook**<br>
  [Jira SCRUM-90](https://cs3398-luna-f26.atlassian.net/browse/SCRUM-90) &nbsp;·&nbsp; [Branch](https://bitbucket.org/cs3398-luna-f26/retedai/branch/SCRUM-90-task-13-cost-control-and-teardo) &nbsp;·&nbsp; [Commit `a9b55b6`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/a9b55b660bcd873b657b377ed7fb2a580c4d12a4) &nbsp;·&nbsp; [Pull request #86](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/86)<br>
  Document operating costs, teardown, and rebuild procedures.

### Exceptions and Follow-up

- **SCRUM-72** appears in Jira as completed outside Sprint 3. Its earlier authentication work is documented in the Sprint 2 follow-up above and is excluded from the 33-task Sprint 3 total.
- **SCRUM-49** retains its Jira database/query title. Its integrated changes implement the detailed knowledge-result frontend, as described in the contribution entry.
- **SCRUM-88** is Done in Jira, while its merged documentation records pending authenticated deployment checks and a SCRUM-85 handoff. Its status is not evidence that every live acceptance check passed.
- **Post-sprint fixes** include Dipesh's [AI timeout correction, `2351f8b`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/2351f8b) on November 23 and [PR #87](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/87), integrated as [`557d35c`](https://bitbucket.org/cs3398-luna-f26/retedai/commits/557d35c) on November 24, replacing demo engineer assignments with a Keycloak-backed directory. These are outside the sprint task totals.
- [PR #88 — COMPLETED SPRINT 3 WORKING/EXECUTABLE](https://bitbucket.org/cs3398-luna-f26/retedai/pull-requests/88) records the demo promotion request. The contribution evidence above uses the verified `deploy` history; promotion completion has not been established in this review.

### Next Steps (Sprint 4)

- **Notification system** — add notifications for case events such as assignment, reassignment, and status changes, with clear delivery and read-state behavior.
- **Platform health checking system** — add a consolidated view of service availability and dependency health, with checks that help identify which component needs attention.
