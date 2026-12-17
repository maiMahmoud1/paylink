# PayLink - Event Contracts

**Status:** Accepted (Member 2 Complete — Pending Final Member 4 Sign-off)  
**Owner:** Member 2  
**Scope:** Biller Catalog, Fees & Commissions, Fraud Detection, Idempotency  
**Last Updated:** 2026-12-17  

---

## 1. Purpose

This document defines the event contracts used for communication between PayLink modules.

Events are integration messages. A module publishes events about state changes it owns, while other modules may consume them without directly modifying its data.

---

## 2. Standard Event Envelope

All integration events follow this structure:

```json
{
  "event_id": "uuid",
  "event_type": "PaymentCompleted",
  "event_version": 1,
  "occurred_at": "2026-12-17T21:00:00Z",
  "producer": "payment_processing",
  "correlation_id": "payment-request-123",
  "payload": {}
}
```

| Field | Description |
|---|---|
| `event_id` | Unique identifier for the event |
| `event_type` | Event name |
| `event_version` | Contract version |
| `occurred_at` | UTC timestamp |
| `producer` | Module that published the event |
| `correlation_id` | Identifier used to trace related operations |
| `payload` | Event-specific data |

---

## 3. Events Published by Member 2 Modules

### 3.1 Biller Catalog Events

| Event | Trigger | Payload |
|---|---|---|
| `BillerCreated` | A new biller is created | `biller_id`, `name`, `code` |
| `BillerStatusChanged` | A biller is activated or disabled | `biller_id`, `is_active` |
| `ServiceCreated` | A service is added to a biller | `service_id`, `biller_id`, `name` |
| `ServiceStatusChanged` | A service is activated or disabled | `service_id`, `biller_id`, `is_active` |

Example: `BillerCreated`

```json
{
  "event_type": "BillerCreated",
  "event_version": 1,
  "producer": "biller_catalog",
  "payload": {
    "biller_id": 10,
    "name": "Electricity Company",
    "code": "ELEC"
  }
}
```

### 3.2 Fees and Commissions Events

| Event | Trigger | Payload |
|---|---|---|
| `PromotionCreated` | A promotion is created | `promotion_id`, `biller_id`, `starts_at`, `ends_at` |

### 3.3 Fraud Detection Events

| Event | Trigger | Payload |
|---|---|---|
| `FraudCheckRejected` | A payment fails fraud validation | `user_id`, `reason` |
| `AccountBlocked` | An account becomes manually or temporarily blocked | `user_id`, `block_type`, `reason` |
| `AccountUnblocked` | An account is manually unblocked or its block is cleared | `user_id` |

Example: `FraudCheckRejected`

```json
{
  "event_type": "FraudCheckRejected",
  "event_version": 1,
  "producer": "fraud",
  "correlation_id": "payment-request-123",
  "payload": {
    "user_id": 501,
    "reason": "Daily limit exceeded"
  }
}
```

Sensitive account or payment information must not be included unnecessarily in integration events.

### 3.4 Idempotency

Idempotency is handled synchronously through its database-backed API (`IdempotencyRecord` in MySQL with a `UniqueConstraint` on `(user_id, idempotency_key)` and request hash verification).

The module distinguishes between:

- **New request:** `created`.
- **Repeated request with the same key and same body:** `duplicate`.
- **Repeated request with the same key and different body:** `conflict`.

The module does not publish asynchronous integration events for these outcomes.

---

## 4. Events Consumed by Member 2 Modules

| Consumer | Event | Action |
|---|---|---|
| Fees & Commissions | `PaymentCompleted` | Calculate and persist agent commission |
| Fees & Commissions | `PaymentFailed` | Do not award commission |
| Biller Catalog | None required | Owns biller and service data |
| Fraud Detection | None required | Performs synchronous fraud checks via `FraudServiceAdapter` |
| Idempotency | None required | Performs synchronous duplicate-request checks |

`PaymentCompleted` and `PaymentFailed` are owned and published by the Payment Processing module (Member 4).

### `PaymentCompleted`

Published only after a payment is successfully completed.

Required payload:

