# ADR-003: Logical Data Ownership

- **Status:** Accepted as a modular-monolith design rule
- **Decision date:** 2026-12-18

## Context
PayLink contains multiple business modules sharing one application and database. Without ownership rules, modules can become tightly coupled through direct updates to each other's data.

## Options considered

### Option A: Separate database for every module
- Pros: strong physical isolation and independent database evolution.
- Cons: operational overhead, distributed transactions, and unnecessary complexity for this project.

### Option B: One shared database with no ownership boundaries
- Pros: simple queries and initial implementation.
- Cons: modules can bypass each other's business rules and create hidden dependencies.

### Option C: Shared database with logical module ownership
- Pros: one manageable database while preserving responsibility boundaries.
- Cons: requires discipline and public interfaces for cross-module operations.

## Decision
Use **Option C**. The application uses a shared database, while each module remains responsible for its own business rules and data access.

## Logical ownership

| Module | Logical responsibility |
|---|---|
| Biller Catalog | Biller and service definitions |
| Fees and Commissions | Fee strategies, fee rules, promotions, and commission calculations |
| Fraud Detection | Fraud rules, blocked-account checks, and attempt validation |
| Wallet Management | Wallet balances, holds, and ledger operations |
| Payment Processing | Payment orchestration and payment lifecycle |
| Biller Integration | External biller communication and adapter configuration |
| Reconciliation | Settlement comparison and mismatch reporting |
| Notifications | Payment-related notification behavior where implemented |

This table describes logical responsibility. It does not imply that every module has a separate database, schema, or independently deployed service.

## Integration rules
1. A module should not directly change another module's data while bypassing its public service operations.
2. Cross-module operations should use public service interfaces or defined event contracts.
3. Financial changes must preserve wallet and ledger invariants.
4. Event consumers must account for duplicate delivery where applicable.
5. Ownership changes must be reflected in the relevant documentation and tests.

## Consequences

### Positive
- Clear responsibility for business rules.
- Reduced accidental coupling.
- Easier module-level testing and maintenance.

### Negative
- Cross-module operations require explicit interfaces.
- Some workflows require coordination between multiple modules.
- A shared database still requires careful transaction and concurrency handling.

## Scope and limitations
This ADR defines logical ownership only. It does not claim physical database isolation or independent deployment. PostgreSQL is shared by the current Docker Compose application.
