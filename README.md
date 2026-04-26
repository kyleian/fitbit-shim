# fitbit-shim

A lightweight self-hosted API that sits between your Gemini-powered macro calculator and Fitbit.

- **Persists every food log** in PostgreSQL — your data lives here regardless of Fitbit availability.
- **Uploads to Fitbit** automatically via the [Fitbit Web API](https://dev.fitbit.com/build/reference/web-api/nutrition/).
- **Retries failed uploads** with exponential backoff (no data is lost if Fitbit is down or rate-limits you).
- **Standards-aligned storage** — food log schema follows [Open mHealth nutrition descriptors](https://www.openmhealth.org/documentation/#/schema-docs/schema-library/schemas/omh_food-type) for portability.

---

## Architecture

```
Gemini app
    │  POST /users/{id}/food-logs
    ▼
fitbit-shim API  ──► PostgreSQL  (canonical store)
    │
    └──► UploadJob (pending)
              │
              ▼ (worker polls every 30 s)
         Fitbit Web API
              │  success → job.status = success, fitbit_log_id saved
              │  failure → retry with backoff (up to 5 times)
              └──  dead  → manual /retry endpoint available
```

## Quick start

### 1. Register a Fitbit app

Go to <https://dev.fitbit.com/apps/new> and create an app:
- **OAuth 2.0 Application Type**: Personal
- **Callback URL**: `http://localhost:8000/auth/fitbit/callback`
- **Default Access Type**: Read & Write
- Grant the **Nutrition** scope.

Note your **Client ID** and **Client Secret**.

### 2. Configure

```bash
cp .env.example .env
# Edit .env — fill in FITBIT_CLIENT_ID, FITBIT_CLIENT_SECRET, SECRET_KEY
```

### 3. Run

```bash
docker compose up --build
```

The API is available at <http://localhost:8000>.  
Interactive docs: <http://localhost:8000/docs>

---

## API overview

### Auth

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/auth/fitbit/login` | Redirect browser here to start OAuth flow |
| `GET` | `/auth/fitbit/callback` | OAuth callback — returns `user_id` |

### Nutrition (food logs)

| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/users/{user_id}/food-logs` | Save a food log and enqueue upload |
| `GET` | `/users/{user_id}/food-logs` | List all saved logs |
| `GET` | `/users/{user_id}/food-logs/{log_id}` | Get a single log |
| `DELETE` | `/users/{user_id}/food-logs/{log_id}` | Delete a log |

**Example POST body** (Gemini output → paste straight in):

```json
{
  "log_date": "2026-04-26",
  "meal_type": "lunch",
  "food_name": "Grilled chicken breast",
  "serving_amount": 1,
  "serving_unit": "serving",
  "calories": 320,
  "protein_g": 42,
  "carbs_g": 0,
  "fat_g": 8,
  "source": "gemini",
  "extra": { "gemini_session_id": "abc123" }
}
```

### Upload jobs

| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/users/{user_id}/upload-jobs` | List all upload jobs |
| `GET` | `/users/{user_id}/upload-jobs/dead` | List jobs that exhausted retries |
| `GET` | `/users/{user_id}/upload-jobs/{job_id}` | Single job detail |
| `POST` | `/users/{user_id}/upload-jobs/{job_id}/retry` | Manually trigger a retry |

---

## Job lifecycle

```
pending → running → success
                 ↘ failed → (backoff) → running → ...
                                                 ↘ dead (5 retries exhausted)
```

Dead jobs can be manually retried via the `/retry` endpoint.

---

## Environment variables

| Variable | Default | Description |
|----------|---------|-------------|
| `FITBIT_CLIENT_ID` | — | **Required** |
| `FITBIT_CLIENT_SECRET` | — | **Required** |
| `FITBIT_REDIRECT_URI` | `http://localhost:8000/auth/fitbit/callback` | Must match Fitbit app config |
| `DATABASE_URL` | `postgresql+asyncpg://fitbit:fitbit@db:5432/fitbit_shim` | |
| `SECRET_KEY` | `changeme-in-production` | Used for session signing |
| `WORKER_POLL_INTERVAL_SECONDS` | `30` | How often the retry worker runs |
| `UPLOAD_MAX_RETRIES` | `5` | Times to retry before marking a job dead |
| `UPLOAD_RETRY_BACKOFF_BASE` | `2` | Exponential backoff base in seconds (2^n) |

---

## Data standard

Internal food log storage follows the **Open mHealth** `omh:food-type` and `omh:nutrition-consumed` schemas.  
This makes it trivial to export to other fitness platforms or FHIR-compatible systems in the future.

When uploading to Fitbit the fields are translated to the [Fitbit Nutrition API](https://dev.fitbit.com/build/reference/web-api/nutrition/create-food-log/) format.  
Any extra fields from Gemini are preserved in `raw_payload` (JSON column) and are never discarded.