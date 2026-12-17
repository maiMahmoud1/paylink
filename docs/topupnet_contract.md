# TopUpNet Integration Contract

## 1. Overview

TopUpNet is an amount-based mobile top-up provider integrated with PayLink.

Unlike traditional billers, TopUpNet does not require a bill inquiry before payment. The customer provides a mobile number and selects a top-up amount.

The integration uses REST API with JSON requests and asynchronous payment confirmation through callbacks.

**Note:** The Student Brief specifies the asynchronous REST/JSON behavior but does not define exact endpoint paths or payload fields. The contract below is the team-designed mock contract implemented for this project.

## 2. Payment Flow

1. PayLink sends a top-up request to TopUpNet.
2. TopUpNet validates the request and returns an initial `accepted` status.
3. TopUpNet later sends a callback indicating either `success` or `failed`.
4. PayLink receives the callback through its webhook endpoint.
5. Duplicate callbacks are ignored and logged.

## 3. Create Top-Up Request

**Endpoint:** `POST /api/v1/topups`

**Request body:**

```json
{
  "payment_reference": "PAY-001",
  "mobile_number": "01012345678",
  "amount_egp": "100.00"
}
```

**Successful response:**

```json
{
  "payment_reference": "PAY-001",
  "transaction_id": "TOPUP-PAY-001",
  "status": "accepted"
}
```

The initial `accepted` response means that TopUpNet has accepted the request for processing. It does not mean that the top-up has completed successfully.

### Validation Rules

- `mobile_number` is required.
- `payment_reference` is required.
- The amount must be between 5 and 10,000 EGP.
- The amount must be positive and finite.
- The amount cannot contain more than two decimal places.

## 4. Query Top-Up Status

**Endpoint:** `GET /api/v1/topups/{transaction_id}`

PayLink can query the provider using the returned transaction ID.

The response contains the transaction information and its current status.

## 5. Callback Contract

The team-designed callback payload is:

```json
{
  "callback_id": "CB-001",
  "transaction_id": "TOPUP-PAY-001",
  "status": "success"
}
```

Supported callback statuses:

- `success`
- `failed`

**PayLink receiver endpoint:**

`POST /api/v1/webhooks/topupnet`

The receiver validates the callback fields and records the callback.

### Duplicate Callback Handling

PayLink uses `callback_id` to detect duplicate callbacks.

- A previously processed callback with identical data is ignored.
- A duplicate callback is logged.
- Reusing the same callback ID with different data returns HTTP `409 Conflict`.
- Invalid or missing callback fields return HTTP `422 Unprocessable Entity`.

The callback receiver currently uses in-memory storage for deduplication. Durable persistence is required for production deployment.

## 6. Mock Callback Simulator

The TopUpNet mock server provides:

`POST /mock/callbacks`

This endpoint simulates a provider callback and updates the mock transaction status. It is a testing endpoint; it does not itself deliver an HTTP callback to the PayLink application.

## 7. Error Handling

| Situation | Expected behavior |
|---|---|
| Invalid amount | Reject the request |
| Missing mobile number | Reject the request |
| Missing payment reference | Reject the request |
| Unknown transaction ID | Return HTTP 404 |
| Same payment reference and same data | Return the existing transaction |
| Same payment reference with different data | Return HTTP 409 |
| Duplicate callback | Ignore and log |
| Callback ID reused with different data | Return HTTP 409 |

## 8. Adapter Responsibilities

`TopUpNetAdapter` implements the common `BillerAdapter` interface.

- `send_payment()` submits a top-up request.
- `query_status()` retrieves transaction status.
- `inquire_bill()` is unsupported because TopUpNet is an amount-based top-up provider rather than a traditional bill inquiry provider.

## 9. Important Integration Notes

- The initial `accepted` status must not be treated as final payment success.
- Final confirmation is asynchronous.
- Duplicate callbacks must not cause duplicate payment processing.
- Payment state transitions and wallet hold/release operations belong to the Payment Processing module.
- Callback authentication and durable event storage are not yet defined by the Student Brief and require further integration decisions.
