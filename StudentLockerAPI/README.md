# Student Locker API

A versioned REST API for managing school lockers and the items stored in them. A locker can be assigned to a student and a location; items can optionally be linked to a locker.

## Stage 1: Ideation and scope

Schools need a simple way to track which student uses each locker, where the locker is located, and which belongings are recorded inside it. This API keeps locker assignments and item records together so staff can create, find, update, and remove those records through a consistent HTTP interface.

- **Primary resource:** Lockers
- **Locker fields:** `id`, `locker_number` (unique), `student_name` (optional), `location`, `created_at`, and `updated_at`
- **Related resource:** Items, with `id`, `name`, `description` (optional), `locker_id` (optional), and `created_at`
- **Planned CRUD endpoints:** `POST /api/v1/lockers`, `GET /api/v1/lockers` and `GET /api/v1/lockers/{locker_id}`, `PUT /api/v1/lockers/{locker_id}`, and `DELETE /api/v1/lockers/{locker_id}`. Items have the same CRUD pattern under `/api/v1/items`.
- **Technology:** Python with FastAPI, SQLite, and FastAPI-generated OpenAPI/Swagger documentation.

## Architecture

```text
Client (browser, Postman, or application)
                    |
                    v
          FastAPI REST API
                    |
                    v
             SQLite database
```

## Requirements and setup

Requires Python 3.10 or later.

After cloning the project, open PowerShell in its folder. Replace `<repository-url>` with the clone URL provided by your instructor:

```powershell
git clone <repository-url>
cd StudentLockerAPI
```

Then create the environment, install dependencies, and start the API:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
uvicorn app.main:app --reload
```

The API listens at `http://127.0.0.1:8000`. SQLite creates `student_lockers.db` in the current directory when the service starts.

## API reference

Interactive Swagger UI: `http://127.0.0.1:8000/docs`  
OpenAPI JSON specification: `http://127.0.0.1:8000/openapi.json`

The generated OpenAPI specification documents every route, HTTP method, path parameter, request schema, success response schema, and documented error response schema. FastAPI's validation error (`422`) schema is included automatically.

All API routes are prefixed with `/api/v1`.

| Resource | Method | Endpoint | Success |
|---|---|---|---|
| Lockers | GET | `/api/v1/lockers` | `200` list |
| Lockers | POST | `/api/v1/lockers` | `201` created locker |
| Locker | GET | `/api/v1/lockers/{locker_id}` | `200` locker |
| Locker | PUT | `/api/v1/lockers/{locker_id}` | `200` updated locker |
| Locker | DELETE | `/api/v1/lockers/{locker_id}` | `204` no content |
| Items | GET | `/api/v1/items` | `200` list |
| Items | POST | `/api/v1/items` | `201` created item |
| Item | GET | `/api/v1/items/{item_id}` | `200` item |
| Item | PUT | `/api/v1/items/{item_id}` | `200` updated item |
| Item | DELETE | `/api/v1/items/{item_id}` | `204` no content |

### Request and response examples

Create a locker:

```http
POST /api/v1/lockers
Content-Type: application/json
```

```json
{
  "locker_number": "A-101",
  "student_name": "Taylor",
  "location": "North Hall"
}
```

The response is `201 Created` and includes the assigned `id`, `created_at`, and `updated_at`:

```json
{
  "id": 1,
  "locker_number": "A-101",
  "student_name": "Taylor",
  "location": "North Hall",
  "created_at": "2026-01-15T10:30:00",
  "updated_at": "2026-01-15T10:30:00"
}
```

Create an item, optionally assigning it to an existing locker:

```json
{
  "name": "Science notebook",
  "description": "Blue cover",
  "locker_id": 1
}
```

`student_name` may be `null` or omitted. `description` and `locker_id` may also be `null` or omitted. Locker numbers are unique. PUT replaces all writable fields on the resource; required fields must be supplied.

### Errors

- `404 Not Found`: requested locker/item does not exist, or an item references a locker that does not exist. Body: `{"detail":"Locker not found"}` (or the corresponding item message).
- `409 Conflict`: a locker number is already in use. Body: `{"detail":"Locker number already exists"}`.
- `422 Unprocessable Entity`: request data is missing, invalid, or outside field constraints. FastAPI returns a JSON `detail` array identifying validation errors.
- `204 No Content`: successful deletion; the response has no body.

## Design choices

- Plural resource paths and HTTP verbs express CRUD operations consistently.
- `/api/v1` makes future API versions possible without breaking existing clients.
- SQLite keeps local setup simple. Foreign keys maintain the item-to-locker relationship, and deleting a locker deletes its assigned items.
- FastAPI generates the OpenAPI specification and interactive Swagger documentation directly from the route and schema definitions.
- Locker numbers are unique. Student names are optional so lockers can be recorded before assignment.

## Tests

```powershell
python -m pytest
```

