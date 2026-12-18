# Pattern: State (payment life cycle)

## Problem
A payment has 8 states and only 9 allowed transitions according to the project brief (section 2.5). Checking the status with if/elif in every service method scatters the rules and makes it easy to allow forbidden transitions.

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
        if self.status in ("FAILED", "UNKNOWN"):
            self.status = "REFUNDED"
```

## AI refactoring prompt
Reconstructed prompt based on the implemented solution (not a verbatim historical prompt):

"Refactor the payment lifecycle using the State design pattern. Represent each payment status as a state class, and allow each state to handle only the events permitted by the project lifecycle specification. Reject invalid transitions without changing the current state or recording history. Preserve transition history with timestamps and reasons. Ensure UNKNOWN cannot be refunded directly: it must first become FAILED. Add tests for every state-event combination."

## AI answer (summary)
The solution delegates lifecycle events to the current state object. Each concrete state implements only its allowed transitions, while the base state rejects unsupported events. The Payment object records successful transitions and exposes its current status and whether it is final.

## My critique
The transition table must match the project brief exactly. UNKNOWN must not transition directly to REFUNDED; it must first become FAILED. Rejecting and refusing payments require a non-empty reason. Invalid transitions must not change the status or append to history.

## Final code
- `app/modules/payments/domain.py`: State pattern implementation using `_State` and concrete state classes.
- Tests: `tests/unit/test_payment_state.py` (56 state-event combinations, plus lifecycle, history, reason-validation, and final-state tests).