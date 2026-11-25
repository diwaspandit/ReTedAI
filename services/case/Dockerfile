FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app
# Built from the repository root so that shared/ is inside the build context
# (docker-compose.yml sets context: . and dockerfile: services/case/Dockerfile).
COPY services/case/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY shared ./shared
COPY services/case/app ./app
COPY services/case/tests ./tests
COPY services/case/pytest.ini .

RUN useradd --create-home appuser
USER appuser

EXPOSE 8001
HEALTHCHECK --interval=10s --timeout=3s --retries=5 CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8001/health')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8001"]
