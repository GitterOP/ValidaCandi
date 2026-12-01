# Tareas del Pre-Piloto HTML (`B_ETAPA1_pdf2json`)

- [x] **T1:** Crear `B_ETAPA1_pdf2json/GUIA_SDD.md` consolidando decisiones D1–D7 de Fase 1. *(Ref: Fase 1 cerrada)*
- [x] **T2:** Redactar `sdd/spec_pre_piloto.md`, `sdd/plan_pre_piloto.md`, `sdd/data-model.md` y `sdd/tasks_pre_piloto.md`. *(Ref: Fase 2–3 SDD)*
- [x] **T3:** Actualizar `.gitignore` para excluir `B_ETAPA1_pdf2json/pre_piloto/output/`. *(Ref: D7)*
- [x] **T4:** Implementar `B_ETAPA1_pdf2json/pre_piloto/generar_pre_piloto.py`:
  - Cálculo SHA-256 de los 16 insumos en modo solo lectura (`RF-01`).
  - Muestreo reproducible (`seed = 42`) de 8 páginas (4 Bloque B + 4 Bloque A) y hasta 2 ítems `< 10` palabras por candidato para Bloque C (`RF-01`, `D3`).
  - Renderizado PNG base64 con `pdftoppm` y conversión segura `render_markdown_safe` (`RF-02`).
  - Interfaz HTML estática con vista dividida, zoom PDF, contexto `p - 1` (`RF-03`), rúbrica v0.1 (`RF-04`), clasificación Bloque C (`RF-05`) y persistencia `localStorage` + exportación JSON/CSV (`RF-06`).
- [x] **T5:** Ejecutar `generar_pre_piloto.py` y verificar generación de `manifest_pre_piloto.json` y `pre_piloto.html`.
- [x] **T6:** Crear y ejecutar `B_ETAPA1_pdf2json/tests/test_pre_piloto.py` con `pytest` validando determinismo, escape HTML, esquema del manifest y ausencia de sesgo en `APP_DATA`.
- [x] **T7:** Verificar `git status` y entregar enlace a `pre_piloto.html` para revisión humana (`[HUMAN GATE 2]`).
