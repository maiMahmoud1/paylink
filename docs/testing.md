# Testing Guide

## Run Tests

Activate the virtual environment and run:

    python -m pytest -q

## Run Lint

    python -m ruff check app tests

## Run Domain Coverage

    python -m pytest --cov=app.modules --cov-report=term-missing --cov-fail-under=70

## PostgreSQL Concurrency Test

The concurrency test requires PostgreSQL because SQLite does not provide equivalent row-level SELECT FOR UPDATE locking behavior.

For the local Docker PostgreSQL instance:

    $env:PAYLINK_TEST_DATABASE_URL = "postgresql+psycopg2://paylink:paylink123@localhost:5433/paylink_concurrency_test"
    python -m pytest tests/test_postgres_concurrency.py -q

The test starts two concurrent payment holds against a wallet balance sufficient for only one payment. It verifies that exactly one hold succeeds and that the final wallet balances are correct.

If PAYLINK_TEST_DATABASE_URL is not configured, the concurrency test is skipped.

GitHub Actions provisions PostgreSQL and configures the required environment variable to execute this test in CI.
