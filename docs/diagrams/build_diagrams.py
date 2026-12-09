"""Genera los diagramas C4 (niveles 1-4), despliegue y secuencia como SVG versionados.

Uso: python docs/diagrams/build_diagrams.py  → docs/diagrams/*.svg
Para PNG: abrir cada SVG en Chrome headless (lo hace docs/build_arc42.py).
"""
from pathlib import Path
import math
from xml.sax.saxutils import escape


def head(x1, y1, x2, y2, size=11, color="#555"):
    """Punta de flecha como polígono (los renderizadores simples ignoran <marker>)."""
    angle = math.atan2(y2 - y1, x2 - x1)
    left = (x2 - size * math.cos(angle - 0.4), y2 - size * math.sin(angle - 0.4))
    right = (x2 - size * math.cos(angle + 0.4), y2 - size * math.sin(angle + 0.4))
    return f'<polygon points="{x2:.1f},{y2:.1f} {left[0]:.1f},{left[1]:.1f} {right[0]:.1f},{right[1]:.1f}" fill="{color}"/>'

OUT = Path(__file__).parent
STYLE = {
    "person": ("#08427B", "#ffffff"), "system": ("#1168BD", "#ffffff"), "external": ("#8C8C8C", "#ffffff"),
    "container": ("#438DD5", "#ffffff"), "db": ("#2E7D6B", "#ffffff"), "queue": ("#B26A00", "#ffffff"),
    "component": ("#85BBF0", "#0b2540"), "code": ("#F4F6F8", "#0b2540"), "boundary": ("none", "#444444"),
    "aws": ("#FF9900", "#1b1b1b"), "monitor": ("#6A4C93", "#ffffff"),
}


def svg(name, width, height, title, nodes, edges, boundaries=(), legend=None):
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
             'font-family="Arial, Helvetica, sans-serif">',
             '<defs><marker id="a" markerWidth="10" markerHeight="10" refX="9" refY="5" orient="auto">'
             '<path d="M0,0 L10,5 L0,10 z" fill="#555"/></marker></defs>',
             f'<rect width="{width}" height="{height}" fill="#ffffff"/>',
             f'<text x="24" y="36" font-size="22" font-weight="700" fill="#0b2540">{escape(title)}</text>']
    for b in boundaries:
        x, y, w, h, label = b
        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="none" stroke="#7a7a7a" '
                     'stroke-width="1.6" stroke-dasharray="8 6"/>')
        parts.append(f'<text x="{x + 12}" y="{y + 22}" font-size="14" font-weight="600" fill="#555">{escape(label)}</text>')
    index = {}
    for n in nodes:
        key, x, y, w, h, name_, tech, desc, kind = n
        index[key] = (x, y, w, h)
        fill, color = STYLE[kind]
        radius = 30 if kind == "person" else 8
        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" fill="{fill}" stroke="#1f3b57" stroke-width="1"/>')
        cy = y + 26
        parts.append(f'<text x="{x + w / 2}" y="{cy}" text-anchor="middle" font-size="15" font-weight="700" fill="{color}">{escape(name_)}</text>')
        if tech:
            cy += 18
            parts.append(f'<text x="{x + w / 2}" y="{cy}" text-anchor="middle" font-size="11.5" font-style="italic" fill="{color}">[{escape(tech)}]</text>')
        for line in desc.split("\n") if desc else []:
            cy += 16
            parts.append(f'<text x="{x + w / 2}" y="{cy}" text-anchor="middle" font-size="12" fill="{color}">{escape(line)}</text>')
    for e in edges:
        src, dst, label = e[0], e[1], e[2]
        dashed = len(e) > 3 and e[3]
        x1, y1, w1, h1 = index[src]
        x2, y2, w2, h2 = index[dst]
        cx1, cy1, cx2, cy2 = x1 + w1 / 2, y1 + h1 / 2, x2 + w2 / 2, y2 + h2 / 2
        # Punto de salida/llegada en el borde de cada caja.
        def edge(cx, cy, w, h, tx, ty):
            dx, dy = tx - cx, ty - cy
            if dx == dy == 0:
                return cx, cy
            sx = (w / 2) / abs(dx) if dx else float("inf")
            sy = (h / 2) / abs(dy) if dy else float("inf")
            s = min(sx, sy)
            return cx + dx * s, cy + dy * s
        ax, ay = edge(cx1, cy1, w1, h1, cx2, cy2)
        bx, by = edge(cx2, cy2, w2, h2, cx1, cy1)
        dash = ' stroke-dasharray="6 4"' if dashed else ""
        parts.append(f'<line x1="{ax:.1f}" y1="{ay:.1f}" x2="{bx:.1f}" y2="{by:.1f}" stroke="#555" stroke-width="1.6"{dash}/>')
        parts.append(head(ax, ay, bx, by))
        mx, my = (ax + bx) / 2, (ay + by) / 2
        lines = label.split("\n")
        box_w = max(len(t) for t in lines) * 6.4 + 10
        parts.append(f'<rect x="{mx - box_w / 2:.1f}" y="{my - 9 - 7 * (len(lines) - 1):.1f}" width="{box_w:.1f}" '
                     f'height="{16 * len(lines) + 2}" fill="#ffffff" opacity="0.92"/>')
        for i, t in enumerate(lines):
            parts.append(f'<text x="{mx:.1f}" y="{my + 4 + 16 * i - 7 * (len(lines) - 1):.1f}" text-anchor="middle" font-size="11.5" fill="#333">{escape(t)}</text>')
    if legend:
        parts.append(f'<text x="24" y="{height - 16}" font-size="12" fill="#555">{escape(legend)}</text>')
    parts.append("</svg>")
    (OUT / f"{name}.svg").write_text("\n".join(parts), encoding="utf-8")


