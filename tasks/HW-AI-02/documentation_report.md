# Documentation Report: HW-AI-02 — Grafo `homework_generator_graph` con Guardrails Pedagógicos

## 1. Metadata
- **Task ID**: `HW-AI-02`
- **Documenter**: Documenter Agent
- **Date**: `2026-12-07`
- **Status**: `COMPLETED`

---

## 2. Updated Documentation Artifacts
- **`CHANGELOG.md`**: Añadida entrada completa de `HW-AI-02` bajo `[Unreleased]` detallando los 4 nodos de `homework_generator_graph`, guardrails pedagógicos, ciclo de 2 reintentos, observabilidad `BE-14` en EUR/USD, autenticación interna `verify_internal_api_key` y resultados de verificación.
- **`ai_service/README.md`**: Documentados el diagrama de arquitectura de `homework_generator_graph` y los endpoints `POST /internal/homework/generate` y `POST /internal/v1/homework/generate`.
- **`ai_service/openapi.json`**: Regenerado desde la aplicación FastAPI de `ai_service` incluyendo ambos endpoints de generación de deberes y los esquemas `HomeworkGenerationRequest` y `HomeworkPackOutput` (9 paths internos).
- **ADRs**: No se requirió nuevo ADR (la arquitectura sigue estrictamente los principios de `docs/backlog/homework-backlog.md`, `ADR-005` ZDR y `ADR-006` `BE-14`).
