FROM node:20-alpine AS frontend-build

WORKDIR /frontend
COPY frontend/package*.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM alexxit/go2rtc:latest AS go2rtc-bin

FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV AUTH_ENABLED=false
ENV DATABASE_URL=sqlite:////data/onvif_dashboard.db
ENV GO2RTC_CONFIG_DIR=/config
ENV GO2RTC_API_URL=http://127.0.0.1:1984
ENV GO2RTC_STREAM_MODE=mse
ENV SEED_EXAMPLE_CAMERAS=true
ENV LOG_LEVEL=INFO

RUN apt-get update \
  && apt-get install -y --no-install-recommends nginx ca-certificates curl \
  && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY backend/requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY backend/app ./app
COPY --from=frontend-build /frontend/dist /usr/share/nginx/html
COPY --from=go2rtc-bin /usr/local/bin/go2rtc /usr/local/bin/go2rtc
COPY allinone/nginx.conf /etc/nginx/nginx.conf
COPY allinone/entrypoint.sh /entrypoint.sh

RUN chmod +x /entrypoint.sh \
  && mkdir -p /data /config /run/nginx /var/log/nginx

EXPOSE 3000

CMD ["/entrypoint.sh"]
