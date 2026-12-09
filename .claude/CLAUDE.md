# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Django 6 hotel reservation system (early stage: models and migrations only; no views, URLs beyond `admin/`, or tests yet). Python >= 3.11, dependencies in `pyproject.toml`.

## Commands

All Django commands run from `hotel_reservation/` (where `manage.py` lives; apps are imported as top-level modules like `rooms`, not `hotel_reservation.rooms`).

Uses uv; the venv is `.venv/` at the repo root. Add deps with `uv add`, not by editing `pyproject.toml`. A repo-root `.env` with the `DB_*` variables must exist before any `manage.py` command (see Architecture).

```bash
uv sync --extra test                         # from repo root
cd hotel_reservation
uv run python manage.py makemigrations       # after any model change; commit the migration
uv run python manage.py migrate
uv run python manage.py createsuperuser
uv run python manage.py runserver
uv run python manage.py test                 # all tests
uv run python manage.py test booking.tests.SomeTestCase.test_name   # single test
```

`pytest` is listed as a test extra, but `pytest-django` is not installed or configured, so use `manage.py test` unless that's added.

## Architecture

- `project/` holds settings, root URLconf, ASGI/WSGI. Database is PostgreSQL (`psycopg`); connection settings come from the repo-root `.env` (loaded with `python-dotenv`; copy `.env.example`). `DB_NAME`, `DB_USER`, `DB_PASSWORD` are required (`KeyError` at startup if missing); `DB_HOST`/`DB_PORT` default to `localhost`/`5432`. The database and role are created by hand in pgAdmin, not by scripts. `manage.py test` creates a `test_<DB_NAME>` database, so the role needs `CREATEDB`.
- `AUTH_USER_MODEL = 'accounts.User'` (custom `AbstractUser`). Reference users via `settings.AUTH_USER_MODEL`, never `django.contrib.auth.models.User`.
- Apps and their relationships:
  - `accounts`: `User` (unique username/email constraints), `UserProfile`, `UserPreferences` (JSON field), both FK to `User`.
  - `rooms`: `RoomType` (base price, max guests) → `Room` (physical room); `Amenity` linked to `RoomType` through explicit junction model `RoomTypeAmenity`; `RoomTypePrice` stores date-range pricing per room type.
  - `booking`: `Booking` FKs to guest, `Room`, and `RoomType`, all `on_delete=PROTECT` so rooms/users with bookings can't be deleted. Status is a `TextChoices` (pending/confirmed/cancelled).
  - `payment`: app registered but empty.
- Business rules are enforced as DB constraints in model `Meta` (`CheckConstraint` / `UniqueConstraint` with `violation_error_message`), e.g. check-out after check-in, non-negative prices, guests >= 1. Follow this pattern for new invariants.
- Several third-party deps (allauth, DRF, htmx, cors-headers, browser-reload, django-cleanup) are in `pyproject.toml` but not yet in `INSTALLED_APPS`/`MIDDLEWARE`; wiring one up requires adding it to settings.
