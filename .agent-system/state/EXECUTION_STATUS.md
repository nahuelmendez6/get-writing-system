# Backlog Execution Status — Get Idiomas AI Writing & Homework System

**Active Branch**: `homework_agent_branch`  
**Active Priority Track**: Agente 3 — Deberes Inteligentes (`docs/backlog/homework-backlog.md`)  
**Paused Track**: Writing Platform — Phases 3–7 (`backlog`)  
**Last Updated**: 2026-12-10  

---

# ACTIVE PRIORITY TRACK — AGENTE 3: DEBERES INTELIGENTES (PILOTO GET 3)

**Source**: `docs/backlog/homework-backlog.md`  
**Strategy**: Vertical Features + AI-First (Curriculum & Teacher Checklist → AI Engine & Pedagogical Benchmark → Student Player → SRS & Families → Privacy/Hetzner)  
**Overall Completion**: 80% (16 / 20 tasks — 15 / 18 Must Have/Demo tasks + `HW-AI-04` Dual Curriculum Ingestion)

---

## HW FASE 1: Base Curricular Multi-Nivel y Panel Semanal Docente
*Objetivo: Catálogo curricular estructurado multi-nivel, currículo real de GET 3 y parte semanal docente en < 60s.*

| ID | Tarea | Prioridad | Dependencias | Estado | Responsable |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `HW-BE-01` | Modelado Curricular, Bandas Privadas y Registro Semanal | Must Have | `BE-02`, `BE-05` | `COMPLETED` | Committer |
| `HW-DATA-01` | Contrato JSON Curricular y Seed Idempotente de GET 3 | Must Have | `HW-BE-01` | `COMPLETED` | Committer |
| `HW-BE-02` | API REST de Catálogo Curricular, Bandas Privadas y Parte Semanal | Must Have | `HW-BE-01` | `COMPLETED` | Committer |
| `HW-FE-01` | Vista Docente: "Visto esta semana" y Gestión Privada de Bandas | Must Have | `HW-BE-02`, `FE-01` | `COMPLETED` | Committer |

---

## HW FASE 2: Motor IA (`ai_service`), Arquetipos Cerrados y Calibración (IA First)
*Objetivo: Construir, blindar y validar con docentes el generador de ejercicios antes del player infantil.*

| ID | Tarea | Prioridad | Dependencias | Estado | Responsable |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `HW-AI-01` | Contratos Pydantic de Arquetipos Cerrados | Must Have | `AI-01` | `COMPLETED` | Committer |
| `HW-AI-02` | Grafo `homework_generator_graph` con Guardrails Pedagógicos | Must Have | `HW-AI-01`, `BE-14` | `COMPLETED` | Committer |
| `HW-QA-01` | Benchmark Pedagógico de Ejercicios con Docentes | Must Have | `HW-DATA-01`, `HW-AI-02` | `COMPLETED` | Committer |

---

## HW FASE 3: Motor Determinista, Enlaces Semanales y Player del Alumno (MVP Vertical)
*Objetivo: Primer recorrido vertical utilizable por un alumno de GET 3 con corrección determinista y gamificación.*

| ID | Tarea | Prioridad | Dependencias | Estado | Responsable |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `HW-BE-03` | Persistencia de Packs, Worker Celery y Enlaces Semanales | Must Have | `HW-BE-02`, `HW-AI-02`, `BE-10` | `COMPLETED` | Committer |
| `HW-BE-04` | Evaluador Determinista de Respuestas y Gamificación por Constancia | Must Have | `HW-BE-03` | `COMPLETED` | Committer |
| `HW-FE-02` | Interfaz del Alumno (`HomeworkPlayerPage`) | Must Have | `HW-BE-04` | `COMPLETED` | Committer |

---

## HW FASE 4: Repetición Espaciada (SRS), Mini-Quiz del Viernes, Familias y Alertas
*Objetivo: Personalización SRS, Mini-Quiz viernes, resumen en castellano para familias y Vista Espejo docente.*

