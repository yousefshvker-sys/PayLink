FROM python:3.12-slim

WORKDIR /srv

COPY mock_billers/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY mock_billers ./mock_billers

# Which mock to run: electroco, aquaco or topupnet
ARG APP
ENV APP=${APP}

EXPOSE 8000
CMD ["sh", "-c", "uvicorn mock_billers.${APP}:app --host 0.0.0.0 --port 8000"]
