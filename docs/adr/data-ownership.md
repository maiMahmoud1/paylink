# ADR 002: Data Ownership

## Status

Proposed

## Context

PayLink is developed as a Modular Monolith with multiple business modules.

The system contains several modules, including:

- Biller Catalog
- Fees and Commissions
- Fraud Detection
- Idempotency
- Wallet Management
- Payment Processing
- Biller Integration
- Notifications

Without clear data ownership, modules may directly modify data belonging to other modules. This can create tight coupling, inconsistent business rules, and difficulties during integration.

## Decision

Each module is responsible for managing its own data and enforcing its own business rules.

The ownership is defined as follows:

| Module | Owned Data | Responsibility |
|---|---|---|
| Biller Catalog | Billers and Services | Manages biller information, service definitions, required fields, and service availability. |
| Fees and Commissions | Fee Strategies, Promotions, Commission Rules | Calculates transaction fees, applies promotions, and calculates agent commissions. |
| Fraud Detection | Fraud Rules, Blocked Accounts, Attempt Records | Evaluates payment risk, enforces limits, and manages account blocking. |
| Idempotency | Idempotency Keys and Request Records | Prevents duplicate processing and detects conflicting requests. |
| Wallet Management | Wallets and Ledger Entries | Manages wallet balances and financial transaction records. |
| Payment Processing | Payment Records and Payment Status | Coordinates payment lifecycle and processing operations. |
| Biller Integration | Biller Connection Configurations | Handles communication with external billers. |
| Notifications | Notification Records | Manages payment-related notifications. |

## Integration Rules

1. A module must not directly modify another module's owned data.
2. Modules should interact through public service interfaces or defined event contracts.
3. Each module is responsible for validating changes to its own data.
4. Shared data access must be coordinated through the owning module.
5. Payment-related events should communicate important state changes between modules without exposing internal implementation details.

## Consequences

### Positive

- Clear responsibility for data and business rules.
- Reduced coupling between modules.
- Easier independent development and testing.
- Safer integration between team members.
- Better maintainability and future scalability.

### Negative

- Modules need clearly defined interfaces.
- Some operations require coordination between multiple modules.
- Event-based communication introduces additional complexity.
- In-memory storage must eventually be replaced or supported by persistent storage.

## Notes

This decision defines logical data ownership within the Modular Monolith. It does not require separate databases for each module.

The implementation should preserve module boundaries even when modules share the same database.
