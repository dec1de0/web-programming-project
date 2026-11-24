# BitRate API

BitRate is a small REST API for checking Python code and basic UI design details. You can create projects, run audits, review findings, and see a score report. It is a student project built with Python, FastAPI, Pydantic, PostgreSQL, SQLAlchemy, Alembic and JWT.

The checks use simple rules. The API **does not run submitted Python code**. For design audits, it checks the element details you send in the request.

## What is this project for?

BitRate helps you find simple problems in code or UI elements and track which problems you have fixed. For example, it can find an `eval()` call in Python code or a button without a label. It creates a finding for each problem and shows a score in a report.

This project is a **backend API**, so you use it through Swagger UI at `/docs`. It does not use AI or scan a website from a URL. Data is persisted in PostgreSQL. Its main purpose is to demonstrate a complete REST API with connected resources and useful business rules.

## Run the project

You need Python 3.10 or newer. Run these commands from the project folder.

**Windows PowerShell**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
# Configure PostgreSQL and .env as described below, then:
python -m alembic upgrade head
python -m uvicorn app.main:app --reload
```

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
# Configure PostgreSQL and .env as described below, then:
python -m alembic upgrade head
python -m uvicorn app.main:app --reload
```

### Configure PostgreSQL before starting the backend

Install and start PostgreSQL 17 (or a compatible PostgreSQL installation).
Create a dedicated role and two databases using psql or pgAdmin as an administrator:

```sql
CREATE ROLE bitrate WITH LOGIN PASSWORD 'replace_with_your_password';
CREATE DATABASE bitrate OWNER bitrate;
CREATE DATABASE bitrate_test OWNER bitrate;
```

Copy `.env.example` to `.env` (`cp .env.example .env` on macOS/Linux,
`Copy-Item .env.example .env` in PowerShell), then set your credentials and port:

```dotenv
DATABASE_URL=postgresql+psycopg://bitrate:YOUR_PASSWORD@localhost:5432/bitrate
TEST_DATABASE_URL=postgresql+psycopg://bitrate:YOUR_PASSWORD@localhost:5432/bitrate_test
```

Generate a signing secret once:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Add the result as `JWT_SECRET_KEY=...` in `.env` (at least 32 bytes).
Keep the same secret across restarts; changing it invalidates existing tokens.
Never commit this value. The application refuses to start without it.

URL-encode special characters in passwords. Environment variables override `.env`.
The `.env` file is ignored by Git; commit only `.env.example`.
The app and Alembic load `.env` from the repository root. Run commands from that root.

```bash
python -m alembic upgrade head
python -m alembic current
python -m uvicorn app.main:app --reload
```

Tables are created by migrations, not by `create_all()` on startup.
For a later schema change: `python -m alembic revision --autogenerate -m "description"`,
review the generated migration, then apply it with `upgrade head`.
`downgrade base` drops all application tables: use it only on a disposable database.

Open <http://127.0.0.1:8000/docs> to use Swagger UI. You can also open <http://127.0.0.1:8000/health> to check that the server is running.

## How it works

1. **Register and log in.** Obtain a JWT and authorize Swagger as described below.
2. **Create a project.** Project names must be unique, even if the letter case is different.
3. **Run an audit.** Choose `code` for Python code or `design` for a list of UI elements. The audit creates findings when it detects problems.
4. **Review the findings.** Mark a finding as resolved, or reopen it. The report shows the original score and the score for findings that are still open.

Each project belongs to one user. Users can only list, read, change and delete their own resources.
One project can have many audits, and one audit can have many findings. You can run a new audit without deleting older ones. Deleting a project also deletes its audits and findings.

Data is stored in **PostgreSQL** and remains available after backend restarts.

### Checks and scores

