from datetime import date, timedelta

from django.test import TestCase

from accounts.models import User
from accounts.serializers import (
    UserPreferencesSerializer,
    UserProfileSerializer,
    UserSerializer,
)

from .helpers import build_registration_payload


class UserSerializerTests(TestCase):
    def test_valid_payload_passes_and_password_is_never_output(self):
        serializer = UserSerializer(data=build_registration_payload())
        self.assertTrue(serializer.is_valid(), serializer.errors)

        existing_user = User.objects.create_user(username="jdoe2", email="j2@example.com", password="x")
        self.assertNotIn("password", UserSerializer(existing_user).data)

    def test_email_is_lowercased_and_unique_ignoring_case(self):
        User.objects.create_user(username="existing", email="jdoe@example.com", password="x")
        serializer = UserSerializer(data=build_registration_payload(email="JDoe@Example.com"))

        self.assertFalse(serializer.is_valid())
        self.assertIn("email", serializer.errors)

    def test_invalid_usernames_are_rejected(self):
        for bad_username in ["jd", "j!doe"]:
            with self.subTest(username=bad_username):
                serializer = UserSerializer(data=build_registration_payload(username=bad_username))
                self.assertFalse(serializer.is_valid())
                self.assertIn("username", serializer.errors)

    def test_weak_password_is_rejected(self):
        serializer = UserSerializer(data=build_registration_payload(password="password"))

        self.assertFalse(serializer.is_valid())
        self.assertIn("password", serializer.errors)


class UserProfileSerializerTests(TestCase):
    def test_user_in_input_is_ignored(self):
        other_user = User.objects.create_user(username="other", email="other@example.com", password="x")
        serializer = UserProfileSerializer(data={"user": other_user.pk, "city": "Austin"})

        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertNotIn("user", serializer.validated_data)

    def test_future_date_of_birth_is_rejected(self):
        tomorrow = date.today() + timedelta(days=1)
        serializer = UserProfileSerializer(data={"date_of_birth": tomorrow.isoformat()})

        self.assertFalse(serializer.is_valid())
        self.assertIn("date_of_birth", serializer.errors)


class UserPreferencesSerializerTests(TestCase):
    def test_object_preferences_are_accepted(self):
        serializer = UserPreferencesSerializer(data={"preferences": {"language": "en"}})

        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_non_object_preferences_are_rejected(self):
        serializer = UserPreferencesSerializer(data={"preferences": ["en"]})

        self.assertFalse(serializer.is_valid())
        self.assertIn("preferences", serializer.errors)
