# Plan de Tareas Atómicas — Etapa 2 (Piloto): Identificación de Hablantes

- **Fase SDD:** Fase 3 (`/tasks`)
- **Artefactos fuente:** [spec.md](spec.md), [plan.md](plan.md), [data-model.md](data-model.md) y `contracts/`
- **Regla de ejecución:** Cada tarea es atómica, verificable, opera en estricto modo solo lectura sobre `/home/jd/Escritorio/CodeCursos` y evita emojis en salidas de terminal.

---

## Bloque 0 — Dependencias y estructura

- [x] **T-01: Definir dependencias mínimas de app y desarrollo**
  - **Archivos:** `ETAPA_2_identificarHab/app/requirements.txt`, `ETAPA_2_identificarHab/requirements-dev.txt`
  - **Referencia SDD:** `plan.md` §2 y §3.2
  - **Detalle:** Especificar `streamlit>=1.39,<2.0` en `app/requirements.txt` (sin dependencias pesadas para Streamlit Cloud) y `numpy`, `scipy`, `pandas`, `openpyxl`, `pytest`, `streamlit` en `requirements-dev.txt`.
  - **Criterio de aceptación:** `pip` / entorno Python resuelve las dependencias y `.gitignore` sigue excluyendo `**/clips/` y `*.zip`.

---

## Bloque 1 — Núcleo compartido (`ETAPA_2_identificarHab/core/`)

- [x] **T-02: Implementar cálculo y verificación SHA-256 (`core/hashes.py`)**
  - **Archivos:** `ETAPA_2_identificarHab/core/__init__.py`, `ETAPA_2_identificarHab/core/hashes.py`
  - **Referencia SDD:** `spec.md` (RF-01), `plan.md` §3.1, `data-model.md` §1
  - **Detalle:** Implementar `sha256_archivo()`, `sha256_bytes()` y `sha256_manifest_canonico()` excluyendo `sha256_manifest` y `sha256_clip`.
  - **Criterio de aceptación:** Modificar `sha256_clip` no altera `sha256_manifest_canonico()`.

- [x] **T-03: Implementar lector de `Consolidado/*.csv`, `Diario/*.json` y `Links.xlsx` (`core/io_consolidado.py`)**
  - **Archivos:** `ETAPA_2_identificarHab/core/io_consolidado.py`
  - **Referencia SDD:** `spec.md` §2, `plan.md` §3.3
  - **Detalle:** Leer CSVs (`utf-8-sig`), mapear nombres de candidatos desde `Links.xlsx`, calcular estadísticas por `(video, Speaker_Tag)`, señales de riesgo (`unmapped_ge50w`, `low_cand_share`, `multi_cand_tag`, `tag_after60_elig`, `many_speakers_ge5`), ventanas `[t_inicio, t_fin]` y extracción del texto alineado desde `Diario/*.json` (con fallback proporcional).
  - **Criterio de aceptación:** Lee los 80 archivos reales sin errores, detecta 360 tags no vacíos elegibles y maneja segmentos con `End <= Start` sin fallar.

- [x] **T-04: Implementar validadores de esquema (`core/validacion_esquemas.py`)**
  - **Archivos:** `ETAPA_2_identificarHab/core/validacion_esquemas.py`
  - **Referencia SDD:** `spec.md` (RF-05, RF-06), `data-model.md` §1 y §2
  - **Detalle:** Validar `manifest_*.json` y `anot_*.json`, verificando unicidad de `tag_uid`/`clip_uid`, enums, reglas condicionales de `mixto` y `no_determinable`, y coincidencia exacta de `sha256_manifest`.
  - **Criterio de aceptación:** Rechaza con excepción clara hashes desacoplados, etiquetas inválidas o `mixto` sin selección cuando hay `>= 2` micro-clips.

---

## Bloque 2 — Muestreo y recorte (`ETAPA_2_identificarHab/muestreo/`)

- [x] **T-05: Implementar muestreador estratificado piloto/censo (`muestreo/muestrear.py`)**
  - **Archivos:** `ETAPA_2_identificarHab/muestreo/muestrear.py`
  - **Referencia SDD:** `spec.md` §2 (RF-01), `contracts/cli_muestrear.md` §1
  - **Detalle:** Soportar `--modo piloto|censo_restante|censo`, seleccionar 8 Bloque B + 8 Bloque A disjuntos con `seed = 20261201`, barajar `orden_anotacion`, asignar alias ciegos `Hablante 1..K`, seleccionar hasta 3 micro-clips espaciados por tag y emitir `manifest_piloto.json`.
  - **Criterio de aceptación:** Corridas repetidas con la misma semilla generan salidas deterministas, exactamente 16 entrevistas (`8 B + 8 A`), sin emojis en stdout.

- [x] **T-06: Implementar recortador MP3 y empaquetador ZIP (`muestreo/recortar_clips.py`)**
  - **Archivos:** `ETAPA_2_identificarHab/muestreo/recortar_clips.py`
  - **Referencia SDD:** `spec.md` (RF-02), `contracts/cli_muestrear.md` §2
  - **Detalle:** Validar `sha256_wav`, recortar con `ffmpeg` (`mono`, `16 kHz`, `64 kbps`, `-map_metadata -1`), actualizar `sha256_clip` en el manifest manteniendo intacto `sha256_manifest`, crear `clips_piloto.zip` y soportar `--solo-verificar`.
  - **Criterio de aceptación:** Genera ZIP válido (~13–20 MB), `--solo-verificar` retorna `0` y `git status` no muestra MP3 ni ZIP rastreados.

