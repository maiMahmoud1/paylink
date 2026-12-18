# ADR-002: Module Communication in PayLink

- **Status:** Accepted for the current implementation
- **Decision date:** 2026-12-18

## 1. Context
PayLink coordinates payment execution across Wallet, Fees, Fraud, Biller Catalog, Payment Processing, and external biller adapters.

The critical payment path must preserve ordering: validation and fee calculation happen before funds are held, and funds are held before a biller is called. Failure handling must release the hold, while Pending and Unknown outcomes must not be treated as confirmed failures.

## 2. Options considered

### Option A: Direct synchronous calls for all module communication
- Pros: straightforward control flow and immediate results.
- Cons: tightly couples modules and makes post-payment side effects harder to isolate.

### Option B: External asynchronous message broker for all communication
- Pros: supports independent consumers and asynchronous processing.
- Cons: adds infrastructure, delivery guarantees, operational complexity, and eventual-consistency concerns.

### Option C: Hybrid communication
Use direct service calls for the critical payment path and an in-process event bus for domain notifications.

- Pros: preserves deterministic payment ordering while reducing direct coupling for event subscribers.
- Cons: event delivery is process-local and synchronous; it is not durable across restarts and does not provide independent consumers.

## 3. Decision
Use **Option C** in the current project.

### Synchronous payment execution
The payment command coordinates the core workflow:
1. Validate fraud rules.
2. Calculate applicable fees and commission.
3. Place a wallet hold.
4. Call the selected biller adapter.
5. Capture the hold on confirmed completion.
6. Retain the hold for Pending or Unknown outcomes.
7. Release the hold when the payment fails.

### In-process event notifications
The application publishes domain events through `app/core/events.py`.

The current EventBus:
- Stores handlers in process memory.
- Invokes subscribed handlers synchronously when an event is published.
- Uses a structured event containing identifiers, event type, version, timestamp, producer, correlation ID, and payload.

This implementation is **not** RabbitMQ, Kafka, or another external broker. It does not provide durable message storage, cross-process delivery, or automatic retry scheduling.

## 4. Event payload
Payment events are built through `build_payment_event`. The payload includes fields such as:
- `payment_ref`
- `user_id`
- `agent_id`
- `biller_code`
- `amount`
- `fee_amount`
- `commission_amount`
- `status`

The exact event type and payload should be verified against `docs/event-contracts.md` when adding new subscribers.

## 5. Consequences

### Benefits
- Core payment operations remain ordered.
- Payment modules communicate through explicit interfaces.
- Event subscribers can react to payment outcomes without being called directly by every payment component.

### Limitations
- Events are not persisted by an external broker.
- A process restart loses in-memory event state and handler state.
- Subscriber execution is not an independently scheduled background job.
- Durable delivery, retry policies, and distributed consumers would require additional infrastructure.

## 6. Verification
The implementation is covered by event and payment integration tests, including payment completion/failure event behavior. The current Docker Compose environment does not include a message-broker service.
