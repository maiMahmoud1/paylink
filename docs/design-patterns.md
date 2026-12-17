# Design Patterns

This document describes the design patterns used in the PayLink project for fee calculation and fraud detection.

**Status:** Updated  
**Owner:** Member 2  
**Last Updated:** 2026-12-17  

---

## 1. Strategy Pattern – Fee Calculation

### Purpose
The Strategy Pattern allows the system to select different fee calculation algorithms at runtime without changing the main fee service.

### Implementation
The pattern is implemented in `app/modules/fees/strategies.py`.

- `FeeStrategy`: Abstract base class that defines the `calculate()` method.
- `FixedFeeStrategy`: Calculates a fixed fee of 2.50 EGP.
- `MobileFeeStrategy`: Calculates 1.5% of the bill amount, with a minimum fee of 1.00 EGP.
- `InternetFeeStrategy`: Charges 2.00 EGP for amounts up to 200 EGP and 4.00 EGP for larger amounts.

The `FeeService` maintains a mapping between service types and their corresponding strategies.

### Workflow
1. The client sends a fee calculation request with a service type and bill amount.
2. `FeeService` looks up the corresponding strategy.
3. If an active promotion exists in MySQL, the fee becomes zero.
4. Otherwise, the selected strategy calculates the fee.
5. The service returns the bill amount, fee amount, and total amount.

### Benefits
- Each fee calculation algorithm is isolated in its own class.
- New fee strategies can be added without rewriting the existing calculation logic.
- The service does not need to know the internal details of each calculation algorithm.
- The design follows the Open/Closed Principle.

---

## 2. Chain of Responsibility – Fraud Detection

### Purpose
The Chain of Responsibility Pattern organizes fraud checks as a sequence of independent, linked handlers. Each rule evaluates a payment and either rejects it immediately or forwards it to the next rule in the chain.

### Implementation
The pattern is implemented in:
- `app/modules/fraud/rules.py`
- `app/modules/fraud/service.py`
- `app/modules/fraud/adapter.py`

The main components are:

- `FraudRule`: Abstract base class defining `_next_rule`, `set_next(rule)`, `handle(...)`, and the abstract `check(...)` method.
- `AmountLimitRule`: Rejects payments below 5 EGP or above 10,000 EGP.
- `DailyLimitRule`: Checks whether the daily total plus the current payment exceeds the user's verification-level limit.
- `build_fraud_chain()`: Links the handlers explicitly using `amount_rule.set_next(daily_rule)`.
- `FraudService`: Executes `self.rule_chain.handle(...)` after checking account blocks and attempt rate limits in MySQL.
- `FraudServiceAdapter`: Decouples `FraudService` from Member 1's data sources by retrieving `verification_level` (from `User`) and `daily_total` (from `LedgerEntry`) via `Member1VerificationProvider` and `Member1DailyTotalProvider`.

The daily limits are:
- Basic account: 5,000 EGP.
- Verified account: 30,000 EGP.

### Workflow
1. `FraudServiceAdapter.validate()` fetches `verification_level` and `daily_total` from Member 1's MySQL models.
2. `FraudService` checks whether the account is manually or temporarily blocked (10 minutes after 5 attempts within 60 seconds).
3. It executes the linked rule chain via `self.rule_chain.handle(...)`.
4. If any rule rejects the payment, the chain stops immediately, persists the attempt in MySQL, publishes `FraudCheckRejected`, and returns the rejection reason.
5. If all rules pass, the payment passes the fraud checks and the attempt is recorded in MySQL.

### Benefits
- Each fraud rule has a single, clear responsibility.
- Handlers are explicitly linked via `set_next()` / `handle()`, following the classic Chain of Responsibility structure.
- New fraud rules can be added or reordered inside `build_fraud_chain()` without modifying existing rules or `FraudService`.
- Processing short-circuits immediately on the first rejection.

---

## 3. Adapter Pattern – Fraud Data Integration

### Purpose
The Adapter Pattern decouples `FraudService` from Member 1's database models (`User` and `LedgerEntry`), allowing fraud validation to receive verified data without tight coupling or relying on untrusted client request fields.

### Implementation
Implemented in `app/modules/fraud/adapter.py` using Python `Protocol` interfaces (`UserVerificationProvider`, `DailyTotalProvider`) and concrete Member 1 implementations (`Member1VerificationProvider`, `Member1DailyTotalProvider`).

---

## 4. Summary

| Pattern | Module | Main Responsibility |
|---|---|---|
| Strategy | Fees | Selects the appropriate fee calculation algorithm. |
| Chain of Responsibility | Fraud | Links and executes independent fraud checks sequentially. |
| Adapter | Fraud | Decouples fraud checks from Member 1's User/Wallet data sources. |# Design Patterns

