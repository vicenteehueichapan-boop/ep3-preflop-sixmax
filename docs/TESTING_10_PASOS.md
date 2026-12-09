# Informe de testing: proceso de 10 pasos

Proyecto: Preflop Six Max (EFT ITY1102) · Autor: Vicente Hueichapan · Ejecución: 09/12/2026.

El proceso se basa en las prácticas estándar de aseguramiento de calidad: planificación, niveles de prueba y pruebas no funcionales. No se usó una guía específica del curso. Las pruebas automatizadas tienen un **marcador de paso** (`tests/conftest.py`): una prueba sin paso asignado hace fallar la recolección, así ninguna queda fuera del informe.

## Resumen

| Paso | Tipo | Herramienta | Resultado | Evidencia |
|---|---|---|---|---|
| 1 | Planificación y criterios de aceptación | RF/RNF → casos | 10 pasos con criterio medible | Este documento, sección 1 |
| 2 | Calidad de datos | pytest `-m datos` | **7/7** ✅ | `evidence/testing/step-02-datos.xml` |
| 3 | Unitarias | pytest `-m unitarias` | **12/12** ✅ | `step-03-unitarias.xml` |
| 4 | Validación del modelo | pytest `-m modelo` + `metrics.json` | **4/4** ✅ · F1 macro 0,898 vs 0,300 | `step-04-modelo.xml`, `artifacts/metrics.json` |
| 5 | Integración | pytest `-m integracion` + stack Docker | **7/7** ✅ + flujo real API ↔ modelo ↔ PostgreSQL ↔ RabbitMQ | `step-05-integracion.xml` |
| 6 | Funcionales / E2E / contrato | pytest `-m funcionales` + OpenAPI + smoke HTTPS | **7/7** ✅ (+28/28 controles en AWS, EP3) | `step-06-funcionales.xml`, `artifacts/cloud-smoke.json` |
| 7 | Rendimiento y carga | Locust | 3.253 req · p95 38 ms · 18,4 req/s (local) / 1.461 req · p95 30 ms · 0 errores (AWS) | `evidence/local/load-local_stats.csv`, `artifacts/load-cloud_stats.csv` |
| 8 | Seguridad | pytest `-m seguridad` + Bandit + pip-audit + Trivy + OWASP ZAP | **14/14** ✅ · 0 hallazgos medios/altos · 0 CVE · ZAP 0 fallas | `step-08-seguridad.xml`, `bandit.json`, `pip-audit.json`, `zap-baseline*.html` |
| 9 | Resiliencia | pytest `-m resiliencia` + caos en Docker | **3/3** ✅ + 2/2 escenarios reales | `step-09-resiliencia.xml`, `resilience-local.json` |
| 10 | Regresión en CI/CD + monitoreo | GitHub Actions + Prometheus/Grafana | Pipeline en verde en cada push; alertas activas | `.github/workflows/ci-cd.yml`, `evidence/local/grafana-dashboard.png` |

**Total automatizado:** 54 pruebas, 0 fallas, **cobertura de código 86 %** (`evidence/testing/coverage.xml`).

---

## 1. Planificación y criterios de aceptación

| Requisito | Criterio de aceptación | Paso |
|---|---|---|
| RF01–RF03 recomendación interpretable | Acción legal, versión del modelo, referencia y regla del rango en cada respuesta | 3, 6 |
| RF06 autorización por rol | Anónimo → 401; alumno → 403; entrenador → 200 | 8 |
| RF08 eventos asíncronos | Evento persistido aunque el broker falle; sin doble conteo | 5, 9 |
| RNF01 latencia | p95 < 300 ms extremo a extremo | 7 |
| RNF05 seguridad | 0 hallazgos medios/altos en SAST, 0 CVE conocidas, ZAP sin fallas | 8 |
| RNF06 observabilidad | Métricas de tráfico, latencia, modelo y dependencias visibles en Grafana | 10 |
| RNF07 confiabilidad | 503 explícito sin análisis inventado; recuperación automática | 9 |
| Modelo | F1 macro ≥ 0,85 y mayor que el baseline en el test reservado | 4 |

## 2. Calidad de datos (7 pruebas)

Esquema y volumen (1.014 filas = 169 × 6), sin nulos ni duplicados, valores dentro del catálogo, **etiquetas que coinciden con `policy.json`** (detecta deriva entre datos y política), particiones disjuntas por mano y cobertura de las 3 acciones en cada partición.

## 3. Unitarias (12 pruebas)

Expansión de rangos (`77+`, `A2s-A5s`), normalización de cartas, cartas duplicadas o inválidas, bote y aportes, turnos fuera de orden, validación de puntuaciones del modelo, rechazo de sustituciones locales en producción, contrato HTTP de inferencia y contenedor SageMaker (`/ping`, `/invocations`).