| ID | Tarea | Prioridad | Dependencias | Estado | Responsable |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `HW-BE-05` | Motor de Repetición Espaciada (SRS) y Mini-Quiz del Viernes | Must Have | `HW-BE-04` | `COMPLETED` | Committer |
| `HW-AI-03` | Grafo de Resumen Semanal para Familias (`family_summary_graph`) | Must Have | `HW-BE-05`, `HW-AI-01` | `COMPLETED` | Committer |
| `HW-BE-06` | Automatización (Celery Beat), Alertas Docentes y Entrega a Familias | Must Have | `HW-BE-05`, `HW-AI-03` | `COMPLETED` | Committer |
| `HW-FE-03` | Panel Docente de Seguimiento (Vista Espejo) e Informe Familiar Móvil | Must Have | `HW-BE-06` | `COMPLETED` | Committer |

---

## HW FASE 4.5: Preparación de Demo Real *(COMPLETADA)*
*Objetivo: Login JWT real, backoffice de usuarios/cursos (contraseña inicial = DNI), eliminación total de controles demo/prototipo y navegación solo con secciones funcionales conectadas a BD real.*

| ID | Tarea | Prioridad | Dependencias | Estado | Responsable |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `HW-DEMO-01` | Login Real JWT, Backoffice de Usuarios/Cursos y Limpieza Total de Prototipo para Demo | Must Have (Demo) | `HW-BE-06`, `HW-FE-03` | `COMPLETED` | Antigravity |

---

## HW FASE 5: Privacidad de Menores, Métricas de Piloto y Despliegue (Hetzner)
*Objetivo: Blindaje RGPD menores, control de costes BE-14, KPIs del piloto GET 3 y despliegue con `celery-beat`.*

| ID | Tarea | Prioridad | Dependencias | Estado | Responsable |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `HW-SEC-01` | Auditoría de Privacidad con Menores y Seguridad | Must Have | `SEC-01`, `HW-BE-06` | `PENDING` | - |
| `HW-BE-07` | Control de Costes (`BE-14`) y Panel de Métricas del Piloto | Must Have | `BE-14`, `HW-BE-06` | `PENDING` | - |
| `HW-OPS-01` | Despliegue en Hetzner (`celery-beat`) y CI/CD | Must Have | `OPS-01`, `HW-SEC-01` | `PENDING` | - |

---

## HW FASE 6: Escalado Multi-Nivel y Phonics con Audio (Post-Piloto GET 3)
*Objetivo: Ingesta asistida de PDFs para nuevos niveles y audio TTS/Jolly Phonics para GET 1–2.*

| ID | Tarea | Prioridad | Dependencias | Estado | Responsable |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `HW-AI-04` | Ingesta Curricular Asistida por IA (`curriculum_ingestor_graph`, CLI + Web `/curriculum`) | Should Have | `HW-DATA-01`, `HW-DEMO-01` | `COMPLETED` | Antigravity |
| `HW-AI-05` | Audio TTS Cacheado y Phonics para Pequeños (GET 1–2) | Should Have | `BE-08`, `HW-FE-02` | `PENDING` | - |

---

# PAUSED TRACK — WRITING PLATFORM BACKLOG (ORIGINAL)

> **Status**: Temporarily paused on `homework_agent_branch` while Agente 3 (Deberes Inteligentes) is prioritized. Do not pick `PAUSED` tasks until this track is explicitly resumed.
> **Writing Overall Completion**: 29% (6 / 21 tasks)

## FASE 1: Arquitectura Base y Motor de Inteligencia Artificial
*Objetivo: Levantar la base del proyecto y tener la IA lista para recibir textos.*

