# ADR-002: Module Communication in PayLink

- **Status:** Proposed

---

## 1. Context

PayLink coordinates bill payments across **Wallet** (Member 1), **Catalog, Fees & Fraud** (Member 2), and **Biller Integration** for ElectroCo, AquaCo, and TopUpNet (Member 3), while **Notifications** (Member 4) and **Reconciliation** (Member 1) handle post-payment workflows.

To stay consistent with Phase 1 design rules and Phase 2 deliverables, module communication must meet four key needs:
- **Financial & Ledger Safety:** Fraud, limit, and fee checks plus wallet fund holds (`AVAILABLE` to `HELD` in `ledger_entries`) must finish before calling any biller, and hold releases or `audit_logs` updates must remain consistent on failure or refund.
- **Lifecycle Consistency:** Payments move across `Initiated`, `FundsHeld`, `SentToBiller`, `Completed`, `Failed`, and `Unknown` (along with Phase 1 refund/reversal paths).
- **Resilience on Hard Cases:** An AquaCo error must mark the payment `Failed`, release the wallet hold, and trigger an SMS (**Hard Case #3**), while an SMS provider outage must not block or fail a completed payment (**Hard Case #5**).
- **Event-Driven Execution:** Notifications and Reconciliation must run via an event-driven broker/bus inside Docker Compose.

---

## 2. Decision

We adopt a **hybrid communication approach** split by responsibility:

- **Direct (Synchronous) Calls for Core Payment Execution:**
  - Payment Processing orchestrates the critical payment path in order:
    1. Validate fraud, limits, and fees.
    2. Place a fund hold in the wallet (`ledger_entries`).
    3. Dispatch the payment via the biller adapter (`ElectroCo`, `AquaCo`, `TopUpNet`) and handle errors, timeouts, retries, callbacks, or `Unknown` status.
    4. Finalize the payment (`Completed` or `Failed`), release the hold on failure, and update `ledger_entries` and `audit_logs`.
- **Event-Driven (Asynchronous) Messages for Post-Payment Workflows:**
  - When a payment reaches `PaymentCompleted`, `PaymentFailed`, or `PaymentRefunded`, Payment Processing publishes an event to the shared message broker / event bus in Docker Compose.
  - **Notifications** consumes these events to render templates, send SMS/Push/Email, retry failed sends, and mark messages `Undelivered` if retries are exhausted.
  - **Reconciliation** consumes relevant events to compare PayLink records against biller settlement files and flag mismatches.

---

## 3. Event Payload Baseline

All published events share a consistent JSON contract aligned with our database schema:

    {
      "eventId": "uuid",
      "eventType": "PaymentCompleted | PaymentFailed | PaymentRefunded",
      "occurredAt": "2026-12-14T12:00:00Z",
      "paymentRef": "PAY-2026-12-14-0001",
      "userId": 1,
      "billerCode": "AQUACO",
      "amount": "150.00", 
      "feeAmount": "2.50",
      "commissionAmount": "1.00",
      "status": "Failed",
      "failureReason": "BILLER_ERROR"
    }

---

## 4. Alternatives Considered

We evaluated two single-mode communication options against Phase 1 rules and Phase 2 hard cases:

- **Option 1 — Direct (Synchronous) Calls for Everything:**
  - **Pros:** Simpler initial setup without a message broker.
  - **Cons:** An SMS provider outage or slowdown delays or breaks payment completion (**Hard Case #5**), and tightly couples payment processing to notification retries and reconciliation.
  - **Decision:** Not chosen.
- **Option 2 — Event-Driven Messages for Every Step:**
  - **Pros:** Strong decoupling across every module.
  - **Cons:** Makes immediate fund holds and synchronous payment responses harder to guarantee before contacting a biller, increasing race-condition risks during concurrent payments.
  - **Decision:** Not chosen.

---

## 5. Consequences

This hybrid choice provides clear benefits while requiring a few practical safeguards:

- **Benefits:**
  - Keeps fund holds, biller calls, and ledger updates deterministic and ordered during payment execution.
  - Isolates payment completion from SMS/Push provider outages (**Hard Case #5**).
  - Gives each team member clean boundaries across direct payment calls and event consumers.
- **Risks & Mitigations:**
  - **Broker Infrastructure:** Running a broker adds a container to Docker Compose. Member 3 will include it with a health check in the Compose setup.
  - **Duplicate Event Delivery:** Consumers may receive the same event more than once. Consumers will check `eventId` / `paymentRef` idempotently before sending notifications or recording reconciliation items.
  - **Schema & Broker Alignment:** Exact broker choice and final payload field names will be confirmed with Members 1, 2, and 3 during integration.

---

## 6. Verification

We will verify this design in Phase 2 through three concrete checks:

- **Hard Case #3:** Verify that an AquaCo failure sets payment status to `Failed`, releases the wallet hold, and triggers an SMS notification event.
- **Hard Case #5:** Verify that a simulated SMS provider outage still allows `PaymentCompleted`, while Notifications retries and marks `Undelivered` after retries fail.
- **End-to-End Integration:** Run the full payment flow in Docker Compose covering wallet hold, biller execution, status update, event publication, and notification handling.
