# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Django 6 hotel reservation system with a DRF API. All four backend apps (`accounts`, `rooms`, `booking`, `payment`) have the full stack: serializers, services, views, URLs and tests. `frontend/` is a Vue 3 app with login, room search and booking pages. Python >= 3.12, dependencies in `pyproject.toml`.

## Commands

All Django commands run from `hotel_reservation/` (where `manage.py` lives; apps are imported as top-level modules like `rooms`, not `hotel_reservation.rooms`).

Uses uv; the venv is `.venv/` at the repo root. Add deps with `uv add`, not by editing `pyproject.toml`. A repo-root `.env` with the `DB_*` variables must exist before any `manage.py` command (see Architecture).

```bash
uv sync --extra test                         # from repo root
cd hotel_reservation
uv run python manage.py makemigrations       # after any model change; commit the migration
uv run python manage.py migrate
uv run python manage.py init_groups           # creates the role groups; registration fails without them
uv run python manage.py createsuperuser
uv run python manage.py runserver
uv run pytest                                # all tests
uv run pytest -k test_name                   # tests matching a name
uv run ruff check .. --fix                   # lint the whole repo and fix what it can
```

Tests are Django `TestCase` classes run by pytest-django; pytest and Ruff are configured in `pyproject.toml`. GitHub Actions (`.github/workflows/ci.yml`) runs Ruff, the missing-migration check, pytest, and the frontend lint, tests and build on every PR.

## Architecture

- `project/` holds settings, root URLconf, ASGI/WSGI. Database is PostgreSQL (`psycopg`); connection settings come from the repo-root `.env` (loaded with `python-dotenv`; copy `.env.example`). `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `SECRET_KEY` and `JWT_PRIVATE_KEY` (an RSA PEM inside double quotes, see `.env.example`) are required (`KeyError` at startup if missing); `DB_HOST`/`DB_PORT` default to `localhost`/`5432`. Optional: `STRIPE_API_KEY` and `STRIPE_WEBHOOK_SECRET` (payments return 503 without them), `STRIPE_CURRENCY` (default `usd`), `BOOKING_HOLD_MINUTES` (default `15`), `EMAIL_HOST` (Amazon SES SMTP; emails print to the console without it, and `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` and `DEFAULT_FROM_EMAIL` are required with it). The database and role are created by hand in pgAdmin, not by scripts. `pytest` creates a `test_<DB_NAME>` database, so the role needs `CREATEDB`.
- `AUTH_USER_MODEL = 'accounts.User'` (custom `AbstractUser`). Reference users via `settings.AUTH_USER_MODEL`, never `django.contrib.auth.models.User`.
- Apps and their relationships:
  - `accounts`: `User` (unique username/email constraints), `UserProfile`, `UserPreferences` (JSON field), both FK to `User`.
  - `rooms`: `RoomType` (base price, max guests) → `Room` (physical room); `Amenity` linked to `RoomType` through explicit junction model `RoomTypeAmenity`; `RoomTypePrice` stores date-range pricing per room type.
  - `booking`: `Booking` FKs to guest, `Room`, and `RoomType`, all `on_delete=PROTECT` so rooms/users with bookings can't be deleted. Status is a `TextChoices` (pending/confirmed/cancelled).
  - `payment`: `StripeCustomer`, `PaymentMethod`, `Payment`, `Receipt`, `Refund`. Stripe reports payment and refund results to `POST /api/v1/payments/webhook/`. The `release_expired_holds` command (in `booking`) cancels unpaid bookings older than `BOOKING_HOLD_MINUTES`.
- Business rules are enforced as DB constraints in model `Meta` (`CheckConstraint` / `UniqueConstraint` with `violation_error_message`), e.g. check-out after check-in, non-negative prices, guests >= 1. Follow this pattern for new invariants.
- Layers: `accounts` is the standard for new endpoints; see `.claude/rules/backend-api.md`.
- Auth: django-allauth headless with its JWT strategy (`HEADLESS_CLIENTS = ('app',)`). Log in at `POST /_allauth/app/v1/auth/login`, refresh at `POST /_allauth/app/v1/tokens/refresh`, then send `Authorization: Bearer <access_token>`. Email verification is mandatory: an unverified login emails a code and returns 401 with `meta.session_token`; send the code as `key` to `POST /_allauth/app/v1/auth/email/verify` with that token in `X-Session-Token` to get the tokens. Tests that log in through allauth need a verified `EmailAddress` for the user. `HEADLESS_JWT_STATEFUL_VALIDATION_ENABLED = True`, so each request also checks the token's login session: logout, password change and user deletion revoke access tokens immediately. DRF uses allauth's `JWTTokenAuthentication` plus `SessionAuthentication` (for staff using the browsable API after logging in at `/admin/`), and `IsAuthenticated` by default. `accounts/apps.py` imports `cryptography...serialization` to work around an allauth 65.23.1 lazy-import bug.
- htmx, cors-headers, browser-reload and django-cleanup are in `pyproject.toml` but not yet in `INSTALLED_APPS`/`MIDDLEWARE`; wiring one up requires adding it to settings.
