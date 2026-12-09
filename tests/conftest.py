import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


@pytest.fixture
def client(tmp_path):
    settings = Settings(database_url='sqlite:///' + str(tmp_path/'test.db'), jwt_secret='test-secret-'*5,
        demo_password='testing-password-12345', rate_limit=1000)
    app = create_app(settings)
    with TestClient(app) as c:
        yield c
