# ADR-001: Modular Monolith Architecture

- **Status:** Accepted
- **Decision owner:** PayLink project team
- **Decision date:** 2026-12-18

## Context
PayLink combines wallet management, biller catalog, fees, fraud detection, payment processing, and external biller integrations. The project needs clear module boundaries without the operational overhead of independently deployed services.

## Options considered

### Option A: Modular Monolith
One deployable application containing modules with explicit service interfaces and event contracts.

- Pros: simpler deployment, lower operational overhead, easier local integration and testing.
- Cons: requires discipline around module boundaries; modules cannot scale independently.

### Option B: Microservices
Each business module runs as an independently deployed service.

- Pros: independent deployment and scaling; stronger runtime isolation.
- Cons: distributed transactions, network failure handling, service discovery, and significantly more infrastructure.

### Option C: Traditional Layered Monolith without explicit module boundaries
A single application organized mainly by technical layers.

- Pros: simple initial structure.
- Cons: business responsibilities can become mixed, increasing coupling as the project grows.

## Decision
Use a **Modular Monolith implemented with layered architecture**. Keep business responsibilities within their modules and expose cross-module operations through service interfaces and defined event contracts.

## Consequences
- Modules remain independently understandable and testable.
- The application is deployed as one main API service.
- Modules share the configured PostgreSQL database but must respect logical data ownership.
- The current EventBus is in-process; it is not an external message broker.
- Independent module deployment and scaling are not provided.
- Future migration to distributed services would require additional infrastructure and distributed-consistency design.

## Verification
The integrated application runs through Docker Compose. Module tests, integration tests, linting, and the Docker build are part of the project verification workflow.
