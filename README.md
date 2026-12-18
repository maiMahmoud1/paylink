# PayLink – Integrated Payment Platform

PayLink is a modular payment platform that allows customers to pay utility bills and mobile top-ups through external biller integrations.

This repository combines the four Phase 2 project contributions into one integrated application.

## 1. Features

- Customer accounts and wallet management.
- Wallet balance, ledger entries, payment holds and releases.
- Biller catalog and biller service configuration.
- Fee calculation and commission handling.
- Fraud validation rules.
- Payment processing using Command and Adapter patterns.
- Payment status handling and callback processing.
- Duplicate callback protection.
- Payment reconciliation.
- ElectroCo API V2 integration with HMAC request authentication.
- AquaCo SOAP integration.
- TopUpNet REST integration.
- Mock services for all three billers.
- FastAPI endpoints and interactive OpenAPI documentation.

## 2. Architecture

PayLink follows a modular monolith architecture.

Main modules:

| Module | Responsibility |
|---|---|
| Accounts and Wallet | Accounts, balances, ledger and fund holds |
| Biller Catalog | Biller registration and service configuration |
| Fees | Customer fees and commissions |
| Fraud | Payment validation rules |
| Payment | Payment commands, lifecycle and callbacks |
| Integrations | External biller communication |
| Reconciliation | Payment and settlement consistency checks |

The application uses an in-process event bus for domain events and module communication. It does not currently require an external message broker such as RabbitMQ or Kafka.

PostgreSQL is used by the Docker Compose deployment.

## 3. Prerequisites

- Docker Desktop installed and running.
- Docker Compose support.
- Git (optional, if cloning the repository).

## 4. Run the Complete Project

Open PowerShell in the repository directory:

    cd paylink-repo

Start the API, PostgreSQL database and three mock billers:

    docker compose up -d --build

The API waits for PostgreSQL to become healthy before starting.

### Service URLs

| Service | URL |
|---|---|
| PayLink API | http://localhost:8100 |
| Swagger UI | http://localhost:8100/docs |
| OpenAPI JSON | http://localhost:8100/openapi.json |
| Health Check | http://localhost:8100/health |
| ElectroCo Mock | http://localhost:8101 |
| AquaCo Mock | http://localhost:8102 |
| TopUpNet Mock | http://localhost:8103 |
| PostgreSQL | localhost:5433 |

Each mock biller also exposes its own FastAPI documentation at `/docs`.

### Verify the API

Open:

    http://localhost:8100/health

A healthy response should look like:

    {"status":"healthy","message":"PayLink API is running"}

Use Swagger UI to explore and execute the available API endpoints.

### Stop the Services

    docker compose down

The PostgreSQL data volume is persistent. Stopping the containers does not automatically delete database data.

## 5. Configuration

The Docker Compose configuration supplies the following integration settings:

- PostgreSQL connection string.
- ElectroCo V2 base URL and test credentials.
- AquaCo base URL.
- TopUpNet base URL.
- ElectroCo API version set to `v2`.

The ElectroCo V2 integration uses HMAC-SHA256 request signing.

Do not use the included mock credentials in a production environment.

## 6. Run Tests Locally

Create and activate a virtual environment:

    py -m venv .venv
    .venv\Scripts\Activate.ps1

Install dependencies:

    python -m pip install -r requirements.txt

Run the test suite:

    python -m pytest -q

Run lint checks:

    python -m ruff check app tests

Run domain module coverage:

    python -m pytest --cov=app.modules --cov-report=term-missing --cov-fail-under=70

### PostgreSQL Concurrency Test

The concurrency test requires PostgreSQL.

For the local Docker Compose database:

    $env:PAYLINK_TEST_DATABASE_URL = "postgresql+psycopg2://paylink:paylink123@localhost:5433/paylink_concurrency_test"
    python -m pytest tests/test_postgres_concurrency.py -q

The test verifies that two simultaneous wallet holds cannot spend more than the available balance.

## 7. Continuous Integration

The GitHub Actions workflow performs:

1. Python environment setup.
2. Dependency installation.
3. Ruff lint checks.
4. Automated tests with domain coverage enforcement.
5. PostgreSQL-backed concurrency testing.
6. Docker image build.

The workflow validates the application but does not currently deploy it to a production environment.

## 8. Test Results

Latest local verification:

- 179 tests passed.
- 1 PostgreSQL concurrency test passed separately.
- 1 test skipped in the full suite because the PostgreSQL test environment variable was not set during that run.
- Domain module coverage: 90.60%.
- Ruff: all checks passed.

The PostgreSQL concurrency test was subsequently executed against the Docker PostgreSQL database and passed.

These are local verification results, not a claim that the remote GitHub Actions workflow has passed.

## 9. Important Implementation Limitations

- Payment status retry delays are configured, but automatic background scheduling and execution are not implemented.
- The payment event bus is in-process rather than backed by a distributed message broker.
- Payment service idempotency currently relies on in-memory state and is not durable across process restarts or multiple application workers.
- The included credentials and mock billers are for development and testing.
- Production deployment, monitoring and operational recovery procedures require additional configuration.

## 10. Project Documentation

Additional technical documentation is available in the `docs/` directory:

- Architecture decisions: `docs/adr/`
- Design patterns: `docs/design-patterns.md` and `docs/patterns/`
- Database design: `docs/database-design.md`
- Biller API contracts: `docs/`
- Performance report: `docs/performance_report.md`
- Timeout and retry policy: `docs/timeout_retry_policy.md`
- Testing guide: `docs/testing.md`
- Deployment comparison: `docs/deployment-comparison.md`
- AI prompt log: `docs/prompt-log.md`
