# Farzandim — server uchun obraz (docker-compose.yml bilan birga ishlatiladi)
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    MEDIA_DIR=/data/media \
    WEB_PORT=8080

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY farzandim ./farzandim

# root emas, alohida foydalanuvchi; videolar va cheklar /data/media da (volume)
RUN useradd --create-home --uid 1000 app && mkdir -p /data/media && chown -R app /data
USER app

EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s \
  CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8080/auth/info', timeout=4).status == 200 else 1)"
CMD ["python", "-m", "farzandim"]
