# PayLink — Integrated Project

This is the combined Phase 2 codebase from the four members. Original source filenames and module paths are retained.

## Included components
- **Member 1:** Accounts, wallets, ledger, holds, refunds and reconciliation.
- **Member 2:** Biller catalog, fee calculation, fraud checks, idempotency and domain events.
- **Member 3:** AquaCo, ElectroCo (v1/v2), TopUpNet adapters, timeout policies, mock billers and callbacks.
- **Member 4:** Payment commands/invoker, payment state handling, callback processing and biller routing/wrapping.

## Run on Windows (PowerShell)

Requirements: Python 3.11 or newer.

1. Extract the ZIP.
2. Open PowerShell inside the extracted `paylink_integrated` folder.
3. Create and activate a virtual environment:

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
```

If activation is blocked in PowerShell:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.venv\Scripts\Activate.ps1
```

4. Install dependencies:

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

5. Start the API:

```powershell
uvicorn app.main:app --reload
```

For convenience, Windows users can double-click `run_local.bat`; it creates the virtual environment, installs dependencies, and starts the API.

The default local database is SQLite. The app creates its mapped tables automatically on first startup in `paylink.db`; no MySQL installation is needed just to start the API.

Open:
- API: http://127.0.0.1:8000
- Swagger UI: http://127.0.0.1:8000/docs
- Health check: http://127.0.0.1:8000/health

## Run mock billers (optional)

Run each command in a separate PowerShell terminal after activating `.venv`:

```powershell
uvicorn mock_billers.electroco.main:app --reload --port 8001
```

```powershell
uvicorn mock_billers.aquaco.main:app --reload --port 8002
```

```powershell
uvicorn mock_billers.topupnet.main:app --reload --port 8003
```

## Tests

```powershell
pytest -q
```

The current submitted test suite is not fully passing: during the preparation check, 132 tests passed and 45 failed. The failures include mismatches between some test expectations and the current service method signatures/routes, plus transaction handling in wallet tests. The API startup and health endpoint were checked successfully, but this does not mean every workflow is complete.

## Database configuration

For local development, the default is `sqlite:///./paylink.db`. To use MySQL instead, install/use the configured MySQL server and set `DATABASE_URL` before starting the API, for example:

```powershell
$env:DATABASE_URL = "mysql+pymysql://USER:PASSWORD@localhost:3306/paylink"
uvicorn app.main:app --reload
```

The original MySQL schema is in `db/migrations/0001_init_schema.sql`. Review the schema against the ORM models before applying it to a shared database.

## Integration note

The current FastAPI entry point registers the Accounts/Wallet, Biller Catalog, Fees, Fraud, Idempotency and TopUpNet callback routers. Payment-processing classes and adapters are included in the codebase, but their complete production dependency wiring (Wallet/Fee/Fraud clients and event bus) still needs to be configured and end-to-end tested. Do not treat this package as production-ready until those checks pass.
