# Hotel Reservation System

A hotel reservation platform with a Django REST Framework API, a PostgreSQL database and a Vue 3 frontend, deployed to AWS.

## Design decisions

### Authentication: stateful JWTs through django-allauth headless

**Decision:** the Vue client authenticates to the API with JWTs issued by django-allauth's headless JWT strategy. Stateful validation is turned on (`HEADLESS_JWT_STATEFUL_VALIDATION_ENABLED = True`), so every request checks the token's server-side login session.

**Options considered**

| Option | Why it wasn't chosen |
|---|---|
| Secure session cookies | The Vue app (S3/CloudFront) and the API are on different domains. Cookies would need `SameSite=None`, CORS with credentials and a CSRF token on every write. |
| allauth session tokens (`X-Session-Token`) | Revoking them is easy, but they're opaque, so the client can't tell when one expires. The "warn before your session expires" requirement would need an extra endpoint. |
| Stateless JWTs (allauth's default) | No database lookup per request. But logout, password changes and user deletion only take effect when the access token expires, and a deleted user's still-valid token caused a 500 error. |

**Why stateful JWTs**
- **Expiry warning:** the client reads the token's `exp` claim to warn the user before their session runs out during booking, without asking the server.
- **No cookies:** an `Authorization: Bearer` header avoids CSRF and cross-domain cookie setup.
- **Instant revocation:** logging out, changing a password or deleting a user revokes the user's tokens on the next request. This matters because administrators manage user roles.
- **One auth system:** django-allauth is already required for OAuth sign-in, so it also provides login, refresh and logout, and the DRF authentication class. No extra JWT library or custom auth views are needed.

**Trade-offs accepted**
- **One extra lookup per request:** each request does an indexed database lookup for the session. That's acceptable for a single API backed by one RDS database, whose views already query the database on every request.
- **No database-free verification:** tokens can't be checked using only the signing key. That benefit mainly helps systems split across many independent services, which this project isn't.
- **Revisit if needed:** if session lookups become a bottleneck, switch to `SESSION_ENGINE = "django.contrib.sessions.backends.cached_db"` with a shared cache such as ElastiCache.

**How it works**

| Token | Purpose | Lifetime | Sent as |
|---|---|---|---|
| `access_token` | Authenticates API requests | 5 minutes | `Authorization: Bearer <token>` |
| `refresh_token` | Gets a new access token; replaced on each use | 1 day | Body of `POST /_allauth/app/v1/tokens/refresh` |
| `session_token` | allauth's own endpoints and unfinished login steps | Lasts as long as the login session | `X-Session-Token` header |

- Log in at `POST /_allauth/app/v1/auth/login` (username or email, plus password). The tokens are returned in `meta`.
- If the email isn't verified yet, the login returns 401 with a `session_token` instead (see [Email verification](#email-verification)).
- Log out at `DELETE /_allauth/app/v1/auth/session`. A 401 response means the logout succeeded.
- Tokens are signed with RS256 using `JWT_PRIVATE_KEY`. Locally it lives in `.env`; in production it lives in AWS Secrets Manager.
- Every `/api/` endpoint requires login unless its view opts out. Registration (`POST /api/v1/accounts/register/`) is the only one that does.

### Sign in with Google alongside passwords

**Decision:** users can sign in with Google or with a username and password. Google sign-in uses allauth's token flow: Google's button gives the Vue app an ID token, the app posts it to `POST /_allauth/app/v1/auth/provider/token`, and allauth replies with the same tokens as a password login.

- **Why Google:** allauth can verify Google's ID token directly using only the client ID, so no redirect back and forth is needed. GitHub has no such option in allauth, and Facebook needs Meta's app review before the public can use it.
- **Why keep passwords:** the spec requires at least one OAuth provider, not only OAuth. Password accounts make it easy to set up manager and administrator demo accounts and sample data.
- **Matching emails aren't linked** (`SOCIALACCOUNT_EMAIL_AUTHENTICATION = False`). A Google sign-in whose email already has a password account is refused with a 401. Accounts can still exist with an address nobody has verified, and linking to one of those needs care: allauth removes its password first. Logins now verify emails, so linking can be turned on as a separate change.
- **Roles:** Google sign-ups don't go through the register endpoint, so `accounts.adapters.SocialAccountAdapter` adds them to the Guest group.

**Setup**
1. In Google Cloud Console, create a project and an OAuth consent screen (External, left in Testing, with your Google accounts added as test users; scopes: email and profile).
2. Create an OAuth client ID of type **Web application** with Authorized JavaScript origins `http://localhost:5173` and `http://localhost` (add the CloudFront URL when deploying). No redirect URIs are needed, and the client secret isn't used.
3. Put the client ID in `GOOGLE_CLIENT_ID` in `.env`, and in `VITE_GOOGLE_CLIENT_ID` in `frontend/.env.local`. Leaving it empty turns Google sign-in off.
4. Run `uv run python manage.py migrate` once to create allauth's social account tables.

### Email verification

**Decision:** a password account gets no tokens until its owner enters a code sent to its email address. This uses allauth's built-in verification by code (`ACCOUNT_EMAIL_VERIFICATION = 'mandatory'`).

1. Register at `POST /api/v1/accounts/register/`, then log in. The login emails a code and returns 401 with a pending `verify_email` flow and `meta.session_token`.
2. Send `{"key": "<code>"}` to `POST /_allauth/app/v1/auth/email/verify` with the header `X-Session-Token: <session_token>`. The reply holds the same tokens as a normal login.

- **Why a code, not a link:** the user stays in the same tab and is logged in straight away.
- **Limits:** a code lasts 15 minutes and allows 3 attempts. Logging in again sends a new one, at most every 10 seconds.
- **Changing an email** through the API means the new address must be verified at the next login.
- **Existing accounts** are asked for a code at their next login. For demo accounts with made-up addresses, add a verified email address in `/admin/` instead.
- **Browsable API:** staff log in at `/admin/`. DRF's own login pages are left out because they would skip verification.

**Sending email with Amazon SES**

Without `EMAIL_HOST`, emails print in the `runserver` console, so local development needs no setup. To send real email through SES's SMTP endpoint:

1. In the SES console, pick a region and verify the sender's address or domain.
2. While the account is in the SES sandbox, also verify every recipient address. SES rejects all others.
3. Create SMTP credentials under **SMTP settings**. They aren't the same as AWS access keys.
4. Set `EMAIL_HOST` (e.g. `email-smtp.us-east-1.amazonaws.com`), `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` and `DEFAULT_FROM_EMAIL` in `.env`, or in AWS Secrets Manager in production.

SMTP works with Django's own email backend. The SES API could use the server's IAM role instead of a stored password, but needs `boto3` and `django-ses`; switching later only changes settings.
