# Preflop Six Max: documentación de arquitectura arc42

Evaluación Final Transversal · ITY1102 Arquitectura de Sistemas de Inteligencia Artificial · Duoc UC
Autor: Vicente Hueichapan (entrega individual) · Diciembre de 2026 · Versión 2.0 (EFT)
Repositorio: https://github.com/vicenteehueichapan-boop/ep3-preflop-sixmax · Demo: https://54.162.150.183/

| Apartado de la pauta | Sección arc42 de este documento |
|---|---|
| 1.1 Introducción y objetivos | 1. Introducción y objetivos |
| 1.2 Contexto y alcance | 2. Restricciones · 3. Contexto y alcance |
| 1.3 Estrategia de solución | 4. Estrategia de solución |
| 1.4 Bloques de construcción | 5. Vista de bloques (C4 niveles 1–4) |
| 1.5 Runtime y despliegue | 6. Vista de ejecución · 7. Vista de despliegue |
| 1.6 Recursos y conceptos clave | 8. Conceptos transversales (infraestructura, capacidad, costos, seguridad, observabilidad) |
| 1.7 Decisiones y calidad | 9. Decisiones (ADR) · 10. Requisitos de calidad |
| 1.8 Integración y resultados | 6 y 8.6 (SageMaker, integración, servicios) · 10.3 resultados |
| 1.9 Riesgos y referencias | 11. Riesgos · 12. Glosario · Referencias APA |

## 1. Introducción y objetivos

### 1.1 Caso empresarial

Una **academia de póker** necesita que sus alumnos practiquen decisiones previas al flop de forma **consistente**, y que el entrenador tenga **trazabilidad** de su progreso. Hoy la práctica depende de la disponibilidad del entrenador, las respuestas no siguen un criterio uniforme y no queda registro para detectar errores recurrentes.

**Preflop Six Max** es un sistema de IA en el que el alumno arma una situación en una mesa de seis asientos (cartas, posición y acciones previas) y recibe la acción recomendada (retirarse, pagar o subir) por un **clasificador PyTorch desplegado en AWS SageMaker**. Cada respuesta se compara con la **política de referencia** de la academia y queda en un historial. El **entrenador** consulta un panel agregado con la concordancia por situación y las manos con más errores.

> Cambio de caso respecto de EP1/EP2 (Pucará): el docente autorizó el cambio en EP3. La EFT es la versión final de ese proyecto e incorpora la retroalimentación recibida (sección 10.4).

### 1.2 Objetivos del sistema de IA

| ID | Objetivo de negocio | Objetivo del sistema de IA | Métrica de éxito |
|---|---|---|---|
| O1 | Práctica autónoma 24/7 sin depender del entrenador | Recomendar una acción legal en tiempo real | p95 < 300 ms; disponibilidad 99 % en ventana de uso |
| O2 | Criterio uniforme en toda la academia | Imitar la política versionada de la academia | F1 macro ≥ 0,85 en test reservado (logrado: 0,898) |
| O3 | Decisiones de enseñanza basadas en datos | Registrar cada análisis y agregar la concordancia por alumno y situación | Panel del entrenador con manos a reforzar |
| O4 | Costo controlado | Inferencia administrada que se apaga fuera de uso | ≤ USD 5 por ventana de demostración; proyección mensual en 8.4 |

**Coherencia entre objetivos y solución (IE2):** la academia no necesita un solver (costoso y opaco), sino un criterio **estable, explicable y medible**. Por eso el modelo aprende una política explícita (auditable en `data/policy.json`). La interfaz siempre muestra la regla que justifica la recomendación, y el valor de negocio no está en la predicción aislada sino en el **historial agregado** que orienta al entrenador.

### 1.3 Stakeholders

| Stakeholder | Interés | Qué espera de la arquitectura |
|---|---|---|
| Alumno | Practicar y entender por qué | Respuesta rápida, explicación, privacidad de su historial |
| Entrenador | Saber qué reforzar | Panel agregado con acceso restringido (rol) |
| Dirección de la academia | Costo y continuidad | Costo predecible, disponibilidad en horario de clases |
| Operación (estudiante, rol DevOps) | Desplegar sin errores | CI/CD, monitoreo, alertas y rollback |
| Docente evaluador | Cumplimiento de la pauta | Arquitectura documentada, demo en AWS y evidencias |

## 2. Restricciones

