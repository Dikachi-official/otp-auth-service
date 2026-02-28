from django.shortcuts import render
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework_simplejwt.tokens import RefreshToken

from .serializers import (
    OTPRequestSerializer,
    OTPVerifySerializer,
    OTPRequestResponseSerializer,
    OTPVerifyResponseSerializer,
    ErrorResponseSerializer,
)
from .services import (generate_otp,
    store_otp,
    get_otp,
    delete_otp,
    check_email_rate_limit,
    check_ip_rate_limit,
    check_lockout,
    record_failed_attempt,
    clear_failed_attempts,
    get_or_create_user,
)
from .tasks import send_otp_email, write_audit_log
from .drf_spectacular_schemas import otp_request_schema, otp_verify_schema

# Create your views here.
def get_client_ip(request):
    "Will extract real IP from request headers"
    x_forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded:
        return x_forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "0.0.0.0")


class OTPRequestView(APIView):
    permission_classes = [AllowAny]  # No login needed to request an OTP
    
    @otp_request_schema
    def post(self, request):
        serializer = OTPRequestSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        email = serializer.validated_data["email"]
        ip = get_client_ip(request)
        user_agent = request.META.get("HTTP_USER_AGENT", "")

        # Check IP rate limit first 
        ip_allowed, ip_retry = check_ip_rate_limit(ip)
        if not ip_allowed:
            return Response(
                {"error": "Too many OTP requests from this IP address", "retry_after": ip_retry},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        # Check email rate limit
        email_allowed, email_retry = check_email_rate_limit(email)
        if not email_allowed:
            # Log the blocked attempt
            write_audit_log.delay(
                "OTP_RATE_LIMITED", email, ip, user_agent, {"reason": "email_rate_limit"}
            )
            return Response(
                {"error": "Too many OTP requests for this email", "retry_after": email_retry},
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )

        # Generate and store OTP
        otp = generate_otp()
        store_otp(email, otp)

        # Enqueue background tasks (non-blocking)
        send_otp_email.delay(email, otp)  # Send email in background
        write_audit_log.delay(
            "OTP_REQUESTED", email, ip, user_agent, {"otp_sent": True}
        )

        return Response(
            {"message": "OTP sent to your email", "expires_in_seconds": 300},
            status=status.HTTP_202_ACCEPTED,
        )


class OTPVerifyView(APIView):
    permission_classes = [AllowAny]
    
    @otp_verify_schema
    def post(self, request):
        serializer = OTPVerifySerializer(data=request.data)
        if not serializer.is_valid():
            return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

        email = serializer.validated_data["email"]
        otp_input = serializer.validated_data["otp"]
        ip = get_client_ip(request)
        user_agent = request.META.get("HTTP_USER_AGENT", "")

        # Check if locked out
        is_locked, unlock_eta = check_lockout(email)
        if is_locked:
            write_audit_log.delay(
                "OTP_LOCKED", email, ip, user_agent, {"unlock_in": unlock_eta}
            )
            return Response(
                {
                    "error": "Account locked due to too many failed attempts",
                    "retry_after": unlock_eta,
                },
                status=status.HTTP_423_LOCKED,
            )

        # Retrieve stored OTP
        stored_otp = get_otp(email)

        if stored_otp is None:
            return Response(
                {"error": "OTP expired or not found. Please request a new one."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Check if OTP matches
        if otp_input != stored_otp:
            # Wrong OTP — record failure
            fail_count = record_failed_attempt(email)
            remaining = max(0, 5 - fail_count)

            write_audit_log.delay(
                "OTP_FAILED", email, ip, user_agent, {"fail_count": fail_count}
            )

            if fail_count >= 5:
                _, unlock_eta = check_lockout(email)
                return Response(
                    {
                        "error": "Too many failed attempts. Account locked.",
                        "retry_after": unlock_eta,
                    },
                    status=status.HTTP_423_LOCKED,
                )

            return Response(
                {"error": f"Invalid OTP. {remaining} attempt(s) remaining."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # OTP is correct
        delete_otp(email)            # One-time use: delete from Redis
        clear_failed_attempts(email) # Reset failure counter

        # Create/get user
        user = get_or_create_user(email)

        # Generate JWT tokens
        refresh = RefreshToken.for_user(user)
        tokens = {
            "access": str(refresh.access_token),
            "refresh": str(refresh),
            "email": email,
        }

        # Log success
        write_audit_log.delay("OTP_VERIFIED", email, ip, user_agent, {"user_id": user.id})

        return Response(tokens, status=status.HTTP_200_OK)
