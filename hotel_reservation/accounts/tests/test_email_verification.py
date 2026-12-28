import re

from django.contrib.auth.models import Group
from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from accounts.models import User

from .helpers import build_registration_payload

LOGIN_URL = "/_allauth/app/v1/auth/login"
VERIFY_URL = "/_allauth/app/v1/auth/email/verify"


class EmailVerificationTests(TestCase):
    def setUp(self):
        # allauth limits codes per address using the cache, which outlives each test
        cache.clear()
        Group.objects.create(name="Guest")
        self.credentials = {"username": "jdoe", "password": "Tr1cky-Harbor-Lantern"}
        response = APIClient().post(reverse("accounts:register"), build_registration_payload(), format="json")
        self.assertEqual(response.status_code, 201, response.data)
        self.user = User.objects.get(username="jdoe")

    def log_in(self):
        """ logs in with a fresh client, so only headers carry state """
        return APIClient().post(LOGIN_URL, self.credentials, format="json")

    def verify(self, session_token, code):
        """ sends a code the way the Vue app does """
        return APIClient().post(VERIFY_URL, {"key": code}, format="json", HTTP_X_SESSION_TOKEN=session_token)

    def emailed_code(self):
        """ returns the code from the latest email, which has a line to itself """
        return re.search(r"^[A-Z0-9]+(?:-[A-Z0-9]+)*$", mail.outbox[-1].body, re.MULTILINE).group()

    def log_in_and_verify(self):
        """ completes a first login and returns a client using its access token """
        session_token = self.log_in().json()["meta"]["session_token"]
        response = self.verify(session_token, self.emailed_code())
        self.assertEqual(response.status_code, 200, response.json())
        token_client = APIClient()
        token_client.credentials(HTTP_AUTHORIZATION=f"Bearer {response.json()['meta']['access_token']}")
        return token_client

    def patch_email(self, client, email):
        """ changes the user's email through the API """
        response = client.patch(
            reverse("accounts:user-detail", kwargs={"user_id": self.user.pk}),
            {"user": {"email": email}}, format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)

    def test_unverified_login_sends_code_instead_of_tokens(self):
        response = self.log_in()

        self.assertEqual(response.status_code, 401)
        self.assertNotIn("access_token", response.json()["meta"])
        self.assertIn({"id": "verify_email", "is_pending": True}, response.json()["data"]["flows"])
        self.assertEqual([message.to for message in mail.outbox], [["jdoe@example.com"]])

    def test_pending_session_token_cannot_use_the_api(self):
        session_token = self.log_in().json()["meta"]["session_token"]

        response = APIClient().get("/api/v1/bookings/", HTTP_X_SESSION_TOKEN=session_token)

        self.assertEqual(response.status_code, 401)

    def test_correct_code_returns_working_tokens_and_later_logins_skip_it(self):
        token_client = self.log_in_and_verify()

        self.assertEqual(token_client.get("/api/v1/bookings/").status_code, 200)
        self.assertEqual(self.log_in().status_code, 200)

    def test_three_wrong_codes_end_the_attempt(self):
        session_token = self.log_in().json()["meta"]["session_token"]
        code = self.emailed_code()

        for _ in range(3):
            self.assertEqual(self.verify(session_token, "WRONG").status_code, 400)

        # even the right code is refused now
        self.assertIn(self.verify(session_token, code).status_code, (409, 410))

    def test_changed_email_must_be_verified_at_next_login(self):
        self.patch_email(self.log_in_and_verify(), "new@example.com")

        self.assertEqual(self.log_in().status_code, 401)
        self.assertEqual(mail.outbox[-1].to, ["new@example.com"])

    def test_resubmitting_the_same_email_keeps_it_verified(self):
        self.patch_email(self.log_in_and_verify(), "JDoe@example.com")

        self.assertEqual(self.log_in().status_code, 200)