| Tipo | Restricción | Consecuencia en el diseño |
|---|---|---|
| Plataforma | AWS Academy Learner Lab (rol `LabRole`, credenciales temporales de 4 h, crédito limitado) | Sin claves AWS en GitHub → CD con runner self-hosted; operación por ventanas |
| Presupuesto | ~USD 10 restantes de crédito | Desarrollo y pruebas en Docker local; AWS solo para validar, grabar y defender |
| AIaaS obligatorio | La pauta exige SageMaker | Inferencia en endpoint SageMaker real-time |
| Equipo | Un integrante | Infraestructura como código y automatización para reducir errores manuales |
| Datos | No existe un dataset público con la política de la academia | Datos sintéticos reproducibles, generados desde la política |
| Alcance | 6 situaciones preflop a 100 BB, sin postflop | Modelo pequeño y validable completo |

## 3. Contexto y alcance

![C4 nivel 1: contexto](diagrams/c4-1-contexto.png)

### 3.1 Interfaces externas, usuarios y flujo de datos

| Interfaz | Actor | Protocolo / formato | Datos | Seguridad |
|---|---|---|---|---|
| Interfaz web (mesa, historial, panel entrenador) | Alumno, entrenador | HTTPS · HTML/JSON | Cartas, situación, recomendaciones | TLS 1.2/1.3, cookie HttpOnly/Secure/SameSite, CSP |
| API REST `/v1/*` (OpenAPI en `/docs`) | Sistemas de la academia, Postman, curl | HTTPS · JSON | Análisis, catálogo, dashboard, resumen del entrenador | JWT (sesión invitada u OAuth2), roles, rate limit |
| AWS SageMaker Runtime | API | HTTPS · JSON (`/invocations`) | `{scenario, hand}` → `{action, scores, model_version}` | IAM SigV4 (perfil de instancia), sin claves en el código |
| GitHub Actions | Desarrollador | git / HTTPS | Código, imágenes | Runner en la EC2; secretos fuera del repo |
| CloudWatch | Contenedores, SageMaker | awslogs / métricas nativas | Logs JSON sin PII, métricas | IAM |
| Grafana `/grafana/` | Operación | HTTPS | Métricas Prometheus | Login propio, sin acceso anónimo |

**Flujo general de datos:** política JSON → dataset → entrenamiento → `model.tar.gz` (S3) + imagen (ECR) → endpoint SageMaker. En tiempo de uso: navegador → Nginx → API → SageMaker → PostgreSQL (análisis + outbox) → RabbitMQ → worker → estadísticas → dashboard y panel del entrenador. Las métricas fluyen API/worker → Prometheus → Grafana.

## 4. Estrategia de solución

### 4.1 Arquitectura seleccionada y justificación técnica

**Arquitectura orientada a servicios con inferencia desacoplada como AIaaS y procesamiento dirigido por eventos.**

| Decisión | Alternativa considerada | Por qué se eligió |
|---|---|---|
| Inferencia en **SageMaker** (endpoint real-time) | Modelo dentro de la API en la EC2; Lambda + API Gateway (como en el caso de referencia ShopFast) | Escala la inferencia independiente de la web (1→2 observado), versiona el modelo y entrega métricas nativas. Lambda tendría *cold start* (~2 s) con PyTorch y un paquete pesado. EC2 sola es más barata, pero acopla capacidad y despliegue |
| **API FastAPI** en contenedor | Flask | Validación declarativa (Pydantic), OpenAPI automático y alto rendimiento |
| **Outbox transaccional + RabbitMQ + worker idempotente** | Actualizar estadísticas en la misma request; Kafka | Desacopla y no pierde eventos. RabbitMQ basta para este volumen; Kafka sería sobredimensionado |
| **Docker Compose** en una EC2 | ECS Fargate / EKS | Menor costo y complejidad con crédito limitado. La imagen es portable a ECS sin cambios (sección 9, ADR-04) |
| **Prometheus + Grafana** + CloudWatch | Solo CloudWatch | La pauta pide Grafana. Prometheus da métricas de aplicación y negocio; CloudWatch cubre logs y el endpoint |
| **CI/CD GitHub Actions** con runner self-hosted | CodePipeline; deploy por SSH con llaves | Credenciales temporales de Academy: el runner en la EC2 evita guardar llaves AWS en GitHub |

### 4.2 Tecnologías, patrones y principios aplicados

