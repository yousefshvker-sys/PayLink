# Pattern: State (payment life cycle)

## Problem
A payment has 8 states and only 9 allowed transitions (brief, section 2.5).
Checking the status with if/elif in every service method scatters the rules
and makes it easy to allow a forbidden transition by mistake.

## Code before
```python
class Payment:
    def __init__(self):
        self.status = "INITIATED"

    def confirm(self):
        if self.status == "SENT_TO_BILLER" or self.status == "UNKNOWN":
            self.status = "COMPLETED"
        else:
            raise Exception("bad state")

    def release_hold(self):
        # BUG-PRONE: easy to forget that UNKNOWN must never be refunded
        if self.status in ("FAILED", "UNKNOWN"):
            self.status = "REFUNDED"
```

## AI refactoring prompt
(paste the prompt you used here)

## AI answer (summary)
(2-3 lines)

## My critique
(what was wrong, unnecessary or risky in the AI answer)

## Final code
`app/modules/payments/domain.py` (see classes `_State`, `_Initiated`, ...)
Tests: `tests/unit/test_payment_state.py` (56 state x event combinations)
