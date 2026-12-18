# ADR 003: Use Biller Adapters and a Transactional Outbox

## Status
Accepted for the adapter and outbox foundations. Background delivery remains future work.

## Context
PayLink integrates with multiple billers that use different communication protocols. Payment state changes may also need to produce events for notifications and other asynchronous processing.

## Options Considered

### Option 1: Direct integration inside the payment service
Advantages:
- Simple initial implementation.
- Fewer abstraction layers.

Disadvantages:
- Couples payment logic to each external provider.
- Makes integration changes harder.
- Event delivery can become inconsistent if separated from database transactions.

### Option 2: Adapter interfaces with a Transactional Outbox
Advantages:
- Isolates provider-specific communication.
- Stores event records in the same transaction as payment state changes.
- Provides a foundation for reliable asynchronous processing.

Disadvantages:
- Requires additional adapter and outbox code.
- A background worker and retry monitoring are still needed for actual event delivery.

## Decision
PayLink uses individual biller adapters and a common adapter interface. It also records outbox events alongside payment state transitions.

## Consequences
- New billers can implement the common adapter interface.
- Payment logic is less dependent on provider protocols.
- Outbox records can be processed asynchronously in a future worker.
- The current outbox implementation does not by itself prove that notifications are delivered.
