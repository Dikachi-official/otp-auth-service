from django.db import models


# Create your models here.

class AuditLog(models.Model):
    # Event types as constants
    OTP_REQUESTED = "OTP_REQUESTED"
    OTP_VERIFIED = "OTP_VERIFIED"
    OTP_FAILED = "OTP_FAILED"
    OTP_LOCKED = "OTP_LOCKED"
    OTP_RATE_LIMITED = "OTP_RATE_LIMITED"

    EVENT_CHOICES = [
        (OTP_REQUESTED, "OTP Requested"),
        (OTP_VERIFIED, "OTP Verified"),
        (OTP_FAILED, "OTP Failed"),
        (OTP_LOCKED, "OTP Locked"),
        (OTP_RATE_LIMITED, "OTP Rate Limited"),
    ]

    event = models.CharField(max_length=50, choices=EVENT_CHOICES)
    email = models.EmailField()
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.TextField(blank=True)
    metadata = models.JSONField(default=dict)  # Extra info stored as JSON
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]  # Newest first by default
        verbose_name = "Audit Log"
        verbose_name_plural = "Audit Logs"

    def __str__(self):
        return f"{self.event} - {self.email} at {self.created_at}"
