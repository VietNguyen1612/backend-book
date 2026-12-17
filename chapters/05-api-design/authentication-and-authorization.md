[Back to Chapter](README.md) | [Back to Book](../../README.md)

# 5.3 Authentication & Authorization

The previous section examined how to shape an API's surface -- GraphQL, gRPC, and the other alternatives to plain REST. But every one of those styles shares the same prerequisite: before a request does anything, the server must answer two distinct questions. *Who is making this call?* (authentication) and *what are they allowed to do?* (authorization). Conflating the two, or getting either one slightly wrong, is behind a remarkable share of real-world incidents: tokens that accept `alg: none` and can be forged by anyone, refresh tokens that survive theft because nobody rotates them, a multi-tenant query that leaks another customer's rows because one endpoint forgot the tenant filter, an internal admin route protected only by obscurity. These are not exotic attacks -- they are ordinary engineering mistakes in systems that handle identity and access, and they recur because the underlying protocols are easy to use without being understood.

By the end of this section you should be able to answer the questions that come up both in production and in system-design interviews: which OAuth 2.0 flow fits which kind of client, and why the Implicit flow is dead; what actually lives inside a JWT and why stateless verification cuts both ways; when short-lived access tokens plus rotating refresh tokens beat server-side sessions, and when they do not; where API keys are appropriate; and, on the authorization side, when plain roles stop being enough and you should reach for attribute-based policies, an external policy engine, or enforcement pushed all the way down into the database.

The section is organized around those two questions. *Authentication* covers the mechanics of establishing identity: the OAuth 2.0 flows (including the device flow for browserless clients), JWT structure and signing, refresh token rotation, API keys, session cookies, and SSO via SAML and OIDC. *Authorization* then covers deciding what an authenticated identity may do: RBAC, ABAC, policy engines such as OPA, PostgreSQL row-level security, and the principle of least privilege that should govern all of it.

## Authentication

Establishing identity sounds like a solved problem -- check a password, set a cookie -- but the moment third parties, mobile apps, microservices, and headless devices enter the picture, "who is this?" fans out into a family of protocols, each tuned to a particular kind of client and threat model. We start with OAuth 2.0, the delegation framework underneath nearly all of them, and work through the token formats and storage strategies it produces.

### OAuth 2.0 Flows

OAuth 2.0 is a delegation framework -- it allows a user to grant a third-party application limited access to their resources without sharing their password. Different "flows" (grant types) are designed for different application types. Here is the architecture:

```
Authorization Code Flow (Server-Side Apps -- Most Secure)
=========================================================

+--------+                               +---------------+
|        |  (1) Authorization Request     |               |
|        |  (redirect to /authorize)      | Authorization |
| User   | -----------------------------> |    Server     |
| (via   |                               |  (Google,     |
| Browser|  (2) User logs in & consents   |   GitHub,     |
|  )     | <----------------------------> |   Auth0)      |
|        |                               |               |
|        |  (3) Redirect with auth code   |               |
|        | <----------------------------- |               |
+--------+                               +---------------+
    |                                          ^     |
    | (3) Auth code sent to                    |     |
    |     your server via redirect             |     |
    v                                          |     |
+--------+                                     |     |
|        |  (4) Exchange code for tokens       |     |
| Your   |  POST /token                        |     |
| Backend|  {code, verifier, redirect_uri}     |     |
| Server | ----------------------------------->|     |
|        |                                     |     |
|        |  (5) Receive access_token           |     |
|        |      + refresh_token                |     |
|        | <-----------------------------------|     |
|        |                                           |
|        |  (6) Use access_token to call APIs        |
|        | ----------------------------------------->|
+--------+                               Resource Server
```

```
Authorization Code + PKCE (all clients)
==============================================

Public clients cannot keep a client secret. Confidential clients also
use their configured client authentication. In both cases the client:

1. Generates a random code_verifier
2. Derives code_challenge = BASE64URL(SHA256(ASCII(code_verifier)))
3. Sends code_challenge with the authorization request
4. Sends code_verifier when exchanging the code for tokens
5. The server verifies BASE64URL(SHA256(ASCII(code_verifier))) == code_challenge

This prevents authorization code interception attacks.
```