The suite has two layers: **unit tests** (`tests/test_unit.py`: schema validation, models, configuration) and **integration tests** (`tests/test_api.py`: locker and item CRUD, assignments, duplicate locker numbers, missing resources, invalid input, OpenAPI contract, and `/health`).

## CI/CD pipeline

### Chosen tools

| Concern | Choice | Why |
|---|---|---|
| Source hosting | GitHub | Repository and CI live in one place |
| CI/CD platform | **GitHub Actions** | Built into GitHub; config is a single YAML file |
| Artifact | **Docker image** in GitHub Container Registry (GHCR) | Same image runs locally, in CI and in production |
| Deployment target | **Render** (image-backed Web Service) | Free tier, pulls images from a registry, supports deploy hooks |

Pipeline file: `.github/workflows/ci-cd.yml`

### What the pipeline does

```text
Push to feature/*  ->  Test  ->  Build image  ->  Smoke-test  ->  Save image artifact        (CI only)
Push to main       ->  Test  ->  Build image  ->  Smoke-test  ->  Push to GHCR
                       ->  Trigger Render deploy  ->  Health check (new SHA must be live)   (CI + CD)
Pull request       ->  Test  ->  Build image  ->  Smoke-test                                 (no deploy)
```

1. **Trigger** - runs on pushes to `main` and `feature/**`, on pull requests to `main`, or manually.
2. **Test** - installs dependencies and runs `python -m pytest -v`: unit tests (`tests/test_unit.py`) and integration tests that call the real endpoints (`tests/test_api.py`). If any test fails, the pipeline stops and nothing is built or deployed.
3. **Build** - builds the Docker image (`linux/amd64`), stamping the commit SHA into it as `APP_VERSION`.
4. **Smoke test** - starts the container and polls `GET /health` to prove it boots.
5. **Artifact** - the image is uploaded as a downloadable workflow artifact (all branches). On `main` it is also pushed to GHCR as `:<commit-sha>` and `:latest`.
6. **Gate** - the deploy job runs only for pushes (or manual runs) on `main`, and only after test and build succeeded.
7. **Deploy** - calls Render's deploy hook with the exact image tag `:<commit-sha>`.
8. **Verify** - polls `https://<your-app>/health` (up to 10 minutes) until it returns `"status":"ok"` **and** reports the commit SHA that was just pushed. An older version still answering will not pass, and the job fails if the new version never comes up.

### Manually triggering the pipeline

- **From GitHub:** Actions tab -> **CI/CD** -> **Run workflow** -> choose a branch -> Run. (Only `main` deploys.)
- **From git:** push an empty commit: `git commit --allow-empty -m "Trigger pipeline" && git push`.

### One-time setup

1. Push this project to a GitHub repository (default branch `main`).
2. Run the workflow once on `main` so the image is published to GHCR. Then open the repo's **Packages** -> the image -> **Package settings** -> set visibility to **Public** (so Render can pull it without credentials).
3. In Render: **New -> Web Service -> Existing Image**, enter `ghcr.io/<your-github-user>/<repo-name-lowercase>:latest`. Set the **Health Check Path** to `/health`.
4. In Render: service **Settings -> Deploy Hook**, copy the URL.
5. In GitHub: **Settings -> Secrets and variables -> Actions** add:
   - `RENDER_DEPLOY_HOOK_URL` - the deploy hook URL from step 4
   - `APP_URL` - your service URL with no trailing slash, e.g. `https://student-locker-api.onrender.com`
6. (Optional) **Settings -> Environments -> production**: add required reviewers if you want a manual approval before each deploy.

> **Note:** Render's free tier has an ephemeral filesystem, so the SQLite file resets on each deploy. That is fine for the activity. For persistent data, attach a Render disk mounted at `/data` or set `DATABASE_URL` to a hosted database.

### Configuration

| Variable | Purpose | Default |
|---|---|---|
| `DATABASE_URL` | SQLAlchemy database URL | `sqlite:///./student_lockers.db` (the Docker image uses `sqlite:////data/student_lockers.db`) |
| `APP_VERSION` | Build identifier returned by `/health` | `dev` (CI sets it to the commit SHA) |
| `PORT` | Port the container listens on | `8000` (Render sets this) |

### Health check

`GET /health` returns `200 {"status":"ok","version":"<commit-sha>"}` after confirming the database answers a query, or `503` if it does not.

### Run with Docker locally

```powershell
docker build -t student-locker-api .
docker run --rm -p 8000:8000 student-locker-api
curl http://localhost:8000/health
```

### Demo script (live demonstration)

1. Open the Actions tab and the live `/docs` page side by side.
2. Make a small visible change, e.g. edit `description=` in `create_app` in `app/main.py`.
3. `git add . && git commit -m "Update API description" && git push origin main`
4. Watch **Test -> Build image -> Deploy to Render** turn green, including the health-check log lines showing the new SHA.
5. Refresh `/docs` to show the change live. Optionally first push a deliberately failing test on a `feature/*` branch to show the pipeline stopping before build/deploy.
