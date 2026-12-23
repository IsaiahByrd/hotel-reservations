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
- Log out at `DELETE /_allauth/app/v1/auth/session`. A 401 response means the logout succeeded.
- Tokens are signed with RS256 using `JWT_PRIVATE_KEY`. Locally it lives in `.env`; in production it lives in AWS Secrets Manager.
- Every `/api/` endpoint requires login unless its view opts out. Registration (`POST /api/v1/accounts/register/`) is the only one that does.

### UI: Tailwind CSS with daisyUI

**Decision:** the Vue app is styled with Tailwind CSS and daisyUI's components and its `corporate` theme. This is the spec's "equivalent design system" option rather than Vuetify, PrimeVue or Quasar.

**Why**
- **Plain HTML:** daisyUI is CSS classes (`btn`, `card`, `alert`), not Vue components, so pages stay ordinary templates with no library-specific components or props to learn.
- **Consistent:** every page uses the same few building blocks and theme colors. Changing the theme in `frontend/src/assets/main.css` restyles the whole site.
- **Small:** Tailwind only ships the classes the pages use.

**Trade-offs accepted**
- **No built-in data tables or charts:** the admin dashboard's sortable tables and the occupancy and revenue charts have to be built by hand or with a small chart library.
### Sign in with Google alongside passwords

**Decision:** users can sign in with Google or with a username and password. Google sign-in uses allauth's token flow: Google's button gives the Vue app an ID token, the app posts it to `POST /_allauth/app/v1/auth/provider/token`, and allauth replies with the same tokens as a password login.

- **Why Google:** allauth can verify Google's ID token directly using only the client ID, so no redirect back and forth is needed. GitHub has no such option in allauth, and Facebook needs Meta's app review before the public can use it.
- **Why keep passwords:** the spec requires at least one OAuth provider, not only OAuth. Password accounts make it easy to set up manager and administrator demo accounts and sample data.
- **Matching emails aren't linked** (`SOCIALACCOUNT_EMAIL_AUTHENTICATION = False`). Registration doesn't verify email addresses, so automatically linking would let someone register a password account with another person's address and take over their later Google sign-in. A Google sign-in whose email already has a password account is refused with a 401. Revisit this once registration verifies emails.
- **Roles:** Google sign-ups don't go through the register endpoint, so `accounts.adapters.SocialAccountAdapter` adds them to the Guest group.

**Setup**
1. In Google Cloud Console, create a project and an OAuth consent screen (External, left in Testing, with your Google accounts added as test users; scopes: email and profile).
2. Create an OAuth client ID of type **Web application** with Authorized JavaScript origins `http://localhost:5173` and `http://localhost` (add the CloudFront URL when deploying). No redirect URIs are needed, and the client secret isn't used.
3. Put the client ID in `GOOGLE_CLIENT_ID` in `.env`, and in `VITE_GOOGLE_CLIENT_ID` in `frontend/.env.local`. Leaving it empty turns Google sign-in off.
4. Run `uv run python manage.py migrate` once to create allauth's social account tables.
