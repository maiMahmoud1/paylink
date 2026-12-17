# ADR-001: Modular Monolith Architecture

- Status: Proposed for team review
- Decision owner: Member 1 (shared architecture responsibility)

## Context

PayLink requires clear module ownership, reliable financial transactions, and a practical deployment for the student project.

## Options

### Option A: Modular monolith

Modules run in one application and communicate through explicit service interfaces and domain events.

- Pros: simpler local deployment, one database transaction when needed, lower operational overhead.
- Cons: module boundaries need discipline; scaling modules independently is limited.

### Option B: Microservices

Each module runs and deploys independently.

- Pros: independent scaling and deployment.
- Cons: distributed transactions, more network failure modes, and more deployment complexity.

## Decision

Use a modular monolith for the core system. Keep Accounts & Wallet behind service functions and API boundaries. Evolve Reconciliation and Notifications to event-driven processing as required by Phase 2.

## Consequences

- Modules must not update another module's tables directly.
- Cross-module operations use public service interfaces or events.
- The team must document ownership of each table and event.
- This ADR must be reviewed with the team because it is a shared architecture decision.
