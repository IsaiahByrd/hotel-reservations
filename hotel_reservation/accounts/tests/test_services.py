from django.contrib.auth.models import Group
from django.core.exceptions import ImproperlyConfigured
from django.test import TestCase
from rest_framework.exceptions import NotFound, ValidationError

from accounts.models import User, UserPreferences, UserProfile
from accounts.services import (
    create_user_with_profile_and_preferences,
    delete_user_with_profile_and_preferences,
    get_user_with_profile_and_preferences,
    update_user_with_profile_and_preferences,
)

from .helpers import build_registration_payload, create_booking_for


class AccountServicesTests(TestCase):
    def setUp(self):
        # groups come from the init_groups command, which the test database doesn't run
        Group.objects.create(name="Guest")

    def create_owner(self):
        """ creates a user with a known password for service tests """
        return User.objects.create_user(
            username="owner", email="owner@example.com", password="Tr1cky-Harbor-Lantern"
        )

    def test_create_hashes_password_and_creates_related_rows(self):
        created_user = create_user_with_profile_and_preferences(
            build_registration_payload(),
            profile_data={"city": "Austin"},
            preferences_data={"preferences": {"language": "en"}},
        )

        self.assertTrue(created_user.check_password("Tr1cky-Harbor-Lantern"))
        self.assertEqual(UserProfile.objects.get(user=created_user).city, "Austin")
        self.assertEqual(UserPreferences.objects.get(user=created_user).preferences, {"language": "en"})

    def test_create_adds_user_to_guest_group(self):
        created_user = create_user_with_profile_and_preferences(build_registration_payload())

        self.assertEqual(list(created_user.groups.values_list("name", flat=True)), ["Guest"])

    def test_create_without_guest_group_fails_and_creates_no_user(self):
        Group.objects.filter(name="Guest").delete()

        with self.assertRaises(ImproperlyConfigured):
            create_user_with_profile_and_preferences(build_registration_payload())
        self.assertFalse(User.objects.filter(username="jdoe").exists())

    def test_create_with_duplicate_username_raises_validation_error(self):
        self.create_owner()

        with self.assertRaises(ValidationError):
            create_user_with_profile_and_preferences(build_registration_payload(username="owner"))

    def test_update_hashes_password_and_creates_missing_profile(self):
        owner = self.create_owner()
        new_password_data = {"password": "Another-Quiet-Meadow9"}

        update_user_with_profile_and_preferences(
            owner, user_data=new_password_data, profile_data={"city": "Austin"}
        )

        owner.refresh_from_db()
        self.assertTrue(owner.check_password("Another-Quiet-Meadow9"))
        self.assertEqual(new_password_data, {"password": "Another-Quiet-Meadow9"})
        self.assertEqual(UserProfile.objects.get(user=owner).city, "Austin")

    def test_get_returns_none_for_missing_related_rows_and_404s_unknown_ids(self):
        owner = self.create_owner()

        self.assertEqual(get_user_with_profile_and_preferences(owner.pk), (owner, None, None))
        with self.assertRaises(NotFound):
            get_user_with_profile_and_preferences(owner.pk + 1000)

    def test_delete_cascades_to_profile(self):
        owner = self.create_owner()
        UserProfile.objects.create(user=owner)

        delete_user_with_profile_and_preferences(owner)

        self.assertFalse(User.objects.filter(username="owner").exists())
        self.assertFalse(UserProfile.objects.exists())

    def test_delete_user_with_bookings_raises_validation_error(self):
        owner = self.create_owner()
        create_booking_for(owner)

        with self.assertRaises(ValidationError):
            delete_user_with_profile_and_preferences(owner)
        self.assertTrue(User.objects.filter(pk=owner.pk).exists())
