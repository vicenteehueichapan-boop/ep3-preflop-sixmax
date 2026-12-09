#!/bin/bash
# Actualiza una EC2 EP3 ya desplegada para la EFT: Prometheus + Grafana + node-exporter.
# Idempotente: se puede ejecutar varias veces. Ejecutar como root en /opt/ep3-preflop/source.
set -euo pipefail
cd /opt/ep3-preflop/source

# 1. Secreto de Grafana: se genera una sola vez y nunca se imprime.
if ! grep -q '^GRAFANA_ADMIN_PASSWORD=' .env; then
  printf 'GRAFANA_ADMIN_PASSWORD=%s\n' "$(openssl rand -base64 24 | tr -d '/+=')" >> .env
  chmod 600 .env
fi

if ! grep -q '^COACH_PASSWORD=' .env; then
  printf 'COACH_PASSWORD=%s\n' "$(openssl rand -base64 24 | tr -d '/+=')" >> .env
fi

# 2. Nginx: publicar /grafana/ por HTTPS (TLS + login de Grafana).
CONF=/etc/nginx/conf.d/ep3-preflop.conf
if ! grep -q 'location /grafana/' "$CONF"; then
  cp "$CONF" "$CONF.bak.$(date +%s)"
  grep -q 'connection_upgrade' "$CONF" || \
    sed -i "1a map \$http_upgrade \$connection_upgrade { default upgrade; '' close; }" "$CONF"
  python3 - "$CONF" <<'PY'
import sys
path = sys.argv[1]
text = open(path).read()
block = """ location /grafana/ {
  proxy_pass http://127.0.0.1:3000;
  proxy_set_header Host $host;
  proxy_set_header X-Forwarded-Proto https;
  proxy_http_version 1.1;
  proxy_set_header Upgrade $http_upgrade;
  proxy_set_header Connection $connection_upgrade;
 }
 location / {
  proxy_pass http://127.0.0.1:8000;"""
marker = " location / {\n  proxy_pass http://127.0.0.1:8000;"
assert text.count(marker) == 1, "No se encontró el bloque location / esperado"
open(path, "w").write(text.replace(marker, block))
PY
fi
nginx -t
systemctl reload nginx

# 3. Validar configuración y reglas de Prometheus antes de levantar (falla si hay errores).
docker run --rm --entrypoint promtool   -v "$PWD/infra/monitoring/prometheus.yml:/etc/prometheus/prometheus.yml:ro"   -v "$PWD/infra/monitoring/alerts.yml:/etc/prometheus/alerts.yml:ro"   prom/prometheus:v3.5.0 check config /etc/prometheus/prometheus.yml

# 4. Reconstruir la API (nuevas métricas) y levantar el stack completo.
docker compose build api
docker compose up -d
docker compose ps
echo "Grafana disponible en https://<IP-publica>/grafana/ (usuario admin; clave en .env, no se imprime)"