| Patrón | Dónde | Efectividad medida |
|---|---|---|
| **Microservicios / servicios separados** | API, publicador, worker, inferencia, BD, broker, monitoreo | Detener el worker no afecta las respuestas (201 sostenido, sección 10.3) |
| **Event-Driven + Pub/Sub** | Publicador → RabbitMQ → worker | El alumno no espera las estadísticas; p95 de 30 ms en AWS |
| **Transactional Outbox** | `analyses` + `outbox` en una transacción | 0 eventos perdidos con el broker caído (prueba de integración) |
| **Consumidor idempotente** | `processed_events` por `event_id` | Reentrega = duplicado contado, no suma dos veces |
| **Adapter / Strategy** | `SageMakerInference`, `HttpInference`, `LocalInference` | El mismo contenedor de SageMaker corre en local sin AWS (paridad de entornos) |
| **Fail-fast + sin fallback silencioso** | 503 si el modelo no responde | Ningún análisis inventado (prueba de resiliencia) |
| **Health check / readiness** | `/health/live`, `/health/ready` + métricas de dependencias | Alerta `DependencyDown` en 1 minuto |
| **Rate limiting** | Por sesión (120/min) e IP | 429 observado en carga real |
| **Alta disponibilidad (parcial)** | Auto-scaling 1–2 del endpoint; `restart: unless-stopped` | Escalado observado; la EC2 única es una limitación declarada (riesgo R1) |

### 4.3 Cumplimiento de principios de diseño y alternativas (IE2)

| Principio | Grado de cumplimiento | Evidencia | Brecha y alternativa |
|---|---|---|---|
| Escalabilidad | **Alto en inferencia, medio en la aplicación** | Target tracking 1–2 instancias; 18 req/s locales con p95 de 38 ms | API, BD y broker en una EC2 → ECS Fargate con ALB y RDS (ADR-04) |
| Flexibilidad | **Alto** | Modelo versionado por hash; adaptador de inferencia intercambiable; configuración por entorno | — |
| Seguridad | **Alto** | JWT + roles, TLS, CSP, rate limit, IAM, 0 hallazgos en SAST/SCA, ZAP sin fallas | `LabRole` más amplio que el mínimo → rol propio por recurso en producción |
| Observabilidad | **Alto** | Prometheus (19 paneles, 7 alertas), CloudWatch, `X-Request-ID` | Trazas distribuidas (OpenTelemetry) como mejora |
| Confiabilidad | **Medio-alto** | Outbox, idempotencia, reintentos, cola de descarte, rollback en CD | Punto único de fallo en la EC2 (R1) |
| Mantenibilidad | **Alto** | CI obligatorio, 54 pruebas, cobertura 86 %, lint, diagramas y dashboard generados desde código | — |

## 5. Vista de bloques de construcción (C4)

### 5.1 Nivel 2: contenedores

![C4 nivel 2: contenedores](diagrams/c4-2-contenedores.png)

| Contenedor | Responsabilidad | Tecnología | Se comunica con |
|---|---|---|---|
| Nginx | Terminación TLS, límites, proxy, publicación de Grafana | Nginx (Amazon Linux) | API, Grafana |
| API REST + interfaz | Validación de la jugada, autenticación y autorización, orquestación de la inferencia, persistencia y outbox, métricas | Python 3.12, FastAPI, React/Vite | SageMaker, PostgreSQL, Prometheus |
| Endpoint SageMaker | Inferencia del clasificador | PyTorch 2.9 CPU, ml.m5.large | S3 (modelo), ECR (imagen) |
| PostgreSQL 17 | Usuarios, análisis, outbox, eventos procesados | Contenedor oficial | API, publicador, worker |
| Publicador | Lee el outbox y publica con *publisher confirms* | Python, pika | PostgreSQL, RabbitMQ |
| RabbitMQ 4 | Cola durable y cola de descarte | AMQP 0-9-1 | Publicador, worker |
| Worker | Estadísticas idempotentes, 3 reintentos | Python, pika | RabbitMQ, PostgreSQL |
| Prometheus / Grafana / node-exporter | Métricas, alertas y dashboards | Prometheus 3.5, Grafana 12 | Todos los servicios (scrape) |

### 5.2 Nivel 3: componentes de la API

![C4 nivel 3: componentes](diagrams/c4-3-componentes.png)

### 5.3 Nivel 4: código

![C4 nivel 4: código](diagrams/c4-4-codigo.png)

El nivel de código muestra el **contrato de inferencia**: tres adaptadores implementan `predict(scenario, hand)` y todos pasan por `validate_prediction()`. Una salida inválida o un proveedor caído se convierten en `InferenceUnavailable`, que la API traduce a **503** y a la métrica `preflop_inference_failures_total`. `model.Predictor` verifica el SHA-256 de los pesos antes de cargarlos y aplica la máscara de acciones legales.

