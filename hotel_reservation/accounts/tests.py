from datetime import date, timedelta

from django.test import TestCase
from rest_framework import serializers

from .models import User, UserPreferences, UserProfile
from .serializers import UserPreferencesSerializer, UserProfileSerializer, UserSerializer


def build_registration_payload(**overrides):
    """ returns valid registration data, with any fields replaced by overrides """
    return {
        "username": "jdoe",
        "email": "jdoe@example.com",
        "first_name": "Jane",
        "last_name": "Doe",
        "password": "Tr1cky-Harbor-Lantern",
        **overrides,
    }


class UserSerializerTests(TestCase):
    def test_valid_data_creates_user_with_hashed_password(self):
        serializer = UserSerializer(data=build_registration_payload())
        self.assertTrue(serializer.is_valid(), serializer.errors)
        created_user = serializer.save()

        self.assertNotEqual(created_user.password, "Tr1cky-Harbor-Lantern")
        self.assertTrue(created_user.check_password("Tr1cky-Harbor-Lantern"))
        self.assertNotIn("password", serializer.data)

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

    def test_update_hashes_new_password(self):
        existing_user = User.objects.create_user(
            username="jdoe", email="jdoe@example.com", password="Tr1cky-Harbor-Lantern"
        )
        serializer = UserSerializer(
            existing_user, data={"password": "Another-Quiet-Meadow9"}, partial=True
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)
        serializer.save()

        existing_user.refresh_from_db()
        self.assertTrue(existing_user.check_password("Another-Quiet-Meadow9"))


class UserProfileSerializerTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="owner", email="owner@example.com", password="x")
        self.other_user = User.objects.create_user(username="other", email="other@example.com", password="x")

    def test_valid_data_creates_profile_for_owner_and_ignores_input_user(self):
        serializer = UserProfileSerializer(
            data={"user": self.other_user.pk, "city": "Austin", "date_of_birth": "1990-05-01"}
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)
        created_profile = serializer.save(user=self.owner)

        self.assertEqual(created_profile.user, self.owner)
        self.assertEqual(created_profile.city, "Austin")
        self.assertFalse(UserProfile.objects.filter(user=self.other_user).exists())

    def test_future_date_of_birth_is_rejected(self):
        tomorrow = date.today() + timedelta(days=1)
        serializer = UserProfileSerializer(data={"date_of_birth": tomorrow.isoformat()})

        self.assertFalse(serializer.is_valid())
        self.assertIn("date_of_birth", serializer.errors)

    def test_second_profile_for_same_user_is_rejected(self):
        UserProfile.objects.create(user=self.owner)
        serializer = UserProfileSerializer(data={"city": "Austin"})
        self.assertTrue(serializer.is_valid(), serializer.errors)

        with self.assertRaises(serializers.ValidationError):
            serializer.save(user=self.owner)


class UserPreferencesSerializerTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="owner", email="owner@example.com", password="x")

    def test_object_preferences_are_saved(self):
        serializer = UserPreferencesSerializer(data={"preferences": {"language": "en"}})
        self.assertTrue(serializer.is_valid(), serializer.errors)
        created_preferences = serializer.save(user=self.owner)

        self.assertEqual(created_preferences.preferences, {"language": "en"})

    def test_non_object_preferences_are_rejected(self):
        serializer = UserPreferencesSerializer(data={"preferences": ["en"]})

        self.assertFalse(serializer.is_valid())
        self.assertIn("preferences", serializer.errors)

    def test_second_preferences_for_same_user_is_rejected(self):
        UserPreferences.objects.create(user=self.owner)
        serializer = UserPreferencesSerializer(data={"preferences": {}})
        self.assertTrue(serializer.is_valid(), serializer.errors)

        with self.assertRaises(serializers.ValidationError):
            serializer.save(user=self.owner)
