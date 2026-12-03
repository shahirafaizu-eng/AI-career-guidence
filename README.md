# AI Career Guide Platform

A full-stack Flask application for personalized career guidance for college students and recent graduates. It combines structured AI guidance with curated career data and deterministic skill-gap and roadmap logic.

## Implemented

- Student registration with unique normalized email addresses and hashed passwords
- Login, logout, CSRF-protected forms, per-student profile editing, role checks, and production secret validation
- Searchable career catalog, per-student saved careers and skill inventory, and weighted skill-gap analysis
- Structured OpenAI career assessments, career chat, resume feedback, and interview preparation with validated outputs
- PDF/DOCX resume text extraction with private in-memory processing and no retained source documents
- Personalized learning roadmaps with owner-scoped milestone updates, progress, and dashboard visualizations
- Admin-only career/skill/resource management and database-backed usage counts
- AI request timeouts and retry limits, route rate limits, input validation, and safe error responses
- SQLAlchemy models, versioned Alembic migrations, and repeatable career/skill/resource seed data

## Technology stack

- Python, Flask, Flask-SQLAlchemy, Flask-Migrate, Flask-Login, Flask-WTF, Flask-Limiter
- MySQL with SQLite available for local smoke tests
- HTML, CSS, JavaScript, Bootstrap 5, Chart.js
- OpenAI Python SDK for AI features
- pypdf and python-docx for resume text extraction
- pytest

## Architecture

The application uses a Flask application factory (`app.create_app`) and shared extensions in `extensions.py`. Feature blueprints separate authentication, student features, career tools, chat, roadmaps, resume analysis, interviews, resources, and administration. SQLAlchemy models define relationships and constraints; Flask-Migrate version-controls schema changes. `database/schema.sql` creates the MySQL database, and `database/seed.py` loads curated career, skill, and resource examples without generating student activity. Secrets and database connection strings are read from environment variables or a local `.env` file.

## Requirements

- Python 3.10 or newer
- MySQL 8.0 or newer for persistent deployment (SQLite is the default local development database)
- An OpenAI API key to use AI-powered assessment, chat, resume review, and interview feedback

## Installation

From the project root in the VS Code terminal:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set a private, random `SECRET_KEY` in `.env`. Set `OPENAI_API_KEY` and optionally `OPENAI_MODEL` to enable AI features. Keep `.env` out of version control. The application does not require an API key for non-AI features or automated tests.

## Database setup

For MySQL, create the database:

```sql
SOURCE database/schema.sql;
```

Set `DATABASE_URL` in `.env` to a URL such as:

```text
mysql+pymysql://username:password@localhost/ai_career_guide?charset=utf8mb4
```

The application defaults to `instance/ai_career_guide.db` when no database URL is configured. Apply the checked-in migrations with:

```powershell
.\.venv\Scripts\python.exe -m flask --app app db upgrade
```

Do not run `db init` for this project: the Alembic migration repository is included. When models change, create a new migration with `flask --app app db migrate -m "Describe the change"`, review it, and apply it with `flask --app app db upgrade`.

Seed the curated careers, skills, and learning resources (safe to re-run):

```powershell
.\.venv\Scripts\python.exe -m database.seed
```

Create the first administrator using a password prompt (no sample administrator credentials are seeded):

```powershell
.\.venv\Scripts\python.exe -m flask --app app create-admin
```

## Run the application

```powershell
.\.venv\Scripts\python.exe -m flask --app app run --debug
```

Open <http://127.0.0.1:5000/>. The `/healthz` endpoint provides a basic application health check.

For production, configure `APP_CONFIG=config.ProductionConfig`, provide a randomly generated `SECRET_KEY` of at least 32 characters, and disable debug mode. Configure a shared Redis-backed `RATELIMIT_STORAGE_URI` when running multiple workers; the default in-memory rate-limit store is intended only for local development.

## Run tests

```powershell
.\.venv\Scripts\python.exe -m pytest
```

Tests use isolated in-memory SQLite databases and mocked AI responses; they do not require MySQL or external API credentials.

## Screenshots

Screenshots can be added here after launching the application with the curated sample catalog.
