# Factory Pattern

## Problem
Creating fee calculation components directly in business logic can make the system dependent on concrete implementations. This makes it harder to change fee policies or introduce new calculation strategies.

## Before
The calling code would need to know which concrete fee implementation to instantiate and configure.

## AI Refactoring Prompt
Use the Factory design pattern to centralize the creation of fee calculation components and keep callers independent of concrete implementations.

## Proposed Solution
A factory is responsible for creating the appropriate fee calculation component. The caller uses the returned component without managing its construction details.

## Final Implementation
PayLink contains a fee factory in:
- `app/modules/fees/factory.py`

The factory separates component creation from the code that uses fee calculation.

## Critique
The factory centralizes construction and improves extensibility. For a small number of implementations, it may introduce an additional abstraction, so it should remain focused.

## Benefits
- Centralizes object creation.
- Reduces dependencies on concrete classes.
- Makes future fee policy changes easier.
