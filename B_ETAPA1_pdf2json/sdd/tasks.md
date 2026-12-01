# Tareas del Piloto Formal (`B_ETAPA1_pdf2json`)

- [x] **T1:** Actualizar `.gitignore` para excluir `B_ETAPA1_pdf2json/muestreo/output/` y crear carpeta `B_ETAPA1_pdf2json/gold/`.
- [x] **T2:** Actualizar `GUIA_SDD.md` y redactar `sdd/spec.md`, `sdd/plan.md`, `sdd/tasks.md` y `quickstart.md`.
- [x] **T3:** Implementar `B_ETAPA1_pdf2json/muestreo/generar_piloto.py` con:
  - Muestreo reproducible (`seed = 2026`) de 24 páginas (16 Bloque B + 8 Bloque A disjuntas) y 24 ítems estratificados del Bloque C.
  - Generación de `piloto.html` autocontenido con JPEG optimizado, `Resaltar texto real`, `PDF seleccionable`, `split-view` en Bloque C, campo `Anotador` y **un único entregable JSON** (sin botones CSV).
- [x] **T4:** Ejecutar `generar_piloto.py` para producir `manifest_piloto.json` y `muestreo/output/piloto.html`.
- [x] **T5:** Crear `B_ETAPA1_pdf2json/tests/test_piloto.py` y ejecutar `pytest` sobre toda la suite de `B_ETAPA1_pdf2json/tests/`.
- [x] **T6:** Verificar `git status` y entregar enlace a `piloto.html` y `quickstart.md`.
