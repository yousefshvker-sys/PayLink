 @'
# PayLink

PayLink is a digital wallet and bill payment backend system built with Python and FastAPI. It allows customers to manage wallet balances and pay electricity, water, and mobile top-up services.

## Main Features

- User accounts and wallet management.
- Wallet balances and transaction ledger.
- Biller and service catalog.
- Bill payment processing.
- Payment state management and refunds.
- Idempotency protection against duplicate requests.
- Fee calculation.
- Fraud detection rules.
- Audit logging.
- Integration with three mock billers:
  - ElectroCo
  - AquaCo
  - TopUpNet
- Payment event and transactional outbox records.

## Technology Stack

- Python
- FastAPI
- SQLAlchemy
- PostgreSQL
- Alembic
- Pytest
- Ruff
- Docker and Docker Compose
- GitHub Actions

## Project Structure

```text
app/
  core/
  modules/
    accounts/
    audit/
    catalog/
    fees/
    fraud/
    payments/
      adapters/
migrations/
tests/
  integration/
  mocks/
  unit/
docs/
  adr/
  design/
  patterns/
