from datetime import date, timedelta
from decimal import Decimal

from django.test import TestCase
from rest_framework.exceptions import NotFound, ValidationError

from booking.models import Booking
from rooms.models import Room, RoomType

from .models import User, UserPreferences, UserProfile
from .serializers import UserPreferencesSerializer, UserProfileSerializer, UserSerializer
from .services import (
    create_user_with_profile_and_preferences,
    delete_user_with_profile_and_preferences,
    get_user_with_profile_and_preferences,
    update_user_with_profile_and_preferences,
)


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


class AccountServicesTests(TestCase):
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
        room_type = RoomType.objects.create(
            name="Standard", description="", max_guests=2, base_price=Decimal("100.00")
        )
        room = Room.objects.create(room_type=room_type, room_number="101", available=True)
        Booking.objects.create(
            guest=owner, room=room, room_type=room_type,
            check_in=date(2027, 1, 1), check_out=date(2027, 1, 3),
            num_guests=1, total_price=Decimal("200.00"),
        )

        with self.assertRaises(ValidationError):
            delete_user_with_profile_and_preferences(owner)
        self.assertTrue(User.objects.filter(pk=owner.pk).exists())