```
Client Credentials Flow (Machine-to-Machine)
=============================================

+--------+                               +---------------+
| Service|  POST /token                   | Authorization |
|   A    |  {client_id, client_secret,    |    Server     |
|        |   grant_type=client_credentials|               |
|        | -----------------------------> |               |
|        |                               |               |
|        |  access_token                  |               |
|        | <----------------------------- |               |
|        |                               +---------------+
|        |
|        |  Use access_token
|        | -----------------------------> Service B
+--------+
```

```
Device Code Flow (TVs, CLIs, IoT)
==================================

+--------+                               +---------------+
| Device |  POST /device/code            | Authorization |
|  (TV)  |  {client_id}                  |    Server     |
|        | -----------------------------> |               |
|        |                               |               |
|        |  {device_code, user_code,     |               |
|        |   verification_uri}           |               |
|        | <----------------------------- |               |
+--------+                               +---------------+
    |                                          ^
    | Display: "Go to https://example.com/device |
    |           Enter code: ABCD-1234"            |
    v                                             |
+--------+                                        |
| User   |  (visits URL, enters code, logs in)    |
| (Phone)| --------------------------------------->|
+--------+
    Meanwhile, Device polls POST /token {device_code}
    until the user completes login.
```

Avoid the implicit flow. A URL fragment stays in the browser but can leak through scripts and history. For sign-in use OpenID Connect (OIDC) with authorization code and PKCE. OAuth alone delegates access.

### Browser sign-in with PKCE

Use a maintained OIDC client with a preconfigured issuer and exact callback URL. The following protocol sketch shows the state the library must protect.

```text
Browser            Application                       Provider
GET /login  ---->  Save state, nonce and verifier
                   in this browser's server session
            <----  Redirect with state, nonce and S256 challenge
Authorize   ---------------------------------------> Verify user
            <--------------------------------------- Redirect with code and state
GET callback --->  Check session and consume state
                   Exchange code + verifier  ------> Token endpoint
                   Verify ID token and nonce <------ Tokens
            <----  Rotate local session cookie
```

1. Generate separate random state, nonce and verifier values per attempt. The challenge is the unpadded Base64url SHA-256 digest of the verifier. Keep the verifier on the server. Expire pending transactions after a few minutes.
2. On callback, atomically consume the state **for this browser session**. Reject mismatches, reuse, expiry and provider errors. A global set of valid state values cannot enforce this binding.
3. Use HTTPS, a timeout, the original redirect URI and client authentication as required. Check response status before parsing. Validate signature, issuer, audience, expiration and nonce with the library. Identify the account by issuer and subject.
4. Keep provider tokens on the server. Rotate the session ID, protect writes against CSRF and exclude credentials, callback parameters and tokens from logs.

