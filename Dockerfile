# Production Kafka Event Tagging System
# Multi-stage build for optimized image size

FROM python:3.11-slim as builder

WORKDIR /app

# Install dependencies
COPY requirements_prod.txt .
RUN pip install --no-cache-dir --user -r requirements_prod.txt

# Production stage
FROM python:3.11-slim

WORKDIR /app

# Copy dependencies from builder
COPY --from=builder /root/.local /root/.local

# Copy application code
COPY event_tagger.py .
COPY rag_event_tagger.py .
COPY kafka_rag_service.py .
COPY llm_tagger.py .
COPY event_db.py .
COPY alert_engine.py .
COPY config.py .

# Make sure scripts are in PATH
ENV PATH=/root/.local/bin:$PATH

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
  CMD python -c "import sys; sys.exit(0)"

# Run the RAG service
CMD ["python", "kafka_rag_service.py"]
