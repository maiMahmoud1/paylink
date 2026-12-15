# Accounts & Wallet Module

## Responsibilities

- Customer and agent account records
- Verification level
- Wallet available and held balances
- Immutable-style ledger history
- Top-ups, holds, captures, releases and refunds

## Financial rules

- Amounts use SQL `NUMERIC(14,2)` and Python `Decimal`.
- Available and held balances are separate.
- A payment hold moves money from available to held.
- Capture consumes held money.
- Release/refund moves held money back to available.
- Wallet rows are selected with `FOR UPDATE` in write transactions.
- Unique payment references prevent creating a second hold for the same payment.

## Important integration boundary

The payment-processing module should request `place_hold`, `capture_hold`, or `release_hold` through the service interface. It should not edit wallet balances or ledger rows itself.

## Verification limits

Basic: 5,000 EGP daily.
Verified: 30,000 EGP daily.
Single payment: 5 EGP minimum, 10,000 EGP maximum.

The daily-limit check is provided as a service helper and must be called by the payment orchestration flow before placing a hold.
