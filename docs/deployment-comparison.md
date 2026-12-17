# Deployment Comparison: Local vs AWS vs Microsoft Azure

**Status:** Finalized  
**Owner:** Member 2  
**Last Updated:** 2026-12-17  

---

## 1. Introduction

PayLink is a FastAPI-based bill payment and digital wallet system implemented using a Modular Monolith architecture backed by MySQL and SQLAlchemy 2.0.

This document compares three deployment options:

1. Local Deployment using Docker.
2. Amazon Web Services (AWS).
3. Microsoft Azure.

The comparison considers cost, scalability, reliability, security, maintenance, and suitability for the PayLink project.

---

## 2. Deployment Options

### Option 1: Local Deployment

The application runs on a local machine or a dedicated server using Docker and Docker Compose.

**Suggested Components:**
- **Docker:** Packages the FastAPI application.
- **Docker Compose:** Runs the application and MySQL database together.
- **MySQL:** Stores application data (Users, Wallets, Ledger, Billers, Fees, Fraud, Idempotency).
- **GitHub Actions:** Runs automated tests (including transactional MySQL and concurrency tests) and code quality checks.

**Advantages:**
- No cloud hosting subscription is required.
- Full control over the deployment environment.
- Easy to configure and debug during development.
- Suitable for local development and demonstrations.

**Disadvantages:**
- Availability depends on the local machine or server.
- Scaling requires additional infrastructure and manual configuration.
- Backups and security updates must be managed manually.
- Hardware or network failures can make the application unavailable.
- Not ideal for a production payment system without additional infrastructure.

---

### Option 2: Amazon Web Services (AWS)

AWS provides managed cloud infrastructure for deploying containerized applications.

**Suggested Components:**
- **Amazon ECS with AWS Fargate:** Runs the FastAPI Docker container without managing servers.
- **Amazon ECR:** Stores Docker images.
- **Amazon RDS for MySQL:** Provides a managed relational database with ACID compliance and automated backups.
- **Application Load Balancer:** Distributes incoming application traffic.
- **Amazon CloudWatch:** Collects logs and monitoring metrics.
- **AWS Secrets Manager:** Stores sensitive configuration and credentials.
- **GitHub Actions:** Builds and deploys the application.

**Advantages:**
- Supports scalable container deployment.
- Fargate removes the need to manage the underlying servers.
- RDS provides managed database backups, patching, and recovery features.
- Integrates with monitoring, networking, and security services.
- Suitable for production workloads.

**Disadvantages:**
- Requires knowledge of several AWS services.
- Configuration and infrastructure management can be complex.
- Costs may increase with compute, database, networking, and storage usage.
- Requires careful configuration of permissions and network access.

---

### Option 3: Microsoft Azure

Azure provides managed container hosting and database services.

**Suggested Components:**
- **Azure Container Apps:** Runs the FastAPI Docker container.
- **Azure Container Registry (ACR):** Stores Docker images.
- **Azure Database for MySQL Flexible Server:** Provides a managed relational database.
- **Azure Monitor / Log Analytics:** Collects application logs and monitoring data.
- **Azure Key Vault:** Stores secrets and sensitive configuration.
- **GitHub Actions:** Builds and deploys the application.

**Advantages:**
- Managed container hosting reduces infrastructure administration.
- Supports automatic scaling based on application traffic.
- Consumption plan supports scaling down to zero when configured.
- Managed MySQL supports automated backups and high availability options.
- Integrates with Microsoft's identity and monitoring ecosystem.

**Disadvantages:**
- Requires familiarity with Azure services and configuration.
- Database and container resources still generate costs.
- Advanced networking and security configuration may require additional effort.
- Actual costs depend on region, resource configuration, and usage.

---

## 3. Comparison Table

| Criteria | Local Deployment | AWS | Microsoft Azure |
|---|---|---|---|
| Initial Cost | Low | Low initial commitment | Low initial commitment |
| Operating Cost | Hardware and electricity | Pay for used resources | Pay for used resources |
| Scalability | Limited and manual | High | High |
| Availability | Depends on local hardware | Managed availability options | Managed availability options |
| Database Management | Manual | Managed through RDS | Managed through Azure Database |
| Backups | Manual configuration | Managed database backups | Automated database backups |
| Security | Managed by project team | Cloud security services | Cloud security services |
| Maintenance | Mostly manual | Managed services reduce effort | Managed services reduce effort |
| Docker Support | Yes | ECS and Fargate | Container Apps |
| Production Suitability | Limited without extra infrastructure | High | High |

---

## 4. Cost Considerations

Exact monthly costs cannot be determined without selecting a cloud region, compute size, database configuration, storage capacity, and expected traffic.

- Local Deployment has no cloud usage bill, but requires hardware, electricity, internet connectivity, and maintenance.
- AWS charges depend on the selected compute resources, database instance, storage, networking, and monitoring usage.
- Azure Container Apps offers consumption-based pricing, including a monthly free grant for eligible resource consumption. Database and other services are billed separately.

Both cloud providers offer pay-as-you-go options, but actual costs must be estimated using their official pricing calculators before deployment.

---

## 5. Security and Reliability Considerations

For a payment system such as PayLink, deployment should include:

- HTTPS for all external communication.
- Secure storage of database credentials and API secrets.
- Restricted database network access.
- Regular automated database backups.
- Application health checks and monitoring.
- Authentication and authorization for administrative operations.
- Protection against duplicate payment requests (enforced via MySQL `UniqueConstraint` on `idempotency_records`).
- Reliable event publishing (e.g., evolving from the in-process `EventBus` to a Transactional Outbox / message broker in production).
- Logging of important payment and security events.

Cloud hosting does not automatically guarantee application security. The project team remains responsible for secure application code and correct service configuration.

---

## 6. Recommendation

For the current development phase, **Local Deployment using Docker Compose** is recommended because it is simple, inexpensive, and suitable for development, testing, and demonstrations.

For a future production deployment, both AWS and Azure are suitable options:
- **Azure Container Apps** is a practical choice for a relatively simple managed container deployment.
- **AWS ECS with Fargate** provides a flexible container platform with a broad ecosystem of cloud services.

The final cloud provider should be selected based on the team's experience, expected workload, required availability, deployment region, and estimated operating cost.

---

## 7. Official References

- AWS ECS Pricing: https://aws.amazon.com/ecs/pricing/
- AWS Fargate Pricing: https://aws.amazon.com/fargate/pricing/
- Amazon RDS Documentation: https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/
- Azure Container Apps Pricing: https://azure.microsoft.com/en-us/pricing/details/container-apps/
- Azure Database for MySQL: https://learn.microsoft.com/en-us/azure/mysql/flexible-server/overview
