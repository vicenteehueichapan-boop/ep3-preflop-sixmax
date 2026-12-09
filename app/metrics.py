"""Métricas Prometheus del sistema.

Las etiquetas son de baja cardinalidad: nunca usan IDs de usuario, request ni cartas.
Las métricas se exponen en un puerto interno (METRICS_PORT) que no publica Nginx.
"""
import os

from prometheus_client import Counter, Gauge, Histogram, start_http_server

LATENCY_BUCKETS = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0)

HTTP_REQUESTS = Counter(
    "preflop_http_requests_total", "Solicitudes HTTP atendidas por la API.",
    ["method", "route", "status"])
HTTP_LATENCY = Histogram(
    "preflop_http_request_duration_seconds", "Latencia de las solicitudes HTTP de la API.",
    ["method", "route"], buckets=LATENCY_BUCKETS)
INFERENCE_LATENCY = Histogram(
    "preflop_inference_duration_seconds", "Latencia de inferencia del modelo por backend.",
    ["backend"], buckets=LATENCY_BUCKETS)
INFERENCE_FAILURES = Counter(
    "preflop_inference_failures_total", "Inferencias fallidas (proveedor no disponible o respuesta inválida).",
    ["backend"])
PREDICTIONS = Counter(
    "preflop_predictions_total", "Recomendaciones entregadas por situación, acción y concordancia con la referencia.",
    ["scenario", "action", "matches_reference"])
DEPENDENCY_UP = Gauge(
    "preflop_dependency_up", "Estado de cada dependencia en el último readiness (1 disponible, 0 caída).",
    ["dependency"])
EVENTS_PUBLISHED = Counter(
    "preflop_events_published_total", "Eventos del outbox confirmados por RabbitMQ.")
EVENTS_PROCESSED = Counter(
    "preflop_events_processed_total", "Eventos consumidos por el worker según resultado.",
    ["result"])


def start_metrics_server(default_port=0):
    """Inicia el endpoint /metrics en un puerto interno si METRICS_PORT > 0."""
    port = int(os.getenv("METRICS_PORT", default_port))
    if port > 0:
        start_http_server(port)
    return port
