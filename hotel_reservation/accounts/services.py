from django.contrib.auth.models import Group
from django.core.exceptions import ImproperlyConfigured
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError, Q
from rest_framework.exceptions import NotFound, ValidationError

from .models import User, UserPreferences, UserProfile

# services expect serializer.validated_data, never raw request data;
# DRF turns the ValidationError/NotFound raised here into 400/404 responses

GUEST_GROUP_NAME = "Guest"
ADMINISTRATOR_GROUP_NAME = "Administrator"
# every user is in exactly one of these groups
ROLE_NAMES = (GUEST_GROUP_NAME, "Manager", ADMINISTRATOR_GROUP_NAME)


def _get_group(name):
    """ returns a role group, which the init_groups command creates """
    try:
        return Group.objects.get(name=name)
    except Group.DoesNotExist as exc:
        raise ImproperlyConfigured(f"The '{name}' group is missing; run 'manage.py init_groups'.") from exc


def get_guest_group():
    """ returns the Guest group """
    return _get_group(GUEST_GROUP_NAME)


def create_user_with_profile_and_preferences(user_data, profile_data=None, preferences_data=None):
    """ creates a user in the Guest group, plus their profile and preferences when given, all-or-nothing """
    try:
        with transaction.atomic():
            # create_user hashes the password
            user = User.objects.create_user(**user_data)
            # every new account starts as a guest; manager/admin roles are given separately
            user.groups.add(get_guest_group())
            if profile_data:
                UserProfile.objects.create(user=user, **profile_data)
            if preferences_data:
                UserPreferences.objects.create(user=user, **preferences_data)
    except IntegrityError as exc:
        # a concurrent request can claim the username/email after the serializer validated it
        raise ValidationError(
            f"Could not create user '{user_data.get('username')}': username or email already exists."
        ) from exc
    return user


def get_user_with_profile_and_preferences(user_id):
    """ returns (user, profile or None, preferences or None) for the given user id """
    try:
        # one query instead of three
        user = User.objects.select_related("userprofile", "userpreferences").get(pk=user_id)
    except User.DoesNotExist as exc:
        raise NotFound(f"User {user_id} not found.") from exc
    # a missing reverse one-to-one raises an AttributeError subclass, so getattr falls back to None
    profile = getattr(user, "userprofile", None)
    preferences = getattr(user, "userpreferences", None)
    return user, profile, preferences


def _apply_fields(instance, field_values):
    """ copies each field value onto the model instance """
    for field, value in field_values.items():
        setattr(instance, field, value)


def update_user_with_profile_and_preferences(user, user_data=None, profile_data=None, preferences_data=None):
    """ updates a user and creates or updates their profile and preferences, all-or-nothing """
    try:
        with transaction.atomic():
            if user_data:
                # copy so the caller's dict keeps its password hash-key
                remaining_user_data = dict(user_data)
                new_password = remaining_user_data.pop("password", None)
                _apply_fields(user, remaining_user_data)
                # set_password hashes it
                if new_password is not None:
                    user.set_password(new_password)
                user.save()

            if profile_data:
                profile, _ = UserProfile.objects.get_or_create(user=user)
                _apply_fields(profile, profile_data)
                profile.save()

            if preferences_data:
                preferences, _ = UserPreferences.objects.get_or_create(user=user)
                _apply_fields(preferences, preferences_data)
                preferences.save()
    except IntegrityError as exc:
        # a concurrent request can claim the username/email after the serializer validated it
        raise ValidationError(
            f"Could not update user '{user.username}': username or email already exists."
        ) from exc
    return user


def delete_user_with_profile_and_preferences(user):
    """ deletes a user; their profile and preferences go with them via on_delete=CASCADE """
    try:
        user.delete()
    except ProtectedError as exc:
        # Booking.guest uses on_delete=PROTECT, so users with bookings can't be removed
        raise ValidationError(f"Cannot delete user '{user.username}': they have bookings.") from exc


def search_users(search=""):
    """ users whose username, email or name contains every word of the search, by username """
    users = User.objects.prefetch_related("groups").order_by("username")
    for word in search.split():
        users = users.filter(
            Q(username__icontains=word)
            | Q(email__icontains=word)
            | Q(first_name__icontains=word)
            | Q(last_name__icontains=word)
        )
    return users


def set_user_role(user, role, *, changed_by):
    """ puts the user in exactly one role group; administrators can't demote themselves """
    # otherwise the last administrator could lock everyone out of the dashboard
    if user.pk == changed_by.pk and role != ADMINISTRATOR_GROUP_NAME:
        raise ValidationError({"role": ["You can't remove your own Administrator role."]})
    group = _get_group(role)
    with transaction.atomic():
        user.groups.set([group])
    return user
