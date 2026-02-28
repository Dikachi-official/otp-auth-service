from config.celery import app
from apps.audit.models import AuditLog


@app.task(name="accounts.send_otp_email")
def send_otp_email(email, otp):
    "So in a real app, this would send an email. But for this assessment, i'll print to console. The Celery worker logs will show this output."
    
    print("=" * 50)
    print(f" OTP EMAIL SENT")
    print(f"   To:  {email}")
    print(f"   OTP: {otp}")
    print(f"   This OTP expires in 5 minutes.")
    print("=" * 50)


@app.task(name="accounts.write_audit_log")
def write_audit_log(event, email, ip, user_agent="", meta=None):
    "This writes an audit log entry to the database asynchronously.Runs in background so the HTTP request doesn't wait for DB write."

    AuditLog.objects.create(
        event=event,
        email=email,
        ip_address=ip,
        user_agent=user_agent,
        metadata=meta or {},
    )
    print(f" AUDIT LOG: event={event}, email={email}, ip={ip}")