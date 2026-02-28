from rest_framework import serializers


class OTPRequestSerializer(serializers.Serializer):
    " To Validates the body of the POST at /api/v1/auth/otp/request"
    email = serializers.EmailField(
        help_text="Email address to send the OTP to"
    )


class OTPVerifySerializer(serializers.Serializer):
    "This Validates the body of POST at url /api/v1/auth/otp/verify"
    email = serializers.EmailField(
        help_text="Email address the OTP was sent to"
    )
    otp = serializers.CharField(
        min_length=6,
        max_length=6,
        help_text="6-digit OTP code"
    )



# Response Schemas (for the Swagger documentation)

class OTPRequestResponseSerializer(serializers.Serializer):
    "Shape of successful OTP request response"
    message = serializers.CharField()
    expires_in_seconds = serializers.IntegerField()

class OTPVerifyResponseSerializer(serializers.Serializer):
    "Shape of successful OTP verify response"
    
    access = serializers.CharField(help_text="JWT access token")
    refresh = serializers.CharField(help_text="JWT refresh token")
    email = serializers.EmailField()


class ErrorResponseSerializer(serializers.Serializer):
    "Shape of error responses"
    error = serializers.CharField()
    retry_after = serializers.IntegerField(required=False)