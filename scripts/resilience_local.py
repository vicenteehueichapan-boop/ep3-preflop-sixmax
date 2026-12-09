"""Paso 9 del testeo: resiliencia sobre el stack Docker local (compose.yaml + compose.local.yaml).

Escenarios:
  1. Worker detenido: el análisis sigue respondiendo 201 y los eventos quedan en el outbox;
     al reiniciar el worker, las estadísticas se ponen al día sin duplicar.
  2. Modelo detenido: la API responde 503 explícito (no inventa recomendaciones) y el readiness
     cae; al volver el modelo, todo se recupera.
Uso: python scripts/resilience_local.py  (requiere el stack local levantado)
"""
import json
import subprocess
import time
from pathlib import Path

import httpx

BASE = "http://127.0.0.1:8000"
COMPOSE = ["docker", "compose", "-f", "compose.yaml", "-f", "compose.local.yaml"]
BODY = {"scenario": "open_BTN", "cards": ["As", "Kh"],
        "actions": [{"position": p, "action": "fold"} for p in ("UTG", "HJ", "CO")]}
OUT = Path("evidence/testing/resilience-local.json")


def compose(*args):
    subprocess.run(COMPOSE + list(args), check=True, capture_output=True)


def wait_until(check, timeout=90):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if check():
            return True
        time.sleep(2)
    return False


def main():
    results = []
    with httpx.Client(base_url=BASE, timeout=15, headers={"Origin": BASE}) as c:
        c.post("/v1/demo/session").raise_for_status()
        processed = lambda: c.get("/v1/dashboard").json()["processed_events"]  # noqa: E731

        before = processed()
        compose("stop", "worker")
        statuses = [c.post("/v1/analyses", json=BODY).status_code for _ in range(3)]
        time.sleep(4)
        stuck = processed()
        compose("start", "worker")
        caught_up = wait_until(lambda: processed() == before + 3)
        results.append({"scenario": "worker detenido", "analysis_status": statuses,
                        "processed_while_down": stuck - before, "caught_up_after_restart": caught_up,
                        "processed_final": processed() - before,
                        "passed": statuses == [201] * 3 and stuck == before and caught_up})

        compose("stop", "inference")
        status_down = c.post("/v1/analyses", json=BODY).status_code
        ready_down = c.get("/health/ready").status_code
        total_before = c.get("/v1/dashboard").json()["total"]
        compose("start", "inference")
        recovered = wait_until(lambda: c.get("/health/ready").status_code == 200)
        status_up = c.post("/v1/analyses", json=BODY).status_code
        results.append({"scenario": "modelo detenido", "analysis_status_down": status_down,
                        "ready_status_down": ready_down, "recovered": recovered, "analysis_status_after": status_up,
                        "no_fabricated_analysis": c.get("/v1/dashboard").json()["total"] == total_before + 1,
                        "passed": status_down == 503 and ready_down == 503 and recovered and status_up == 201})

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"environment": "Docker local", "results": results}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(results, indent=2, ensure_ascii=False))
    if not all(r["passed"] for r in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