- **Code:** Python syntax errors, calls to `eval` or `exec`, possible hardcoded secrets, and functions longer than 30 lines.
- **Design:** missing labels on interactive elements, text contrast below 4.5:1, font size below 14 px, and provided interactive width or height below 44 px.
- **Score:** starts at 100. Each finding removes points: low = 5, medium = 10, high = 20, critical = 30. The score cannot go below 0.
- **Report:** `initial_score` includes all findings from the audit. `current_score` includes only open findings.

Marking a finding as resolved means that a user says it was fixed. To check the changed code or design again, run a new audit. These checks are for a class project; they are not a full security scan or a visual review of a real web page.

## API endpoints

Public authentication endpoints (without `/api/v1`):

| Method | Path | Result |
|---|---|---|
| POST | `/auth/register` | Create a user (201) |
| POST | `/auth/login` | Return a JWT access token (200) |

Both accept JSON `{"username":"alice","password":"example-password-123"}`.
Usernames have 3–50 ASCII letters/digits/`_`/`.`/`-`, are trimmed and stored lowercase.
Passwords have 8–128 characters, preserve whitespace and are stored as salted Argon2id hashes.
JWTs are signed using HS256 and expire after 30 minutes. Log in again to obtain a new token.

All project, audit, and finding endpoints below start with `/api/v1` and require
`Authorization: Bearer <access_token>`. `/health` and `/docs` remain public.

| Method | Path | What it does |
|---|---|---|
| POST | `/projects` | Create a project |
| GET | `/projects` | List projects; supports `search`, `offset`, and `limit` |
| GET | `/projects/{project_id}` | Get one project |
| PATCH | `/projects/{project_id}` | Change a project's name or description |
| DELETE | `/projects/{project_id}` | Delete a project and its related data |
| POST | `/projects/{project_id}/audits` | Run a code or design audit |
| GET | `/projects/{project_id}/audits` | List audits; supports `kind`, `offset`, and `limit` |
| GET | `/audits/{audit_id}` | Get one audit |
| GET | `/audits/{audit_id}/findings` | List findings; supports `severity`, `status`, `offset`, and `limit` |
| PATCH | `/audits/{audit_id}/findings/{finding_id}` | Resolve or reopen a finding |
| GET | `/audits/{audit_id}/report` | Get scores and finding counts |

List endpoints use `offset=0` and `limit=20` by default. `offset` must be 0 or higher, and `limit` must be between 1 and 100. IDs use the UUID format.

## Try it in Swagger UI

In <http://127.0.0.1:8000/docs>, open an endpoint, click **Try it out**, enter the data, and click **Execute**.

**0. Register and authenticate:**

- Execute `POST /auth/register` with your chosen username and password.
- Execute `POST /auth/login` with the same JSON.
- Copy only the `access_token` value from the response.
- Click **Authorize**, paste the token without the word `Bearer`, apply credentials and close.
- Swagger now attaches the Bearer header to protected requests.

**1. Create a project:** `POST /api/v1/projects`

```json
{"name": "Demo", "description": "My class project"}
```

The response has status **201**. Copy the project's `id` for the next request.

**2. Run a code audit:** `POST /api/v1/projects/{project_id}/audits`

```json
{"kind": "code", "source": "password = 'demo'\neval('2 + 2')"}
```

You can also run a design audit:

```json
{
  "kind": "design",
  "elements": [
    {
      "kind": "button",
      "label": "",
      "text_color": "#777777",
      "background_color": "#777777",
      "font_size": 12,
      "width": 30,
      "height": 30
    }
  ]
}
```

Copy the audit's `id`, then use `GET /api/v1/audits/{audit_id}/findings` to see its findings.

**3. Resolve a finding:** `PATCH /api/v1/audits/{audit_id}/findings/{finding_id}`

```json
{"status": "resolved", "resolution_note": "Removed the eval call"}
```

To reopen it, send `{"status": "open"}`. Use `GET /api/v1/audits/{audit_id}/report` to compare `initial_score` and `current_score`.

### Error responses

