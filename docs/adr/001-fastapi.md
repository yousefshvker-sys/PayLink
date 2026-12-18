# ADR 001: Use FastAPI for the Backend

## Status
Accepted

## Context
PayLink requires a backend API for wallet operations, biller catalog management, and bill payments. The API should support validation, documentation, and automated testing.

## Options Considered

### Option 1: FastAPI
Advantages:
- Automatic OpenAPI documentation.
- Type hints and request validation.
- Supports asynchronous endpoints.
- Integrates with Python libraries.

Disadvantages:
- Requires familiarity with asynchronous programming.
- Some advanced behavior requires additional configuration.

### Option 2: Django REST Framework
Advantages:
- Mature ecosystem.
- Built-in ORM and administration features.
- Large community.

Disadvantages:
- More framework functionality than required.
- Different project structure and configuration overhead.

## Decision
FastAPI was selected because it provides a lightweight API framework with automatic OpenAPI documentation and good support for Python type hints.

## Consequences
- API documentation is available through FastAPI.
- Modules can expose independent routers.
- Database and business logic remain separated from HTTP endpoints.
