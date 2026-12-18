# PayLink Deployment Guide

## 1. Prerequisites

- Docker Desktop with Docker Compose.
- Git.
- The project repository cloned locally.

## 2. Configure Environment

Create the local environment file:

```powershell
Copy-Item .env.example .env
```

Review `.env` and configure the required values before starting the services. Do not commit `.env` or expose its secrets.

## 3. Deploy Locally

Build and start the application and its supporting services:

```powershell
docker compose up --build -d
```

Check running services:

```powershell
docker compose ps
```

View application logs:

```powershell
docker compose logs -f api
```

## 4. Verify Deployment

Check the API health endpoint:

```powershell
Invoke-RestMethod http://localhost:8000/health
```

The application should report a healthy status.

Open the interactive API documentation:

http://localhost:8000/docs

If the health check fails, inspect the logs:

```powershell
docker compose logs --tail 100 api
docker compose logs --tail 100 db
```

## 5. Rollback Procedure

If a new application version causes problems:

1. Identify the last known good Git commit or release tag.
2. Switch to that version:

```powershell
git checkout <known-good-commit-or-tag>
```

3. Rebuild and restart the services:

```powershell
docker compose up --build -d
```

4. Verify the application using the health endpoint and API documentation.
5. If the problem remains, inspect the service logs before taking further action.

Return to the development branch when ready:

```powershell
git switch main
```

### Database Rollback Warning

Switching application code back does not automatically reverse database migrations.

Before applying migrations in a production environment, take a database backup and prepare a tested recovery procedure.

Do not delete Docker volumes as a rollback step: this may permanently remove database data.

## 6. Deployment Limitations

This guide documents local Docker Compose deployment and manual rollback.

The current CI workflow builds and tests the application and builds Docker images; it does not perform automatic runtime deployment, post-deployment health checks, or automated rollback.

Production deployment would additionally require a deployment environment, database backup and recovery procedures, monitoring, and a tested migration strategy.