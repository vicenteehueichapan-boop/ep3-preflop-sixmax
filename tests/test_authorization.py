"""Autorización por rol: solo el entrenador ve las métricas agregadas de todos los alumnos."""
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.policy import expected_actions

COACH_PASSWORD = 'coach-password-12345'


@pytest.fixture
def coach_client(tmp_path):
    settings = Settings(database_url='sqlite:///' + str(tmp_path / 'test.db'), jwt_secret='test-secret-' * 5,
                        demo_password='testing-password-12345', coach_password=COACH_PASSWORD, rate_limit=1000)
    with TestClient(create_app(settings)) as c:
        yield c


def login(client, username, password):
    response = client.post('/v1/auth/token', data={'username': username, 'password': password})
    assert response.status_code == 200
    return response.json()


def test_anonymous_gets_401(coach_client):
    assert coach_client.get('/v1/coach/summary').status_code == 401


def test_student_guest_gets_403(coach_client):
    coach_client.post('/v1/demo/session')
    assert coach_client.get('/v1/coach/summary').status_code == 403


def test_student_account_gets_403(coach_client):
    token = login(coach_client, 'alumno', 'testing-password-12345')
    assert token['role'] == 'student'
    headers = {'Authorization': 'Bearer ' + token['access_token']}
    assert coach_client.get('/v1/coach/summary', headers=headers).status_code == 403


def test_coach_sees_aggregates_across_students(coach_client):
    for cards in (['As', 'Kh'], ['7s', '2h']):
        student = TestClient(coach_client.app)
        student.post('/v1/demo/session')
        body = {'scenario': 'open_BTN', 'cards': cards, 'actions': expected_actions('open_BTN')}
        assert student.post('/v1/analyses', json=body).status_code == 201
    token = login(coach_client, 'entrenador', COACH_PASSWORD)
    assert token['role'] == 'coach'
    summary = coach_client.get('/v1/coach/summary', headers={'Authorization': 'Bearer ' + token['access_token']}).json()
    assert summary['analyses'] == 2 and summary['students'] == 2
    assert summary['by_scenario'][0]['scenario'] == 'open_BTN'
    assert 0 <= summary['agreement'] <= 1


def test_coach_account_absent_without_password(client):
    response = client.post('/v1/auth/token', data={'username': 'entrenador', 'password': 'cualquier-clave-123'})
    assert response.status_code == 401


def test_security_headers_on_app_and_docs(client):
    page = client.get('/health/live')
    assert page.headers['X-Frame-Options'] == 'DENY'
    assert "frame-ancestors 'none'" in page.headers['Content-Security-Policy']
    assert "'unsafe-inline'" not in page.headers['Content-Security-Policy']
    assert 'camera=()' in page.headers['Permissions-Policy']
    docs = client.get('/docs')
    assert 'cdn.jsdelivr.net' in docs.headers['Content-Security-Policy']
