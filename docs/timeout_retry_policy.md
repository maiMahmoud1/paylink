# Biller Timeout and Retry Policy

## 1. Purpose

This policy defines request timeouts and payment status reconciliation behavior.

Its main safety objective is to prevent duplicate payments and avoid releasing customer funds while the biller's payment outcome is uncertain.

## 2. Request Timeout

The shared timeout policy sets synchronous biller HTTP requests to 10 seconds.

The policy is used by the ElectroCo V1/V2, AquaCo, and TopUpNet adapters.

If HTTPX raises a timeout exception, the integration layer converts it into `BillerTimeoutError`.

## 3. Payment Timeout Handling

A timeout during payment submission does not prove that the biller rejected or failed to receive the payment.

The implemented behavior is:

1. The biller wrapper treats timeout and transport failures as `UNKNOWN`.
2. The payment command keeps the customer's funds on hold.
3. The payment is not automatically submitted again.
4. The hold is not captured or released while the outcome remains unknown.
5. The biller's `query_status` operation can be used to investigate the payment outcome.

## 4. Payment Status Retry Schedule

The configured retry delays are:

| Attempt | Delay |
|---|---:|
| First retry | 1 minute |
| Second retry | 5 minutes |
| Third retry | 15 minutes |

These values are exposed through `get_status_retry_delays()`.

**Implementation limitation:** Automatic scheduling and execution of status queries are not implemented. The constants define the intended schedule but do not run background jobs.

## 5. Resolving an Unknown Payment

After a status query:

- `COMPLETED`: the payment can proceed through the successful completion flow.
- `FAILED`: the payment can proceed through the failure flow and release its hold.
- `PENDING` or `UNKNOWN`: keep the payment unresolved and do not release the hold.

The payment command and callback handling are responsible for the payment lifecycle and wallet hold transitions.

## 6. Safety Rules

- Never automatically resubmit a payment after an ambiguous timeout.
- Never release a hold while the payment outcome is unknown.
- Use status queries to investigate uncertain payment outcomes.
- Keep payment submission separate from status reconciliation.
- Protect against duplicate callbacks and repeated settlement operations.

## 7. Implementation Status

Implemented:
- Shared 10-second HTTP request timeout.
- Conversion of HTTPX timeout exceptions into `BillerTimeoutError`.
- Mapping of biller timeout/transport failures to `UNKNOWN` in the payment flow.
- Retaining wallet holds for `PENDING` and `UNKNOWN` outcomes.
- Avoiding automatic payment resubmission after timeout.
- Configured status retry delays of 60, 300, and 900 seconds.
- Unit and integration tests for timeout and hold behavior.

Not implemented:
- Background scheduling and automatic execution of status retries.
- A persistent retry queue or worker for unresolved payments.
