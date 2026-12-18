# Pattern: Chain of Responsibility (fraud checks)

## Problem
Before a payment is accepted we check: blocked account, single-payment limits, daily limit (depending on verification level), and velocity (more than 5 payments in 60 seconds). Putting all checks in one function makes it difficult to maintain and extend.

## Code before
```python
def check_payment(user, amount, daily_total, recent):
    if user.blocked:
        return False, "blocked"
    if amount < 5 or amount > 10000:
        return False, "amount"
    limit = 5000 if user.level == "BASIC" else 30000
    if daily_total + amount > limit:
        return False, "daily limit"
    if len([t for t in recent if now - t < 60]) > 5:
        return False, "velocity"
    return True, None
```

## AI refactoring prompt
Reconstructed prompt based on the implemented solution (not a verbatim historical prompt):

"Refactor the payment fraud checks using the Chain of Responsibility pattern. Create separate rules for blocked accounts, single-payment limits, daily limits based on verification level, and payment velocity. Each rule should either reject the payment or pass it to the next rule. Make the rules independently testable and build the chain using business configuration. Include boundary tests, especially the fifth and sixth payments within the velocity window."

## AI answer (summary)
The solution separates each fraud check into its own rule and links the rules into a chain. A factory builds the chain from configuration, and the first failing rule returns a rejection decision without evaluating later rules.

## My critique
The boundary behavior must be precise: the fifth payment within 60 seconds is allowed, while the sixth is rejected. Only payments inside the time window should count. Unknown verification levels should raise an explicit error instead of silently using another limit.

## Final code
- `app/modules/fraud/domain.py`: fraud rule classes and chain implementation.
- `app/modules/fraud/factory.py`: builds the chain from business configuration.
- Tests: `tests/unit/test_fraud.py` (23 collected test cases).