# ---------- C4 nivel 1: contexto ----------
svg("c4-1-contexto", 1200, 640, "C4 · Nivel 1 · Diagrama de contexto: Preflop Six Max", [
    ("alumno", 70, 90, 230, 110, "Alumno", "Persona", "Practica decisiones preflop\ny revisa su historial", "person"),
    ("coach", 70, 400, 230, 110, "Entrenador", "Persona", "Revisa concordancia y\nmanos a reforzar", "person"),
    ("sistema", 470, 240, 280, 130, "Preflop Six Max", "Sistema de software", "Recomienda fold/call/raise\ncon un modelo de IA", "system"),
    ("aws", 900, 90, 250, 110, "AWS SageMaker", "Plataforma AIaaS", "Hospeda el endpoint\ndel modelo PyTorch", "external"),
    ("github", 900, 270, 250, 100, "GitHub Actions", "CI/CD", "Lint, tests, build,\nescaneo y despliegue", "external"),
    ("cw", 900, 430, 250, 100, "Amazon CloudWatch", "Observabilidad AWS", "Logs y métricas\ndel endpoint", "external"),
], [
    ("alumno", "sistema", "Elige cartas y situación\n[HTTPS]"),
    ("coach", "sistema", "Consulta resumen agregado\n[HTTPS + JWT rol coach]"),
    ("sistema", "aws", "Invoca el modelo\n[HTTPS + IAM SigV4]"),
    ("github", "sistema", "Despliega versión probada\n[runner self-hosted]"),
    ("sistema", "cw", "Envía logs JSON", True),
], legend="Alcance: academia de póker, 6 situaciones preflop a 100 BB. Política didáctica propia (no GTO).")

