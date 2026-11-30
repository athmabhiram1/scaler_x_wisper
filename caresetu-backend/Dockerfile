FROM python:3.11-slim

WORKDIR /code

# curl is needed for the compose api healthcheck (curl -f /healthz)
RUN apt-get update && apt-get install -y --no-install-recommends curl tesseract-ocr tesseract-ocr-hin tesseract-ocr-eng \
  && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir fastapi uvicorn sqlalchemy asyncpg websockets httpx pydantic python-multipart pillow pytesseract

COPY app ./app

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
