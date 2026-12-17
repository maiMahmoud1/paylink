-- PayLink Database Schema (Phase 1) - MySQL 8.0
-- 11 Core Tables | Ledger-Driven Balances | DECIMAL(14,2) Precision

CREATE DATABASE IF NOT EXISTS paylink_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE paylink_db;

-- 1. users
CREATE TABLE users (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    full_name VARCHAR(255) NOT NULL,
    email VARCHAR(255) NOT NULL UNIQUE,
    phone VARCHAR(32) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(32) NOT NULL,                         -- customer, agent, admin, support
    verification_level VARCHAR(16) NOT NULL DEFAULT 'basic',
    is_blocked BOOLEAN NOT NULL DEFAULT FALSE,
    blocked_until TIMESTAMP NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT chk_users_verification CHECK (verification_level IN ('basic', 'verified'))
) ENGINE=InnoDB;

-- 2. agents
CREATE TABLE agents (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL UNIQUE,
    terminal_code VARCHAR(64) NOT NULL UNIQUE,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_agents_user FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB;

-- 3. wallets
CREATE TABLE wallets (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL UNIQUE,
    currency CHAR(3) NOT NULL DEFAULT 'EGP',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_wallets_user FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB;

-- 4. billers
CREATE TABLE billers (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    code VARCHAR(64) NOT NULL UNIQUE,                  -- ElectroCo, AquaCo, TopUpNet, NetCo
    name VARCHAR(255) NOT NULL,
    protocol_type VARCHAR(64) NOT NULL,                -- REST_JSON, SOAP_XML, WEBHOOK, CSV_BATCH
    api_version VARCHAR(16) NOT NULL DEFAULT 'v1',
    protocol_metadata JSON NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 5. biller_services
CREATE TABLE biller_services (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    biller_id BIGINT NOT NULL,
    code VARCHAR(64) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL,
    required_field_label VARCHAR(128) NOT NULL,
    min_amount DECIMAL(14,2) NOT NULL,
    max_amount DECIMAL(14,2) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_biller_services_biller FOREIGN KEY (biller_id) REFERENCES billers(id),
    CONSTRAINT chk_service_amounts CHECK (min_amount >= 0 AND max_amount >= min_amount)
) ENGINE=InnoDB;

-- 6. payments
CREATE TABLE payments (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    payment_ref VARCHAR(128) NOT NULL UNIQUE,
    idempotency_key VARCHAR(128) NOT NULL UNIQUE,
    service_id BIGINT NOT NULL,
    agent_id BIGINT NULL,
    account_identifier VARCHAR(128) NOT NULL,
    bill_amount DECIMAL(14,2) NOT NULL,
    fee_amount DECIMAL(14,2) NOT NULL DEFAULT 0.00,
    total_amount DECIMAL(14,2) NOT NULL,
    commission_amount DECIMAL(14,2) NOT NULL DEFAULT 0.00,
    state VARCHAR(32) NOT NULL DEFAULT 'Initiated',
    failure_reason VARCHAR(255) NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_payments_service FOREIGN KEY (service_id) REFERENCES biller_services(id),
    CONSTRAINT fk_payments_agent FOREIGN KEY (agent_id) REFERENCES agents(id),
    CONSTRAINT chk_payments_state CHECK (
        state IN (
            'Initiated',
            'FundsHeld',
            'Rejected',
            'SentToBiller',
            'Completed',
            'Failed',
            'Unknown',
            'Refunded'
        )
    ),
    CONSTRAINT chk_payments_amounts CHECK (
        bill_amount >= 0 AND fee_amount >= 0 AND total_amount >= 0 AND commission_amount >= 0
    )
) ENGINE=InnoDB;

-- 7. ledger_entries
CREATE TABLE ledger_entries (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    wallet_id BIGINT NOT NULL,
    payment_id BIGINT NULL,
    entry_type VARCHAR(32) NOT NULL,                   -- TOPUP, HOLD, RELEASE, CAPTURE, REFUND
    bucket VARCHAR(16) NOT NULL,                       -- AVAILABLE or HELD
    amount DECIMAL(14,2) NOT NULL,
    reference_key VARCHAR(128) NOT NULL,
    description VARCHAR(255) NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_ledger_wallet FOREIGN KEY (wallet_id) REFERENCES wallets(id),
    CONSTRAINT fk_ledger_payment FOREIGN KEY (payment_id) REFERENCES payments(id),
    CONSTRAINT chk_ledger_bucket CHECK (bucket IN ('AVAILABLE', 'HELD')),
    INDEX idx_ledger_wallet_bucket (wallet_id, bucket),
    INDEX idx_ledger_reference (reference_key)
) ENGINE=InnoDB;

-- 8. payment_attempts
CREATE TABLE payment_attempts (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    payment_id BIGINT NOT NULL,
    attempt_number INT NOT NULL DEFAULT 1,
    status VARCHAR(32) NOT NULL,                       -- SENT, TIMEOUT, SUCCESS, REFUSED, CALLBACK_RECEIVED
    request_payload JSON NULL,
    response_payload JSON NULL,
    error_message VARCHAR(255) NULL,
    next_retry_at TIMESTAMP NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_attempts_payment FOREIGN KEY (payment_id) REFERENCES payments(id),
    INDEX idx_attempts_retry (status, next_retry_at)
) ENGINE=InnoDB;

-- 9. notifications
CREATE TABLE notifications (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    payment_id BIGINT NULL,
    channel VARCHAR(16) NOT NULL,                      -- SMS, EMAIL, PUSH
    status VARCHAR(32) NOT NULL DEFAULT 'pending',     -- pending, sent, undelivered
    retry_count INT NOT NULL DEFAULT 0,
    payload JSON NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_notifications_user FOREIGN KEY (user_id) REFERENCES users(id),
    CONSTRAINT fk_notifications_payment FOREIGN KEY (payment_id) REFERENCES payments(id),
    CONSTRAINT chk_notifications_channel CHECK (channel IN ('SMS', 'EMAIL', 'PUSH')),
    CONSTRAINT chk_notifications_retries CHECK (retry_count >= 0 AND retry_count <= 3)
) ENGINE=InnoDB;

-- 10. reconciliation_items
CREATE TABLE reconciliation_items (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    biller_id BIGINT NOT NULL,
    batch_ref VARCHAR(128) NOT NULL,
    payment_ref VARCHAR(128) NOT NULL,
    biller_amount DECIMAL(14,2) NULL,
    paylink_amount DECIMAL(14,2) NULL,
    paylink_status VARCHAR(32) NULL,
    mismatch_type VARCHAR(64) NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'open',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_reconciliation_biller FOREIGN KEY (biller_id) REFERENCES billers(id),
    INDEX idx_reconciliation_batch (biller_id, batch_ref)
) ENGINE=InnoDB;

-- 11. audit_logs
CREATE TABLE audit_logs (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    actor_user_id BIGINT NULL,
    action_type VARCHAR(64) NOT NULL,
    entity_type VARCHAR(64) NOT NULL,
    entity_id VARCHAR(128) NOT NULL,
    reason VARCHAR(255) NULL,
    metadata_json JSON NULL,
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_audit_actor FOREIGN KEY (actor_user_id) REFERENCES users(id),
    INDEX idx_audit_entity (entity_type, entity_id)
) ENGINE=InnoDB;
