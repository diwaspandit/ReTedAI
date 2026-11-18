FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
# Built from the repository root so that shared/ is inside the build context
# (docker-compose.yml sets context: . and dockerfile: services/auth/Dockerfile).
COPY services/auth/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY shared ./shared
COPY services/auth/app ./app
COPY services/auth/tests ./tests
COPY services/auth/pytest.ini .
RUN useradd --create-home appuser
USER appuser
EXPOSE 8005
HEALTHCHECK --interval=10s --timeout=3s --retries=5 CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8005/health')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8005"]
