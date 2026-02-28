# OTP Authentication Service

A backend email-based One-Time Password (OTP) authentication service built with Django and Django REST Framework.

This service allows users to authenticate without passwords. A user submits their email address, receives a 6-digit OTP, verifies the OTP, and receives JWT access and refresh tokens for authenticated API access.

---

## Overview

This project demonstrates:

- Email-based OTP authentication (no passwords)
- JWT authentication using access and refresh tokens
- Redis-backed OTP storage and rate limiting
- Background processing with Celery
- PostgreSQL as the primary database
- API documentation with drf-spectacular (Swagger UI)
- Dockerized setup for easy local development

---

## Architecture

- OTPs are generated and stored in Redis with expiration.
- Rate limits are enforced per email and per IP using Redis.
- Email sending and audit logging run asynchronously via Celery.
- JWT tokens are issued using SimpleJWT.
- Audit logs are stored in PostgreSQL.
- The entire stack runs via Docker Compose.

---

## Tech Stack

- Python 3.11
- Django 4.2
- Django REST Framework
- PostgreSQL
- Redis
- Celery
- SimpleJWT
- drf-spectacular (OpenAPI / Swagger)
- Docker & Docker Compose

---

## Getting Started

### Prerequisites

You only need:

- Docker
- Docker Compose

---

### Setup

Clone the repository:

```
git clone https://github.com/Dikachi-official/otp-auth-service
cd Authentication_service
```

Copy the environment file:

```
cp .env.example .env
```

The default `.env` values are preconfigured for local Docker usage.

---

### Run the Application

```
docker compose up --build
```

On first run, Docker will:

- Build the web image
- Start PostgreSQL
- Start Redis
- Run migrations
- Start Celery worker
- Start Django server

---

## Accessing the Application

- API Base URL:  
  http://localhost:8000

- Swagger Documentation:  
  http://localhost:8000/api/docs/


- Django Admin:  
  http://localhost:8000/admin/

---

## API Endpoints

### 1. Request OTP

**POST** `/api/v1/auth/otp/request`

Request body:

```
{
  "email": "user@email.com"
}
```

Response: `202 Accepted`

- OTP is valid for 5 minutes.
- OTP is single-use.

Rate limits:

- Maximum 3 requests per email per 10 minutes
- Maximum 10 requests per IP per hour

If exceeded:

- Returns `429 Too Many Requests`
- Includes `retry_after` (seconds)

---

### 2. Verify OTP

**POST** `/api/v1/auth/otp/verify`

Request body:

```
{
  "email": "user@example.com",
  "otp": "482910"
}

Rules:
- Wrong OTP returns `400 Bad Request`
- After 5 failed attempts, account locks for 15 minutes
- Locked account returns `423 Locked`
- Successful verification deletes the OTP

---

### 3. Audit Logs (Protected)

(GET) `/api/v1/audit/logs`

Requires header:

```
Authorization: Bearer <access_token>
```

Response:

- Paginated (10 per page)
- Ordered by newest first

Supported filters:

```
email
event=OTP_FAILED
from_date=2026-01-01
to_date=2026-12-31
```

---

## How to Test Using Swagger

1. Open:  
   http://localhost:8000/api/docs/

2. Call `POST /api/v1/auth/otp/request`

3. Retrieve the OTP from Celery logs:

   ```
   docker compose logs -f celery_worker
   ```

4. Call `POST /api/v1/auth/otp/verify` with the OTP.

5. Copy the `access` token.

6. Click the **Authorize** button in Swagger.

7. Enter:

   ```
   Bearer <access_token>
   ```

8. You can now access protected endpoints like `/api/v1/audit/logs`.

---

## Running Migrations

```
docker compose exec web python manage.py makemigrations
docker compose exec web python manage.py migrate
```

---

## Running Tests

test files exist inside tests:

```
docker compose exec web python manage.py test
```

---

## Background Services

This project runs multiple services:

- `web` – Django application
- `postgres` – PostgreSQL database
- `redis` – Redis for OTP storage and rate limiting
- `celery_worker` – Background task processing

To check logs:

```
docker compose logs -f
```

To inspect a specific service:

```
docker compose logs -f web
docker compose logs -f celery_worker
```

---

## Notes

- OTP delivery is logged to the Celery worker for local development.
- Real email delivery can be configured via SMTP settings in Django.
- JWT authentication is stateless and suitable for distributed systems.

---

This service demonstrates secure OTP-based authentication with rate limiting, lockout protection, audit logging, and proper API documentation, all containerized.