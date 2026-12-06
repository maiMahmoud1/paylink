
# ElectroCo API V1 - Proposed Mock Contract

> This is a team-proposed contract based on the high-level requirements in the Student Brief.
>
> Exact API schemas were not provided. This is not an official ElectroCo API specification.

## 1. General Information

- Protocol: HTTP
- API Style: REST
- Data Format: JSON
- Base URL: http://localhost:8001
- Version: V1

## 2. Bill Inquiry

### Request

- Method: POST
- Endpoint: /api/v1/inquiries
- Content-Type: application/json

Request body:

```json
{
  "meter_number": "123456789"
}
```

### Successful Response

HTTP Status: 200

```json
{
  "request_id": "REQ-001",
  "bill_reference": "BILL-001",
  "amount_egp": "350.00",
  "currency": "EGP",
  "status": "success"
}
```

### Missing Meter Number

HTTP Status: 400

```json
{
  "detail": "meter_number is required"
}
```

### Meter Not Found

HTTP Status: 404

```json
{
  "detail": {
    "code": "METER_NOT_FOUND",
    "message": "Meter number not found"
  }
}
```

## 3. Send Payment

### Request

- Method: POST
- Endpoint: /api/v1/payments
- Content-Type: application/json

Request body:

```json
{
  "payment_reference": "PAY-101",
  "bill_reference": "BILL-001",
  "amount_egp": "350.00"
}
```

### Successful Response

HTTP Status: 200

```json
{
  "payment_reference": "PAY-101",
  "bill_reference": "BILL-001",
  "status": "success",
  "paid_amount_egp": "350.00"
}
```

### Validation Errors

| Condition | HTTP Status | Description |
|---|---:|---|
| Missing required fields | 400 | Required payment data is missing |
| Invalid amount | 400 | Amount is not a valid decimal |
| Zero or negative amount | 400 | Amount must be positive |
| Non-finite amount | 400 | NaN and Infinity are rejected |
| Invoice not found | 404 | Bill reference does not exist |
| Invoice already paid | 409 | Invoice has already been paid |
| Payment reference reused with different data | 409 | Conflicting duplicate payment |

## 4. Payment Idempotency

The mock server uses `payment_reference` as the idempotency key.

- Repeating the same payment reference with the same bill reference and amount returns the original successful response.
- Reusing the same payment reference with a different bill reference or amount returns HTTP 409 Conflict.
- A different payment reference cannot pay an invoice that has already been paid.

This behavior prevents the same payment from being processed more than once in the mock server.

## 5. Query Payment Status

### Request

- Method: GET
- Endpoint: /api/v1/payments/{payment_reference}

Example:

`GET /api/v1/payments/PAY-101`

### Successful Response

HTTP Status: 200

```json
{
  "payment_reference": "PAY-101",
  "bill_reference": "BILL-001",
  "status": "success",
  "paid_amount_egp": "350.00"
}
```

### Payment Not Found

HTTP Status: 404

```json
{
  "detail": "Payment not found"
}
```

## 6. Amount Rules

- Currency: EGP only.
- Amounts are represented in Egyptian pounds.
- Amounts are expected to use two decimal places.
- Exact decimal arithmetic must be used for financial calculations.
- ElectroCo V1 receives amounts in pounds, not piasters.

## 7. Mock Server Behavior

- The Mock Server returns predictable test data.
- The test meter number `123456789` returns a successful bill inquiry response.
- Any other meter number returns HTTP 404.
- A missing or empty meter number returns HTTP 400.
- The mock invoice `BILL-001` has an amount of EGP 350.00.
- A successful payment changes the invoice status to `PAID`.
- Successful payment information is stored in memory.
- Payment status can be queried using the payment reference.

## 8. Implementation Notes and Limitations

- This contract is a team design decision based on the high-level project requirements.
- It is not an official ElectroCo API specification.
- The Mock Server implements this contract for development and testing.
- Payment data is currently stored in memory and is not persistent across server restarts.
- Production implementations would require persistent storage and safe concurrent payment handling.
- The mock server is intended for testing integration behavior, not for real financial transactions.
