# Adapter Pattern

## Problem
Each external biller exposes a different communication protocol and response format. Mixing these differences into the payment service would tightly couple the core business logic to external APIs.

## Before
Without adapters, the payment service would need separate HTTP, SOAP, request formatting, and response handling logic for every biller.

## AI Refactoring Prompt
Refactor external biller integrations using the Adapter design pattern. Keep the payment service independent of the communication protocol used by each biller.

## Proposed Solution
PayLink defines a common biller adapter interface. ElectroCo, AquaCo, and TopUpNet implement their own adapters while exposing a consistent interface to the payment service.

## Final Implementation
- `app/modules/payments/adapters/base.py`
- `app/modules/payments/adapters/electroco.py`
- `app/modules/payments/adapters/aquaco.py`
- `app/modules/payments/adapters/topupnet.py`

## Critique
The pattern reduces coupling and makes it easier to add new billers. However, differences in external capabilities and failure behavior still require careful handling.

## Benefits
- Isolates external API differences.
- Improves maintainability.
- Makes adapter testing independent from payment business logic.
- Simplifies adding new billers.
