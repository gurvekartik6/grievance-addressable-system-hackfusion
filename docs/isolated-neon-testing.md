# Isolated Neon testing (Windows PowerShell)

Use only the independently verified isolated-staff-testing branch, never main.
This branch was cloned from production; keep the application bound to loopback,
do not publish it or use real citizen information in tests.

From the repository root, pull main and install dependencies in a virtual environment:
```powershell
git pull origin main
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev,ai]"
```

Copy the direct (not pooled) connection URL for isolated-staff-testing from the
Neon console privately. Set the following variables in the same terminal:
```powershell
$env:DATABASE_URL = Read-Host "Isolated Neon direct connection URL"
$env:ENVIRONMENT = "testing"
$env:JANSAHAYAK_TEST_DB_HOST = "ep-broad-salad-bcrqe5th.c-16.us-east-1.aws.neon.tech"
$env:DATABASE_SSL = "verify-full"
$env:ISOLATED_DEMO_MODE = "true"
$env:DEMO_REMOTE_TEST_OPT_IN = "true"
$env:DEMO_SIGNING_KEY = python -c "import secrets; print(secrets.token_urlsafe(48))"
$env:CORS_ORIGINS = '["http://localhost:3000"]'
$env:DEBUG = "false"
$env:LIVE_CHANNELS = "false"
$env:SIMULATED_CHANNELS = "true"
$env:OIDC_ISSUER = ""
$env:OIDC_AUDIENCE = ""
$env:OIDC_JWKS_URL = ""
$env:OIDC_PUBLIC_KEY = ""
$env:JANSAHAYAK_DEMO_STAFF_PASSWORD = Read-Host "Unique test-only shared password (12+ characters)"
python -m alembic upgrade head
python -m scripts.seed_isolated_demo
```
Seed once only. The private CSV contains the independent citizen password.
For subsequent staff rotation use python -m scripts.reset_demo_staff_passwords.
The CSV is not rewritten by rotation. Never commit credentials.

Start the API in the same terminal:
```powershell
Remove-Item Env:JANSAHAYAK_DEMO_STAFF_PASSWORD
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```
In a second terminal, cd frontend; npm ci. Set in frontend/.env.local:
```ini
NEXT_PUBLIC_API_BASE=http://localhost:8000/api/v1
NEXT_PUBLIC_ISOLATED_DEMO=true
```
Then npm run dev -- --hostname 127.0.0.1. Open http://localhost:3000.
Verify /ready, then sign in independently as citizen, reviewer01, reviewer02,
waterdept, officer01waterdept, and admin at jansahayak.example. Check department
scope, wrong-password rejection, and complete a fictional grievance lifecycle.
This runbook is not evidence of executed tests. Real provider delivery is excluded.
