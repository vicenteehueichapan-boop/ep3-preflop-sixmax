# Informe de mejora empresarial: Preflop Six Max

EFT ITY1102 · Vicente Hueichapan · Diciembre de 2026

Este informe separa lo **medido** (rendimiento, calidad, costo de la plataforma) de lo **proyectado** (impacto en la academia). El sistema no se ha usado todavía con alumnos reales, así que el impacto de negocio se presenta como hipótesis con supuestos explícitos y con la forma de medirlo.

## 1. Problema de negocio y cómo lo aborda el sistema

| Problema de la academia | Capacidad del sistema | Indicador |
|---|---|---|
| La práctica depende de la disponibilidad del entrenador | Mesa disponible 24/7, sin login, recomendación en < 300 ms | Análisis por alumno por semana |
| Criterio no uniforme entre sesiones | Modelo que imita la política versionada y muestra la regla aplicada | Concordancia modelo–política (95,8 % en carga local; F1 macro 0,898 en test) |
| El entrenador no sabe qué reforzar | Panel del entrenador: concordancia por situación y manos con más discrepancias | Tiempo de preparación de clase; manos repetidas por alumno |
| Costo de operar sin control | Inferencia administrada que se enciende por ventanas, con métricas de costo | USD por 1.000 análisis |

## 2. Resultados medidos de la plataforma

| Dimensión | Resultado | Evidencia |
|---|---|---|
| Calidad del modelo | Accuracy 94,87 % · F1 macro 0,898 (baseline 0,300) | `artifacts/metrics.json` |
| Experiencia de uso | p95 de 30 ms en AWS (objetivo < 300 ms) | `artifacts/load-cloud_stats.csv` |
| Escalabilidad | Auto-scaling 1→2 instancias bajo carga, 0 errores | `artifacts/cloud-metrics.json` |
| Confiabilidad | Sin pérdida de eventos con el worker caído; 503 explícito si cae el modelo | `evidence/testing/resilience-local.json` |
| Seguridad | 0 hallazgos medios/altos, 0 CVE, ZAP sin fallas | `evidence/testing/` |
| Calidad de software | 54 pruebas, cobertura 86 %, CI obligatorio | `.github/workflows/ci-cd.yml` |

## 3. Impacto proyectado (supuestos explícitos)

Supuestos de una academia mediana:
- 500 alumnos activos que hacen 30 análisis por semana.
- Un entrenador que dedica 4 horas semanales a corregir ejercicios a mano, con un costo de USD 25/h.

| Indicador | Línea base (supuesta) | Con el sistema (hipótesis) | Cómo se medirá |
|---|---|---|---|
| Horas de corrección del entrenador | 4 h/semana | 1,5 h/semana (revisa solo el panel y las manos con más error) | Registro de horas antes y después (4 semanas) |
| Ejercicios practicados por alumno | ~5/semana (dependen de la clase) | 30/semana (práctica autónoma) | `preflop_predictions_total` por semana |
| Concordancia de los alumnos con la política | Desconocida | Medible por situación y en descenso de errores | Panel del entrenador: concordancia por situación |
| Costo de la plataforma | — | ≈ USD 50/mes (endpoint en horario de clases) o < USD 10/mes (Serverless) | Factura AWS + métricas de uso |

**ROI estimado (solo como orden de magnitud):** el ahorro de 2,5 h/semana × USD 25 × 4,3 semanas ≈ **USD 270/mes** frente a un costo de USD 50/mes. El retorno operativo sería del orden de **5×**, sin contar el valor de retención de alumnos. Debe validarse con un piloto (sección 5), porque las horas de corrección son un supuesto.

## 4. Optimizaciones aplicadas (mejora continua)

| # | Optimización | Antes | Después | Impacto |
|---|---|---|---|---|
| 1 | Modelo precargado en memoria | 1,348 ms por inferencia (carga por petición) | 0,086 ms | 15,7× menos latencia de cómputo |
| 2 | Inferencia separada en SageMaker con auto-scaling | Modelo compartía CPU con la web | Escala 1→2 sola | Capacidad independiente |
| 3 | Outbox + worker asíncrono | Estadísticas en la request | Respuesta sin esperar al worker | p95 de 30 ms |
| 4 | Cabeceras de seguridad en la app (tras ZAP) | 8 alertas (2 medias) | 2 alertas (1 baja, 1 informativa) | Defensa en profundidad |
| 5 | Observabilidad con métricas de negocio | Solo logs | Grafana con concordancia y recomendaciones por situación | Decisiones con datos |
| 6 | Entorno local con la imagen real de SageMaker | Pruebas solo en AWS | Docker Compose local | Costo de prueba ≈ 0 |
| 7 | CI/CD con escaneos y rollback | Despliegue manual | 5 jobs automáticos | Menos errores de despliegue |

## 5. Hoja de ruta (siguientes mejoras)

| Prioridad | Mejora | Valor esperado |
|---|---|---|
| 1 | **Piloto de 4 semanas** con un curso para medir horas de corrección y evolución de la concordancia | Validar el ROI con datos reales |
| 2 | SageMaker **Serverless Inference** o apagado automático fuera de horario (EventBridge) | −60 % a −90 % en el costo de inferencia |
| 3 | Agrupar las 6 inferencias de `/v1/comparison` en una sola invocación | −80 % de llamadas en esa función |
| 4 | Validar y ampliar la política con un especialista (más escenarios de defensa) | Mayor valor pedagógico; mejora de la clase *call* |
| 5 | ECS Fargate en 2 zonas + RDS + Amazon MQ | Disponibilidad 99,9 % para operación 24/7 |
| 6 | Despliegue *canary* de nuevas versiones del modelo (variantes con peso en SageMaker) | Reentrenar sin riesgo |
