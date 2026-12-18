# Deployment Comparison: Local vs AWS vs Microsoft Azure

## 1. Introduction
PayLink is a FastAPI bill-payment and digital-wallet application implemented as a Modular Monolith.

This document compares the current local Docker deployment with possible future AWS and Azure deployments.

## 2. Current deployment: Local Docker Compose

The current development environment uses:
- Docker and Docker Compose.
- FastAPI application container.
- PostgreSQL database container.
- ElectroCo, AquaCo, and TopUpNet mock biller containers.
- GitHub Actions for automated linting, tests, and Docker image build.

### Current local endpoints

| Component | Host endpoint |
|---|---|
| PayLink API | `http://localhost:8100` |
| Swagger UI | `http://localhost:8100/docs` |
| OpenAPI | `http://localhost:8100/openapi.json` |
| Health | `http://localhost:8100/health` |
| ElectroCo mock | `http://localhost:8101` |
| AquaCo mock | `http://localhost:8102` |
| TopUpNet mock | `http://localhost:8103` |
| PostgreSQL | `localhost:5433` |

The API connects to PostgreSQL through the Docker Compose service network. The database is not exposed using the same host port as the API.

### Advantages
- No cloud hosting subscription is required for local demonstrations.
- Easy to run and debug.
- Provides a repeatable container-based environment.
- Suitable for development, integration testing, and project demonstration.

### Limitations
- Availability depends on the host machine.
- Scaling and failover are not configured as production infrastructure.
- Backups, monitoring, and security updates require operational management.
- The mock billers are for testing, not real payment processing.

## 3. Future option: Amazon Web Services

Possible services:
- Amazon ECS with AWS Fargate for container hosting.
- Amazon ECR for container images.
- Amazon RDS for PostgreSQL.
- Application Load Balancer for inbound traffic.
- CloudWatch for logs and monitoring.
- AWS Secrets Manager for credentials.

Advantages include managed container hosting, database backup options, and integration with cloud monitoring and security services.

Disadvantages include configuration complexity, cloud costs, and the need to manage network permissions and infrastructure.

## 4. Future option: Microsoft Azure

Possible services:
- Azure Container Apps for container hosting.
- Azure Container Registry for images.
- Azure Database for PostgreSQL Flexible Server.
- Azure Monitor and Log Analytics for monitoring.
- Azure Key Vault for secrets.

Advantages include managed container hosting, scaling options, and integration with Azure identity and monitoring services.

Disadvantages include cloud costs, configuration effort, and the need to manage database and network security.

## 5. Comparison

| Criteria | Local Docker Compose | AWS | Azure |
|---|---|---|---|
| Initial setup | Simple | More complex | More complex |
| Operating cost | Local hardware and electricity | Usage-based cloud costs | Usage-based cloud costs |
| Scaling | Manual | Managed options | Managed options |
| Database | PostgreSQL container | Managed PostgreSQL option | Managed PostgreSQL option |
| Backups | Must be configured and verified | Managed options | Managed options |
| Monitoring | Local logs and tools | CloudWatch | Azure Monitor |
| Production suitability | Demonstration/development | Suitable with secure configuration | Suitable with secure configuration |

## 6. Cost considerations
Exact cloud costs depend on region, compute sizing, database configuration, storage, networking, and traffic. Use the providers' pricing calculators before selecting a production configuration.

## 7. Recommendation
Local Docker Compose is appropriate for the current development, testing, and demonstration phase.

AWS and Azure are possible future hosting choices. A production decision should follow a deployment design covering availability, database backups, secrets, monitoring, network security, recovery, and expected traffic.

## 8. Deployment and rollback status
The current CI workflow installs dependencies, runs Ruff, runs pytest with the configured coverage threshold, and builds a Docker image. It does **not** deploy the application to AWS, Azure, or a production environment.

No automated production rollback pipeline is currently claimed. A future deployment process should use versioned images, health checks, database migration planning, and a documented rollback procedure.

## 9. Official references
- AWS ECS: https://aws.amazon.com/ecs/
- AWS Fargate: https://aws.amazon.com/fargate/
- Amazon RDS for PostgreSQL: https://aws.amazon.com/rds/postgresql/
- Azure Container Apps: https://azure.microsoft.com/en-us/products/container-apps/
- Azure Database for PostgreSQL: https://azure.microsoft.com/en-us/products/postgresql/