- **401:** missing, invalid or expired JWT, or incorrect login credentials. Includes `WWW-Authenticate: Bearer`.
- **422:** invalid input, such as an empty name, a wrong UUID, an unknown audit type, or a missing resolution note. FastAPI returns a `detail` field.
- **404:** a project, audit, or finding does not exist, belongs to another user, or a finding belongs to a different audit.
- **409:** a username or project name is already taken, or a finding already has the requested status.

Authentication errors use `{"detail":"Invalid credentials or access token"}`. Authentication validation errors omit submitted input so passwords are not echoed.

Business errors use this JSON format: `{"error": {"code": "...", "message": "..."}}`.

## Project structure

```text
app/
  main.py                  application lifespan, JWT configuration and database engine
  security.py              Argon2 hashing and JWT signing/verification
  api/routes/              API endpoints
  api/dependencies.py      request session, commit/rollback and authenticated user
  schemas/                 Pydantic request and response models
  services/                business rules and audit checks
  database.py              environment configuration and session factory
  models.py                SQLAlchemy tables and relationships
alembic/                   versioned schema migrations
tests/                     API, database and authentication tests
docs/                     architecture notes and Swagger checklist
```

Routes receive HTTP requests and call services. Services apply the rules and query PostgreSQL through SQLAlchemy sessions. Pydantic checks request data. One error handler turns business errors into HTTP responses.

## Run tests

```bash
python -m pytest -q
```

Tests require TEST_DATABASE_URL pointing to a **separate disposable database ending in `_test`**.
They apply Alembic migrations and erase test data; one test drops and recreates test tables.
Without TEST_DATABASE_URL, database tests are skipped.

The tests cover successful requests, invalid input, conflicts, and deletion of related data. The [Swagger checklist](docs/swagger-checklist.md) gives steps for a manual demo of every endpoint.

## PostgreSQL verification

On 17 November 2026: **7 integration tests passed** against PostgreSQL 17.12.
Alembic upgrade, downgrade/upgrade and schema comparison passed. All 12 operations
were executed in Swagger UI, including validation/conflict/not-found responses.
A real Uvicorn process restart preserved a project, its audit and resolved finding.
See [verification](docs/swagger-checklist.md) and [changed files](docs/database-changes.md).

The local verification used PostgreSQL on `127.0.0.1:55432` and API port `8001`
to avoid existing services. A local ignored `.env` is already configured on this Mac.
To start that installed database again (separate terminal, keep running):

```bash
/opt/homebrew/opt/postgresql@17/bin/postgres -D /opt/homebrew/var/postgresql@17 -p 55432 -h 127.0.0.1 -k /tmp
```

For this existing checkout, the virtual environment is one directory above the repository:

```bash
source ../.venv/bin/activate
python -m alembic upgrade head
python -m uvicorn app.main:app --reload --port 8001
```

This local Homebrew cluster uses its default local authentication; other team members
should configure their own role, password and `.env` as shown above.


## Assignment 7: authentication and ownership

Migration `0002` adds `users` and `projects.owner_id`. Existing projects are retained
with a NULL owner and are inaccessible through the API. A trusted database operator
can assign them to a verified registered user's ID manually. Registration never
claims legacy data. New API-created projects always take the owner ID from the JWT user;
clients cannot submit or change `owner_id`. Project names remain globally unique,
as in Assignment 6, including names reserved by legacy projects.

Ownership follows **User → Project → Audit → Finding**. Foreign resources return 404.
Authorization uses ownership, satisfying the assignment's roles-or-ownership option.

Verified on 24 November 2026 with PostgreSQL 17.12: **29 tests passed**, including
missing/invalid/expired tokens, access restrictions for two users, duplicate and concurrent
registration, password hashes, migration recreation, legacy-data preservation and persistence
across application lifespans. `alembic check` found no schema differences.
Swagger verified registration 201, duplicate 409, malformed JSON 422, wrong password 401,
login 200, and protected GET 401 before authorization / 200 afterwards (local port 8002).
See [file explanations](docs/auth-changes.md) and [manual checklist](docs/swagger-checklist.md).
