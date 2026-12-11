from datetime import date, timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient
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


class UserCreateViewTests(TestCase):
    def setUp(self):
        self.api_client = APIClient()
        self.register_url = reverse("accounts:register")

    def test_anonymous_user_can_register(self):
        response = self.api_client.post(self.register_url, build_registration_payload(), format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertNotIn("password", response.data)
        self.assertTrue(User.objects.get(username="jdoe").check_password("Tr1cky-Harbor-Lantern"))

    def test_weak_password_returns_400(self):
        response = self.api_client.post(
            self.register_url, build_registration_payload(password="password"), format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("password", response.data)
        self.assertFalse(User.objects.filter(username="jdoe").exists())


class UserDetailViewTests(TestCase):
    def setUp(self):
        self.api_client = APIClient()
        self.owner = User.objects.create_user(username="owner", email="owner@example.com", password="x")
        self.other_user = User.objects.create_user(username="other", email="other@example.com", password="x")
        UserProfile.objects.create(user=self.owner, city="Austin")

    def detail_url(self, user_id):
        """ builds the detail url for a user id """
        return reverse("accounts:user-detail", kwargs={"user_id": user_id})

    def test_user_can_view_themself(self):
        self.api_client.force_authenticate(self.owner)
        response = self.api_client.get(self.detail_url(self.owner.pk))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["user"]["username"], "owner")
        self.assertEqual(response.data["profile"]["city"], "Austin")
        self.assertIsNone(response.data["preferences"])
        self.assertNotIn("password", response.data["user"])

    def test_user_cannot_view_someone_else(self):
        self.api_client.force_authenticate(self.other_user)
        response = self.api_client.get(self.detail_url(self.owner.pk))

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_staff_can_view_anyone_and_gets_404_for_unknown_ids(self):
        self.other_user.is_staff = True
        self.other_user.save()
        self.api_client.force_authenticate(self.other_user)

        self.assertEqual(self.api_client.get(self.detail_url(self.owner.pk)).status_code, status.HTTP_200_OK)
        self.assertEqual(
            self.api_client.get(self.detail_url(self.owner.pk + 1000)).status_code, status.HTTP_404_NOT_FOUND
        )

    def test_anonymous_request_is_rejected(self):
        response = self.api_client.get(self.detail_url(self.owner.pk))

        self.assertIn(response.status_code, (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN))

    def test_user_can_patch_any_section_and_gets_full_shape_back(self):
        self.api_client.force_authenticate(self.owner)
        response = self.api_client.patch(
            self.detail_url(self.owner.pk),
            {"user": {"first_name": "Olive"}, "profile": {"city": "Dallas"},
             "preferences": {"preferences": {"language": "en"}}},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["user"]["first_name"], "Olive")
        self.assertEqual(response.data["profile"]["city"], "Dallas")
        self.assertEqual(response.data["preferences"]["preferences"], {"language": "en"})

    def test_user_cannot_patch_someone_else(self):
        self.api_client.force_authenticate(self.other_user)
        response = self.api_client.patch(
            self.detail_url(self.owner.pk), {"profile": {"city": "Dallas"}}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(UserProfile.objects.get(user=self.owner).city, "Austin")

    def test_password_change_is_hashed_and_keeps_session(self):
        self.owner.set_password("Tr1cky-Harbor-Lantern")
        self.owner.save()
        self.assertTrue(self.api_client.login(username="owner", password="Tr1cky-Harbor-Lantern"))

        response = self.api_client.patch(
            self.detail_url(self.owner.pk), {"user": {"password": "Another-Quiet-Meadow9"}}, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.owner.refresh_from_db()
        self.assertTrue(self.owner.check_password("Another-Quiet-Meadow9"))
        self.assertEqual(self.api_client.get(self.detail_url(self.owner.pk)).status_code, status.HTTP_200_OK)

    def test_non_object_body_returns_400(self):
        self.api_client.force_authenticate(self.owner)
        response = self.api_client.patch(self.detail_url(self.owner.pk), [1, 2], format="json")

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_user_can_delete_themself(self):
        self.api_client.force_authenticate(self.owner)
        response = self.api_client.delete(self.detail_url(self.owner.pk))

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(User.objects.filter(pk=self.owner.pk).exists())
        self.assertFalse(UserProfile.objects.exists())

    def test_user_cannot_delete_someone_else(self):
        self.api_client.force_authenticate(self.other_user)
        response = self.api_client.delete(self.detail_url(self.owner.pk))

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(User.objects.filter(pk=self.owner.pk).exists())

    def test_deleting_user_with_bookings_returns_400(self):
        room_type = RoomType.objects.create(
            name="Standard", description="", max_guests=2, base_price=Decimal("100.00")
        )
        room = Room.objects.create(room_type=room_type, room_number="101", available=True)
        Booking.objects.create(
            guest=self.owner, room=room, room_type=room_type,
            check_in=date(2027, 1, 1), check_out=date(2027, 1, 3),
            num_guests=1, total_price=Decimal("200.00"),
        )
        self.other_user.is_staff = True
        self.other_user.save()
        self.api_client.force_authenticate(self.other_user)

        response = self.api_client.delete(self.detail_url(self.owner.pk))

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertTrue(User.objects.filter(pk=self.owner.pk).exists())

    def test_staff_cannot_delete_superuser(self):
        self.owner.is_superuser = True
        self.owner.save()
        self.other_user.is_staff = True
        self.other_user.save()
        self.api_client.force_authenticate(self.other_user)

        response = self.api_client.delete(self.detail_url(self.owner.pk))

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(User.objects.filter(pk=self.owner.pk).exists())


class JWTAuthenticationTests(TestCase):
    login_url = "/_allauth/app/v1/auth/login"
    refresh_url = "/_allauth/app/v1/tokens/refresh"

    def setUp(self):
        self.api_client = APIClient()
        self.owner = User.objects.create_user(
            username="owner", email="owner@example.com", password="Tr1cky-Harbor-Lantern"
        )
        self.detail_url = reverse("accounts:user-detail", kwargs={"user_id": self.owner.pk})

    def log_in(self):
        """ logs in through allauth and returns its meta block (access and refresh tokens) """
        response = self.api_client.post(
            self.login_url, {"username": "owner", "password": "Tr1cky-Harbor-Lantern"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.json())
        return response.json()["meta"]

    def test_login_returns_access_and_refresh_tokens(self):
        login_meta = self.log_in()

        self.assertTrue(login_meta["is_authenticated"])
        self.assertIn("access_token", login_meta)
        self.assertIn("refresh_token", login_meta)

    def test_bearer_access_token_authenticates_api_requests(self):
        access_token = self.log_in()["access_token"]
        # a fresh client proves the token, not a login cookie, is what authenticates
        token_client = APIClient()
        token_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")

        response = token_client.get(self.detail_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["user"]["username"], "owner")

    def test_missing_or_invalid_token_is_rejected(self):
        unauthenticated_client = APIClient()
        self.assertIn(
            unauthenticated_client.get(self.detail_url).status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )

        unauthenticated_client.credentials(HTTP_AUTHORIZATION="Bearer not-a-real-token")
        self.assertIn(
            unauthenticated_client.get(self.detail_url).status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )

    def test_refresh_token_returns_new_access_token(self):
        refresh_token = self.log_in()["refresh_token"]

        response = APIClient().post(self.refresh_url, {"refresh_token": refresh_token}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.json())
        self.assertIn("access_token", response.json()["data"])

    def bearer_client(self, access_token):
        """ returns a client that sends only the given bearer token (no login cookie) """
        token_client = APIClient()
        token_client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")
        return token_client

    def test_access_token_stops_working_after_logout(self):
        login_meta = self.log_in()
        token_client = self.bearer_client(login_meta["access_token"])
        self.assertEqual(token_client.get(self.detail_url).status_code, status.HTTP_200_OK)

        logout_response = token_client.delete("/_allauth/app/v1/auth/session")
        self.assertEqual(logout_response.status_code, status.HTTP_401_UNAUTHORIZED, logout_response.json())

        self.assertEqual(token_client.get(self.detail_url).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_access_token_stops_working_after_password_change(self):
        token_client = self.bearer_client(self.log_in()["access_token"])
        self.owner.set_password("Another-Quiet-Meadow9")
        self.owner.save()

        self.assertEqual(token_client.get(self.detail_url).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_deleted_users_token_returns_401_not_500(self):
        token_client = self.bearer_client(self.log_in()["access_token"])
        self.assertEqual(token_client.delete(self.detail_url).status_code, status.HTTP_204_NO_CONTENT)

        self.assertEqual(token_client.get(self.detail_url).status_code, status.HTTP_401_UNAUTHORIZED)
