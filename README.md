# AWS Cloud Storage — FastAPI + PostgreSQL + Redis + S3(MinIO)

A personal file storage application:
- registration / authentication (JWT, access+refresh)
- refresh tokens and sessions are stored in **Redis**
- user and file metadata — in **PostgreSQL**
- the files themselves — in **S3-compatible storage**. Locally, free
  **MinIO** is used (S3 API without real AWS and without any cost). Switching to real
  AWS S3 is done by editing `.env` — no code changes needed (see below)
- frontend — **Jinja2** templates, served by the same FastAPI application
  (no separate frontend server/bundler)
- all I/O (DB, Redis, S3) is fully **asynchronous** (asyncpg, redis.asyncio, aioboto3)

## Stack

FastAPI · SQLAlchemy 2.0 (async) · asyncpg · Alembic · Redis · aioboto3 · MinIO ·
Jinja2 · JWT (python-jose) · bcrypt (passlib)

## Quick start (fully free, local)

Only Docker and Docker Compose are required.

```bash
# 1. copy the example config (already done, but just in case)
cp .env.example .env

# 2. bring up the whole stack
docker compose up --build
```

What happens:
- `postgres`, `redis`, `minio` start up
- `backend` waits for them to be ready, applies Alembic migrations (`alembic upgrade head`)
  and starts FastAPI via `uvicorn`
- on startup, backend creates the bucket in MinIO if it doesn't exist yet

Open in your browser:
- **http://localhost:8000** — the application itself (redirects to `/login`)
- **http://localhost:9001** — MinIO web console (login/password — `S3_ACCESS_KEY`/`S3_SECRET_KEY` from `.env`, defaults to `minioadmin`/`minioadmin`), you can visually inspect uploaded files
- **http://localhost:8000/docs** — automatic Swagger API documentation

## How to use

1. `/register` — create an account (email + password)
2. `/login` — log in (access/refresh tokens are set as HttpOnly cookies)
3. `/dashboard` — personal dashboard:
   - upload a file
   - view a list of all your files
   - download (a temporary presigned S3/MinIO link is generated,
     the backend itself does not proxy file bytes)

## Project structure

```
aws-cloud-storage/
├── app/
│   ├── main.py                 # FastAPI application, HTML pages
│   ├── core/                   # config, JWT/passwords, Redis client
│   ├── api/v1/{auth,files}.py  # REST endpoints
│   ├── models/                 # SQLAlchemy models (User, File)
│   ├── schemas/                # Pydantic schemas
│   ├── crud/                   # DB operations
│   ├── services/                # auth_service, s3_service (aioboto3)
│   ├── db/                     # engine/session
│   ├── templates/               # Jinja2: base/register/login/dashboard
│   └── static/                  # css/js
├── alembic/                     # DB migrations
├── alembic.ini
├── requirements.txt
├── Dockerfile
├── .dockerignore
├── docker-compose.yml
├── .env.example
└── .env
```

## Switching from MinIO to real AWS S3

The code (`app/services/s3_service.py`) is written so that moving to real
AWS S3 only requires changing variables in `.env` — the code itself stays untouched:

```env
# Local (free, MinIO)
S3_ENDPOINT_URL=http://minio:9000
S3_PUBLIC_ENDPOINT_URL=http://localhost:9000
S3_ACCESS_KEY=minioadmin
S3_SECRET_KEY=minioadmin

# Real AWS
S3_ENDPOINT_URL=
S3_PUBLIC_ENDPOINT_URL=
S3_ACCESS_KEY=<AWS_ACCESS_KEY_ID>
S3_SECRET_KEY=<AWS_SECRET_ACCESS_KEY>
S3_BUCKET_NAME=<real bucket>
S3_REGION=eu-central-1
```

`S3_ENDPOINT_URL` — the address the backend uses to reach the storage
from within the docker network. `S3_PUBLIC_ENDPOINT_URL` — the address that ends up in the
presigned link and is opened by the user's browser (for real AWS both
fields are simply left empty, and aioboto3 talks to `s3.amazonaws.com` directly).

## Useful commands

```bash
# Backend logs
docker compose logs -f backend

# Create a new migration after changing models
docker compose exec backend alembic revision --autogenerate -m "description"
docker compose exec backend alembic upgrade head

# Stop and remove containers (data in volumes is preserved)
docker compose down

# Stop and fully wipe data (DB + files in MinIO)
docker compose down -v
```

## Security (what's already covered)

- passwords are stored only as a bcrypt hash
- the access token is short-lived (15 min by default), sent via an HttpOnly cookie
- the refresh token is not only a JWT — it's also validated against Redis (key
  `refresh:{user_id}:{jti}`), which enables real logout and token
  rotation (a used refresh token is deleted from Redis immediately)
- downloading a file is restricted to its owner (`owner_id` check in the DB); the file
  is served directly from S3/MinIO via a temporary presigned link, not through the backend

## Possible next steps (out of scope for the current requirements)

- rate limiting on login via Redis (brute-force protection)
- background file processing (antivirus scan, thumbnails) — this is where
  RabbitMQ/Celery would fit in as a separate task queue, unrelated to authentication
- actually deploying the backend to AWS (ECS/EC2) and the DB to RDS — intentionally
  not done right now; only S3-compatible storage is used (via MinIO locally)

## Author
Yuriy — [GitHub](https://github.com/yurii-kryvyk)