### 5.4 Relaciones entre componentes principales

`main.py` (endpoints) depende de `policy.py` (reglas, sin estado), `inference.py` (adaptador), `db.py` (persistencia) y `metrics.py`. `events.py` comparte `db.py` para el procesamiento idempotente. `serve.py` y `model.py` se empaquetan en una imagen distinta (inferencia) y comparten `policy.features()` con el entrenamiento: así se garantiza que **la codificación usada al entrenar sea la misma que usa producción**.

## 6. Vista de ejecución (runtime)

### 6.1 Flujo de entrenamiento

1. `data/policy.json` (rangos por situación, versión `didactica-1.0.0`) → `scripts/train.py` expande 169 manos × 6 situaciones = **1.014 registros**.
2. Partición **agrupada por mano** (semilla 42): 708 / 150 / 156, sin fuga entre particiones.
3. `features()` → 10 variables (valor de las dos cartas normalizado, suited, pareja, situación one-hot).
4. MLP 10→32→16→3 · Adam (lr 0,001) · batch 32 · entropía cruzada ponderada por clase · parada temprana por F1 macro de validación (época 210 de 270, 5,5 s en CPU).
5. Evaluación única en test → `metrics.json`. Pesos → `weights.json` + `metadata.json` (SHA-256 → versión `preflop-5b0e112653`).
6. `model.tar.gz` → S3 → `CreateModel` + `EndpointConfig` → endpoint `ep3-preflop` con auto-scaling.

### 6.2 Flujo de predicción y consumo de APIs

![Secuencia de análisis](diagrams/secuencia-analisis.png)

| Endpoint | Método | Autenticación | Respuesta |
|---|---|---|---|
| `/v1/demo/session` | POST | — (rate limit por IP) | Cookie JWT invitado, 30 min |
| `/v1/auth/token` | POST | Usuario + clave (Argon2) | JWT + rol |
| `/v1/catalog` | GET | Sesión | 6 situaciones y secuencias |
| `/v1/analyses` | POST | Sesión | 201: acción, puntuaciones, versión, referencia, regla, `event_id` |
| `/v1/analyses/{id}` | GET | Sesión (propietario) | 404 si es ajeno |
| `/v1/comparison` | GET | Sesión | La misma mano en las 6 situaciones |
| `/v1/dashboard` | GET | Sesión | Historial y estadísticas propias |
| `/v1/coach/summary` | GET | **Rol entrenador** (403 si no) | Concordancia global y por situación; manos con más discrepancias |
| `/health/live` · `/health/ready` | GET | — | Proceso · dependencias |

### 6.3 Escenarios de falla en ejecución

| Falla | Comportamiento | Verificado |
|---|---|---|
| SageMaker no disponible | 503, sin guardar análisis; readiness 503; alerta `DependencyDown` | ✅ Docker local y pruebas |
| Worker detenido | 201 normal; eventos esperan en el outbox; al reiniciar se procesan sin duplicar | ✅ Docker local |
| Broker caído al guardar | El análisis y el evento quedan persistidos; el publicador reintenta | ✅ prueba de integración |
| Mensaje repetido | El `event_id` ya procesado se descarta (contado como duplicado) | ✅ |
| Despliegue defectuoso | El smoke test falla → rollback automático al commit anterior | Pipeline (job deploy) |

## 7. Vista de despliegue

![Despliegue en AWS](diagrams/despliegue-aws.png)

### 7.1 Infraestructura en AWS y estrategia de disponibilidad

| Recurso | Configuración | Disponibilidad |
|---|---|---|
| EC2 `t3.medium` (2 vCPU, 4 GiB) | Amazon Linux 2023, IMDSv2, EBS gp3 20 GB cifrado, IP elástica | `restart: unless-stopped`; health checks de Docker; recuperación probada recreando contenedores |
| SageMaker endpoint `ep3-preflop` | `ml.m5.large` (2 vCPU, 8 GiB), variante `main` | Target tracking 1–2 instancias (60 invocaciones/instancia/min, cooldown 60 s) |
| S3 | Bucket privado, bloqueo público, AES256 | 11 nueves de durabilidad (servicio administrado) |
| ECR | Imagen de inferencia, *scan on push* | Administrado |
| CloudWatch | Logs 7 días; métricas del endpoint | Administrado |
| Grupo de seguridad | Entrada 80 (ACME) y 443 | BD, broker y monitoreo sin puertos públicos |

