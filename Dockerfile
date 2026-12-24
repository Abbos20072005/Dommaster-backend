# One image for every process of the backend (web / ws / worker / beat, see docker-compose.yml).
# Not in the image: .env, the FCM key, media, private, logs, staticfiles — they are mounted from the host.
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    TZ=Asia/Tashkent

# the FCM key path is relative to the working directory (utils/send_notification.py)
WORKDIR /app

COPY requirements.txt .
# gunicorn is not in requirements.txt: it does not run on Windows, where the project is developed
RUN pip install -r requirements.txt gunicorn==23.0.0

COPY . .

# mount points; the user itself comes from docker-compose.yml (APP_UID / APP_GID = the owner of the host folders)
RUN mkdir -p logs media private staticfiles && chown 1000:1000 logs media private staticfiles
USER 1000:1000

CMD ["gunicorn", "config.wsgi:application", "--bind", "127.0.0.1:8000"]
