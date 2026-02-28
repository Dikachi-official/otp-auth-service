from drf_spectacular.utils import extend_schema, OpenApiExample
from .serializers import (
    OTPRequestSerializer,
    OTPVerifySerializer,
    OTPRequestResponseSerializer,
    OTPVerifyResponseSerializer,
    ErrorResponseSerializer,
)



# OTP Request Schema

otp_request_schema = extend_schema(
    summary="Request an OTP",
    description=(
        "Send a 6-digit OTP to the provided email. "
        "Rate limited: max 3 per email per 10 minutes, max 10 per IP per hour."
    ),
    request=OTPRequestSerializer,
    responses={
        202: OTPRequestResponseSerializer,
        400: ErrorResponseSerializer,
        429: ErrorResponseSerializer,
    },
    examples=[
        OpenApiExample(
            "Success",
            value={"message": "OTP sent", "expires_in_seconds": 300},
            response_only=True,
            status_codes=["202"],
        ),
        OpenApiExample(
            "Rate Limited",
            value={"error": "Too many OTP requests for this email", "retry_after": 342},
            response_only=True,
            status_codes=["429"],
        ),
    ],
)



# OTP Verify Schema

otp_verify_schema = extend_schema(
    summary="Verify OTP and get JWT tokens",
    description=(
        "Verify the 6-digit OTP. On success, returns JWT access and refresh tokens. "
        "Max 5 failed attempts per 15 minutes before lockout."
    ),
    request=OTPVerifySerializer,
    responses={
        200: OTPVerifyResponseSerializer,
        400: ErrorResponseSerializer,
        423: ErrorResponseSerializer,
    },
    examples=[
        OpenApiExample(
            "Success",
            value={
                "access": "<access-token>",
                "refresh": "<refresh-token>",
                "email": "user@email.com",
            },
            response_only=True,
            status_codes=["200"],
        ),
        OpenApiExample(
            "Locked Out",
            value={
                "error": "Account locked due to too many failed attempts",
                "retry_after": 600,
            },
            response_only=True,
            status_codes=["423"],
        ),
    ],
)