# PayLink — Member 1 Phase 2

FastAPI module scaffold for Accounts & Wallet, Ledger, Holds, Refunds, Payment State Pattern, and Reconciliation.

## Run with Docker (recommended)

Requirements: Docker Desktop with Docker Compose enabled.

From the project root:

```bash
docker compose up --build
```

Docker Compose starts MySQL 8.4, waits for its health check, builds the FastAPI image, applies Alembic migrations, then starts the API.

- API: http://localhost:8000
- Swagger docs: http://localhost:8000/docs
- Health check: http://localhost:8000/health
- MySQL from your host machine: `127.0.0.1:3307` (inside Docker, the hostname is `db` and port is `3306`).

Stop containers:

```bash
docker compose down
```

Stop and delete the persisted MySQL data volume (destructive):

```bash
docker compose down -v
```

View logs:

```bash
docker compose logs -f api
```

## Run locally without Docker

```bash
python -m venv .venv
```

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
alembic upgrade head
uvicorn app.main:app --reload
```

The default local database is SQLite for quick startup. Set `DATABASE_URL` in `.env` to the team's MySQL database before integration.

## Run tests

```bash
pytest -q
```

## Important before merging

1. Compare model/table names with the existing team's schema.
2. Run the Hard Case #4 concurrency integration test against MySQL/InnoDB.
3. Connect payment processing to the wallet service interface.
4. Connect the reconciliation request to the team's event bus/worker.
5. Align the State Pattern with the final payment lifecycle implementation.

This package is a standalone starting implementation, not a claim that the whole team system has already been integrated or that all Phase 2 acceptance criteria have passed.