**Failure lab.** Start two browser sessions and swap their callback state in a test double. Both must fail before token exchange. Repeat a successful callback and simulate a provider timeout. Neither should create a session. See [OAuth security guidance](https://www.rfc-editor.org/rfc/rfc9700.html).

### Device Code Flow in Depth

The Device Code flow (the diagram above) exists for clients that cannot present a usable browser or accept a redirect: smart TVs, CLIs (`gh auth login`, `az login`), and other input-constrained or headless devices. Typing a password on a TV remote is miserable and embedding a `client_secret` in a distributed binary is insecure, so the flow moves the actual login onto a *second, trusted device* (the user's phone or laptop) while the original device simply polls in the background.

The exchange has two phases. First the device asks the authorization server for a pair of codes:

```text
POST /device/code
client_id=cli_app&scope=openid+profile

HTTP/1.1 200 OK
{
  "device_code": "GmRhmhcxhwAzkoEqiMEg_DnyEysNkuNhszIySk9eS",
  "user_code": "WDJB-MJHT",
  "verification_uri": "https://example.com/device",
  "verification_uri_complete": "https://example.com/device?code=WDJB-MJHT",
  "expires_in": 900,
  "interval": 5
}
```

The device displays the short, human-typeable `user_code` and the `verification_uri` ("Go to example.com/device and enter WDJB-MJHT"), while it keeps the long, secret `device_code` to itself. The user opens that URL on their phone, authenticates normally, and approves the request. Meanwhile the device polls the token endpoint:

```python
# device_flow_poll.py -- the polling half of the device flow
import time, httpx

def poll_for_token(device_code: str, interval: int, token_url: str, client_id: str):
    while True:
        resp = httpx.post(token_url, data={
            "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
            "device_code": device_code,
            "client_id": client_id,
        })
        body = resp.json()

        if resp.status_code == 200:
            return body                      # success: access + refresh tokens
        error = body.get("error")
        if error == "authorization_pending":
            time.sleep(interval)             # user hasn't approved yet -- keep waiting
        elif error == "slow_down":
            interval += 5                    # server says we're polling too fast
            time.sleep(interval)
        elif error in ("expired_token", "access_denied"):
            raise RuntimeError(f"Device flow failed: {error}")
        else:
            raise RuntimeError(f"Unexpected error: {error}")
```

A typical run prints (illustrative):

```console
$ mycli login
To sign in, open https://example.com/device and enter code: WDJB-MJHT
Waiting for authorization...
[polling] authorization_pending
[polling] authorization_pending
[polling] slow_down            # backing off: 5s -> 10s
[polling] authorization_pending
Login successful. Tokens stored.
```

**How to read this output:** the device never sees the user's credentials -- it only ever holds the `device_code` and polls. The two non-error "errors" are the whole protocol: `authorization_pending` is the *normal* state while the user is still on their phone (you keep polling at `interval` seconds), and `slow_down` is the server throttling an over-eager client, which you must honor by *increasing* the interval, not ignoring it -- hammering the endpoint can get the client blocked. The poll loop is bounded by `expires_in` (here 900s); past that the server returns `expired_token` and the device must restart with a fresh `/device/code` request. This decoupling of "where you authenticate" from "where you use the token" is exactly why the flow needs no redirect URI and no client secret, which is the point to make in an interview.

### JWT (JSON Web Token)

A JWT is a compact, URL-safe token consisting of three base64url-encoded parts separated by dots: `Header.Payload.Signature`.

```
Token structure:
================

eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJ1c2VyXzEyMyIsImVtYWlsIjoiYWxpY2VAZXhhbXBsZS5jb20iLCJyb2xlcyI6WyJ1c2VyIiwiYWRtaW4iXSwiaWF0IjoxNzExMzI0ODAwLCJleHAiOjE3MTEzMjg0MDAsImlzcyI6Imh0dHBzOi8vYXV0aC5leGFtcGxlLmNvbSIsImF1ZCI6Imh0dHBzOi8vYXBpLmV4YW1wbGUuY29tIn0.signature_here

Decoded:
--------

HEADER:
{
  "alg": "RS256",         // Signing algorithm
  "typ": "JWT",           // Token type
  "kid": "key-id-123"     // Key ID (for key rotation)
}

PAYLOAD (Claims):
{
  "sub": "user_123",                       // Subject (user ID)
  "email": "alice@example.com",            // Custom claim
  "roles": ["user", "admin"],              // Custom claim
  "iat": 1711324800,                       // Issued At
  "exp": 1711328400,                       // Expiration (1 hour later)
  "iss": "https://auth.example.com",       // Issuer
  "aud": "https://api.example.com"         // Audience
}

SIGNATURE:
  RS256(
    base64urlEncode(header) + "." + base64urlEncode(payload),
    private_key
  )
```

Signing algorithms:

- **HS256** (HMAC-SHA256) -- Symmetric: the same secret key signs and verifies. Simple but requires sharing the secret between issuer and verifier.
- **RS256** (RSA-SHA256) -- Asymmetric: private key signs, public key verifies. Preferred for distributed systems because verifiers only need the public key.
- **ES256** (ECDSA-SHA256) -- Asymmetric like RS256 but with smaller keys and faster signing.

A service can check a signed access token without a session lookup. A user who logs out may still have a valid access token. Immediate revocation needs a further check, such as a server-side session version.

**Runnable verifier** with the [lab test dependencies](../../start.md). The issuer must include the access-token type, audience and a list of roles in this contract. Load the verification key from trusted configuration. A signing key belongs only on the issuer.

```python
# access_token.py
import jwt

def verify_access(token, public_key):
    claims = jwt.decode(
        token, public_key, algorithms=["RS256"],
        issuer="https://auth.example.com",
        audience="https://api.example.com",
        options={"require": ["exp", "iat", "iss", "aud", "sub", "type", "roles"]},
    )
    roles = claims["roles"]
    if (claims["type"] != "access" or not isinstance(claims["sub"], str)
            or not claims["sub"] or not isinstance(roles, list)
            or not all(isinstance(role, str) for role in roles)):
        raise jwt.InvalidTokenError("Invalid access claims")
    return claims
```

At the HTTP boundary catch `jwt.InvalidTokenError` and return a generic 401 with `WWW-Authenticate: Bearer`. A verified user lacking the required permission gets 403. The resource owner and tenant still matter. Never choose the algorithm from the incoming token.

For a working password login see [session authentication](#session-based-authentication). Send credentials in the HTTPS request body. Query strings often end up in access logs, even on POST requests.

### Refresh Tokens

Access tokens should be short-lived (15-60 minutes) to limit the damage window if they are compromised. Refresh tokens are longer-lived (days to weeks) and are used to obtain new access tokens without requiring the user to log in again.

Token rotation is a critical security measure: each time a refresh token is used, a new refresh token is issued and the old one is invalidated. If a stolen refresh token is used after the legitimate user has already rotated it, the server can detect reuse and revoke all tokens for that user.

A safe rotation requires one atomic decision. Here is the transaction outline for opaque, high-entropy refresh tokens stored as digests.

```text
BEGIN
  lock the session family, then the matching token record
  if missing, expired or revoked: reject
  if already used: revoke family, commit revocation, then reject
  otherwise: mark used and insert a fresh child digest in that family
COMMIT
issue access token with current permissions and return the new refresh token
```

Retain used digests until the family expires. Check family status on every refresh. Concurrent refreshes can look like theft, so serialize client refresh attempts. Test two uses of the same token, including simultaneous use. A separate Redis read followed by a write leaves a race. Family revocation alone cannot invalidate access tokens already accepted offline.

Keep browser refresh cookies HttpOnly, Secure and SameSite. Enforce CSRF checks on cookie-authenticated writes. HttpOnly limits JavaScript access to the cookie, but injected scripts can still send requests.

### API Keys

API keys are a simple authentication mechanism suited for server-to-server communication. They are not appropriate for user authentication because they provide no identity context and are often long-lived.

Best practices for API keys:

- **Hash before storing** -- Store only the hash in the database, like passwords. If the database is breached, the keys are useless.
- **Prefix for identification** -- Use a recognizable prefix like `sk_live_` (secret key, production) or `pk_test_` (public key, test) so keys can be visually identified and routed.
- **Rate limit per key** -- Associate rate limits with each key to prevent abuse.
- **Support rotation** -- Allow users to create new keys and revoke old ones without downtime.

```python
# api_key_auth.py
import hashlib, secrets
from fastapi import FastAPI, Security, HTTPException
from fastapi.security import APIKeyHeader

app = FastAPI()
api_key_header = APIKeyHeader(name="X-API-Key")

def generate_api_key() -> tuple[str, str]:
    """Returns (raw_key, hashed_key). Store hashed_key in DB."""
    raw_key = f"sk_live_{secrets.token_urlsafe(32)}"
    hashed_key = hashlib.sha256(raw_key.encode()).hexdigest()
    return raw_key, hashed_key

# Empty by default. Register the digest from generate_api_key() when
# provisioning a partner. Persist active credentials in a real deployment.
active_clients = {}

def verify_api_key(api_key: str = Security(api_key_header)) -> dict:
    hashed = hashlib.sha256(api_key.encode()).hexdigest()
    client = active_clients.get(hashed)
    if not client:
        raise HTTPException(status_code=401, detail="Invalid API key")
    return client

@app.get("/api/v1/data")
def get_data(client: dict = Security(verify_api_key)):
    return {"message": f"Hello, {client['name']}"}
```

Provision a key inside a test and check both outcomes. Never log the raw key. SHA-256 is appropriate for these random 256-bit credentials. Passwords need a slow password hasher. In production use an indexed lookup of active digests, enforce scopes, rate-limit by verified client ID and remove revoked digests.

```python
from fastapi.testclient import TestClient

client = TestClient(app)
key, digest = generate_api_key()
active_clients[digest] = {"id": "partner", "name": "Partner App"}
assert client.get("/api/v1/data", headers={"X-API-Key": key}).status_code == 200
assert client.get("/api/v1/data", headers={"X-API-Key": "unknown"}).status_code == 401
```

### Session-Based Authentication

In session-based auth, the server creates a session record (in Redis or a database) after login and sends the session ID to the client as a cookie. On subsequent requests, the browser automatically includes the cookie, and the server looks up the session.

Delete the server-side session to revoke it. Configure idle or absolute expiration and protect browser writes, including login and logout, against CSRF.

**Project excerpt** from `bookstore/books/session.py`. Django's session, authentication and CSRF middleware are enabled. The browser first requests `/csrf/`, submits form fields and the CSRF header to `/login/` and uses the new token after login. POST to `/logout/` to flush the session.

```python
from django.contrib.auth import authenticate, login, logout
from django.core.cache import cache
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_GET, require_POST


@require_GET
@never_cache
def csrf(request):
    return JsonResponse({"token": get_token(request)})


@require_POST
@sensitive_post_parameters("password")
@never_cache
def sign_in(request):
    # Local lab only. Use a shared limiter at the trusted edge across workers.
    key = "login:" + request.META["REMOTE_ADDR"]
    cache.add(key, 0, timeout=60)
    try:
        attempts = cache.incr(key)
    except ValueError:  # expired between add and incr
        return JsonResponse({"detail": "Retry later"}, status=429)
    if attempts > 10:
        return JsonResponse({"detail": "Retry later"}, status=429)
    user = authenticate(
        request,
        username=request.POST.get("username", ""),
        password=request.POST.get("password", ""),
    )
    if user is None:
        return JsonResponse({"detail": "Invalid credentials"}, status=401)
    login(request, user)
    return JsonResponse({"token": get_token(request)})


@require_POST
def sign_out(request):
    logout(request)
    return JsonResponse({"signed_out": True})
```

The local cache limits one process. On multiple workers use shared atomic counters and limits for both verified client addresses and accounts. Set secure cookies over HTTPS, configure an expiration policy and never log passwords. Test a missing CSRF header and reuse of a logged-out session in the [bookstore lab](../../start.md).

### SSO (Single Sign-On)

SSO allows users to authenticate once and gain access to multiple applications. There are two main protocols:

- **SAML (Security Assertion Markup Language)** -- XML-based, primarily used in enterprise environments. The Identity Provider (IdP) sends a signed XML assertion to the Service Provider (SP). Mature but complex.

- **OIDC (OpenID Connect)** -- Built on top of OAuth 2.0, modern and simpler than SAML. The authorization server issues an ID token (a JWT containing user identity information) alongside the access token. OIDC is the standard for modern SSO.

The ID token contains claims like `sub` (user identifier), `email`, `name`, `email_verified`, and `at_hash` (access token hash for binding). Your application verifies the ID token signature and extracts user information without needing a separate API call.

> **Key Takeaway:** Use OAuth 2.0 Authorization Code + PKCE for user-facing applications, Client Credentials for service-to-service, and API keys for simple external integrations. Always use asymmetric signing (RS256/ES256) for JWTs in distributed systems. Short-lived access tokens + refresh token rotation is the gold standard for session management.

## Authorization

Everything so far answers only the first question -- the server now knows the caller is `user_123` with certain roles in their token. Authorization is the second, harder question: given that identity, which actions and which data are permitted? The models below are ordered roughly by expressiveness, from simple role checks to context-aware policies to enforcement inside the database itself, and the engineering skill is choosing the simplest one that fits.

### RBAC (Role-Based Access Control)

RBAC assigns users to roles, and roles to permissions. It is simple, widely understood, and sufficient for most applications. The user does not have direct permissions -- they inherit them through their role assignments.

```
User "Alice" --> Role "editor" --> Permissions: [read, write, publish]
User "Bob"   --> Role "viewer" --> Permissions: [read]
```

The limitation of RBAC is role explosion: as your application grows, you may end up creating dozens of narrow roles (`us-east-editor-for-department-x`). When this happens, consider ABAC.

```python
# rbac.py -- RBAC implementation
from fastapi import FastAPI, Depends, HTTPException
from enum import Enum
from functools import wraps

app = FastAPI()

class Permission(str, Enum):
    READ = "read"
    WRITE = "write"
    DELETE = "delete"
    ADMIN = "admin"

# Role -> permission mapping
ROLE_PERMISSIONS = {
    "viewer":  {Permission.READ},
    "editor":  {Permission.READ, Permission.WRITE},
    "admin":   {Permission.READ, Permission.WRITE, Permission.DELETE, Permission.ADMIN},
}

def get_current_user():
    """Simulated dependency -- in practice, decode JWT or look up session."""
    return {"id": "user_123", "roles": ["editor"]}

def require_permission(permission: Permission):
    """Dependency that checks for a specific permission."""
    def checker(user: dict = Depends(get_current_user)):
        user_permissions = set()
        for role in user.get("roles", []):
            user_permissions |= ROLE_PERMISSIONS.get(role, set())

        if permission not in user_permissions:
            raise HTTPException(
                status_code=403,
                detail=f"Permission '{permission.value}' required",
            )
        return user
    return checker

@app.get("/articles")
def list_articles(user: dict = Depends(require_permission(Permission.READ))):
    return {"articles": [{"id": 1, "title": "Hello World"}]}

@app.post("/articles")
def create_article(user: dict = Depends(require_permission(Permission.WRITE))):
    return {"message": "Article created"}

@app.delete("/articles/{article_id}")
def delete_article(
    article_id: int,
    user: dict = Depends(require_permission(Permission.DELETE)),
):
    return {"message": f"Article {article_id} deleted"}
```

### ABAC (Attribute-Based Access Control)

ABAC evaluates policies based on attributes of the user, the resource, the action, and the environment/context. It is more flexible than RBAC and can express rules like "a user can edit a document only if they belong to the same department as the document owner, and it is during business hours."

```python
# abac.py -- ABAC implementation
from dataclasses import dataclass
from datetime import datetime

@dataclass
class AccessRequest:
    user_attrs: dict     # {"department": "engineering", "clearance": 3}
    resource_attrs: dict # {"department": "engineering", "classification": 2}
    action: str          # "read", "write", "delete"
    context: dict        # {"time": datetime, "ip": "10.0.0.1"}

def is_allowed(request: AccessRequest) -> bool:
    user, resource = request.user_attrs, request.resource_attrs
    department = user.get("department")
    clearance = user.get("clearance")
    level = resource.get("classification")
    if not department or department != resource.get("department"):
        return False
    if type(clearance) is not int or type(level) is not int:
        return False
    if not 0 <= level <= clearance:
        return False
    if request.action == "read":
        return True
    if request.action == "write":
        now = request.context.get("time")
        return isinstance(now, datetime) and 9 <= now.hour < 18
    return False
```

Department and clearance are mandatory for every action. Only writes require business hours. Use authenticated attributes and the server clock converted to the business timezone. A rule granting access on clearance alone would accidentally permit deletes.

| Department matches | Sufficient clearance | Action | Local time | Decision |
|---|---|---|---|---|
| Yes | Yes | Read | 21:00 | Allow |
| Yes | No | Read | 10:00 | Deny |
| Yes | Yes | Write | 18:00 | Deny |
| Yes | Yes | Write | 09:00 | Allow |
| No | Yes | Write | 10:00 | Deny |
| Yes | Yes | Delete | 10:00 | Deny |

### Policy Engines: OPA (Open Policy Agent)

For complex authorization needs, externalize your policy decisions to a dedicated engine. OPA (Open Policy Agent) uses the Rego language to define policies, which can be tested independently, versioned, and shared across services.

```rego
# policy.rego -- OPA policy example
package authz

default allow = false

# Allow admins to do anything
allow {
    input.user.roles[_] == "admin"
}

# Allow users to read their own data
allow {
    input.action == "read"
    input.resource.owner == input.user.id
}

# Allow editors to write to their department's resources
allow {
    input.action == "write"
    input.user.roles[_] == "editor"
    input.user.department == input.resource.department
}
```

Query OPA from your Python service:

```python
# opa_client.py
import httpx
from fastapi import FastAPI, HTTPException

app = FastAPI()
OPA_URL = "http://localhost:8181/v1/data/authz/allow"

async def check_permission(user: dict, action: str, resource: dict) -> bool:
    async with httpx.AsyncClient() as client:
        response = await client.post(
            OPA_URL,
            json={
                "input": {
                    "user": user,
                    "action": action,
                    "resource": resource,
                }
            },
        )
        result = response.json()
        return result.get("result", False)

@app.get("/documents/{doc_id}")
async def get_document(doc_id: int):
    user = {"id": "user_123", "roles": ["editor"], "department": "engineering"}
    resource = {"id": doc_id, "owner": "user_456", "department": "engineering"}

    allowed = await check_permission(user, "read", resource)
    if not allowed:
        raise HTTPException(403, "Access denied by OPA policy")

    return {"id": doc_id, "content": "Document content"}
```

You can probe the same policy directly against OPA's REST API to see the raw decision it returns:

```console
$ curl -s http://localhost:8181/v1/data/authz/allow \
    -d '{"input":{"user":{"id":"user_123","roles":["editor"],"department":"engineering"},"action":"read","resource":{"id":1,"owner":"user_456","department":"engineering"}}}'
{"result":false}
```

OPA evaluates every `allow` rule and returns `true` if any of them holds (Rego rules sharing a name combine as a logical OR). Walk the request: the "read your own data" rule fails because `user_456` owns the resource, not `user_123`; the "editor writes their department" rule fails because the action is `read`, not `write`; the admin rule fails because `editor != admin`. No rule matches, so the result should be the `default allow = false` -- meaning a correct policy returns `{"result":false}` and the user is denied. The lesson for production and interviews: always test the *deny* path, because `default allow = false` is the only thing standing between you and an accidental open door. A bare `{}` response (no `result` key) means the rule was undefined -- treat that as deny, which is exactly why the client code defaults to `False`.

### Row-Level Security (RLS)

PostgreSQL's Row-Level Security feature allows you to define policies at the database level that restrict which rows a user can see or modify. This is especially powerful for multi-tenant applications, where each tenant should only see their own data.

```sql
-- Enable RLS on the orders table
ALTER TABLE orders ENABLE ROW LEVEL SECURITY;

-- Policy: users can only see their own orders
CREATE POLICY user_orders ON orders
    FOR SELECT
    USING (user_id = NULLIF(current_setting('app.current_user_id', true), '')::int);

-- Policy: users can only insert orders for themselves
CREATE POLICY user_insert_orders ON orders
    FOR INSERT
    WITH CHECK (user_id = NULLIF(current_setting('app.current_user_id', true), '')::int);

-- Policy: admins can see all orders
CREATE POLICY admin_all_orders ON orders
    FOR SELECT
    USING (current_setting('app.current_user_role', true) = 'admin');
```

Use a non-owner role without superuser or BYPASSRLS privileges. Grant only the table operations it needs. Owners normally bypass RLS unless the table uses FORCE ROW LEVEL SECURITY. Derive the principal from trusted authentication code. Never accept a requested role from the client.

```python
# rls_example.py
from sqlalchemy import text

def query_orders(engine, principal):
    with engine.begin() as conn:
        conn.execute(text("""
            SELECT set_config('app.current_user_id', :uid, true),
                   set_config('app.current_user_role', :role, true)
        """), {"uid": str(principal.user_id), "role": principal.role})
        return conn.execute(text("""
            SELECT id, user_id, status FROM orders ORDER BY id
        """)).mappings().all()
```

The final `true` limits both values to the transaction. Bind parameters to [set_config](https://www.postgresql.org/docs/current/functions-admin.html). Some drivers cannot bind values directly in SET statements.

Test two tenants and then an unset principal on the same pooled connection. Each user should see only their rows and an unset principal should see none. This protects against forgetting a filter. Arbitrary SQL running as a role that can change these settings can still impersonate a different user. See [PostgreSQL row security](https://www.postgresql.org/docs/current/ddl-rowsecurity.html).

### Principle of Least Privilege

The principle of least privilege states that every user, service, and process should be granted only the minimum permissions necessary to perform its function. This is not just a best practice -- it is a fundamental security principle that limits the blast radius of any compromise.

In practice, this means:

- Default deny: start with no permissions and explicitly grant what is needed.
- Avoid wildcard permissions: `"actions": ["s3:GetObject"]` is better than `"actions": ["s3:*"]`.
- Time-bound elevated access: use temporary credentials or just-in-time access for administrative operations.
- Regular audits: periodically review who has access to what and remove stale permissions.
- Service accounts with minimal scope: each microservice should have credentials that access only the resources it needs.

> **Key Takeaway:** Start with RBAC -- it covers 80% of use cases with simple, auditable role assignments. Graduate to ABAC or a policy engine like OPA when you need fine-grained, context-aware decisions. Row-level security in PostgreSQL is a powerful safety net for multi-tenant data isolation. Always default to deny and grant the minimum access required.

## Summary

Authentication and authorization are separate problems, and this section treated them in turn. On the authentication side, OAuth 2.0 gives us a flow for each kind of client: Authorization Code for server-side apps, Authorization Code + PKCE for browsers and mobile (the Implicit flow is deprecated), Client Credentials for machine-to-machine, and the Device Code flow for TVs and CLIs that cannot present a browser. The tokens these flows produce are usually JWTs -- signed, self-contained, and verifiable by any service holding the public key, which is precisely their strength (no shared session store) and their weakness (revocation needs extra machinery). The working compromise is short-lived access tokens paired with rotating refresh tokens, where reuse of a rotated token signals compromise and revokes everything. API keys remain appropriate for simple server-to-server integrations -- hashed at rest, prefixed, rate-limited -- while session cookies still win when easy revocation matters more than statelessness, and OIDC has become the standard way to extend all of this into single sign-on.

On the authorization side, the decision rules are about expressiveness:

- Start with RBAC -- roles mapping to permissions cover most applications and stay auditable.
- Move to ABAC when role explosion sets in and decisions depend on attributes and context.
- Externalize to a policy engine like OPA once policies need testing, versioning, and sharing across services -- and always test the deny path.
- Use PostgreSQL row-level security as a multi-tenant safety net, turning tenant isolation into a database invariant rather than a per-query habit.

Underneath it all sits least privilege: default deny, grant the minimum, audit regularly. One authentication factor we deliberately deferred is the password's replacement itself, which is where 5.4 WebAuthn & Passkeys picks up.

*Last reviewed: 2026-06-08*

[← 5.2 Beyond REST](beyond-rest.md)

**Next:** [5.4 WebAuthn & Passkeys](webauthn-and-passkeys.md)
