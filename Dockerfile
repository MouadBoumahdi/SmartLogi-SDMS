# Image of the SDMS API
FROM python:3.14-slim

# No .pyc files, and logs shown immediately
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# 1. Dependencies first: this layer is cached while requirements.txt does not change
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 2. Application code and migrations
COPY app ./app
COPY alembic ./alembic
COPY alembic.ini .

# Run as a normal user, not root
RUN useradd --create-home sdms
USER sdms

EXPOSE 8000

# Create / update the tables, then start the API
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
