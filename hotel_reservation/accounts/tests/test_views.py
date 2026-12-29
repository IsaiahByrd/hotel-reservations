from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from accounts.models import User, UserProfile

from .helpers import build_registration_payload, create_booking_for


class UserCreateViewTests(TestCase):
    def setUp(self):
        self.api_client = APIClient()
        self.register_url = reverse("accounts:register")
        # groups come from the init_groups command, which the test database doesn't run
        Group.objects.create(name="Guest")

    def test_anonymous_user_can_register(self):
        response = self.api_client.post(self.register_url, build_registration_payload(), format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertNotIn("password", response.data)
        self.assertTrue(User.objects.get(username="jdoe").check_password("Tr1cky-Harbor-Lantern"))

    def test_registered_user_can_use_guest_endpoints(self):
        self.api_client.post(self.register_url, build_registration_payload(), format="json")
        self.api_client.force_authenticate(User.objects.get(username="jdoe"))

        response = self.api_client.get("/api/v1/bookings/")

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)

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

    def test_user_sees_their_role_names_but_cannot_change_them(self):
        manager_group, _ = Group.objects.get_or_create(name="Manager")
        self.owner.groups.add(manager_group)
        self.api_client.force_authenticate(self.owner)

        response = self.api_client.get(self.detail_url(self.owner.pk))
        self.assertEqual(response.data["user"]["groups"], ["Manager"])

        response = self.api_client.patch(
            self.detail_url(self.owner.pk), {"user": {"groups": ["Administrator"]}}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["user"]["groups"], ["Manager"])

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
        create_booking_for(self.owner)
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


class UserRoleViewTests(TestCase):
    def setUp(self):
        self.api_client = APIClient()
        self.groups = {
            name: Group.objects.get_or_create(name=name)[0] for name in ("Guest", "Manager", "Administrator")
        }
        self.admin = self.create_user("admin", "Administrator", first_name="Grace", last_name="Hopper")
        self.guest = self.create_user("ada", "Guest", first_name="Ada", last_name="Lovelace")
        self.manager = self.create_user("bob", "Manager", email="bob@hotel.example")

    def create_user(self, username, role, **fields):
        """ creates a user in one role group """
        fields.setdefault("email", f"{username}@example.com")
        user = User.objects.create_user(username=username, password="x", **fields)
        user.groups.add(self.groups[role])
        return user

    def role_url(self, user_id):
        """ builds the role url for a user id """
        return reverse("accounts:user-role", kwargs={"user_id": user_id})

    def test_admin_lists_users_with_their_roles(self):
        self.api_client.force_authenticate(self.admin)
        response = self.api_client.get(reverse("accounts:user-list"))

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(
            [(user["username"], user["groups"]) for user in response.data],
            [("ada", ["Guest"]), ("admin", ["Administrator"]), ("bob", ["Manager"])],
        )
        self.assertNotIn("password", response.data[0])

    def test_search_matches_every_word_in_names_usernames_and_emails(self):
        self.api_client.force_authenticate(self.admin)
        url = reverse("accounts:user-list")

        for search, usernames in [
            ("ada lovelace", ["ada"]),
            ("HOTEL.example", ["bob"]),
            ("ada hopper", []),
            ("", ["ada", "admin", "bob"]),
        ]:
            with self.subTest(search=search):
                response = self.api_client.get(url, {"search": search})
                self.assertEqual([user["username"] for user in response.data], usernames)

    def test_admin_sets_a_users_only_role(self):
        self.api_client.force_authenticate(self.admin)
        response = self.api_client.put(self.role_url(self.guest.pk), {"role": "Manager"}, format="json")

        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)
        self.assertEqual(response.data["groups"], ["Manager"])
        self.assertEqual(list(self.guest.groups.values_list("name", flat=True)), ["Manager"])

    def test_unknown_role_or_user_is_rejected(self):
        self.api_client.force_authenticate(self.admin)

        response = self.api_client.put(self.role_url(self.guest.pk), {"role": "Owner"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("role", response.data)

        response = self.api_client.put(self.role_url(self.guest.pk + 1000), {"role": "Guest"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_admin_cannot_remove_their_own_administrator_role(self):
        self.api_client.force_authenticate(self.admin)

        response = self.api_client.put(self.role_url(self.admin.pk), {"role": "Manager"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["role"], ["You can't remove your own Administrator role."])
        self.assertEqual(list(self.admin.groups.values_list("name", flat=True)), ["Administrator"])

        response = self.api_client.put(self.role_url(self.admin.pk), {"role": "Administrator"}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK, response.data)

    def test_new_role_applies_to_the_users_next_request(self):
        self.api_client.force_authenticate(self.admin)
        self.api_client.put(self.role_url(self.manager.pk), {"role": "Administrator"}, format="json")

        self.api_client.force_authenticate(self.manager)
        response = self.api_client.get(reverse("accounts:user-list"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_guests_and_managers_cannot_see_or_change_roles(self):
        for user in (self.guest, self.manager):
            with self.subTest(user=user.username):
                self.api_client.force_authenticate(user)

                response = self.api_client.get(reverse("accounts:user-list"))
                self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
                response = self.api_client.put(self.role_url(user.pk), {"role": "Administrator"}, format="json")
                self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

        self.assertEqual(list(self.manager.groups.values_list("name", flat=True)), ["Manager"])
