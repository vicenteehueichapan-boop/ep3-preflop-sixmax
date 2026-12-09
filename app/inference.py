import json
import math

from app.policy import ACTIONS


class InferenceUnavailable(RuntimeError):
    pass


def validate_prediction(result):
    if result.get("action") not in ACTIONS or not result.get("model_version"):
        raise InferenceUnavailable("Respuesta del modelo invalida")
    scores = result.get("scores", {})
    if set(scores) != set(ACTIONS) or any(not isinstance(v, (int, float)) or not math.isfinite(v) or not 0 <= v <= 1 for v in scores.values()) or abs(sum(scores.values()) - 1) > 0.001:
        raise InferenceUnavailable("Puntuaciones invalidas")
    return result


class LocalInference:
    def __init__(self):
        from app.model import Predictor
        self.predictor = Predictor()

    def predict(self, scenario, hand):
        return validate_prediction(self.predictor.predict(scenario, hand))


class HttpInference:
    """Invoca el mismo contenedor de inferencia de SageMaker por HTTP (/invocations).

    Se usa en desarrollo local con Docker Compose para probar la imagen real sin AWS.
    """

    def __init__(self, settings, transport=None):
        import httpx
        self.url = settings.model_url.rstrip("/")
        self.client = httpx.Client(timeout=httpx.Timeout(8.0, connect=3.0), transport=transport)

    def predict(self, scenario, hand):
        try:
            reply = self.client.post(self.url + "/invocations", json={"scenario": scenario, "hand": hand})
            reply.raise_for_status()
            return validate_prediction(reply.json())
        except InferenceUnavailable:
            raise
        except Exception as exc:
            raise InferenceUnavailable("El servicio de inferencia no esta disponible; intenta nuevamente.") from exc

    def ping(self):
        self.client.get(self.url + "/ping").raise_for_status()


class SageMakerInference:
    def __init__(self, settings):
        import boto3
        from botocore.config import Config
        self.endpoint = settings.endpoint_name
        self.client = boto3.client("sagemaker-runtime", region_name=settings.aws_region,
                                   config=Config(connect_timeout=3, read_timeout=8, retries={"total_max_attempts": 1}))

    def predict(self, scenario, hand):
        try:
            reply = self.client.invoke_endpoint(EndpointName=self.endpoint, ContentType="application/json",
                Body=json.dumps({"scenario": scenario, "hand": hand}).encode())
            return validate_prediction(json.loads(reply["Body"].read()))
        except InferenceUnavailable:
            raise
        except Exception as exc:
            raise InferenceUnavailable("El endpoint no esta disponible; intenta nuevamente.") from exc

