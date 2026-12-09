"""Genera el dashboard de Grafana versionado (infra/monitoring/grafana/dashboards/preflop.json).

Ejecutar: python infra/monitoring/build_dashboard.py
Se genera desde código para revisar los cambios en git y no editar JSON a mano.
"""
import json
from pathlib import Path

DS = {"type": "prometheus", "uid": "prometheus"}
OUT = Path(__file__).parent / "grafana/dashboards/preflop.json"
panels = []
y = 0


def row(title):
    global y
    panels.append({"type": "row", "title": title, "collapsed": False, "gridPos": {"h": 1, "w": 24, "x": 0, "y": y}})
    y += 1


def panel(kind, title, targets, x, w, h=7, unit=None, extra=None, description=""):
    item = {
        "type": kind, "title": title, "description": description, "datasource": DS,
        "gridPos": {"h": h, "w": w, "x": x, "y": y},
        "targets": [{"datasource": DS, "expr": expr, "legendFormat": legend, "refId": chr(65 + i)}
                    for i, (expr, legend) in enumerate(targets)],
        "fieldConfig": {"defaults": {"unit": unit or "short"}, "overrides": []},
        "options": {},
    }
    if extra:
        for key, value in extra.items():
            if isinstance(value, dict) and isinstance(item.get(key), dict):
                item[key].update(value)
            else:
                item[key] = value
    panels.append(item)


def thresholds(steps):
    return {"fieldConfig": {"defaults": {"thresholds": {"mode": "absolute", "steps": steps}}}}


GREEN_RED = [{"color": "red", "value": None}, {"color": "green", "value": 1}]

row("Disponibilidad")
panel("stat", "Servicios activos", [("sum(up)", "activos")], 0, 4, 5,
      description="Targets que responden a Prometheus (api, publisher, worker, node, prometheus).")
panel("stat", "API disponible (rango)", [('avg_over_time(up{job="api"}[$__range]) * 100', "uptime")], 4, 4, 5, "percent",
      {**thresholds([{"color": "red", "value": None}, {"color": "orange", "value": 95}, {"color": "green", "value": 99}])},
      description="Porcentaje del rango en que la API respondió. Meta: 99 % en ventana de uso.")
panel("stat", "Dependencias", [("preflop_dependency_up", "{{dependency}}")], 8, 8, 5, None,
      {**thresholds(GREEN_RED), "options": {"colorMode": "background"}},
      description="1 = disponible. Se refresca cada 30 s desde la API.")
panel("stat", "Tasa de error 5xx (5 min)", [("preflop:http_error_ratio:5m * 100", "error")], 16, 4, 5, "percent",
      thresholds([{"color": "green", "value": None}, {"color": "orange", "value": 3}, {"color": "red", "value": 5}]))
panel("stat", "Concordancia modelo vs referencia", [
    ('sum(preflop_predictions_total{matches_reference="true"}) / clamp_min(sum(preflop_predictions_total), 1) * 100', "concordancia")],
    20, 4, 5, "percent",
    thresholds([{"color": "red", "value": None}, {"color": "orange", "value": 80}, {"color": "green", "value": 90}]),
    description="Indicador de negocio: % de recomendaciones que coinciden con la política de la academia.")
y += 5

row("Tráfico y latencia")
panel("timeseries", "Solicitudes por segundo por ruta", [
    ('sum by (route) (rate(preflop_http_requests_total[1m]))', "{{route}}")], 0, 12, 8, "reqps")
panel("timeseries", "Latencia HTTP p50 / p95 / p99", [
    ('histogram_quantile(0.50, sum by (le) (rate(preflop_http_request_duration_seconds_bucket[1m])))', "p50"),
    ('histogram_quantile(0.95, sum by (le) (rate(preflop_http_request_duration_seconds_bucket[1m])))', "p95"),
    ('histogram_quantile(0.99, sum by (le) (rate(preflop_http_request_duration_seconds_bucket[1m])))', "p99")],
    12, 12, 8, "s")
y += 8
panel("timeseries", "Respuestas por código HTTP", [
    ('sum by (status) (rate(preflop_http_requests_total[1m]))', "{{status}}")], 0, 12, 7, "reqps",
    description="401/403/429 evidencian los controles de seguridad; 5xx, fallos.")
panel("timeseries", "Inferencia del modelo: p95 y fallos", [
    ('histogram_quantile(0.95, sum by (le, backend) (rate(preflop_inference_duration_seconds_bucket[1m])))', "p95 {{backend}}"),
    ('sum by (backend) (rate(preflop_inference_failures_total[1m]))', "fallos/s {{backend}}")], 12, 12, 7, "s")
y += 7

row("Negocio y eventos")
panel("piechart", "Recomendaciones por acción", [
    ('sum by (action) (preflop_predictions_total)', "{{action}}")], 0, 8, 8)
panel("bargauge", "Recomendaciones por situación", [
    ('sum by (scenario) (preflop_predictions_total)', "{{scenario}}")], 8, 8, 8)
panel("timeseries", "Eventos RabbitMQ: publicados y procesados", [
    ('rate(preflop_events_published_total[1m])', "publicados"),
    ('sum by (result) (rate(preflop_events_processed_total[1m]))', "{{result}}")], 16, 8, 8, "ops")
y += 8

row("Infraestructura EC2")
panel("timeseries", "CPU de la EC2", [
    ('100 * (1 - avg(rate(node_cpu_seconds_total{mode="idle"}[1m])))', "CPU %")], 0, 8, 7, "percent")
panel("timeseries", "Memoria usada de la EC2", [
    ('100 * (1 - node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)', "memoria %")], 8, 8, 7, "percent")
panel("alertlist", "Alertas activas", [], 16, 8, 7, None,
      {"options": {"alertInstanceLabelFilter": "", "showInstances": True, "stateFilter": {"firing": True, "pending": True}},
       "targets": []})
y += 7

# Grafana necesita un id único por panel para renderizarlos.
for number, item in enumerate(panels, start=1):
    item["id"] = number

dashboard = {
    "uid": "preflop-overview", "title": "Preflop Six Max · Operación", "tags": ["preflop", "eft"],
    "timezone": "browser", "schemaVersion": 39, "version": 1, "refresh": "10s",
    "time": {"from": "now-30m", "to": "now"}, "panels": panels,
}
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(dashboard, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
print(OUT, len(panels), "paneles")
