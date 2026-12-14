# Design Patterns

This document describes the design patterns used in the PayLink project for fee calculation and fraud detection.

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
3. If an active promotion exists, the fee becomes zero.
4. Otherwise, the selected strategy calculates the fee.
5. The service returns the bill amount, fee amount, and total amount.

### Benefits
- Each fee calculation algorithm is isolated in its own class.
- New fee strategies can be added without rewriting the existing calculation logic.
- The service does not need to know the internal details of each calculation algorithm.
- The design follows the Open/Closed Principle.

## 2. Chain of Responsibility – Fraud Detection

### Purpose
The Chain of Responsibility Pattern organizes fraud checks as a sequence of independent rules. Each rule evaluates a payment and can reject it before it proceeds to the next rule.

### Implementation
The pattern is implemented in:
- `app/modules/fraud/rules.py`
- `app/modules/fraud/service.py`

The main components are:

- `FraudRule`: Abstract base class defining the `check()` interface.
- `AmountLimitRule`: Rejects payments below 5 EGP or above 10,000 EGP.
- `DailyLimitRule`: Checks whether the daily total plus the current payment exceeds the user's verification-level limit.
- `FraudService`: Executes the rules in order and stops when a rule rejects the payment.

The daily limits are:
- Basic account: 5,000 EGP.
- Verified account: 30,000 EGP.

### Workflow
1. `FraudService` checks whether the account is manually blocked.
2. It checks whether the account is temporarily blocked due to excessive attempts.
3. It tracks the user's recent attempts and blocks the account after more than five attempts within 60 seconds.
4. It executes the fraud rules in order.
5. If any rule rejects the payment, the service immediately returns the rejection reason.
6. If all rules pass, the payment passes the fraud checks.

### Benefits
- Each fraud rule has one clear responsibility.
- New fraud rules can be introduced without placing all validation logic inside one large method.
- The rules are evaluated in a defined order.
- Processing stops as soon as a rule rejects the payment.

### Implementation Note
The current implementation uses an ordered list of rule objects inside `FraudService`. Each rule is called sequentially, and processing stops on the first rejection. This provides a Chain of Responsibility-style validation pipeline, although the handlers are not connected through explicit next-handler references.

## 3. Summary

| Pattern | Module | Main Responsibility |
|---|---|---|
| Strategy | Fees | Selects the appropriate fee calculation algorithm. |
| Chain of Responsibility | Fraud | Executes independent fraud checks in sequence. |
