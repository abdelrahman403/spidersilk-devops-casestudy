FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PORT=8080

WORKDIR /app

# Install dependencies first to leverage layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source
COPY app.py .
COPY templates/ templates/
COPY static/ static/
COPY entrypoint.sh .
RUN chmod +x entrypoint.sh

# Run as a non-root user. Pre-create the shared static dir owned by the app
# user so that a mounted volume inherits writable ownership (Docker named
# volumes initialize from the image path's ownership).
RUN useradd --create-home --uid 10001 --user-group appuser \
    && mkdir -p /shared/static \
    && chown -R appuser:appuser /app /shared
USER appuser

EXPOSE 8080

ENTRYPOINT ["./entrypoint.sh"]