**Estrategia de disponibilidad:** el componente con mayor demanda (inferencia) es administrado y escala solo. La aplicación se recupera sola ante caídas de proceso y la operación tiene alertas. La meta de **99 % en la ventana de clases** es alcanzable. Para 99,9 % 24/7 se requiere la evolución del ADR-04 (ECS en 2 zonas de disponibilidad + RDS Multi-AZ + Amazon MQ).

### 7.2 Estrategia CI/CD y pipeline implementado

| Etapa (job) | Qué hace | Falla si |
|---|---|---|
| `quality` | Ruff, Bandit (SAST), pip-audit (SCA) | Error de lint, hallazgo medio/alto o CVE conocida |
| `test` | 54 pruebas pytest con cobertura y reportes JUnit | Cualquier prueba falla |
| `frontend` | `npm ci` + build de Vite | Error de compilación |
| `containers` | Build de las imágenes API e inferencia, `promtool`, `docker compose config`, Trivy | Imagen no construye, reglas inválidas o CVE crítica corregible |
| `deploy` | Runner en la EC2: checkout del SHA probado → `compose up` → smoke test HTTPS → **rollback automático** | Smoke test falla |

Estrategias de despliegue de modelos consideradas (IE7):

- **Modelo en producción:** versión por hash y endpoint reemplazable desde su configuración.
- **Canary / blue-green:** SageMaker admite variantes con peso (`ProductionVariants`) para enviar, por ejemplo, el 10 % del tráfico a un modelo nuevo. Se documenta como siguiente paso.
- **Edge computing:** no se adopta. El modelo pesa menos de 10 KB y podría correr en el navegador (ONNX/JS), pero perdería control de versión, auditoría y métricas centralizadas, que son el valor para el entrenador.

## 8. Conceptos transversales

### 8.1 Infraestructura computacional según la demanda del modelo (IE4)

| Recurso | Elección | Justificación técnica |
|---|---|---|
| CPU vs **GPU / TPU** | **CPU** | MLP de ~900 parámetros: la inferencia tarda 2–3 ms en CPU (CloudWatch `ModelLatency`) y el entrenamiento 5,5 s. Una GPU (`ml.g4dn.xlarge`, ~USD 0,74/h) costaría ~6× más sin beneficio medible; una TPU solo aplica a modelos grandes de TensorFlow/JAX |
| Instancia de inferencia | `ml.m5.large` | Propósito general, memoria suficiente para PyTorch CPU. Alternativa más barata: `ml.t2.medium` (~USD 0,056/h) para tráfico bajo; descartada por créditos variables y latencia de arranque |
| Framework | PyTorch 2.9 CPU | Contenedor propio pequeño; pesos en JSON (sin deserializar objetos Python) |
| Servidor de aplicación | `t3.medium` | 9 contenedores en ~2,5 GiB; CPU con créditos *burstable* adecuada para tráfico intermitente de clases |
| Red | VPC por defecto, IP elástica, TLS | Una sola región (us-east-1) por restricción del laboratorio |
| Almacenamiento | S3 (artefactos), EBS gp3 (PostgreSQL) | Volumen de datos en MB; gp3 entrega 3.000 IOPS base |

### 8.2 Dimensionamiento y planificación de capacidad (IE9, IE10)

**Supuestos de carga de la academia:** 500 alumnos activos; en hora punta, 20 % conectados (100 usuarios) que analizan una mano cada 5 s → **~20 req/s** de análisis más ~5 req/s de consultas.

| Componente | Capacidad medida | Demanda punta | Holgura | Escalamiento |
|---|---|---|---|---|
| Inferencia SageMaker (1 × ml.m5.large) | Modelo 2–3 ms + overhead 3–9 ms → ~100 inferencias/s por instancia con un worker | 20 inv/s (+6× en comparación) | ~3× | Target tracking hasta 2 (configurable) |
| API (1 contenedor uvicorn) | 18,4 req/s con p95 38 ms en un portátil (20 usuarios) | 25 req/s | Ajustada | Más workers uvicorn o réplicas en ECS detrás de un ALB |
| PostgreSQL | 1 INSERT doble por análisis | 20 escrituras/s | Alta | RDS si se requiere Multi-AZ |
| RabbitMQ + worker | Procesó 100 % de eventos en las cargas | 20 eventos/s | Alta | Más consumidores (`prefetch=1`) |

