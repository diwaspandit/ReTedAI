FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app
# Built from the repository root so that shared/ is inside the build context
# (docker-compose.yml sets context: . and dockerfile: services/ai/Dockerfile).
COPY services/ai/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY shared ./shared
COPY services/ai/app ./app
COPY services/ai/tests ./tests
COPY services/ai/pytest.ini .

RUN useradd --create-home appuser
USER appuser

EXPOSE 8002
HEALTHCHECK --interval=10s --timeout=3s --retries=5 CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8002/health')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8002"]
