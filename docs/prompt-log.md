
# PayLink - AI Prompt Log

This document records how AI tools were used during Phase 1
of the PayLink project.

## Entry 1 - FastAPI Application Setup

**Initial Prompt:**

Create a simple FastAPI application for the PayLink project
with a home endpoint and a health check endpoint.

**Result:**

The AI generated a basic FastAPI application using Python.

**Evaluation:**

The response was correct and suitable for the initial project setup.

---

## Entry 2 - Docker Configuration

**Initial Prompt:**

Create a Dockerfile and Docker Compose configuration
for a Python FastAPI application with a PostgreSQL database.

**Result:**

The AI generated a Dockerfile and a Compose configuration
containing two services: API and PostgreSQL.

**Evaluation:**

The configuration was tested by running Docker Compose.
The application started successfully.

---

## Entry 3 - GitHub Actions CI Workflow

**Initial Prompt:**

Create a GitHub Actions workflow to build, lint,
and test a FastAPI application.

**Initial AI Response Issue:**

The first response did not clearly specify the required
project structure and dependency installation steps.

**Improved Prompt:**

Create a complete GitHub Actions CI workflow for a Python 3.12
FastAPI project. The workflow must check out the repository,
install dependencies from requirements.txt, run Ruff,
execute Pytest, and build the Docker image.

**Final Result:**

The improved workflow successfully ran on both push
and pull_request events.

**Evaluation:**

The workflow passed successfully on GitHub Actions.

---

## Entry 4 - Python Code Linting

**Initial Prompt:**

Check the Python test file for code quality issues.

**Initial AI Response Issue:**

The initial response did not explain the exact Ruff
import sorting error or how to fix it automatically.

**Improved Prompt:**

Explain the Ruff I001 import sorting error in test_main.py
and provide the exact command to automatically fix it.
Then provide a command to verify that the issue is resolved.

**Final Result:**

The command `ruff check app test_main.py --fix`
successfully fixed the import formatting issue.

**Evaluation:**

Ruff reported that all checks passed after the correction.

---

## Entry 5 - Automated Testing

**Initial Prompt:**

Write tests for the PayLink FastAPI application.

**Result:**

The AI generated tests for the home endpoint
and the health check endpoint using FastAPI TestClient.

**Evaluation:**

Both tests passed successfully using Pytest.

---

## Conclusion

AI tools were used to support application setup,
Docker configuration, CI automation, linting,
and automated testing.

All generated configurations and code were reviewed
and tested before being included in the project.
---

# Phase 2 - AI-Assisted Review and Corrections

**Documentation note:** The following entries are reconstructed summaries
of actual project review decisions. They are not verbatim historical prompts
or evidence that the AI initially made each mistake.

## Review 1 - Transactional Outbox Scope

**Review finding:**
An Outbox database table was added to persist payment events.

**Correction:**
The documentation must not claim that notifications are delivered
automatically. A publisher or background worker is still required.

**Reason:**
Persisting events and delivering events are two separate responsibilities.

## Review 2 - Unknown Payment Outcomes

**Review finding:**
A payment may enter the UNKNOWN state when the biller's response
does not establish whether the payment succeeded.

**Correction:**
Do not refund a payment directly from UNKNOWN without reconciliation.

**Reason:**
The biller may have completed the payment even if the response was lost.
An immediate refund could cause an incorrect wallet balance.

## Review 3 - Test Coverage Interpretation

**Review finding:**
The overall application coverage is 87%, but individual modules
have different coverage levels.

**Correction:**
Report the overall percentage separately from individual module coverage.
For example, payments/service.py has 55% coverage.

**Reason:**
Reporting only the overall percentage could hide important testing gaps.

## Review 4 - Callback Idempotency Evidence

**Review finding:**
Repeated TopUpNet callbacks were tested and returned the same
completed payment result without charging the wallet again.

**Correction:**
Describe this as verified sequential replay protection.
Do not claim that concurrent callback processing has been verified
unless a concurrency test is added.

**Reason:**
Sequential duplicate handling does not by itself prove
correct behavior under simultaneous requests.

## Review 5 - CI/CD Scope

**Review finding:**
The CI workflow builds, lints, tests, checks coverage,
and builds the Docker image.

**Correction:**
Do not describe the workflow as a complete deployment pipeline.
Runtime deployment, health verification after deployment,
and rollback automation still require implementation or evidence.

**Reason:**
Building a Docker image is not the same as deploying and operating
the application.

## Phase 2 Evaluation

These entries document actual review findings and corrections.
They must not be counted as five rejected AI suggestions.
The requirement for five documented rejected or corrected AI suggestions
still needs additional genuine evidence.