- [x] **T-07: Ejecutar muestreo y recorte real del piloto**
  - **Archivos:** `ETAPA_2_identificarHab/muestreo/manifest_piloto.json`, `ETAPA_2_identificarHab/muestreo/clips/clips_piloto.zip` (local)
  - **Referencia SDD:** `spec.md` (RF-01, RF-02)
  - **Detalle:** Correr `muestrear.py` y `recortar_clips.py` sobre `/home/jd/Escritorio/CodeCursos` con semilla `20261201`.
  - **Criterio de aceptación:** `manifest_piloto.json` pasa validación de esquemas y todos los micro-clips pasan `--solo-verificar`.

---

## Bloque 3 — App de anotación Streamlit (`ETAPA_2_identificarHab/app/`)

- [x] **T-08: Implementar cargador seguro de ZIP y verificación SHA-256 (`app/cargador_clips.py`)**
  - **Archivos:** `ETAPA_2_identificarHab/app/cargador_clips.py`
  - **Referencia SDD:** `spec.md` (RF-03), `plan.md` §1 y §3.2
  - **Detalle:** Descubrir `muestreo/manifest_*.json`, autodetectar manifest desde un ZIP subido con `st.file_uploader`, soportar carga local (`muestreo/clips/`) o `st.secrets["CLIPS_ZIP_URL"]` en `/tmp/`, y verificar `sha256_clip` de cada MP3.
  - **Criterio de aceptación:** Acepta ZIP válido, rechaza MP3 faltante o alterado reportando `clip_uid` exacto.

- [x] **T-09: Implementar gestión de estado, cronómetro y exportación JSON (`app/estado_anotacion.py`)**
  - **Archivos:** `ETAPA_2_identificarHab/app/estado_anotacion.py`
  - **Referencia SDD:** `spec.md` (RF-05, RF-06), `data-model.md` §2
  - **Detalle:** Manejar estado por entrevista y por `tag_uid`, cronómetro por entrevista (tope 900 s por inactividad), cálculo de progreso, serialización/importación de `anot_<anotador>_<fecha>_n<tags>.json` con validación de `sha256_manifest`.
  - **Criterio de aceptación:** Importar un JSON de progreso distinto de `sha256_manifest` lanza error; progreso y tiempos se preservan al navegar.

- [x] **T-10: Construir interfaz Streamlit ciega agrupada por entrevista (`app/streamlit_app.py`)**
  - **Archivos:** `ETAPA_2_identificarHab/app/streamlit_app.py`
  - **Referencia SDD:** `spec.md` (RF-03..RF-06), `plan.md` §3.4–3.5
  - **Detalle:** Barra lateral con carga de ZIP, selector de manifest, progreso dual, navegación y exportar/importar + respaldo `localStorage`; panel principal con tarjetas por hablante (`Hablante 1..K`), reproductor HTML5 compacto (`-3s`/`+3s`, velocidad) y botones de rúbrica v1.0 sin exponer `Speaker_Name`, `Es_Candidato` ni `estrato`.
  - **Criterio de aceptación:** `streamlit_app.py` arranca sin errores y ningún texto visible en UI revela metadatos ocultos de `general.py`.

---

## Bloque 4 — Métricas, reporte y validación (`metricas/`, `reporte/`, `tests/`, `quickstart.md`)

- [x] **T-11: Implementar Capa A censal, métricas de identidad, causa raíz y bootstrap (`metricas/*.py`)**
  - **Archivos:** `ETAPA_2_identificarHab/metricas/capa_a.py`, `ETAPA_2_identificarHab/metricas/calculo_identidad.py`, `ETAPA_2_identificarHab/metricas/causa_raiz.py`, `ETAPA_2_identificarHab/metricas/inferencia.py`, `ETAPA_2_identificarHab/metricas/calcular_metricas.py`
  - **Referencia SDD:** `spec.md` (RF-07), `contracts/cli_metricas.md`, `data-model.md` §3
  - **Detalle:** Implementar métricas por palabras elegibles y por tag/entrevista, sensibilidad `mixto` (fraccional/optimista/estricto), atribución determinista de causa raíz y bootstrap por clúster de video ($B = 10{.}000$).
  - **Criterio de aceptación:** CLI genera CSVs y JSON válidos conforme a `data-model.md` con códigos de salida `0/1/2`.

- [x] **T-12: Implementar generador de informe (`reporte/generar_reporte.py`)**
  - **Archivos:** `ETAPA_2_identificarHab/reporte/generar_reporte.py`
  - **Referencia SDD:** `spec.md` (RF-08), `contracts/cli_reporte.md`
  - **Detalle:** Generar `reporte/informe_piloto.md` con Capa A, Capa B, causas raíz, peores casos y proyección de horas para el censo de 64 videos restantes.
  - **Criterio de aceptación:** Genera Markdown limpio en español académico sin emojis en stdout.

- [x] **T-13: Escribir suite de pruebas unitarias y manual `quickstart.md`**
  - **Archivos:** `ETAPA_2_identificarHab/tests/test_esquemas_y_hashes.py`, `ETAPA_2_identificarHab/tests/test_muestreo_y_estado.py`, `ETAPA_2_identificarHab/tests/test_metricas_sinteticas.py`, `ETAPA_2_identificarHab/quickstart.md`
  - **Referencia SDD:** Fase 5 SDD (`spec.md` §2–4)
  - **Detalle:** Cubrir casos sintéticos de `mixto`, causas raíz (`head60`, `fallo_normalizacion_fn`, `omision_llm_mapping`), bootstrap por clúster, validación de ZIP y flujo completo del anotador en `quickstart.md`.
  - **Criterio de aceptación:** `pytest ETAPA_2_identificarHab/tests/` pasa al 100 %.
