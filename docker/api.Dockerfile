FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PORT=8080

WORKDIR /app

COPY requirements/api.txt requirements/api.txt
COPY constraints.txt constraints.txt
RUN python -m pip install --no-cache-dir -r requirements/api.txt -c constraints.txt

COPY pyproject.toml README.md ./
COPY src/ src/
COPY project.yaml ./
RUN python -m pip install --no-cache-dir --no-deps .

EXPOSE 8080

CMD ["sh", "-c", "exec uvicorn asi_project.api.main:create_app --factory --host 0.0.0.0 --port ${PORT:-8080}"]
