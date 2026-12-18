# Transactional Outbox Pattern

## Problem
A payment operation may need to update the database and publish an event. If the database update succeeds but event delivery fails, other parts of the system may never learn about the payment result.

## Before
Publishing an event directly as a separate operation from the payment transaction can create inconsistent results when one operation succeeds and the other fails.

## AI Refactoring Prompt
Introduce the Transactional Outbox pattern so payment state changes and event records are stored in the same database transaction. Keep event delivery separate from the main payment operation.

## Proposed Solution
PayLink stores an outbox event in the same database transaction as a payment state transition. A separate processing component can later read pending events, deliver notifications, and update their processing status.

## Final Implementation
The project includes:
- `OutboxEvent` model in `app/modules/payments/models.py`.
- Outbox table migration in `migrations/versions/c7e91a42b603_create_outbox_events.py`.
- Event creation in the payment transition logic in `app/modules/payments/service.py`.

The event contains the payment identifier, event type, payload, processing status, and retry-related fields.

## Critique
The pattern prevents losing the event record when the payment transaction commits. However, an outbox table alone does not provide event delivery. A worker, retry policy, and monitoring are still needed.

## Benefits
- Keeps payment changes and event records transactionally consistent.
- Supports reliable asynchronous processing.
- Allows retries without repeating the original payment operation.
- Provides a foundation for notifications and reconciliation.