**Coherencia diseño–capacidad:** el cuello de botella está en la **integración** (TLS, red y base de datos), no en el modelo. Por eso la inferencia escala aparte y la API es el siguiente componente a replicar. El objetivo de escalado de la demo (60 inv/instancia/min) es deliberadamente bajo para **observar** el auto-scaling dentro del presupuesto. Para producción se recomienda ~1.500 inv/instancia/min (≈25 inv/s, el 25 % de la capacidad estimada).

### 8.3 Objetivos de rendimiento

| Métrica | Objetivo | Medido (AWS) | Medido (local) |
|---|---|---|---|
| Latencia p50 / p95 / p99 | < 100 / 300 / 500 ms | 21 / 30 / 54 ms | 21 / 38 / 71 ms |
| Throughput | ≥ 20 req/s | 4,9 req/s (5 usuarios, límite de sesión) | 18,4 req/s (20 usuarios) |
| Tasa de error 5xx | < 1 % | 0 % | 0 % |
| Latencia del modelo | < 50 ms | 2–3 ms | 8–20 ms (contenedor local) |

### 8.4 Costos estimados

| Escenario | Componentes | Costo |
|---|---|---|
| **Ventana de demo** (lo implementado) | EC2 + SageMaker ~3 h + reposo | ≈ USD 2,6 por evaluación |
| **Producción 24/7, 1 instancia** | ml.m5.large 730 h (USD 84) + t3.medium (USD 30,5) + EBS/IP/CloudWatch (~USD 7) | **≈ USD 122/mes** |
| Producción horario de clases (12 h × 22 días) | Endpoint apagado fuera de horario | ≈ USD 50/mes |
| Alternativa **SageMaker Serverless Inference** | Pago por ms de cómputo; sin costo en reposo | < USD 10/mes con el tráfico estimado (mayor *cold start*) |

Fuente de tarifas: catálogo público de precios de AWS (us-east-1, verificado el 20/11/2026). Son estimaciones; la factura real depende del uso.

### 8.5 Seguridad, escalabilidad, monitoreo y resiliencia (IE15)