| Field | Type | Description |
|---|---|---|
| `payment_id` | integer or string | Unique payment identifier |
| `user_id` | integer | Customer who made the payment |
| `agent_id` | integer or null | Agent associated with the payment |
| `fee_amount` | decimal string | Fee collected for the payment |
| `commission_rate` | decimal string | Commission rate agreed for the payment |

Example:

```json
{
  "event_id": "unique-event-uuid",
  "event_type": "PaymentCompleted",
  "event_version": 1,
  "occurred_at": "2026-12-17T21:00:00Z",
  "producer": "payment_processing",
  "correlation_id": "payment-request-123",
  "payload": {
    "payment_id": 1001,
    "user_id": 501,
    "agent_id": 20,
    "fee_amount": "10.00",
    "commission_rate": "0.40"
  }
}
```

### `PaymentFailed`

Published when payment processing reaches a failed state.

Required payload:

| Field | Type | Description |
|---|---|---|
| `payment_id` | integer or string | Unique payment identifier |
| `user_id` | integer | Customer who made the payment |
| `agent_id` | integer or null | Agent associated with the payment |

### Commission Rules

- Commission is calculated only for `PaymentCompleted`.
- `PaymentFailed` must never award commission.
- Commission is calculated using `fee_amount` and `commission_rate` in the event.
- `payment_id` is used to prevent awarding commission more than once for the same payment.
- Monetary values must be sent as decimal strings to avoid floating-point precision issues.
- The event envelope `correlation_id` should be used to trace related operations.
- The Fees module validates the event type and required payload fields before processing.

---

## 5. Event Ownership and Consumers

| Event | Producer | Proposed Consumer |
|---|---|---|
| `BillerCreated` | Biller Catalog | Biller Integration |
| `BillerStatusChanged` | Biller Catalog | Biller Integration |
| `ServiceCreated` | Biller Catalog | Biller Integration |
| `ServiceStatusChanged` | Biller Catalog | Biller Integration |
| `PromotionCreated` | Fees & Commissions | Notifications |
| `FraudCheckRejected` | Fraud Detection | Notifications |
| `AccountBlocked` | Fraud Detection | Notifications |
| `AccountUnblocked` | Fraud Detection | Notifications |
| `PaymentCompleted` | Payment Processing | Fees & Commissions, Notifications |
| `PaymentFailed` | Payment Processing | Fees & Commissions, Notifications |

Consumers listed above must be confirmed with the relevant team members.

---

## 6. Reliability and Consistency Rules

1. Every event must have a unique `event_id`.
2. Events must include a UTC timestamp (`occurred_at`).
3. Consumers handle duplicate event delivery safely (idempotent processing via `payment_id`).
4. Consumers validate event type and version.
5. Events must not expose passwords, credentials, or unnecessary sensitive information.
6. A failed event handler must not silently discard the event.
7. Event publishing should eventually use a reliable mechanism such as the Transactional Outbox Pattern.

---

## 7. Implementation Status

The project currently includes an in-process synchronous `EventBus` implementation backed by MySQL persistence for all Member 2 modules.

### Implemented Publishers

- Biller Catalog publishes: `BillerCreated`, `BillerStatusChanged`, `ServiceCreated`, `ServiceStatusChanged`
- Fees & Commissions publishes: `PromotionCreated`
- Fraud Detection publishes: `FraudCheckRejected`, `AccountBlocked`, `AccountUnblocked`

### Implemented Consumer

- Fees & Commissions subscribes to `PaymentCompleted` and `PaymentFailed`.
- Completed payments calculate and persist agent commission.
- Failed payments receive zero commission.
- Duplicate payment events are ignored using `payment_id`.

### Completed in Member 2

- All owned data (`biller_catalog`, `fees`, `fraud`, `idempotency`) migrated to **MySQL + SQLAlchemy 2.0**.
- `FraudService` refactored to classic **Chain of Responsibility** (`set_next` / `handle`).
- `FraudServiceAdapter` integrated with **Member 1** (`User.verification_level` and `LedgerEntry` for `daily_total`).
- `Idempotency` concurrency protection verified with MySQL `UniqueConstraint` and `ThreadPoolExecutor` tests.

### Current Limitations

- The `EventBus` is in-memory and synchronous.
- Payment event contracts (`PaymentCompleted` / `PaymentFailed`) still require final confirmation with Member 4.
- No external message broker or Transactional Outbox is implemented yet for production.
