# PayLink

PayLink is a digital wallet and bill payment backend system that allows customers to pay electricity, water, mobile, and internet bills using their wallet balance.

## Features

- Customer accounts and digital wallets.
- Wallet balance management and transaction history.
- Wallet top-ups.
- Biller catalog and service management.
- Payment processing with fees and commissions.
- Payment lifecycle management using the State pattern.
- Fraud detection using the Chain of Responsibility pattern.
- Payment idempotency to prevent duplicate charges.
- Integration with three mock billers:
  - ElectroCo (REST JSON)
  - AquaCo (SOAP/XML)
  - TopUpNet (REST JSON with asynchronous callbacks)
- Payment event persistence using the Transactional Outbox pattern.
- API documentation through OpenAPI and Swagger UI.

## Technology Stack

- Python
- FastAPI
- PostgreSQL 16
- SQLAlchemy
- Alembic
- Docker and Docker Compose
- Pytest
- Ruff

 ## Project Structure

- `app/` â€” Application source code.
  - `core/` â€” Core configuration and shared components.
  - `modules/` â€” Accounts, audit, catalog, fees, fraud, and payments.
- `config/` â€” Business rules configuration.
- `docs/` â€” Design documents, ADRs, and design patterns.
- `migrations/` â€” Database migrations.
- `mock_billers/` â€” Mock external biller services.
- `tests/` â€” Automated tests.
- `Dockerfile` â€” API container configuration.
- `docker-compose.yml` â€” Multi-service setup.
- `requirements.txt` â€” Application dependencies.
- `requirements-dev.txt` â€” Development dependencies.

## Prerequisites

- Docker Desktop with Docker Compose.
- Git.

No local Python or PostgreSQL installation is required when running the application through Docker Compose.

## Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/yousefshvker-sys/PayLink.git
cd PayLink
```


### 2. Configure environment variables

Create your local environment file:

```bash
cp .env.example .env
```

On Windows PowerShell, use:

```powershell
Copy-Item .env.example .env
```

Update the values in `.env` before using the system outside local development. Do not commit `.env` or expose its secrets.

### 3. Start the application

```bash
docker compose up --build -d
```

This starts the API, PostgreSQL database, and all three mock biller services.

### 4. Verify the application

Health check:

```text
http://localhost:8000/health
```

Swagger UI:

```text
http://localhost:8000/docs
```

OpenAPI schema:

```text
http://localhost:8000/openapi.json
```

### 5. Stop the application

```bash
docker compose down
```

To stop the services and remove the database volume as well:

```bash
docker compose down -v
```

**Warning:** The second command permanently removes the persisted local PostgreSQL data.

## Mock Biller Services

| Service | Integration | Local URL |
|---|---|---|
| ElectroCo | REST JSON | http://localhost:9001 |
| AquaCo | SOAP/XML | http://localhost:9002 |
| TopUpNet | REST JSON + callbacks | http://localhost:9003 |

These mock services simulate external biller systems for integration testing and demonstration.

## Running Tests

Install development dependencies:

```bash
pip install -r requirements-dev.txt
```

Run the test suite:

```bash
pytest -q
```

Run lint checks:

```bash
ruff check .
```

Generate a coverage report:

```bash
coverage run -m pytest
coverage report
```

## Design Documentation

Additional technical documentation is available under `docs/`:

- `docs/design/` â€” system design and diagrams.
- `docs/adr/` â€” Architecture Decision Records.
- `docs/patterns/` â€” design pattern documentation.

## Security Notes

- Keep `.env` private.
- Use strong secrets for administrative access and biller callbacks.
- Do not use development credentials in production.
- External biller integrations are represented by mock services in this project.

## Project Status

PayLink is an academic backend project demonstrating digital wallet operations, bill payments, external service integrations, payment lifecycle management, and automated testing.
