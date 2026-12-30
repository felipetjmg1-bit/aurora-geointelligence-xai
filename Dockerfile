# CPU-first runtime. Rasterio wheels bundle compatible GDAL runtime libraries.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MPLBACKEND=Agg \
    PORT=7860 \
    AURORA_SERVER_NAME=0.0.0.0

WORKDIR /app

RUN groupadd --system aurora && useradd --system --gid aurora --create-home aurora

COPY --chown=aurora:aurora . .
RUN python -m pip install --no-cache-dir pip==26.3 \
    && if [ -f requirements.lock ]; then \
         python -m pip install --no-cache-dir --require-hashes -r requirements.lock; \
       else \
         python -m pip install --no-cache-dir -r requirements.txt; \
       fi

USER aurora

EXPOSE 7860

HEALTHCHECK --interval=30s --timeout=5s --start-period=45s --retries=3 \
  CMD python -c "import socket; s=socket.create_connection(('127.0.0.1', 7860), timeout=4); s.close()" || exit 1

CMD ["python", "app.py"]
