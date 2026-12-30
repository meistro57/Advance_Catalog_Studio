FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    CATALOG_STUDIO_LOCAL_SQL=1 \
    CATALOG_STUDIO_DB_SERVER=db \
    CATALOG_STUDIO_HOST=0.0.0.0 \
    CATALOG_STUDIO_DEBUG=0

WORKDIR /app

COPY catalog_studio/requirements.txt ./catalog_studio/requirements.txt
RUN pip install --no-cache-dir -r catalog_studio/requirements.txt

COPY VERSION ./VERSION
COPY catalog_studio/ ./catalog_studio/

RUN mkdir -p catalog_studio/uploads catalog_studio/exports catalog_studio/snapshots /data

EXPOSE 5050

CMD ["python", "catalog_studio/app.py"]
