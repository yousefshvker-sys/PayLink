# Pattern: Chain of Responsibility (fraud checks)

## Problem
Before a payment is accepted we check: blocked account, single-payment limits,
daily limit (depends on the verification level) and velocity (more than 5
payments in 60 seconds). Putting all of this in one function makes it long, and
every new rule means editing the same function and risking the old rules.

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
        return False, "velocity"   # BUG-PRONE: is the 6th payment rejected, or the 7th?
    return True, None
```

## AI refactoring prompt
(paste the prompt you used here)

## AI answer (summary)
(2-3 lines)

## My critique
(what was wrong, unnecessary or risky in the AI answer)

## Final code
`app/modules/fraud/domain.py` (classes `FraudRule`, `BlockedAccountRule`, ...)
`app/modules/fraud/factory.py` (builds the chain from config)
Tests: `tests/unit/test_fraud.py` (23 tests, boundaries included)
