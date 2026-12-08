# ISP Billing

Multi-tenant billing platform for Kenyan ISPs and hotspot operators: MikroTik, FreeRADIUS and M-Pesa, built to never lose a shilling and never fail an audit.

- **Where the project is now:** [docs/STATUS.md](docs/STATUS.md)
- **All documentation:** [docs/README.md](docs/README.md)
- **Rules for contributors and AI agents:** [CLAUDE.md](CLAUDE.md)

## Quick start (Windows)

You need Docker Desktop running. Nothing else has to be installed to run the project.

```powershell
git clone https://github.com/jose-oyuko/ISP-BILLING.git
cd ISP-BILLING
Copy-Item .env.example .env        # local development settings
.\scripts\dev.ps1 up               # build and start PostgreSQL, Redis, Django, Celery
.\scripts\dev.ps1 migrate          # create database tables
```

Create a first ISP and owner (you'll be asked for the owner's password):

```powershell
docker compose run --rm web python manage.py create_tenant --name "Kahawa Net" --slug kahawa --owner-email you@example.com
```

Open http://localhost:8010/health. You should see:

```json
{"status": "ok", "checks": {"database": "ok", "redis": "ok"}}
```

On macOS/Linux, or in Git Bash, use the `docker compose` commands in the table below directly.

## Everyday commands

| Task | PowerShell helper | Plain Docker Compose |
| --- | --- | --- |
| Start everything | `.\scripts\dev.ps1 up` | `docker compose up -d --build` |
| Stop everything | `.\scripts\dev.ps1 down` | `docker compose down` |
| Follow logs | `.\scripts\dev.ps1 logs web` | `docker compose logs -f web` |
| Run tests | `.\scripts\dev.ps1 test` | `docker compose run --rm web pytest` |
| Lint and format check | `.\scripts\dev.ps1 lint` | `docker compose run --rm web ruff check .` |
| Auto-fix formatting | `.\scripts\dev.ps1 fmt` | `docker compose run --rm web ruff format .` |
| Apply migrations | `.\scripts\dev.ps1 migrate` | `docker compose run --rm web python manage.py migrate` |
| Any manage.py command | `.\scripts\dev.ps1 manage <cmd>` | `docker compose run --rm web python manage.py <cmd>` |

## Pre-commit checks (once per machine)

Lint, formatting and secret scanning run automatically before each commit:

```powershell
uvx pre-commit install
```

## Layout

```text
backend/        Django project (config/ settings and URLs, apps/ one folder per domain)
frontend/       React apps (from phase 0.5)
infra/          FreeRADIUS, WireGuard and MikroTik templates (from phase 1.2)
docs/           Plans, decisions, standards and phase reports
scripts/        Developer helpers
compose.yaml    Local development stack
```
