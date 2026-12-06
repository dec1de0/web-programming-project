# BitRate

BitRate is a full-stack code and design review workspace built with Python, FastAPI, Pydantic, PostgreSQL, SQLAlchemy, Alembic, JWT and a responsive HTML/CSS/JavaScript frontend. Create projects, run independent code/design audits, resolve findings and keep your review history.

Choose **DeepSeek AI** for source-code and screenshot/HTML/CSS reviews, or **basic checks** for Python and UI element specifications. Submitted code is inspected, **never executed**. AI is optional and requires a server-side API key.

## Application link

Public application: **https://bitrate-chi.vercel.app/**. API documentation: <https://bitrate-chi.vercel.app/docs>.

The AutoFix and Live Website Review release expects database schema `0004`. Check `/ready` to see which schema the live deployment is serving.

Local development: <http://127.0.0.1:8002/>.

See [deployment steps](docs/deployment.md) and [Assignment 8 file explanations](docs/mvp-changes.md).

## What is this project for?

BitRate helps you find simple problems in code or UI elements and track which problems you have fixed. For example, it can find an `eval()` call in Python code or a button without a label. It creates a finding for each problem and shows a score in a report.

Use the web application at `/` or the API documentation at `/docs`. Reports are persisted in PostgreSQL and isolated by resource ownership.

## Review workflows

- **Code Review** accepts pasted source and source files. The same page links to the manual design review for screenshots, HTML/CSS and UI specifications.
- **Repository AutoFix** reads a pinned GitHub commit, reviews up to 15 explicitly selected files and proposes changes for selected findings. A fine-grained PAT needs Contents and Pull requests read/write plus Metadata read access. Select only the intended repository and choose a short expiration. The token is kept in page memory. Selected source is sent to DeepSeek after consent and stored in the project alongside the review. Approve individual files to open a PR on a new branch. [GitHub PAT guide](https://docs.github.com/en/authentication/keeping-your-account-and-data-secure/managing-your-personal-access-tokens)
- **Live Website Review** captures desktop and mobile sections for up to three public pages of the same origin. It sends screenshots and bounded DOM observations to DeepSeek after consent. Use a verified public-only Browserless fleet and the documented DeepSeek image model. If live capture is unavailable, use manual screenshot upload. You can connect a corresponding repository from the report after confirming the relationship. [Live capture deployment setup](docs/deployment.md#live-website-review)

The shared AI limit counts saved audits, website and repository reports, and fix proposals together. For the database relationships, code excerpts and demo, see the [Russian defense guide](docs/AUTOFIX-DEFENSE.md).

## Run the project

Use Python 3.12 for deployment (declared in `.python-version`). The local environment was also tested on Python 3.14. Run these commands from the project folder.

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

Open <http://127.0.0.1:8000/> for the frontend, or <http://127.0.0.1:8000/docs> for Swagger UI. You can also open <http://127.0.0.1:8000/health> to check that the server is running.

## Optional DeepSeek configuration

Set these variables in the ignored `.env` (and separately in Vercel for deployment):

```dotenv
DEEPSEEK_API_KEY=your_key_here
DEEPSEEK_MODEL=deepseek-flash
DEEPSEEK_VISION_MODEL=deepseek-flash
```

Restart the backend after editing `.env`. Never put provider keys in frontend JavaScript or commit them.
Without a key, the UI clearly disables AI and offers real basic checks. There is no fabricated AI fallback.
AI input: up to 40,000 source characters; screenshot PNG/JPEG/WebP up to 2 MiB / 16 MP / 8192 px per side.
A review sends submitted source, image and context to DeepSeek. BitRate stores only the validated report,
model provenance and findings, not the original source or screenshot. Provider data handling is separate.

## Browser workflow

1. `/` — landing page based on the supplied visual prototype.
2. `/register` and `/login` — create an account and sign in.
3. `/audit/new` — choose code or design, a project, review type and input.
4. `/analyzing` — real pending request; no invented percentages or scan telemetry.
5. `/reports/{id}` — scores, summary, filtered findings, resolve/reopen, private link and JSON export.
6. `/projects` and `/projects/{id}` — search, create, edit/delete projects and inspect audit history.

The four prototype screens are separate navigable pages. Authentication and project management are supporting pages.
JWT lives in `sessionStorage` for this tab; refresh preserves login, sign-out clears it. Protected requests
attach the Bearer header. Expired/missing tokens redirect to login; the server independently enforces ownership.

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
- **Score (0–5):** starts at 5. Each distinct finding deducts 0.25 (low), 0.5 (medium), 1 (high), or 1.5 (critical). The score stops at 0. For example, one high and one low finding give **3.75/5**.
- **Report:** `initial_score` includes all audit findings. `current_score` and category scores use open findings. Live Website Review and Repository AutoFix score the findings from the captured pages or selected files.
- **Severity criteria:** low covers local friction or cleanup. Medium covers a clear problem with a workaround. High covers a broken important task or serious exposure. Critical requires evidence of a broadly blocked core task or severe security impact. AI findings specify the evidence, impact, and an actionable change.
- **Why 0–5?** A short scale makes reports easier to compare. The model classifies evidence and impact. BitRate computes the score, so identical findings always produce the same grade. A 5 means the review recorded no applicable findings. Its scope still depends on what was reviewed.
- **Compatibility:** API and report values are now on the 0–5 scale and can have fractions. Stored integers retain their existing scale and are divided by 20 when read, so historical grades keep their relative value without a database migration.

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
| POST | `/projects/{project_id}/audits` | Run a basic code or design audit |
| POST | `/projects/{project_id}/ai-audits` | Run a DeepSeek code or design audit |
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
  web/                     frontend HTML, CSS, JS and SVG icon
  web.py                   explicit frontend page routes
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


## Assignment 8 verification

On 1 December 2026: **56 automated tests passed** against PostgreSQL 17.12.
The final check results and browser QA are documented in [verification](docs/mvp-verification.md).
Tests mock DeepSeek HTTP responses to exercise failures and validated persistence without billing an account;
a live provider test requires the owner's API key. The local browser exercised registration, code/design
basic audits, finding resolution, persistence after reload, project editing, and incorrect login.

Deployment uses Vercel's FastAPI runtime with external PostgreSQL (e.g. Neon). `vercel.json` sets a 120-second
function limit; the provider call is capped at 85 seconds. `/ready` verifies the database and schema revision;
`/health` checks the app process. Migrations are explicit: `python scripts/migrate.py` against the target database.
