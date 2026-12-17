FROM python:3.12-slim AS base
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /lab/bookstore
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY books/ books/
COPY manage.py settings.py wsgi.py ./
FROM base AS tests
COPY test-requirements.txt pytest.ini ./
COPY tests/ tests/
RUN pip install --no-cache-dir -r test-requirements.txt
CMD ["python", "-m", "pytest", "-q"]

FROM base AS runtime
USER 10001
CMD ["gunicorn", "wsgi:application", "--bind=0.0.0.0:8000"]