# ---------- C4 nivel 2: contenedores ----------
svg("c4-2-contenedores", 1500, 860, "C4 · Nivel 2 · Contenedores (despliegue EFT)", [
    ("user", 40, 360, 200, 90, "Alumno / Entrenador", "Navegador", "", "person"),
    ("nginx", 310, 350, 200, 110, "Nginx", "Reverse proxy", "TLS 1.2/1.3, límites,\n/grafana/ protegido", "container"),
    ("spa", 580, 110, 240, 100, "Interfaz React", "Vite · servida por la API", "Mesa, historial,\npanel entrenador", "container"),
    ("api", 580, 330, 240, 150, "API REST", "Python 3.12 · FastAPI", "Valida jugada, JWT/roles,\nrate limit, outbox,\n/metrics (9100)", "container"),
    ("pg", 580, 600, 240, 100, "PostgreSQL 17", "Base de datos", "Usuarios, análisis,\noutbox, eventos", "db"),
    ("pub", 900, 600, 200, 100, "Publicador", "Python · pika", "Lee outbox y publica\ncon confirmación", "container"),
    ("rmq", 1160, 600, 200, 100, "RabbitMQ 4", "Broker AMQP", "Cola durable +\ncola de descarte", "queue"),
    ("worker", 1160, 400, 200, 100, "Worker", "Python · pika", "Estadísticas\nidempotentes", "container"),
    ("sm", 900, 130, 230, 110, "Endpoint SageMaker", "PyTorch · ml.m5.large", "/invocations · escala 1→2", "aws"),
    ("prom", 900, 360, 200, 90, "Prometheus", "Métricas + alertas", "7 reglas", "monitor"),
    ("graf", 1160, 160, 200, 100, "Grafana", "Dashboards", "Operación y negocio", "monitor"),
], [
    ("user", "nginx", "HTTPS"),
    ("nginx", "api", "HTTP local"),
    ("api", "spa", "Sirve estáticos", True),
    ("api", "sm", "InvokeEndpoint\nHTTPS + IAM"),
    ("api", "pg", "SQL: análisis + outbox\n(misma transacción)"),
    ("pub", "pg", "SELECT pendientes"),
    ("pub", "rmq", "publish + confirm"),
    ("rmq", "worker", "consume + ack"),
    ("worker", "pg", "Estadísticas"),
    ("prom", "api", "scrape /metrics", True),
    ("prom", "worker", "scrape", True),
    ("graf", "prom", "PromQL"),
], boundaries=[(280, 80, 1110, 650, "EC2 t3.medium · Docker Compose · us-east-1")],
    legend="SageMaker queda fuera de la EC2: la capacidad de inferencia escala de forma independiente de la aplicación.")

# ---------- C4 nivel 3: componentes de la API ----------
svg("c4-3-componentes", 1500, 760, "C4 · Nivel 3 · Componentes de la API (app/)", [
    ("config", 60, 110, 260, 110, "Configuración", "config.py · dotenv", "Valida entorno: producción\nexige SageMaker+PG+RMQ", "component"),
    ("router", 420, 110, 260, 110, "Endpoints REST", "main.py · FastAPI", "/v1/analyses, /catalog,\n/comparison, /dashboard,\n/coach/summary, /health", "component"),
    ("policy", 780, 110, 260, 110, "Motor de reglas", "policy.py", "Rangos, turnos, bote,\nfeatures(), referencia", "component"),
    ("auth", 60, 300, 260, 110, "Seguridad", "main.py · PyJWT + Argon2", "Sesión invitada, OAuth2,\nroles, rate limit, CSP", "component"),
    ("db", 420, 300, 260, 110, "Persistencia", "db.py · SQLAlchemy 2", "Modelos ORM, outbox,\nprocess_event idempotente", "component"),
    ("infer", 780, 300, 260, 110, "Adaptador de inferencia", "inference.py", "SageMaker | HTTP | Local\n+ validación de salida", "component"),
    ("sm", 1150, 300, 290, 110, "SageMaker / contenedor", "serve.py + model.py", "Predictor PyTorch con\nverificación SHA-256", "aws"),
    ("metrics", 60, 490, 260, 100, "Métricas", "metrics.py · prometheus_client", "HTTP, inferencia,\nnegocio, dependencias", "component"),
    ("events", 420, 490, 260, 100, "Mensajería", "events.py · pika", "Publicador y worker\ncon reintentos", "component"),
    ("pg", 1150, 490, 290, 100, "PostgreSQL", "Base de datos", "", "db"),
], [
    ("router", "config", "Settings", True),
    ("router", "policy", "state_for()"),
    ("router", "auth", "Depends(current_user)"),
    ("router", "db", "Analysis + Outbox"),
    ("router", "infer", "infer()"),
    ("infer", "sm", "/invocations"),
    ("events", "db", "process_event"),
    ("db", "pg", "SQL"),
], boundaries=[(40, 70, 1030, 550, "Contenedor API (FastAPI)")],
    legend="Todos los componentes registran métricas en metrics.py. Patrones: adaptador de inferencia, outbox, consumidor idempotente, fail-fast (503).")

