"""El backend HTTP respeta el contrato /invocations del contenedor SageMaker."""
import json

import httpx
import pytest

from app.config import Settings
from app.inference import HttpInference, InferenceUnavailable


def test_http_inference_backend_uses_sagemaker_contract():
    seen = {}

    def handler(request):
        seen['path'] = request.url.path
        seen['body'] = json.loads(request.content)
        return httpx.Response(200, json={'action': 'raise', 'raw_action': 'raise', 'model_version': 'v-test',
                                         'scores': {'fold': 0.0, 'call': 0.0, 'raise': 1.0}})

    settings = Settings(database_url='sqlite://', jwt_secret='x' * 40, demo_password='y' * 16,
                        model_backend='http', model_url='http://inference:8080/')
    backend = HttpInference(settings, transport=httpx.MockTransport(handler))
    assert backend.predict('open_BTN', 'AKo')['action'] == 'raise'
    assert seen == {'path': '/invocations', 'body': {'scenario': 'open_BTN', 'hand': 'AKo'}}

    down = HttpInference(settings, transport=httpx.MockTransport(lambda r: httpx.Response(503)))
    with pytest.raises(InferenceUnavailable):
        down.predict('open_BTN', 'AKo')



def test_sagemaker_container_ping_and_invocations(monkeypatch):
    import importlib

    from fastapi.testclient import TestClient

    from app.policy import ROOT

    monkeypatch.setenv('MODEL_DIR', str(ROOT / 'artifacts'))
    serve = importlib.import_module('app.serve')
    container = TestClient(serve.app)
    assert container.get('/ping').json()['version'].startswith('preflop-')
    reply = container.post('/invocations', json={'scenario': 'open_UTG', 'hand': 'AA'})
    assert reply.status_code == 200 and reply.json()['action'] == 'raise'
    assert container.post('/invocations', json={'scenario': 'open_UTG', 'hand': 'XX'}).status_code == 422
