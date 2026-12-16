# NutriFeed API image. Python 3.12 so TensorFlow can be installed (INSTALL_ML=1) to serve a trained model.
FROM python:3.12-slim

ARG INSTALL_ML=0
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1

WORKDIR /app
COPY requirements.txt requirements-ml.txt ./
RUN pip install -r requirements.txt && if [ "$INSTALL_ML" = "1" ]; then pip install -r requirements-ml.txt; fi

COPY . .
RUN useradd --create-home --uid 10001 nutrifeed && mkdir -p /data/uploads /data/models \
    && chown -R nutrifeed /data
USER nutrifeed

ENV STORAGE_DIR=/data/uploads MODEL_DIR=/data/models
# Hosts such as Render set PORT; locally it is 8000.
EXPOSE 8000
CMD ["sh", "-c", "alembic upgrade head && python -m scripts.seed && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --workers ${WEB_CONCURRENCY:-2}"]