# ---------- C4 nivel 4: código (inferencia y modelo) ----------
svg("c4-4-codigo", 1500, 760, "C4 · Nivel 4 · Código: adaptadores de inferencia y modelo", [
    ("iface", 560, 90, 360, 120, "«protocolo» Predictor", "predict(scenario, hand) → dict", "action, raw_action, scores,\nmodel_version", "code"),
    ("sage", 80, 300, 360, 130, "SageMakerInference", "inference.py", "client: boto3 sagemaker-runtime\nconnect 3 s · read 8 s · 1 intento\npredict() → InvokeEndpoint", "code"),
    ("http", 560, 300, 360, 130, "HttpInference", "inference.py", "client: httpx (3 s / 8 s)\npredict() → POST /invocations\nping() → GET /ping", "code"),
    ("local", 1040, 300, 360, 130, "LocalInference", "inference.py", "predictor: model.Predictor\n(solo desarrollo y tests)", "code"),
    ("validate", 560, 500, 360, 110, "validate_prediction()", "inference.py", "acción ∈ ACTIONS · scores finitos\nen [0,1] · suma = 1 ± 0,001", "code"),
    ("pred", 1040, 500, 360, 140, "model.Predictor", "model.py", "Classifier: MLP 10→32→16→3\nverifica SHA-256 de weights.json\nmáscara: call solo en bb_vs_btn", "code"),
    ("err", 80, 500, 360, 110, "InferenceUnavailable", "excepción", "→ HTTP 503 + métrica\npreflop_inference_failures_total", "code"),
], [
    ("sage", "iface", "implementa"),
    ("http", "iface", "implementa"),
    ("local", "iface", "implementa"),
    ("sage", "validate", "usa"),
    ("http", "validate", "usa"),
    ("local", "pred", "compone"),
    ("sage", "err", "lanza"),
    ("validate", "err", "lanza"),
], legend="La API elige el adaptador por MODEL_BACKEND; producción solo acepta 'sagemaker' (Settings.validate).")

# ---------- Despliegue ----------
svg("despliegue-aws", 1500, 760, "Vista de despliegue · AWS us-east-1 + CI/CD", [
    ("dev", 40, 110, 210, 100, "Desarrollador", "git push", "", "person"),
    ("gh", 310, 110, 260, 110, "GitHub Actions", "ubuntu-latest", "quality · test · frontend\n· containers (Trivy)", "external"),
    ("runner", 680, 160, 230, 100, "Runner self-hosted", "en la EC2", "checkout SHA · compose up\nsmoke test · rollback", "container"),
    ("ec2", 680, 320, 230, 130, "EC2 t3.medium", "Amazon Linux 2023", "Nginx + Docker Compose\n(9 contenedores) · IMDSv2", "container"),
    ("eip", 360, 345, 200, 80, "IP elástica + TLS", "Let's Encrypt", "", "external"),
    ("ecr", 1250, 170, 200, 90, "Amazon ECR", "Imagen inferencia", "scan on push", "aws"),
    ("s3", 1000, 170, 220, 90, "Amazon S3", "model.tar.gz + datos", "privado · AES256", "aws"),
    ("sm", 1020, 400, 220, 110, "SageMaker endpoint", "ml.m5.large · 1-2", "target tracking\n60 inv/instancia/min", "aws"),
    ("cw", 1020, 560, 220, 90, "CloudWatch", "Logs 7 días + métricas", "", "aws"),
    ("users", 40, 345, 210, 80, "Usuarios", "Internet", "", "person"),
], [
    ("dev", "gh", "push main"),
    ("gh", "runner", "job deploy\n(DEPLOY_ENABLED)"),
    ("runner", "ec2", "docker compose"),
    ("users", "eip", "HTTPS 443"),
    ("eip", "ec2", ""),
    ("ec2", "sm", "IAM LabRole"),
    ("sm", "s3", "carga modelo", True),
    ("sm", "ecr", "imagen", True),
    ("ec2", "cw", "awslogs", True),
], boundaries=[(650, 90, 820, 600, "Cuenta AWS Academy · us-east-1")],
    legend="Grupo de seguridad propio: solo 80 (ACME) y 443. PostgreSQL, RabbitMQ, Prometheus y Grafana sin puertos públicos.")

