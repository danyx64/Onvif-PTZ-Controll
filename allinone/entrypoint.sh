#!/bin/sh
set -eu

mkdir -p /data /config /run/nginx /var/log/nginx

if [ ! -f /config/go2rtc.yaml ]; then
  cat > /config/go2rtc.yaml <<'EOF'
api:
  listen: ":1984"
rtsp:
  listen: ":8554"
webrtc:
  listen: ":8555"
streams: {}
EOF
fi

shutdown() {
  kill "${NGINX_PID:-}" "${GO2RTC_PID:-}" "${BACKEND_PID:-}" 2>/dev/null || true
}

trap shutdown INT TERM

uvicorn app.main:app --host 127.0.0.1 --port 18080 &
BACKEND_PID="$!"

echo "Waiting for backend on 127.0.0.1:18080..."
i=0
until curl -fsS http://127.0.0.1:18080/health >/dev/null 2>&1; do
  i=$((i + 1))
  if [ "$i" -ge 60 ]; then
    echo "Backend did not become ready" >&2
    shutdown
    exit 1
  fi
  sleep 1
done

go2rtc -config /config/go2rtc.yaml &
GO2RTC_PID="$!"

nginx -g "daemon off;" &
NGINX_PID="$!"

echo "ONVIF PTZ Dashboard ready on port 3000"

while true; do
  for pid in "$BACKEND_PID" "$GO2RTC_PID" "$NGINX_PID"; do
    if ! kill -0 "$pid" 2>/dev/null; then
      wait "$pid" 2>/dev/null || true
      shutdown
      exit 1
    fi
  done
  sleep 2
done