This document describes the design patterns used in the PayLink project for fee calculation and fraud detection.

**Status:** Updated  
**Owner:** Member 2  
**Last Updated:** 2026-12-17  

---

## 1. Strategy Pattern – Fee Calculation

### Purpose
The Strategy Pattern allows the system to select different fee calculation algorithms at runtime without changing the main fee service.

### Implementation
The pattern is implemented in `app/modules/fees/strategies.py`.

- `FeeStrategy`: Abstract base class that defines the `calculate()` method.
- `FixedFeeStrategy`: Calculates a fixed fee of 2.50 EGP.
- `MobileFeeStrategy`: Calculates 1.5% of the bill amount, with a minimum fee of 1.00 EGP.
- `InternetFeeStrategy`: Charges 2.00 EGP for amounts up to 200 EGP and 4.00 EGP for larger amounts.

The `FeeService` maintains a mapping between service types and their corresponding strategies.

### Workflow
1. The client sends a fee calculation request with a service type and bill amount.
2. `FeeService` looks up the corresponding strategy.
3. If an active promotion exists in MySQL, the fee becomes zero.
4. Otherwise, the selected strategy calculates the fee.
5. The service returns the bill amount, fee amount, and total amount.

### Benefits
- Each fee calculation algorithm is isolated in its own class.
- New fee strategies can be added without rewriting the existing calculation logic.
- The service does not need to know the internal details of each calculation algorithm.
- The design follows the Open/Closed Principle.

---

## 2. Chain of Responsibility – Fraud Detection

### Purpose
The Chain of Responsibility Pattern organizes fraud checks as a sequence of independent, linked handlers. Each rule evaluates a payment and either rejects it immediately or forwards it to the next rule in the chain.

### Implementation
The pattern is implemented in:
- `app/modules/fraud/rules.py`
- `app/modules/fraud/service.py`
- `app/modules/fraud/adapter.py`

The main components are:

- `FraudRule`: Abstract base class defining `_next_rule`, `set_next(rule)`, `handle(...)`, and the abstract `check(...)` method.
- `AmountLimitRule`: Rejects payments below 5 EGP or above 10,000 EGP.
- `DailyLimitRule`: Checks whether the daily total plus the current payment exceeds the user's verification-level limit.
- `build_fraud_chain()`: Links the handlers explicitly using `amount_rule.set_next(daily_rule)`.
- `FraudService`: Executes `self.rule_chain.handle(...)` after checking account blocks and attempt rate limits in MySQL.
- `FraudServiceAdapter`: Decouples `FraudService` from Member 1's data sources by retrieving `verification_level` (from `User`) and `daily_total` (from `LedgerEntry`) via `Member1VerificationProvider` and `Member1DailyTotalProvider`.

The daily limits are:
- Basic account: 5,000 EGP.
- Verified account: 30,000 EGP.

### Workflow
1. `FraudServiceAdapter.validate()` fetches `verification_level` and `daily_total` from Member 1's MySQL models.
2. `FraudService` checks whether the account is manually or temporarily blocked (10 minutes after 5 attempts within 60 seconds).
3. It executes the linked rule chain via `self.rule_chain.handle(...)`.
4. If any rule rejects the payment, the chain stops immediately, persists the attempt in MySQL, publishes `FraudCheckRejected`, and returns the rejection reason.
5. If all rules pass, the payment passes the fraud checks and the attempt is recorded in MySQL.

### Benefits
- Each fraud rule has a single, clear responsibility.
- Handlers are explicitly linked via `set_next()` / `handle()`, following the classic Chain of Responsibility structure.
- New fraud rules can be added or reordered inside `build_fraud_chain()` without modifying existing rules or `FraudService`.
- Processing short-circuits immediately on the first rejection.

---

## 3. Adapter Pattern – Fraud Data Integration

### Purpose
The Adapter Pattern decouples `FraudService` from Member 1's database models (`User` and `LedgerEntry`), allowing fraud validation to receive verified data without tight coupling or relying on untrusted client request fields.

### Implementation
Implemented in `app/modules/fraud/adapter.py` using Python `Protocol` interfaces (`UserVerificationProvider`, `DailyTotalProvider`) and concrete Member 1 implementations (`Member1VerificationProvider`, `Member1DailyTotalProvider`).

---

## 4. Summary

| Pattern | Module | Main Responsibility |
|---|---|---|
| Strategy | Fees | Selects the appropriate fee calculation algorithm. |
| Chain of Responsibility | Fraud | Links and executes independent fraud checks sequentially. |
| Adapter | Fraud | Decouples fraud checks from Member 1's User/Wallet data sources. |