| ID | Tarea | Componentes | Estado | Responsable |
| :--- | :--- | :--- | :--- | :--- |
| `TASK-1.1` | Core Backend | `BE-01 / BE-02` | `COMPLETED` | Committer |
| `TASK-1.2` | Servicio de IA y Grafo | `AI-01 / AI-02` | `COMPLETED` | Committer |
| `TASK-1.3` | Evaluación y Rúbricas Base | `AI-03 / BE-06` | `COMPLETED` | Committer |

## FASE 2: Benchmark, Privacidad y Ajuste del Modelo
*Objetivo: Validación empírica de precisión de IA y políticas legales antes de UI.*

| ID | Tarea | Componentes | Estado | Responsable |
| :--- | :--- | :--- | :--- | :--- |
| `TASK-2.1` | Benchmark de IA (MAE $\le 0.5$, 80% acierto) | `QA-01 / AI-04` | `COMPLETED` | Committer |
| `TASK-2.2` | Privacidad y Zero Data Retention (ZDR) | `SEC-01` | `COMPLETED` | Committer |
| `TASK-2.3` | Control de Consumo y Alertas de Tokens | `BE-14` | `COMPLETED` | Committer |

## FASE 3: Identidad y Estructura Académica Básica *(PAUSED)*

| ID | Tarea | Componentes | Estado | Responsable |
| :--- | :--- | :--- | :--- | :--- |
| `TASK-3.1` | Autenticación Segura sin DNI | `BE-03 / FE-01` | `PAUSED` | - |
| `TASK-3.2` | Gestión de Usuarios y Roles | `BE-04 / FE-01B`| `PAUSED` | - |
| `TASK-3.3` | Configuración de Actividades (B1-C2) | `BE-07 / FE-02` | `PAUSED` | - |

## FASE 4: Piloto Digital y Procesamiento Asíncrono *(PAUSED)*

| ID | Tarea | Componentes | Estado | Responsable |
| :--- | :--- | :--- | :--- | :--- |
| `TASK-4.1` | Almacenamiento S3 y Entregas Digitales | `BE-08 / BE-09` | `PAUSED` | - |
| `TASK-4.2` | Editor Digital VirtualWritingEditor | `FE-03` | `PAUSED` | - |
| `TASK-4.3` | Workers Asíncronos Celery & Redis | `BE-10` | `PAUSED` | - |

## FASE 5: Canvas Docente y Portal del Alumno *(PAUSED)*

| ID | Tarea | Componentes | Estado | Responsable |
| :--- | :--- | :--- | :--- | :--- |
| `TASK-5.1` | Modelos AIEvaluation & TeacherReview | `BE-11` | `PAUSED` | - |
| `TASK-5.2` | Canvas Interactivo y MistakeCard | `FE-04 / FE-05` | `PAUSED` | - |
| `TASK-5.3` | Portal de Resultados y Flujo Segunda Versión | `FE-03B / FE-03C`| `PAUSED` | - |

## FASE 6: Manuscritos OCR, Analíticas y Despliegue *(PAUSED)*

| ID | Tarea | Componentes | Estado | Responsable |
| :--- | :--- | :--- | :--- | :--- |
| `TASK-6.1` | OCR Multimodal Literal | `AI-04 / BE-12` | `PAUSED` | - |
| `TASK-6.2` | Vista Dividida (Split View) | `FE-06` | `PAUSED` | - |
| `TASK-6.3` | Dashboards y CI/CD en Hetzner | `BE-13 / FE-07 / OPS-01` | `PAUSED` | - |

## FASE 7: Sistema Comercial de Membresías y Licencias *(PAUSED)*

| ID | Tarea | Componentes | Estado | Responsable |
| :--- | :--- | :--- | :--- | :--- |
| `TASK-7.1` | Modelo de Licencias StudentLicense | `BE-05b` | `PAUSED` | - |
| `TASK-7.2` | Control de Acceso y Cuotas Estudiantiles | `BE-05c` | `PAUSED` | - |
| `TASK-7.3` | Interfaz de Gestión Comercial Admin | `FE-02b` | `PAUSED` | - |
