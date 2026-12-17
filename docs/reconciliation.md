# Reconciliation

## Input CSV

Required columns:

- `payment_reference`
- `status`
- `amount`

## Matching rule

A row matches only when PayLink has the same payment reference, status, and amount. Missing payments, status differences, and amount differences are stored in `reconciliation_mismatches`.

## Hard Case #7

If PayLink marks a payment as `failed` while the biller settlement file says `completed`, the row is flagged for support review. Reconciliation does not automatically change the wallet or payment state.

## Event-driven integration

The current implementation is a synchronous service boundary. For the full Phase 2 event-driven requirement, publish a `SettlementReconciliationRequested` event to the team's chosen event bus and run reconciliation in a worker/consumer. Do not introduce a second broker until the team has selected and configured one.
