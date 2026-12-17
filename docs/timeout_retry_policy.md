# Biller Timeout and Retry Policy

## 1. Purpose

This document defines how PayLink handles biller communication timeouts and payment status retries.

The policy is designed to prevent duplicate payments and ensure that customer funds are not released before the biller's payment outcome is known.

## 2. Biller Request Timeout

All synchronous requests to ElectroCo must use a timeout of 10 seconds.

If a request exceeds this limit, the integration layer raises a `BillerTimeoutError`.

The timeout applies to:
- Bill inquiries.
- Payment submissions.
- Payment status queries.

## 3. Payment Timeout Handling

If an ElectroCo payment submission times out, PayLink must treat the payment outcome as unknown.

The expected payment behavior is:

1. Mark the payment as `Unknown`.
2. Keep the customer's funds on hold.
3. Inform the customer that the payment is still being processed.
4. Do not automatically submit the same payment again.
5. Query the biller's payment status to determine the final outcome.

A timeout does not prove that the biller failed to receive the payment.

## 4. Payment Status Retry Schedule

When a payment outcome is unknown, the status should be queried according to this schedule:

| Attempt | Delay after previous event |
|---|---:|
| First status query | 1 minute |
| Second status query | 5 minutes |
| Third status query | 15 minutes |

A maximum of three scheduled status retries is defined by this policy.

The current implementation exposes these retry delays as configuration constants. Automatic scheduling and execution of these queries have not yet been implemented.

## 5. Final Payment Outcome

After querying the biller:

- If the biller confirms successful payment, the payment should become `Completed`.
- If the biller confirms that the payment was not made or was rejected, the payment should become `Failed` and the hold may be released.
- If the outcome remains unknown, the payment must remain `Unknown` and the hold must not be released automatically.

The payment lifecycle and hold-release transitions are handled by the Payment Processing module.

## 6. Safety Rules

- Never automatically retry a payment submission after an ambiguous timeout.
- Never release a customer hold while the payment outcome is unknown.
- Use status queries to resolve uncertain payment outcomes.
- Avoid duplicate charges by keeping payment submission separate from status-reconciliation operations.

## 7. Implementation Status

Currently implemented:
- 10-second timeout for ElectroCo V1 and V2 requests.
- Conversion of HTTPX timeout exceptions into `BillerTimeoutError`.
- Configured status retry delays of 60, 300, and 900 seconds.
- Unit tests for timeout conversion and retry delay configuration.

Pending integration:
- Mapping `BillerTimeoutError` to the `Unknown` payment state.
- Keeping the wallet hold when the payment is unknown.
- Automatically scheduling and executing status queries.
- Applying final payment state transitions through the Payment Processing module.

These pending items require integration with the Payment Processing module.