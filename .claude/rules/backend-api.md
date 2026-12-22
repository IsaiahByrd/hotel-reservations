---
paths:
  - "hotel_reservation/**/*.py"
---

# Backend API

## Layers

New endpoints follow `accounts/views.py` and `accounts/services.py`:

- Serializers only validate.
- Views check permissions, validate, call a service and build the response.
- Services do all saving and hold the business rules.

Two apps differ. Match the existing style when editing them, but don't copy it into new code or refactor it unasked:

- `booking`: the view calls `serializer.save()`, and the serializer calls the service.
- `rooms`: the service runs the serializer and returns serialized data.

## Errors

A service raises either DRF errors (`ValidationError`, `NotFound`) or its own exceptions that the view translates, as `payment/views.py` does: 404 not found, 409 conflict, 502 Stripe failure, 503 not configured.

## Permissions

- Reuse `IsGuest`, `IsManager` and `IsAdministrator` from `accounts/permissions.py`.
- Role checks don't cover ownership. Limit guests to their own records, as `_get_visible_booking` in `booking/views.py` does.

## Data

- Back data integrity rules with a constraint in the model's `Meta`, not only a service check.
- Include the migration in the same commit as the model change.

## Tests

Endpoint tests cover success, invalid input, the wrong role, and another user's object. Test databases start without groups, so add them with `Group.objects.get_or_create(name="Guest")`.