| Capa | Control implementado |
|---|---|
| Transporte | TLS 1.2/1.3 (Let's Encrypt, renovación automática), HTTP → HTTPS; SageMaker vía HTTPS + SigV4 |
| Autenticación | Sesión invitada (JWT HS256 de 30 min en cookie HttpOnly/Secure/SameSite=Strict) y OAuth2 con Argon2 |
| Autorización | Rol decidido en el servidor (alumno / entrenador); 403 sin rol; aislamiento por propietario (404) |
| Protección de datos | Usuarios seudónimos (`guest-<uuid>`); logs sin cuerpos, cookies ni tokens; S3 cifrado; EBS cifrado; secretos solo en `.env` del servidor (0600) |
| Aplicación | CSP estricta, X-Frame-Options, Permissions-Policy, COOP/CORP, validación de origen en escrituras, cuerpo máximo de 32 KiB |
| Abuso | Rate limit por sesión (120/min), sesiones por IP (20/min), login (10/min en Nginx) |
| Cadena de suministro | Bandit, pip-audit, Trivy y ZAP en el proceso; acciones de GitHub fijadas por SHA |
| Resiliencia | Outbox, reintentos (3), cola de descarte, `restart` de contenedores, rollback de CD |

### 8.6 Herramientas de observabilidad implementadas

- **Prometheus:** métricas `preflop_http_requests_total`, `preflop_http_request_duration_seconds`, `preflop_inference_duration_seconds`, `preflop_inference_failures_total`, `preflop_predictions_total` (negocio), `preflop_dependency_up` y `preflop_events_*`, más node-exporter para CPU y memoria.
- **Grafana** (dashboard versionado de 19 paneles): disponibilidad, tráfico, p50/p95/p99, códigos HTTP (401/403/429 visibles), inferencia, recomendaciones por acción y situación, concordancia con la referencia, eventos de RabbitMQ y CPU/memoria de la EC2.
- **Alertas** (7 reglas): error > 5 % (crítica) o 3–5 % (advertencia), p95 > 1,5 s o 0,8–1,5 s, dependencia caída, servicio caído y eventos en la cola de descarte.
- **CloudWatch:** logs JSON con `request_id` (correlación con el encabezado `X-Request-ID`) y métricas nativas del endpoint (Invocations, ModelLatency, errores 4XX/5XX).

![Grafana en tiempo real durante la carga](../evidence/local/grafana-dashboard.png)

## 9. Decisiones de arquitectura (ADR)

| ADR | Decisión | Contexto | Consecuencias |
|---|---|---|---|
| ADR-01 | Inferencia en SageMaker real-time, fuera de la EC2 | La pauta exige AIaaS; la inferencia debe escalar aparte | (+) escalado y versionado; (−) cobra por hora: se opera por ventanas |
| ADR-02 | Outbox transaccional + RabbitMQ + consumidor idempotente | Las estadísticas no deben bloquear ni perderse | (+) sin pérdidas ni dobles conteos; (−) entrega al menos una vez y consistencia eventual en el dashboard |
| ADR-03 | Sin fallback silencioso: 503 si el modelo falla | Una recomendación inventada engaña al alumno | (+) honestidad y trazabilidad; (−) menor disponibilidad percibida (mitigada con auto-scaling) |
| ADR-04 | Docker Compose en una EC2 (no ECS/EKS) | Crédito y tiempo limitados | (+) simple y barato; (−) punto único de fallo. Evolución: misma imagen en ECS Fargate + ALB + RDS |
| ADR-05 | Runner self-hosted para el CD | Credenciales de Academy temporales | (+) sin llaves AWS en GitHub; (−) el runner depende de que la EC2 esté encendida (`DEPLOY_ENABLED`) |
| ADR-06 | Datos sintéticos desde una política versionada | No existe un dataset real con el criterio de la academia | (+) reproducible y auditable; (−) mide concordancia, no rendimiento estratégico real |
| ADR-07 | Rol decidido en el servidor por configuración | Evitar elevación de privilegios por claims manipulados | (+) seguro y sin migrar la BD; (−) una sola cuenta de entrenador (ampliable a una tabla de roles) |
| ADR-08 | Adaptador HTTP de inferencia para desarrollo local | Probar la misma imagen de SageMaker sin AWS ni costo | (+) paridad de entornos; (−) producción lo prohíbe explícitamente para no simular AWS |

## 10. Requisitos de calidad

### 10.1 Árbol de calidad

| Atributo | Escenario | Medida objetivo | Resultado |
|---|---|---|---|
| Disponibilidad | Clases de 19:00 a 23:00 | ≥ 99 % | Uptime en Grafana; recuperación automática probada |
| Latencia | Alumno analiza una mano | p95 < 300 ms | 30 ms (AWS) |
| Escalabilidad | Pico de 100 alumnos | Sin errores 5xx | Auto-scaling 1→2 observado; 0 % de errores |
| Seguridad | Alumno intenta ver datos de otros o del entrenador | 404 / 403 | 14 pruebas de seguridad en verde; ZAP sin fallas |
| Confiabilidad | Cae el broker o el worker | 0 eventos perdidos | Outbox y procesamiento al reiniciar |
| Mantenibilidad | Cambio de código | CI en verde antes de desplegar | 5 jobs obligatorios |

### 10.2 Testing (resumen; detalle en `docs/TESTING_10_PASOS.md`)

54 pruebas automatizadas (cobertura 86 %) trazadas a 10 pasos: datos, unitarias, modelo, integración, funcionales, carga, seguridad, resiliencia y regresión en CI.

### 10.3 Resultados

| Indicador | Resultado |
|---|---|
| Modelo (test reservado) | Accuracy 94,87 % · F1 macro 0,898 vs baseline 0,300 |
| Integración en AWS | 28/28 controles HTTPS (SageMaker + RabbitMQ reales) |
| Carga AWS | 1.461 solicitudes · 0 errores · p95 30 ms · escalado 1→2 |
| Seguridad | 0 hallazgos medios/altos (Bandit), 0 CVE (pip-audit), ZAP 0 fallas (de 8 a 2 alertas tras las mejoras) |
| Resiliencia | Worker y modelo detenidos: comportamiento correcto y recuperación |

### 10.4 Mejoras incorporadas desde la retroalimentación (EP3 → EFT)

| Observación o brecha | Mejora implementada |
|---|---|
| El monitoreo dependía solo de CloudWatch | Prometheus + Grafana + 7 alertas; métricas de negocio |
| Despliegue manual | Pipeline CI/CD de 5 jobs con rollback |
| Autenticación sin autorización por rol | Rol entrenador y endpoint/panel agregado (403 para alumnos) |
| Testing sin proceso formal | Proceso de 10 pasos, trazabilidad por marcador, ZAP, resiliencia |
| Cabeceras de seguridad delegadas a Nginx | CSP y cabeceras en la propia app (defensa en profundidad) |
| C4 hasta nivel 3 | C4 en 4 niveles generado desde código |
| Pruebas solo en AWS (costosas) | Stack completo en Docker local con la misma imagen de inferencia |

## 11. Riesgos y deuda técnica

| ID | Riesgo | Prob. | Impacto | Mitigación |
|---|---|---|---|---|
| R1 | EC2 única (punto único de fallo) | Media | Alto | Reinicio automático, rollback, monitoreo; evolución a ECS Multi-AZ (ADR-04) |
| R2 | Agotar el crédito de AWS Academy | Media | Alto | Operación por ventanas; endpoint eliminado fuera de uso; desarrollo en Docker local |
| R3 | La política sintética no refleja una estrategia óptima | Alta | Medio | Se declara como política didáctica; validar con un especialista; reentrenar con datos reales |
| R4 | Clase *call* con pocos ejemplos (7 en test) | Alta | Bajo | Métrica declarada inestable; ampliar escenarios de defensa |
| R5 | Rol `LabRole` con más permisos de los necesarios | Media | Medio | Fuera de Academy: rol IAM por recurso (mínimo privilegio) |
| R6 | Certificado de corta duración vence con la EC2 apagada | Media | Medio | Timer con `Persistent=true` renueva al arrancar; checklist previo a la demo |
| R7 | Tráfico interno sin TLS dentro de la EC2 | Baja | Medio | Red Docker privada sin puertos públicos; TLS interno con servicios administrados |
| R8 | Sesiones por IP limitan a un aula detrás de NAT | Media | Bajo | Límite configurable por entorno |

## 12. Glosario

| Término | Definición |
|---|---|
| AIaaS | IA como servicio: el proveedor cloud aloja, escala y monitorea el modelo |
| Endpoint de inferencia | URL administrada que recibe datos y devuelve la predicción del modelo |
| Outbox transaccional | Guardar el dato y su evento en la misma transacción para no perder eventos |
| Idempotencia | Procesar dos veces el mismo mensaje produce el mismo efecto que una sola vez |
| p95 | Latencia bajo la cual queda el 95 % de las solicitudes |
| F1 macro | Promedio del F1 de cada clase, con el mismo peso por clase |
| BB / preflop | Ciega grande (unidad de apuesta) / fase previa a las cartas comunitarias |

## Referencias

Amazon Web Services. (s.f.-a). *Amazon SageMaker AI pricing*. Recuperado el 20 de noviembre de 2026, de https://aws.amazon.com/sagemaker/ai/pricing/

Amazon Web Services. (s.f.-b). *Automatic scaling of Amazon SageMaker AI models*. Amazon SageMaker AI Developer Guide. https://docs.aws.amazon.com/sagemaker/latest/dg/endpoint-auto-scaling.html

Amazon Web Services. (s.f.-c). *Deploy models for real-time inference*. Amazon SageMaker AI Developer Guide. https://docs.aws.amazon.com/sagemaker/latest/dg/realtime-endpoints.html

Brown, S. (s.f.). *The C4 model for visualising software architecture*. https://c4model.com/

Broadcom. (s.f.). *Consumer acknowledgements and publisher confirms*. RabbitMQ Documentation. https://www.rabbitmq.com/docs/confirms

Duoc UC. (2025). *Evaluación Final Transversal ITY1102: Encargo con presentación*. Material de asignatura.

OWASP Foundation. (s.f.). *ZAP baseline scan*. https://www.zaproxy.org/docs/docker/baseline-scan/

Prometheus Authors. (s.f.). *Overview*. Prometheus Documentation. https://prometheus.io/docs/introduction/overview/

Richardson, C. (s.f.). *Pattern: Transactional outbox*. Microservices.io. https://microservices.io/patterns/data/transactional-outbox.html

Starke, G., & Hruschka, P. (s.f.). *arc42 template*. https://arc42.org/overview

## Declaración de uso de inteligencia artificial

Se usaron dos asistentes de IA, citados según la guía de bibliotecas Duoc UC (https://bibliotecas.duoc.cl/ia):

- **Codex de OpenAI** (EP3): apoyo en el diseño, la programación del sistema base, las pruebas y la documentación.
- **Claude Code de Anthropic** (EFT): análisis de la pauta y la rúbrica; implementación de las métricas Prometheus, Grafana, el pipeline CI/CD, la autorización por rol, el proceso de testing y las cabeceras de seguridad; generación de diagramas desde código y redacción de este documento.

Todo resultado reportado proviene de ejecuciones reales, y sus evidencias están en el repositorio (`evidence/`, `artifacts/`). El estudiante revisó y validó el contenido y responde por las decisiones y la defensa.