## 4. Validación del modelo (4 pruebas)

| Métrica (test reservado, 156 filas) | MLP | Baseline mayoritario |
|---|---:|---:|
| Accuracy | 0,9487 | 0,8205 |
| F1 macro | **0,8979** | 0,3005 |
| Acciones ilegales antes del filtro | 0 | — |

También se verifica la integridad del artefacto: la versión `preflop-5b0e112653` deriva del SHA-256 de los pesos, y se comprueba que nunca se devuelva *call* fuera de la defensa de BB.

## 5. Integración (7 pruebas + stack real)

Persistencia del análisis con evento outbox, idempotencia del worker, durabilidad sin broker y métricas Prometheus por ruta e inferencia. Sobre Docker local se verificó el flujo completo: `POST /v1/analyses` → contenedor de inferencia (misma imagen que SageMaker) → PostgreSQL → RabbitMQ → worker (`processed_events` = 1), con los 5 targets de Prometheus en estado `up`.

## 6. Funcionales / E2E / contrato (7 pruebas)

Errores de entrada (422), comparación entre posiciones, OpenAPI y health, sesión invitada sin credenciales, historial al recargar y panel agregado del entrenador. En AWS, `scripts/smoke_cloud.py` ejecutó **28/28 controles** por HTTPS contra SageMaker y RabbitMQ reales.

## 7. Rendimiento y carga

| Entorno | Usuarios | Duración | Solicitudes | p50 | p95 | p99 | Throughput | Errores |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| AWS (EP3) | 5 | 5 min | 1.461 | 21 ms | 30 ms | 54 ms | 4,9 req/s | 0 |
| Docker local (EFT) | 20 | 3 min | 3.253 | 21 ms | 38 ms | 71 ms | 18,4 req/s | 1 (429 esperado) |

El único error local fue un **429** al crear la sesión número 21 desde la misma IP: es el límite anti-abuso de 20 sesiones por minuto actuando, no una falla. En AWS, CloudWatch mostró latencia del modelo de 2–3 ms y escalado de 1 a 2 instancias.

## 8. Seguridad

| Control | Herramienta | Resultado |
|---|---|---|
| Autenticación (401), autorización por rol (403), aislamiento (404), rate limit (429), CSRF por origen, cookie manipulada, cabeceras | pytest `-m seguridad` | 14/14 |
| SAST del código | Bandit (`-ll`) | 0 hallazgos medios o altos (742 líneas) |
| Dependencias | pip-audit | 37 dependencias, 0 vulnerabilidades conocidas |
| Imagen Docker | Trivy (CI) | 0 críticas corregibles |
| DAST | OWASP ZAP baseline | **Antes: 8 alertas (2 medias). Después: 2 (1 baja, 1 informativa), 0 fallas, 66 controles pasados** |

Mejora aplicada a partir del escaneo: la app ahora envía CSP (estricta, sin `unsafe-inline`), `X-Frame-Options`, `Permissions-Policy`, COOP y CORP. Riesgo aceptado: COEP (se requiere solo para aislamiento cross-origin, que la app no usa, y bloquearía Google Fonts).

## 9. Resiliencia

| Escenario (Docker local) | Comportamiento esperado | Resultado |
|---|---|---|
| Worker detenido | Análisis 201; eventos esperan en el outbox; al reiniciar se procesan sin duplicar | ✅ 3/3 procesados al volver |
| Modelo detenido | 503 explícito, readiness 503, sin análisis inventado; recuperación automática | ✅ |

## 10. Regresión en CI/CD y monitoreo

Cada push a `main` ejecuta en GitHub Actions: lint, SAST, auditoría de dependencias, 54 pruebas con cobertura, build de la interfaz, build de las dos imágenes, validación de Prometheus y Compose, Trivy y despliegue con smoke test y rollback. En operación, Grafana muestra tráfico, p50/p95/p99, errores, inferencia, dependencias y negocio, con 7 alertas (error > 5 %, p95 > 1,5 s, dependencia caída, servicio caído, cola de descarte).

## Oportunidades de optimización detectadas

1. La latencia está dominada por la integración (TLS, red y base de datos), no por el modelo (2–3 ms). Siguiente mejora: agrupar las 6 inferencias de `/v1/comparison` en una sola invocación.
2. El límite de sesiones por IP (20/min) puede afectar a un aula detrás de una misma IP pública: conviene configurarlo por entorno.
3. Cobertura de `app/events.py` en 43 %: el bucle de reconexión se valida con el stack real, pero falta una prueba con un broker simulado.
