from allauth.account.models import EmailAddress
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from accounts.models import User


class JWTAuthenticationTests(TestCase):
    login_url = "/_allauth/app/v1/auth/login"
    refresh_url = "/_allauth/app/v1/tokens/refresh"

    def setUp(self):
        self.api_client = APIClient()
        self.owner = User.objects.create_user(
            username="owner", email="owner@example.com", password="Tr1cky-Harbor-Lantern"
        )
        # an unverified email would stop the login and ask for a code
        EmailAddress.objects.create(user=self.owner, email=self.owner.email, verified=True, primary=True)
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
