from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status
from django.core.cache import cache
from unittest.mock import patch



#To override_settings and replaces Redis with a simple in-memory dict, so the tests work without needing a real Redis server running.
CACHE_OVERRIDE = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    }
}


@override_settings(CACHES=CACHE_OVERRIDE)
@patch("apps.accounts.views.send_otp_email.delay")
@patch("apps.accounts.views.write_audit_log.delay")
class OTPRequestTests(APITestCase):
    '''Tests for /api/v1/auth/otp/request(POST)
    
    The @patch decorators replace the real Celery tasks with fake ones.
    This means tasks don't actually run, we just check they were called. Every test method receives mock_audit and mock_email as arguments.
    '''

    def setUp(self):
        "This runs before EVERY test. Clears cache so tests don't affect each other."
        cache.clear()
        self.email = "testuser@email.com"
        self.url = reverse("otp-request")

    def test_otp_request_happy_path_returns_202(self, mock_audit, mock_email):
        #Test: A valid email should get back 202 Accepted.This is the 'happy path' — everything works correctly.
        response = self.client.post(self.url, {"email": self.email})

        # Check status code is 202
        self.assertEqual(response.status_code, status.HTTP_202_ACCEPTED)

        # Check the response body has the right fields
        self.assertIn("message", response.data)
        self.assertIn("expires_in_seconds", response.data)
        self.assertEqual(response.data["expires_in_seconds"], 300)

    def test_otp_is_stored_in_cache(self, mock_audit, mock_email):
        #Test: After requesting OTP, it should actually be saved in Redis (cache).We check the cache directly to confirm.
        
        self.client.post(self.url, {"email": self.email})

        # The OTP should now be in the cache under key "otp:testuser@email.com"
        stored_otp = cache.get(f"otp:{self.email}")
        self.assertIsNotNone(stored_otp)
        self.assertEqual(len(stored_otp), 6)  # Must be exactly 6 digits
        self.assertTrue(stored_otp.isdigit())  # Must be all numbers

    def test_celery_tasks_are_called(self, mock_audit, mock_email):
        '''
        Test: When OTP is requested, both Celery tasks should be triggered.
        '''
        self.client.post(self.url, {"email": self.email})

        # Both tasks should have been called exactly once
        mock_email.assert_called_once()
        mock_audit.assert_called_once()

    def test_invalid_email_returns_400(self, mock_audit, mock_email):
        #Test: Sending a non-email string should return 400 Bad Request.
        
        response = self.client.post(self.url, {"email": "not-an-email"})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_missing_email_returns_400(self, mock_audit, mock_email):
        #Test: Sending an empty body should return 400 Bad Request.
        
        response = self.client.post(self.url, {})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_email_rate_limit_triggers_429(self, mock_audit, mock_email):
        '''
        Test: Making 4 requests with the same email should trigger 429 on the 4th.
        Rate limit is: max 3 per email per 10 minutes.
        '''
        # First 3 requests should succeed
        for i in range(3):
            response = self.client.post(self.url, {"email": self.email})
            self.assertEqual(response.status_code, status.HTTP_202_ACCEPTED,
                             msg=f"Request {i+1} should succeed but got {response.status_code}")

        # 4th request should be blocked
        response = self.client.post(self.url, {"email": self.email})
        self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

        # Response should include helpful error and retry_after
        self.assertIn("error", response.data)
        self.assertIn("retry_after", response.data)


    def test_rate_limited_response_has_retry_after(self, mock_audit, mock_email):
        '''
        Test: The 429 response must include retry_after (seconds to wait).
        '''
        # Hit the rate limit
        for _ in range(4):
            self.client.post(self.url, {"email": self.email})

        response = self.client.post(self.url, {"email": self.email})
        self.assertEqual(response.status_code, status.HTTP_429_TOO_MANY_REQUESTS)
        self.assertIn("retry_after", response.data)
        self.assertIsInstance(response.data["retry_after"], int)


