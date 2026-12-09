"""Las métricas Prometheus reflejan solicitudes, inferencias, fallos y dependencias."""
from prometheus_client import REGISTRY

from app.inference import InferenceUnavailable
from app.policy import expected_actions


def sample(name, **labels):
    return REGISTRY.get_sample_value(name, labels) or 0.0


def guest(client):
    assert client.post('/v1/demo/session').status_code == 200


def analysis_body(scenario='open_BTN', cards=('As', 'Kh')):
    return {'scenario': scenario, 'cards': list(cards), 'actions': expected_actions(scenario)}


def test_http_requests_use_route_template_not_ids(client):
    guest(client)
    before = sample('preflop_http_requests_total', method='GET', route='/v1/analyses/{analysis_id}', status='404')
    client.get('/v1/analyses/no-existe-1')
    client.get('/v1/analyses/no-existe-2')
    after = sample('preflop_http_requests_total', method='GET', route='/v1/analyses/{analysis_id}', status='404')
    assert after - before == 2
    # Un ID concreto nunca debe aparecer como etiqueta (cardinalidad acotada).
    assert REGISTRY.get_sample_value('preflop_http_requests_total',
        {'method': 'GET', 'route': '/v1/analyses/no-existe-1', 'status': '404'}) is None


def test_prediction_and_inference_latency_are_counted(client):
    guest(client)
    predictions = sample('preflop_predictions_total', scenario='open_BTN', action='raise', matches_reference='true')
    inferences = sample('preflop_inference_duration_seconds_count', backend='local')
    assert client.post('/v1/analyses', json=analysis_body()).status_code == 201
    assert sample('preflop_predictions_total', scenario='open_BTN', action='raise', matches_reference='true') - predictions == 1
    assert sample('preflop_inference_duration_seconds_count', backend='local') - inferences == 1


def test_inference_failure_is_counted_and_returns_503(client):
    class Broken:
        def predict(self, *args):
            raise InferenceUnavailable('Endpoint no disponible')
    client.app.state.predictor = Broken()
    guest(client)
    failures = sample('preflop_inference_failures_total', backend='local')
    errors = sample('preflop_http_requests_total', method='POST', route='/v1/analyses', status='503')
    assert client.post('/v1/analyses', json=analysis_body()).status_code == 503
    assert sample('preflop_inference_failures_total', backend='local') - failures == 1
    assert sample('preflop_http_requests_total', method='POST', route='/v1/analyses', status='503') - errors == 1


def test_readiness_reports_each_dependency(client):
    assert client.get('/health/ready').status_code == 200
    assert sample('preflop_dependency_up', dependency='database') == 1.0


class FakeChannel:
    def __init__(self):
        self.acks, self.nacks = [], []

    def basic_ack(self, tag):
        self.acks.append(tag)

    def basic_nack(self, tag, requeue):
        self.nacks.append((tag, requeue))


class Delivery:
    delivery_tag = 1


def test_worker_counts_processed_duplicate_and_retry(client):
    import json

    from app.db import Outbox
    from app.events import callback
    from sqlalchemy import select

    guest(client)
    assert client.post('/v1/analyses', json=analysis_body()).status_code == 201
    sessions = client.app.state.sessions
    with sessions() as session:
        event_id = session.scalars(select(Outbox.id)).first()
    # En modo local el evento ya quedó procesado: una reentrega es un duplicado.
    duplicate = sample('preflop_events_processed_total', result='duplicate')
    dead = sample('preflop_events_processed_total', result='dead_letter')
    channel = FakeChannel()
    callback(sessions, channel, Delivery(), None, json.dumps({'event_id': event_id}).encode())
    assert sample('preflop_events_processed_total', result='duplicate') - duplicate == 1
    assert channel.acks == [1]
    # Un evento sin fila en el outbox no se reintenta: va a la cola de descarte.
    callback(sessions, channel, Delivery(), None, b'{"event_id": "desconocido"}')
    assert sample('preflop_events_processed_total', result='dead_letter') - dead == 1
    assert channel.nacks == [(1, False)]
