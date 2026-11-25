# ReTedAI Authentication Flow

This document defines the authentication flow for SCRUM-52. It describes the
implemented backend boundary from SCRUM-53 and the web application behavior
that will be integrated when the web authentication work is implemented.

## Scope and status

This document is limited to the authentication flow. It will not add service
code, database migrations, or authorization features owned by another SCRUM.

| Area | Status |
| --- | --- |
| Keycloak development realm and client configuration | Implemented by SCRUM-54 |
| Local JWT access-token verification in backend services | Implemented by SCRUM-53 |
| Passing the caller's `Authorization` header through Kong | Implemented by SCRUM-53 |
| Backend role checks for protected endpoints | Implemented by SCRUM-53 |
| Browser login and callback handling | Will be implemented/integrated |
| Browser account-registration experience | Proposed; the imported development realm currently disables self-registration |
| Browser token storage and refresh | Will be implemented/integrated |
| Logout through Keycloak | Will be implemented/integrated |

The web application must not be described as obtaining or attaching Keycloak
tokens until that integration is implemented.

## Architectural boundaries

> **Key architectural boundary:** Each backend service will run in its own
> container and own its service boundary.

Services will not import another service's Python package or access another
service's database schema directly. Authentication verification will therefore
be performed locally by each service that protects an endpoint.

The auth service's verifier in
[`services/auth/app/auth.py`](../app/auth.py) is the source
pattern. Equivalent verifier copies in the case, AI, and knowledge services
will allow those services to validate tokens without importing the auth
service's package.

Keycloak will be the identity provider. It will handle user credentials,
identity, token issuance, and token lifetime. Kong will route application API
requests, but it will not authenticate users, create identities, or inject
identity headers.

The auth database schema will remain part of the database architecture when
database-backed auth data is required. SCRUM-53 will not be treated as having
implemented database-backed authorization. The current backend role checks
will use the ReTedAI roles extracted from the verified Keycloak access token.

## Request flow

When the web authentication integration is implemented, the expected flow will
be:

```text
User
  -> Web application
  -> Keycloak directly for login or registration
  <- Keycloak returns an authorization result and tokens
Web application
  -> Kong with Authorization: Bearer <access token>
  -> Owning backend service
  -> Local Keycloak-token verifier
  <- Authorized response or 401/403
```

Keycloak login and token exchange will not be routed through Kong. Application
API requests will normally use Kong:

```text
Browser -> Kong -> auth, case, AI, or knowledge route
```

Kong will preserve the caller's `Authorization` header. It will not add
`x-user-id` or `x-user-role` headers as an identity source.

## Login and token issuance

When login is integrated, the web application will redirect the user to the
Keycloak `retedai` realm. Keycloak will authenticate the user and return an
authorization result for the `retedai-web` OpenID Connect client.

The client is configured as a public client and will use the authorization-code
flow with PKCE when the browser integration is implemented. The browser
integration will not send the user's password to the ReTedAI backend services.

After successful authentication, Keycloak will issue an access token. The web
application will use that access token for ReTedAI API calls by sending:

```http
Authorization: Bearer <access-token>
```

The access token will be a signed JWT. It will not be a permanent API key or a
user password.

## Account creation

Account creation will be handled by Keycloak when the realm's registration
policy enables it, or by an administrator through the configured Keycloak
administration process. The imported development realm currently sets
`registrationAllowed` to `false`, so self-registration will not be treated as
an implemented user flow.

If self-registration is enabled in a future configuration, the browser will
send the user to Keycloak's registration experience rather than implementing a
separate password-creation endpoint in ReTedAI.

## Access-token verification

Each protected backend service will verify the received access token locally.
The verifier will:

1. Extract the bearer token from the `Authorization` header.
2. Obtain the signing key from Keycloak's JWKS endpoint.
3. Verify the RS256 signature.
4. Require the `exp`, `iss`, `aud`, and `sub` claims.
5. Validate the issuer, audience, and expiration.
6. Require an access-token type and the expected authorized party.
7. Read the supported ReTedAI roles.

The current verifier returns `401` for a missing, invalid, or expired token,
`403` when the token has no supported ReTedAI role, and `503` when Keycloak
signing keys cannot be fetched.

The service will use the token's `sub` claim as the verified caller identity.
The raw token will only be retained where it is needed to forward the caller's
authorization to a downstream service; it will not be serialized as user data
or displayed in logs.

## JWT contents

The access token will contain claims similar to:

```json
{
  "sub": "keycloak-user-id",
  "iss": "http://localhost:8180/realms/retedai",
  "aud": "retedai-web",
  "azp": "retedai-web",
  "typ": "Bearer",
  "exp": 1792250000,
  "realm_access": {
    "roles": ["analyst"]
  }
}
```

The payload will be encoded and signed, not encrypted. Services will trust the
claims only after signature and claim validation succeeds.

## Authorization after verification

After a service verifies the token, it will apply its endpoint authorization
rule. The confirmed SCRUM-93 permissions are:

| Permission | `analyst` | `approver` | `admin` |
| --- | --- | --- | --- |
| View any case | Yes | Yes | Yes |
| Edit any case | Yes | Yes | Yes |
| Assign or reassign any case | Yes | Yes | Yes |
| Approve cases | No | Yes | Yes |
| Create knowledge documents | No | No | Yes |

Case view, edit, and assignment permissions are not restricted by the case's
assignee or creator.

The auth schema will not be described as the current source of these endpoint
role decisions. If a future SCRUM requires application-specific permissions
that cannot be represented by Keycloak roles, that SCRUM will define the
additional auth-schema lookup and its ownership.

## Downstream service calls

When the AI service calls the case or knowledge service on behalf of a user,
the AI service will forward the caller's bearer token. The downstream service
will verify the same token using its own local verifier.

```text
Browser -> Kong -> AI service
                    -> Case service
                    -> Knowledge service
```

This will preserve the caller's identity and authorization across service
boundaries without sharing Python packages or directly accessing another
service's schema.

## Token expiration and logout

Access tokens will expire according to the Keycloak realm configuration. The
web authentication integration will later handle token renewal using the
selected OpenID Connect client flow. A service will not extend an expired
token; it will reject it.

Logout will be handled through Keycloak's logout flow rather than through a
ReTedAI service endpoint. When the browser authentication integration is
implemented, the web application will send the user through Keycloak logout,
clear its local authentication state, and redirect the user as required by the
configured client. These browser behaviors will remain future work until
implemented by the web authentication SCRUM.

## Non-goals

This SCRUM-52 document will not:

- Add a login or registration page.
- Add token storage or refresh code.
- Add a new user table or duplicate Keycloak credentials.
- Make Kong responsible for authorization.
- Treat identity headers as trustworthy.
- Add database-backed authorization without a SCRUM that owns that work.
- Claim that the current web development session helper has been replaced.
