FROM python:3.12-slim

WORKDIR /app

# Install the scraper package (provides shared models) and the backend.
COPY scraper /app/scraper
COPY backend /app/backend

RUN pip install --no-cache-dir -e /app/scraper && \
    pip install --no-cache-dir -e /app/backend

WORKDIR /app/backend

EXPOSE 8000
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8000"]