# ---------- Secuencia ----------
def sequence():
    actors = ["Navegador", "Nginx", "FastAPI", "SageMaker", "PostgreSQL", "Publicador", "RabbitMQ", "Worker"]
    w, h, gap = 1500, 720, 180
    xs = [90 + i * gap for i in range(len(actors))]
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="Arial, Helvetica, sans-serif">',
             '<defs><marker id="a" markerWidth="10" markerHeight="10" refX="9" refY="5" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#333"/></marker></defs>',
             f'<rect width="{w}" height="{h}" fill="#fff"/>',
             '<text x="24" y="36" font-size="22" font-weight="700" fill="#0b2540">Secuencia · POST /v1/analyses (síncrono) y evento (asíncrono)</text>']
    for x, a in zip(xs, actors, strict=True):
        parts.append(f'<rect x="{x - 70}" y="60" width="140" height="40" rx="6" fill="#438DD5"/>')
        parts.append(f'<text x="{x}" y="86" text-anchor="middle" font-size="14" font-weight="700" fill="#fff">{a}</text>')
        parts.append(f'<line x1="{x}" y1="100" x2="{x}" y2="{h - 30}" stroke="#999" stroke-dasharray="5 5"/>')
    steps = [
        (0, 1, "POST /v1/analyses (cookie JWT)"), (1, 2, "proxy HTTP"), (2, 2, "valida sesión, origen, rate limit y jugada"),
        (2, 3, "InvokeEndpoint {scenario, hand}"), (3, 2, "{action, scores, version}"),
        (2, 4, "BEGIN · INSERT análisis + outbox · COMMIT"), (2, 0, "201 recomendación + referencia"),
        (5, 4, "SELECT outbox pendiente FOR UPDATE"), (5, 6, "publish (persistente) + confirm"),
        (6, 7, "entrega mensaje"), (7, 4, "process_event: dedup por event_id"), (7, 6, "ack"),
    ]
    y = 140
    for a, b, label in steps:
        if a == b:
            parts.append(f'<rect x="{xs[a] + 8}" y="{y - 14}" width="250" height="22" fill="#F4F6F8" stroke="#bbb"/>')
            parts.append(f'<text x="{xs[a] + 14}" y="{y + 2}" font-size="12" fill="#333">{escape(label)}</text>')
        else:
            dash = ' stroke-dasharray="6 4"' if a > b else ""
            parts.append(f'<line x1="{xs[a]}" y1="{y}" x2="{xs[b]}" y2="{y}" stroke="#333" stroke-width="1.5"{dash}/>')
            parts.append(head(xs[a], y, xs[b], y, color="#333"))
            parts.append(f'<text x="{(xs[a] + xs[b]) / 2}" y="{y - 6}" text-anchor="middle" font-size="12" fill="#222">{escape(label)}</text>')
        y += 46
    parts.append(f'<text x="24" y="{h - 8}" font-size="12" fill="#555">La respuesta al alumno no espera al worker. Entrega al menos una vez + consumidor idempotente = sin pérdidas ni dobles conteos.</text>')
    parts.append("</svg>")
    (OUT / "secuencia-analisis.svg").write_text("\n".join(parts), encoding="utf-8")


sequence()
print("Diagramas generados en", OUT)
