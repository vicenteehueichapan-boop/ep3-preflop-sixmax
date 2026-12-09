"""Ejecuta los pasos automatizados del proceso de testeo y deja la evidencia en evidence/testing/.

Pasos con pytest (marcadores en tests/conftest.py): 2 datos, 3 unitarias, 4 modelo,
5 integracion, 6 funcionales, 8 seguridad (parte funcional) y 9 resiliencia (parte unitaria).
Los pasos 7 (carga), 8 (escaneos) y 9 (caos sobre Docker) tienen sus propios scripts y reportes.
Uso: python scripts/run_test_steps.py
"""
import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "evidence/testing"
STEPS = [
    ("02", "datos", "Calidad de datos"),
    ("03", "unitarias", "Pruebas unitarias"),
    ("04", "modelo", "Validación del modelo"),
    ("05", "integracion", "Pruebas de integración"),
    ("06", "funcionales", "Pruebas funcionales / E2E / contrato"),
    ("08", "seguridad", "Pruebas de seguridad (autenticación, autorización, límites)"),
    ("09", "resiliencia", "Pruebas de resiliencia (fallos controlados)"),
]


def run(step, marker):
    report = OUT / f"step-{step}-{marker}.xml"
    env = {**os.environ, "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"}
    subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-m", marker,
                    f"--junitxml={report}"], cwd=ROOT, env=env, check=False)
    suite = ET.parse(report).getroot().find("testsuite")
    return {k: int(suite.get(k)) for k in ("tests", "failures", "errors", "skipped")} | {"seconds": float(suite.get("time"))}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    summary = {"executed_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "steps": []}
    for step, marker, title in STEPS:
        result = run(step, marker)
        summary["steps"].append({"step": step, "marker": marker, "title": title, **result,
                                 "passed": result["failures"] == result["errors"] == 0})
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    for s in summary["steps"]:
        print(f"Paso {s['step']} {s['title']}: {s['tests']} pruebas, {s['failures'] + s['errors']} fallas")
    if not all(s["passed"] for s in summary["steps"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
