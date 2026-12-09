"""Completa .env con los secretos que necesita Docker Compose en local (no sobrescribe nada)."""
import secrets
from pathlib import Path

target = Path(__file__).resolve().parents[1] / ".env"
if not target.exists():
    raise SystemExit("Primero ejecuta: python scripts/setup_local.py")
current = {line.split("=", 1)[0] for line in target.read_text(encoding="utf-8").splitlines() if "=" in line}
wanted = {
    "DB_PASSWORD": secrets.token_hex(16),
    "RABBIT_PASSWORD": secrets.token_hex(16),
    "GRAFANA_ADMIN_PASSWORD": secrets.token_urlsafe(16),
    "COACH_PASSWORD": secrets.token_urlsafe(16),
    "AWS_DEFAULT_REGION": "us-east-1",
}
added = [key for key in wanted if key not in current]
with target.open("a", encoding="utf-8") as f:
    for key in added:
        f.write(f"{key}={wanted[key]}\n")
print("Agregadas:", ", ".join(added) or "ninguna (ya existían)")
