FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc libffi-dev && \
    rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN mkdir -p data output feedback logs templates

ENV PYTHONUNBUFFERED=1

# Default: run the scheduler
CMD ["python", "main.py", "--schedule"]
