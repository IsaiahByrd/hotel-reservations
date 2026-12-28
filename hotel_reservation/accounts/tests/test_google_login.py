from unittest.mock import patch

from allauth.socialaccount.models import SocialAccount
from allauth.socialaccount.providers.oauth2.client import OAuth2Error
from django.contrib.auth.models import Group
from django.core import mail
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from accounts.models import User

GOOGLE_TOKEN_URL = "/_allauth/app/v1/auth/provider/token"
CLIENT_ID = "test-client.apps.googleusercontent.com"
GOOGLE_SETTINGS = {"google": {"APPS": [{"client_id": CLIENT_ID, "secret": "", "key": ""}]}}
# Google's token check is faked; this is what a real ID token decodes to
GOOGLE_CLAIMS = {
    "sub": "google-user-123",
    "email": "ana@example.com",
    "email_verified": True,
    "given_name": "Ana",
    "family_name": "Lopez",
}
VERIFY = "allauth.socialaccount.providers.google.views._verify_and_decode"


@override_settings(SOCIALACCOUNT_PROVIDERS=GOOGLE_SETTINGS)
class GoogleLoginTests(TestCase):
    def setUp(self):
        self.api_client = APIClient()
        # groups come from the init_groups command, which the test database doesn't run
        Group.objects.create(name="Guest")

    def sign_in_with_google(self):
        """ posts an ID token the way the Vue app does """
        return self.api_client.post(
            GOOGLE_TOKEN_URL,
            {"provider": "google", "process": "login", "token": {"client_id": CLIENT_ID, "id_token": "fake"}},
            format="json",
        )

    @patch(VERIFY, return_value=GOOGLE_CLAIMS)
    def test_first_google_sign_in_creates_guest_account_and_returns_tokens(self, _verify):
        response = self.sign_in_with_google()

        self.assertEqual(response.status_code, 200, response.json())
        self.assertIn("access_token", response.json()["meta"])
        self.assertIn("refresh_token", response.json()["meta"])
        user = User.objects.get(email="ana@example.com")
        self.assertEqual((user.first_name, user.last_name), ("Ana", "Lopez"))
        self.assertEqual(list(user.groups.values_list("name", flat=True)), ["Guest"])

    @patch(VERIFY, return_value=GOOGLE_CLAIMS)
    def test_returning_google_user_gets_same_account(self, _verify):
        first_id = self.sign_in_with_google().json()["data"]["user"]["id"]

        response = self.sign_in_with_google()

        self.assertEqual(response.status_code, 200, response.json())
        self.assertEqual(response.json()["data"]["user"]["id"], first_id)
        self.assertEqual(User.objects.filter(email="ana@example.com").count(), 1)
        self.assertEqual(SocialAccount.objects.count(), 1)

    @patch(VERIFY, return_value=GOOGLE_CLAIMS)
    def test_email_of_password_account_is_refused_not_linked(self, _verify):
        existing = User.objects.create_user(
            username="ana", email="ana@example.com", password="Tr1cky-Harbor-Lantern"
        )

        response = self.sign_in_with_google()

        self.assertEqual(response.status_code, 401, response.json())
        self.assertNotIn("access_token", response.json().get("meta", {}))
        self.assertEqual(User.objects.filter(email="ana@example.com").count(), 1)
        self.assertFalse(SocialAccount.objects.filter(user=existing).exists())
        self.assertEqual(mail.outbox, [])

    @patch(VERIFY, side_effect=OAuth2Error("bad signature"))
    def test_token_google_rejects_returns_400(self, _verify):
        response = self.sign_in_with_google()

        self.assertEqual(response.status_code, 400)
        self.assertFalse(User.objects.exists())
