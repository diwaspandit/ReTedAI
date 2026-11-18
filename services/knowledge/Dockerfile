FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
# Built from the repository root so that shared/ is inside the build context
# (docker-compose.yml sets context: . and dockerfile: services/knowledge/Dockerfile).
COPY services/knowledge/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY shared ./shared
COPY services/knowledge/app ./app
COPY services/knowledge/tests ./tests
COPY services/knowledge/pytest.ini .
RUN useradd --create-home appuser
USER appuser
EXPOSE 8003
HEALTHCHECK --interval=10s --timeout=3s --retries=5 CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8003/health')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8003"]
