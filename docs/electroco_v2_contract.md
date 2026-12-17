

# ElectroCo V2 Integration Contract



## 1. Overview



ElectroCo V2 is a redesigned version of the ElectroCo REST API.



The V2 integration uses new field names, represents monetary amounts in Egyptian Piasters instead of EGP Pounds, and requires HMAC-SHA256 request signing.



V1 remains supported independently and is not modified by this integration.



**Important:** This document describes the team-designed mock contract. The Student Brief specifies the required changes but does not define exact field names, endpoint paths, or signature details.



## 2. Base URL



```text

http://localhost:8001

```



## 3. API Endpoints



| Method | Endpoint | Description |

|---|---|---|

| POST | /api/v2/inquiries | Inquire about a bill |

| POST | /api/v2/payments | Submit a payment |

| GET | /api/v2/payments/{payment_id} | Query payment status |



## 4. Field Mapping: V1 to V2



| V1 Field | V2 Field |

|---|---|

| meter_number | meter_id |

| payment_reference | payment_id |

| bill_reference | bill_id |

| amount_egp | amount_piasters |



## 5. Currency Conversion



V1 uses EGP Pounds, while V2 uses Piasters.



```text

1 EGP = 100 Piasters

```



Example:



```text

350.00 EGP = 35000 Piasters

```



The adapter performs the conversion before sending the payment request.



Amounts with more than two decimal places are rejected.



## 6. Authentication



All V2 requests require HMAC-SHA256 authentication.



Required headers:



| Header | Description |

|---|---|

| X-Key-Id | API key identifier |

| X-Timestamp | Unix timestamp in seconds |

| X-Signature | HMAC-SHA256 hexadecimal signature |



### Signature Generation



The canonical message is constructed as:



```text

METHOD

PATH

TIMESTAMP

BODY

```



The request body uses its exact raw bytes.



The signature is generated using:



```text

HMAC-SHA256(secret_key, canonical_message)

```



The server verifies the API key, timestamp, and signature.



Requests with missing or invalid authentication headers, invalid signatures, or expired timestamps are rejected.



The mock server allows a timestamp tolerance of 300 seconds.



## 7. Inquiry Request



**Request:**



```http

POST /api/v2/inquiries

Content-Type: application/json

```



Example body:



```json

{

  "meter_id": "123456789"

}

```



Example response:



```json

{

  "request_id": "REQ-V2-001",

  "bill_id": "BILL-001",

  "amount_piasters": 35000,

  "currency": "EGP",

  "status": "success"

}

```



## 8. Payment Request



**Request:**



```http

POST /api/v2/payments

Content-Type: application/json

```



Example body:



```json

{

  "payment_id": "PAY-001",

  "bill_id": "BILL-001",

  "amount_piasters": 35000

}

```



Example response:



```json

{

  "payment_id": "PAY-001",

  "bill_id": "BILL-001",

  "status": "success"

}

```



### Payment Validation



The mock server validates:



- Payment ID is provided.

- Bill ID is provided.

- Amount is a positive integer.

- Bill exists.

- Bill is unpaid.

- Payment amount matches the invoice amount.



### Idempotency



The payment ID acts as the idempotency key.



- Repeating the same payment ID with identical data returns the existing payment result.

- Reusing the same payment ID with different data returns HTTP 409 Conflict.

- A payment must not be processed twice.
The mock server stores payment records in an in-memory dictionary.
Payment records are not persistent and are cleared when the server process restarts.
This implementation is intended for integration testing, not production storage.


## 9. Payment Status



**Request:**



```http

GET /api/v2/payments/{payment_id}

```



Example:



```http

GET /api/v2/payments/PAY-001

```



Example response:



```json

{

  "payment_id": "PAY-001",

  "bill_id": "BILL-001",

  "status": "success"

}

```



## 10. Error Handling

| HTTP Status | Meaning |
|---|---|
| 400 | Missing or invalid request fields, invalid amount, or amount mismatch |
| 401 | Missing or invalid authentication headers, invalid API key, invalid signature, or expired timestamp |
| 404 | Invoice, meter, or payment not found |
| 409 | Payment ID reused with different data, or invoice already paid |

## 11. Security Notes



- API secrets are configured separately from request payloads.

- Signatures are compared using constant-time comparison.

- Request timestamps help limit replay attacks.

- Payment idempotency prevents duplicate processing for the same payment ID.



The 300-second timestamp window alone does not eliminate all replay risks.



## 12. Compatibility



ElectroCo V2 is implemented in a separate adapter:



```text

app/integrations/electroco_v2_adapter.py

```



The existing V1 adapter remains unchanged:



```text

app/integrations/electroco_adapter.py

```



Both versions use the shared BillerAdapter interface.




