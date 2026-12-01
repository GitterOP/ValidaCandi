# Etapa B1: PDF a JSON Estructurado (`estructurador.py`). Guía Consolidada

Este documento consolida las decisiones cerradas de la Etapa B1 para la validación de la **Fuente 1, Paso 1a** (`Planes/*.pdf` -> `Resultados/Estructura/*.json` mediante [estructurador.py](file:///home/jd/Escritorio/CodeCursos/common/estructurador.py)) y sirve de índice hacia los artefactos del **piloto formal** y su calibración previa:

- **Piloto Formal (actual):**
  - [sdd/spec.md](sdd/spec.md): especificación formal v1.0 (muestra de 24 páginas + 24 Bloque C, Rúbrica v1.0, visor con capa de texto y entregable único JSON).
  - [sdd/plan.md](sdd/plan.md): arquitectura de [muestreo/generar_piloto.py](muestreo/generar_piloto.py), compresión JPEG en HTML único y flujo con colaborador.
  - [sdd/data-model.md](sdd/data-model.md): esquemas de `manifest` y entregables JSON.
  - [sdd/tasks.md](sdd/tasks.md): lista de tareas del piloto formal.
  - [quickstart.md](quickstart.md): guía práctica para el anotador / colaborador técnico.
- **Pre-Piloto de Calibración (cerrado):**
  - [sdd/spec_pre_piloto.md](sdd/spec_pre_piloto.md), [sdd/plan_pre_piloto.md](sdd/plan_pre_piloto.md), [pre_piloto/manifest_pre_piloto.json](pre_piloto/manifest_pre_piloto.json).

> **Estado:** Pre-piloto calibrado y cerrado el 2026-12-01. Piloto formal (`seed = 2026`, 24 páginas + 24 Bloque C) listo para anotación humana en local.

---

## 1. Contexto y alcance

El módulo [estructurador.py](file:///home/jd/Escritorio/CodeCursos/common/estructurador.py) procesa 8 planes de gobierno en PDF (752 páginas totales) usando `Docling` con `do_ocr = False`, `lote_size = 15` y `HierarchicalChunker`, produciendo 2.788 fragmentos (`knowledge_chunks`) en `Resultados/Estructura/*.json`. El paso posterior ([chunker.py](file:///home/jd/Escritorio/CodeCursos/common/chunker.py)) envía al LLM **exclusivamente** `content.raw_text`, aplicando primero el filtro `_es_chunk_valido()` (`< 10` palabras o `> 30 %` dígitos), mientras que `location` (`page`, `section`, `column`) no entra al prompt ni es leído por etapas posteriores (`section` y `column` no se consumen en ningún módulo de `CodeCursos`).

**Objetivo del piloto formal:** estimar con rigor estadístico la fidelidad textual, integridad de tablas y preservación de propuestas entre la página visual del PDF y el JSON, calibrar la varianza para dimensionar la muestra final (margen objetivo $E = \pm 3\text{ pp}$ con corrección por población finita $N = 752$) y evaluar el acuerdo/flujo antes de escalar.

---

## 2. Registro de decisiones cerradas

| # | Decisión | Justificación |
|:-:|:---------|:--------------|
| **D1** | **Unidad de muestreo = Página del PDF** (con bloques asignados y contexto `p - 1` / `p + 1`). | Permite medir *Recall* real (omisiones de texto, páginas perdidas, colapsos por `min(paginas)` e imágenes sin OCR). |
| **D2** | **Rúbrica v1.0 en dos niveles (Nivel Página + Nivel Chunk), condicional y en lenguaje llano.** | Mide omisiones (grado, utilidad y causa asistida por `Resaltar texto real` y `PDF seleccionable`) y comprensión global a nivel página, más calidad de tabla/texto chunk por chunk con botón `"Marcar todos: Bien"`. |
| **D3** | **Tres bloques muestrales en el piloto formal (`seed = 2026`):** **24 páginas** (**16 Bloque B** aleatorias [2/candidato] + **8 Bloque A** de zonas de riesgo [1/candidato, disjuntas de B], estratos ocultos al anotador) y **24 fragmentos del Bloque C** (muestra estratificada de los 238 chunks `< 10` palabras). | El Bloque B permite estimación insesgada ponderada por $N_i / 752$ e IC 95 % bootstrap; el Bloque A diagnostica fallos críticos; el Bloque C audita el puente de filtrado `< 10` palabras con su página PDF al lado. |
| **D4** | **Atribución automática de defectos del PDF fuente** (caso `8_cerron.pdf` con codificación/CMap corrupta). | El anotador juzga lo que ve (*Bien / Defectos menores / Error grave*); el análisis automático en Capa A desagrega defectos preexistentes del PDF vs. `estructurador.py`. |
| **D5** | **Metadatos `section` / `column` excluidos de la anotación humana.** | Verificado en `/home/jd/Escritorio/CodeCursos` que ningún paso posterior los lee; el efecto de `lote_size = 15` (`"Sin Sección"`) se reporta automáticamente en Capa A. |
| **D6** | **Herramienta HTML estática autocontenida de carga automática y un único entregable JSON.** | Ejecución local instantánea sin servidor ni Streamlit, 100 % offline, con identificador de anotador y descarga única `anotaciones_piloto_<anotador>.json`. |
| **D7** | **Trazabilidad SHA-256, semilla fija (`2026`) y exclusión de HTMLs generados en `.gitignore`.** | Garantiza reproducibilidad y solo lectura sobre `/home/jd/Escritorio/CodeCursos`; las salidas en `muestreo/output/` se regeneran determinísticamente desde `manifest_piloto.json`. |

---

## 3. Criterios de cierre del piloto formal

1. 24 de 24 páginas y 24 de 24 ítems del Bloque C anotados y exportados en `gold/anotaciones_piloto_<anotador>.json`.
2. Validación de `manifest_sha256` y hashes SHA-256 sin desviaciones frente a `CodeCursos`.
3. Análisis estadístico en `metricas/` y `reporte/`: tasas de omisión útil, causa (`fallo_extraccion` vs. `imagen_sin_ocr`), calidad de chunks y tablas, tasa de propuestas perdidas en Bloque C, IC 95 % por bootstrap ($B = 10{.}000$) y cálculo del tamaño muestral final $n_B$ (con corrección por población finita $N = 752$).
