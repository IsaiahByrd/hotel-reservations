from django.test import TestCase

from .models import User
from .serializers import UserSerializer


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
