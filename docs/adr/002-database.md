# ADR 002: Use PostgreSQL and SQLAlchemy

## Status
Accepted

## Context
PayLink stores users, wallets, ledger entries, billers, services, payments, and payment events. Financial operations require persistent relational data and transaction support.

## Options Considered

### Option 1: PostgreSQL with SQLAlchemy
Advantages:
- Relational integrity and foreign keys.
- ACID transactions.
- Indexes and constraints.
- SQLAlchemy supports maintainable database access and migrations.

Disadvantages:
- Requires database configuration and migration management.
- Operational maintenance is required.

### Option 2: MongoDB
Advantages:
- Flexible document structure.
- Convenient for rapidly changing document schemas.

Disadvantages:
- Relational financial records and constraints require additional application logic.
- Less natural fit for ledger relationships and transactional workflows.

## Decision
PostgreSQL with SQLAlchemy was selected for persistent storage and relational data management.

## Consequences
- Financial records use relational tables.
- Database migrations are managed with Alembic.
- Transactions help maintain consistency between payment and ledger operations.
