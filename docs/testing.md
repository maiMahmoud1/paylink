# Tests

Run:

```bash
pytest -q
```

The included tests cover wallet balance movement, insufficient funds, duplicate capture protection, payment-state transitions, and settlement status mismatch.

Hard Case #4 requires an integration test against MySQL/InnoDB with two concurrent transactions and a wallet balance sufficient for only one payment. SQLite does not provide equivalent row-level `SELECT FOR UPDATE` behavior, so the SQLite unit tests are not evidence that the concurrency case has passed.
