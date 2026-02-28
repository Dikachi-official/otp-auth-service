import random
import string
import time
from django.core.cache import cache


# Redis Key Helpers
def otp_key(email):
    #The Key where we store the actual OTP value
    return f"otp:{email}"


def email_rate_key(email):
    #Key for counting how many OTP requests this email has made
    return f"rate:email:{email}"

def email_rate_expiry_key(email):
    #Key where we store WHEN the email rate limit expires
    return f"rate:email:{email}:expiry"

def ip_rate_key(ip):
    #key for counting how many OTP requests this IP has made
    return f"rate:ip:{ip}"


def ip_rate_expiry_key(ip):
    "key where we store WHEN the IP rate limit expires"
    return f"rate:ip:{ip}:expiry"

def failed_attempts_key(email):
    "Key for counting wrong OTP attempts"
    return f"failed:{email}"

def failed_attempts_expiry_key(email):
    #The key where we store when the lockout expires "
    return f"failed:{email}:expiry"



# OTP Generation
def generate_otp():
    'Generate a random 6-digit number as a string'
    return "".join(random.choices(string.digits, k=6))



# Helper: Calculate retry_after without .ttl()
def _get_retry_after(expiry_key):
    '''
    To read the stored expiry timestamp and calculate seconds remaining.
    This works with ALL cache backends including LocMemCache (used in tests).
    Returns 0 if no expiry is stored.
    '''
    expiry_timestamp = cache.get(expiry_key)
    if expiry_timestamp is None:
        return 0
    remaining = int(expiry_timestamp - time.time())
    return max(0, remaining)


# Rate Limiting
def check_email_rate_limit(email):
    '''
    Max 3 OTP requests per email per 10 minutes.
    Returns (is_allowed, retry_after_seconds)
    '''
    key = email_rate_key(email)
    expiry_key = email_rate_expiry_key(email)
    count = cache.get(key, 0)

    if count >= 3:
        retry_after = _get_retry_after(expiry_key)
        return False, retry_after

    timeout = 600  # 600 seconds = 10 minutes
    if count == 0:
        # First request: set counter AND store expiry timestamp
        cache.set(key, 1, timeout=timeout)
        cache.set(expiry_key, time.time() + timeout, timeout=timeout)
    else:
        cache.incr(key)

    return True, 0


def check_ip_rate_limit(ip):
    '''
    Max 10 OTP requests per IP per 1 hour.
    Returns (is_allowed, retry_after_seconds)
    '''
    key = ip_rate_key(ip)
    expiry_key = ip_rate_expiry_key(ip)
    count = cache.get(key, 0)

    if count >= 10:
        retry_after = _get_retry_after(expiry_key)
        return False, retry_after

    timeout = 3600  # 3600 seconds = 1 hour
    if count == 0:
        cache.set(key, 1, timeout=timeout)
        cache.set(expiry_key, time.time() + timeout, timeout=timeout)
    else:
        cache.incr(key)

    return True, 0


# OTP Storage
def store_otp(email, otp):
    #Save OTP in Redis with 5-minute TTL
    cache.set(otp_key(email), otp, timeout=300)  # 300 seconds = 5 minutes


def get_otp(email):
    #Retrieve stored OTP from Redis"
    return cache.get(otp_key(email))


def delete_otp(email):
    "Delete OTP after successful use (one-time-use enforcement)"
    cache.delete(otp_key(email))


# Failed Attempts (Lockout)
def check_lockout(email):
    '''
    Check if email is locked out (5 failed attempts in 15 minutes).
    Returns (is_locked, retry_after_seconds)
    '''
    key = failed_attempts_key(email)
    expiry_key = failed_attempts_expiry_key(email)
    count = cache.get(key, 0)

    if count >= 5:
        retry_after = _get_retry_after(expiry_key)
        return True, retry_after

    return False, 0


def record_failed_attempt(email):
    '''
    Record a failed OTP attempt.
    Returns new failure count.
    '''
    key = failed_attempts_key(email)
    expiry_key = failed_attempts_expiry_key(email)
    count = cache.get(key, 0)

    timeout = 900  # 900 seconds = 15 minutes
    if count == 0:
        # First failure: set counter AND store expiry timestamp
        cache.set(key, 1, timeout=timeout)
        cache.set(expiry_key, time.time() + timeout, timeout=timeout)
    else:
        cache.incr(key)

    return cache.get(key, 1)


def clear_failed_attempts(email):
    "Clear failure counter after successful OTP verification"
    cache.delete(failed_attempts_key(email))
    cache.delete(failed_attempts_expiry_key(email))


# User Creation/Update
def get_or_create_user(email):
    '''
    Find existing user by email or create a new one.
    Returns the user object.
    '''
    from django.contrib.auth.models import User

    user = User.objects.filter(email=email).first()

    if not user:
        username = email.split("@")[0]
        base_username = username
        counter = 1
        while User.objects.filter(username=username).exists():
            username = f"{base_username}{counter}"
            counter += 1

        user = User.objects.create_user(
            username=username,
            email=email,
            password=None,
        )

    return user