@override_settings(CACHES=CACHE_OVERRIDE)
@patch("apps.accounts.views.send_otp_email.delay")
@patch("apps.accounts.views.write_audit_log.delay")
class OTPVerifyTests(APITestCase):
    
    #Tests for POST /api/v1/auth/otp/verify

    def setUp(self):
        "Runs before every test. Clears cache and sets up URLs."
        cache.clear()
        self.email = "verifyuser@email.com"
        self.request_url = reverse("otp-request")
        self.verify_url = reverse("otp-verify")

    def _request_otp(self, mock_audit, mock_email):
        "Helper: Request an OTP and return the OTP value from cache."
        self.client.post(self.request_url, {"email": self.email})
        otp = cache.get(f"otp:{self.email}")
        return otp

    def test_correct_otp_returns_200_with_tokens(self, mock_audit, mock_email):
        '''
        Test: Verifying the correct OTP should return 200 with JWT tokens.
        This is the full happy path for the whole OTP flow.
        '''
        otp = self._request_otp(mock_audit, mock_email)

        response = self.client.post(
            self.verify_url,
            {"email": self.email, "otp": otp}
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        # JWT tokens should be in the response
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)
        self.assertIn("email", response.data)
        self.assertEqual(response.data["email"], self.email)

    def test_otp_is_one_time_use(self, mock_audit, mock_email):
        """
        To Test: Using the same OTP twice should fail on the second attempt.
        OTPs must be deleted from Redis after successful use.
        """
        otp = self._request_otp(mock_audit, mock_email)

        # First verify — should succeed
        response1 = self.client.post(
            self.verify_url,
            {"email": self.email, "otp": otp}
        )
        self.assertEqual(response1.status_code, status.HTTP_200_OK)

        # Second verify with same OTP — should fail (OTP was deleted)
        response2 = self.client.post(
            self.verify_url,
            {"email": self.email, "otp": otp}
        )
        self.assertEqual(response2.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("error", response2.data)

    def test_wrong_otp_returns_400_with_remaining_attempts(self, mock_audit, mock_email):
        #Test: A wrong OTP should return 400 and show remaining attempts.

        self._request_otp(mock_audit, mock_email)

        response = self.client.post(
            self.verify_url,
            {"email": self.email, "otp": "000000"}  # Deliberately wrong
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("error", response.data)
        # The error message should mention remaining attempts
        self.assertIn("remaining", response.data["error"])

    def test_lockout_after_5_failed_attempts_returns_423(self, mock_audit, mock_email):
        #Test: After 5 wrong OTPs, the account should be locked (423).

        self._request_otp(mock_audit, mock_email)

        # Make 5 wrong attempts
        for i in range(5):
            response = self.client.post(
                self.verify_url,
                {"email": self.email, "otp": "000000"}
            )

        # The last response (5th failure) should be 423 Locked
        self.assertEqual(response.status_code, status.HTTP_423_LOCKED)

    def test_locked_account_returns_retry_after(self, mock_audit, mock_email):
        #Test: The 423 response should include retry_after (unlock ETA in seconds).

        self._request_otp(mock_audit, mock_email)

        # Trigger lockout
        for _ in range(5):
            self.client.post(
                self.verify_url,
                {"email": self.email, "otp": "000000"}
            )

        # Try again — should be locked
        response = self.client.post(
            self.verify_url,
            {"email": self.email, "otp": "000000"}
        )
        self.assertEqual(response.status_code, status.HTTP_423_LOCKED)
        self.assertIn("retry_after", response.data)
        # retry_after should be a positive number of seconds
        self.assertGreater(response.data["retry_after"], 0)

    def test_expired_or_missing_otp_returns_400(self, mock_audit, mock_email):
        #Test: Trying to verify without requesting an OTP first should return 400.

        response = self.client.post(
            self.verify_url,
            {"email": "nootp@email.com", "otp": "123456"}
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("error", response.data)

    def test_otp_wrong_format_returns_400(self, mock_audit, mock_email):
        #Test: OTP that's not 6 digits should fail validation.

        response = self.client.post(
            self.verify_url,
            {"email": self.email, "otp": "12"}  # Too short
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_user_is_created_on_first_successful_verify(self, mock_audit, mock_email):
        #Test: A new user should be created in the database when OTP is verified.

        from django.contrib.auth.models import User

        otp = self._request_otp(mock_audit, mock_email)

        # User should not exist before verify
        self.assertFalse(User.objects.filter(email=self.email).exists())

        # Verify OTP
        self.client.post(
            self.verify_url,
            {"email": self.email, "otp": otp}
        )

        # User should now exist
        self.assertTrue(User.objects.filter(email=self.email).exists())

    def test_existing_user_is_not_duplicated(self, mock_audit, mock_email):
        '''
        For Test: Verifying OTP again with same email should reuse existing user, not create duplicate.
        '''
        from django.contrib.auth.models import User

        # First login — creates user
        otp = self._request_otp(mock_audit, mock_email)
        self.client.post(self.verify_url, {"email": self.email, "otp": otp})

        # Second login with same email
        cache.clear()
        self.client.post(self.request_url, {"email": self.email})
        otp2 = cache.get(f"otp:{self.email}")
        self.client.post(self.verify_url, {"email": self.email, "otp": otp2})

        # Should still only be 1 user with this email
        self.assertEqual(User.objects.filter(email=self.email).count(), 1)