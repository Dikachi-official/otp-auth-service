from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import status
from django.contrib.auth.models import User
from rest_framework_simplejwt.tokens import RefreshToken
from apps.audit.models import AuditLog

CACHE_OVERRIDE = {
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    }
}


@override_settings(CACHES=CACHE_OVERRIDE)
class AuditLogTests(APITestCase):
    #Tests for GET /api/v1/audit/logs

    def setUp(self):
        #Create a test user and get a JWT token for authenticated requests.
        self.url = reverse("audit-logs")

        # Create a test user
        self.user = User.objects.create_user(
            username="audituser",
            email="audit@example.com",
            password="testpass123"
        )

        # Get a real JWT token for this user
        refresh = RefreshToken.for_user(self.user)
        self.access_token = str(refresh.access_token)

        # Create some sample audit log entries in the database
        AuditLog.objects.create(
            event="OTP_REQUESTED",
            email="alice@example.com",
            ip_address="192.168.1.1",
            user_agent="TestBrowser/1.0",
            metadata={"otp_sent": True},
        )
        AuditLog.objects.create(
            event="OTP_VERIFIED",
            email="bob@example.com",
            ip_address="10.0.0.1",
            user_agent="TestBrowser/2.0",
            metadata={"user_id": 1},
        )
        AuditLog.objects.create(
            event="OTP_FAILED",
            email="alice@example.com",
            ip_address="192.168.1.1",
            user_agent="TestBrowser/1.0",
            metadata={"fail_count": 1},
        )

    def _auth_header(self):
        'Helper: returns the Authorization header dict.'
        return {"HTTP_AUTHORIZATION": f"Bearer {self.access_token}"}

    def test_unauthenticated_request_returns_401(self):
        #On Test: Without a JWT token, the audit log endpoint should return 401.
        
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_authenticated_request_returns_200(self):
        # For test: With a valid JWT token, should return 200 with audit log data.
        
        response = self.client.get(self.url, **self._auth_header())
        self.assertEqual(response.status_code, status.HTTP_200_OK)


    def test_response_is_paginated(self):

        #Test: Response should have pagination fields (count, results, next, previous).

        response = self.client.get(self.url, **self._auth_header())
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("count", response.data)
        self.assertIn("results", response.data)
        self.assertIn("next", response.data)
        self.assertIn("previous", response.data)


    def test_returns_all_logs_by_default(self):
        
        #on test: Without filters, should return all 3 audit log entries we created.

        response = self.client.get(self.url, **self._auth_header())
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 3)


    def test_filter_by_email(self):
        '''
        Test: ?email=alice should return only Alice's 2 audit logs.
        '''
        response = self.client.get(
            self.url + "?email=alice@example.com",
            **self._auth_header()
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 2)
        for entry in response.data["results"]:
            self.assertIn("alice", entry["email"])

    def test_filter_by_event(self):

        #Test: event=OTP_VERIFIED should return only the 1 verified event.
        
        response = self.client.get(
            self.url + "?event=OTP_VERIFIED",
            **self._auth_header()
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["event"], "OTP_VERIFIED")


    def test_results_are_ordered_newest_first(self):
        # During test: The most recently created log should appear first in results.
        
        response = self.client.get(self.url, **self._auth_header())
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        results = response.data["results"]
        if len(results) >= 2:
            # created_at of first result should be >= second result
            first_date = results[0]["created_at"]
            second_date = results[1]["created_at"]
            self.assertGreaterEqual(first_date, second_date)


    def test_audit_log_fields_are_present(self):
        # Each audit log entry should have all required fields.
        
        response = self.client.get(self.url, **self._auth_header())
        self.assertEqual(response.status_code, status.HTTP_200_OK)

        first_result = response.data["results"][0]
        required_fields = ["id", "event", "email", "ip_address", "user_agent", "metadata", "created_at"]
        for field in required_fields:
            self.assertIn(field, first_result, msg=f"Missing field: {field}")