
# ADR 001: Data Ownership and Cross-Module Access

**Status:** Accepted  
**Owner:** Member 2  
**Scope:** PayLink Modular Monolith (`biller_catalog`, `fees`, `fraud`, `idempotency`, and integrations with Member 1 & Member 4)  
**Date:** 2026-12-18  

---

## 1. Context

PayLink is built as a **Modular Monolith** using FastAPI, SQLAlchemy 2.0, and a shared MySQL database. While all modules share the same database instance during this phase, tight coupling between modules (such as directly mutating another module's tables) makes the codebase fragile, harder to test, and difficult to extract into independent services in the future.

We need a clear rule defining:
1. Which module owns each database table.
2. How modules read or react to data owned by other modules.

---

## 2. Decision

We adopt **Strict Logical Data Ownership** per module:

- **Single Writer Principle:** Each database table has exactly one owning module responsible for its schema, migrations, and all write operations (`INSERT`, `UPDATE`, `DELETE`).
- **No Direct Cross-Module Writes:** A module must never modify tables owned by another module.
- **Controlled Cross-Module Reads:** When a module needs read-only data owned by another module, it accesses it through a dedicated **Adapter / Protocol interface** rather than scattering raw queries across business logic.
- **Asynchronous / Event-Driven Integration:** State changes that affect other modules are communicated via the **Event Contracts** (e.g., `PaymentCompleted`, `PaymentFailed`, `BillerCreated`, `FraudCheckRejected`).

---

## 3. Data Ownership Matrix

| Owner | Module | Owned Tables / Models |
|---|---|---|
| **Member 1** | Core / Users & Wallet | `users`, `wallets`, `ledger_entries` |
| **Member 2** | Biller Catalog | `billers`, `services` |
| **Member 2** | Fees & Commissions | `promotions` (and commission records) |
| **Member 2** | Fraud Detection | `fraud_attempts`, `account_blocks` |
| **Member 2** | Idempotency | `idempotency_records` |
| **Member 4** | Payment Processing | `payments` |

---

## 4. Applied Integration Examples

1. **Fraud Detection reading Member 1 data (`app/modules/fraud/adapter.py`):**
   - `FraudService` requires `verification_level` and `daily_total`.
   - Instead of coupling `FraudService` directly to Member 1's SQLAlchemy models, `FraudServiceAdapter` uses `UserVerificationProvider` and `DailyTotalProvider` protocols implemented by `Member1VerificationProvider` and `Member1DailyTotalProvider`.
   - Both providers perform **read-only** queries against `User` and `LedgerEntry` (`HOLD`/`CAPTURE` entries from `AVAILABLE` bucket).

2. **Fees & Commissions reacting to Member 4 events:**
   - Member 2 does not query or mutate `payments` directly to calculate commissions.
   - Instead, it consumes `PaymentCompleted` and `PaymentFailed` events and uses `payment_id` for idempotent commission calculation.

3. **Idempotency protection:**
   - Member 2 owns `idempotency_records` and enforces uniqueness at the MySQL level via `UniqueConstraint(user_id, idempotency_key)` to prevent race conditions under concurrent requests.

---

## 5. Consequences

### Positive
- Clear boundaries and accountability for every table.
- Business logic (`FraudService`, `FeeService`) remains testable and decoupled from external schemas.
- Easier future migration from Modular Monolith to Microservices if needed.
- Prevents accidental data corruption across modules (especially in wallet balances and ledger entries).

### Trade-offs
- Requires maintaining lightweight adapter classes (`FraudServiceAdapter`) and agreed event contracts (`Event Contracts`).
- Cross-module changes (e.g., renaming a column in `User` or `LedgerEntry`) require coordination between Member 1 and Member 2.
