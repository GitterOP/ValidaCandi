# Etapa 2: Identificación de Hablantes (`general.py`). Guía Consolidada

Este documento consolida las **decisiones cerradas** de la Fase 1 del SDD para el **piloto de la Etapa 2** y sirve de índice hacia los artefactos formales de Fase 2 y Fase 3 ubicados en `sdd/`:

- [spec.md](sdd/spec.md): especificación funcional, diseño muestral del piloto y compatibilidad con censo, rúbrica v1.0, métricas y casos límite.
- [plan.md](sdd/plan.md): arquitectura técnica (solo lectura sobre `CodeCursos` vs. app Streamlit con subida de ZIP), módulos y decisiones de UX.
- [data-model.md](sdd/data-model.md): esquemas JSON y CSV (`manifest_piloto.json`, `anot_*.json`, `resultados_piloto_tags.csv`, `resultados_piloto_videos.csv`, `resumen_piloto.json`).
- [tasks.md](sdd/tasks.md): plan de tareas atómicas y medibles para Fase 4 (Implementación).
- Contratos CLI: [cli_muestrear.md](sdd/contracts/cli_muestrear.md), [cli_metricas.md](sdd/contracts/cli_metricas.md) y [cli_reporte.md](sdd/contracts/cli_reporte.md).

> **Estado:** Decisiones de Fase 1 cerradas el 2026-12-01. Artefactos de Fase 2 y Fase 3 redactados y listos para revisión antes de pasar a Fase 4 (`/implement`).

---

## 1. Contexto y alcance

El módulo [general.py](file:///home/jd/Escritorio/CodeCursos/common/general.py) (Fuente 2, Paso 3) consume los 80 JSONs de diarización de WhisperX (`Resultados/Diario/*.json`) y ejecuta tres operaciones:
1. **Fusión determinista (`merge_diarization`):** agrupa segmentos contiguos con el mismo `speaker` y produce `Resultados/Consolidado/*.csv`.
2. **Inferencia de identidades (`analyze_identities_with_llm`):** envía únicamente los **primeros 60 bloques fusionados** (`df_merged.head(60)`) al LLM local para obtener un mapeo `Speaker_Tag -> Speaker_Name`.
3. **Etiquetado binario del candidato foco (`normalizar_nombres_candidatos_csv`):** compara `Speaker_Name` contra el nombre del candidato en `Discursos/Links.xlsx` para asignar `Es_Candidato` (`1` o `0`).

En el paso siguiente ([fragmentador_oraciones.py](file:///home/jd/Escritorio/CodeCursos/common/fragmentador_oraciones.py#L255-L261)), **todo el flujo aguas abajo depende exclusivamente de `Es_Candidato == 1`** y de tener `>= 10` palabras por intervención (`es_intervencion_valida()`). Como la Etapa 1 ([informe_global.md](file:///home/jd/Escritorio/ValidaCandi/ETAPA_1_speech2textDi/reporte/informe_global.md)) ya validó la transcripción (`WER = 1.33%`) y las fronteras locales de diarización (`WDER = 2.90%`), esta Etapa 2 evalúa estrictamente **quién habla** (validez de `Es_Candidato` y pureza intra-tag).

**Fuera de alcance:**
- Reevaluar errores de transcripción palabra por palabra (cubierto en Etapa 1).
- Auditar la identidad nominal exacta de periodistas, moderadores o terceros en `Speaker_Name` (ningún paso posterior la utiliza; el filtro de palabras clave `moderador`/`panelista`/`entrevistador` en `fragmentador_oraciones.py` afecta a 0 filas con `Es_Candidato == 1` en los 80 CSVs).

---

## 2. Hallazgos empíricos del corpus (`Resultados/Consolidado/`)

| Indicador | Valor verificado (2026-12-01) |
|:----------|:------------------------------|
| Repositorio fuente (solo lectura) | `/home/jd/Escritorio/CodeCursos` |
| Cobertura de archivos | 80 CSVs (`Consolidado/`), 80 WAVs (`Audios/`), 80 JSONs (`Diario/`) — correspondencia 1 a 1 sin faltantes |
| Intervenciones fusionadas totales | 9.705 filas |
| Pares `(video, Speaker_Tag)` totales | 438 (405 no vacíos; 33 archivos con tag vacío `""` = 75 intervenciones, 170 palabras) |
| Pares `(video, Speaker_Tag)` elegibles para Paso 4 (`>= 1` interv. `>= 10` pal.) | **360** no vacíos (media **4,50/video**; **86** marcados `Es_Candidato == 1` y **274** con `0`, más 1 caso en tags vacíos) |
| Micro-clips totales en censo (máx. 3 por tag elegible) | 879 micro-clips (media 11,0/video); en piloto de 16 videos: ~72 tags y ~176 micro-clips |
| Archivos con `0` filas `Es_Candidato == 1` | 0 |
| Archivos con `> 1` `Speaker_Tag` marcado `Es_Candidato == 1` | 8 (`4_1_keiko`, `16_2_rla`, `28_3_carlosal`, `31_4_chau`, `38_4_chau`, `46_5_jorgeni`, `63_7_cesara`, `73_8_cerron`) |
| Archivos con tags exclusivos después del bloque 60 (`head(60)`) | 34 |
| Archivos con tags sin mapear (`Speaker_Tag == Speaker_Name`) | 51 (27 tags no vacíos sin mapear tienen `>= 100` palabras) |
| Caso crítico de pérdida potencial detectado | `29_3_carlosal.csv`: `SPEAKER_02` sin mapear (`Es_Candidato = 0`, 5.430 pal.) vs. `SPEAKER_01` (`Es_Candidato = 1`, 1.386 pal., 20,3 %) |
| Archivos con `< 25 %` de palabras como candidato | 3 (`29_3_carlosal.csv`: 20,3 %, `67_7_cesara.csv`: 18,7 %, `68_7_cesara.csv`: 21,1 %) |
| Archivos con señales de riesgo por candidato | Todos los 8 candidatos tienen entre 2 y 9 videos con riesgo (`4_chau`: 2, `5_jorgeni`: 2, `2_rla`: 3, `6_robertosa`: 3, `1_keiko`: 5, `3_carlosal`: 6, `8_cerron`: 8, `7_cesara`: 9) |

---

## 3. Registro de decisiones cerradas

| # | Decisión | Justificación |
|:-:|:---------|:--------------|
| **D1** | **Validación enfocada en `Es_Candidato`** (`candidato` / `otro` / `mixto` / `no_determinable`), sin exigir identidad nominal de terceros. | Evalúa exactamente la variable que filtra el Paso 4 minimizando carga cognitiva. |
| **D2** | **Unidad muestral = par `(video, Speaker_Tag)` elegible** (no vacío y con `>= 1` intervención de `>= 10` palabras). | `general.py` decide la identidad por `(video, Speaker_Tag)`; excluir tags `< 10` pal. y `""` evita anotar ruido que nunca entra al Paso 4 (auditado automáticamente en Capa A). |
| **D3** | **Evidencia multimodal corta (hasta 3 micro-clips de 8–12 s + extracto de texto).** | Escuchar inicio, medio y fin dentro del video rompe el sesgo de confirmación textual y detecta mezcla o deriva intra-tag. |
| **D4** | **Ceguera anti-sesgo en la UI:** ocultar `Speaker_Name`, `Es_Candidato`, `estrato` y `criterio_seleccion`, mostrando alias neutros (`Hablante 1`, `Hablante 2`, ...). | Evita sesgo de anclaje hacia las predicciones de `general.py`. |
| **D5** | **Piloto estratificado de 16 entrevistas (`seed = 20261201`):** 1 Bloque B aleatorio + 1 Bloque A de riesgo por candidato, disjuntos. | Permite estimación insesgada desde Bloque B y auditoría dirigida de fallos conocidos en Bloque A; con 2 videos con riesgo mínimos por candidato, la disjunción es factible en los 8 candidatos. |
| **D6** | **Interfaz en Streamlit + subida de ZIP (`clips_piloto.zip`) con verificación SHA-256**, compatible con Streamlit Community Cloud y modo local. | Respeta la regla de no versionar audios en Git, mantiene el patrón probado de la Etapa 1 y facilita la portabilidad entre entornos. |
| **D7** | **Persistencia mediante exportar/importar JSON + respaldo en `localStorage`.** | Trazable por `sha256_manifest` sin base de datos externa y con cronómetro por entrevista. |
| **D8** | **Métricas primarias en dos vistas:** Precisión, Recall y F1 de `Es_Candidato` **(i) ponderadas por palabras elegibles (`>= 10` pal.)** y **(ii) por `(video, Speaker_Tag)` / entrevista**, con IC 95 % bootstrap por clúster de video ($B = 10{.}000$) en Bloque B. | Refleja tanto el volumen real de discurso que entra al RAG como la tasa de entrevistas sin error crítico. |
| **D9** | **Tratamiento explícito de tags `mixto`:** fracción empírica $f_c$ de micro-clips marcados como candidato para el puntaje central, más análisis de sensibilidad (todo positivo vs. todo negativo). | Evita distorsionar Precisión/Recall cuando WhisperX mezcla dos voces bajo un mismo `Speaker_Tag`. |
| **D10** | **Atribución determinista de causa raíz** (`corte_head60`, `omision_llm_mapping`, `fallo_normalizacion_fn`, `error_llm_identidad_fn`, `falso_positivo_llm`, `falso_positivo_normalizacion`, `impureza_diarizacion`). | Separa fallos de diseño de `general.py` (ej. límite `head(60)`) de errores del LLM, de reglas de texto o de diarización previa. |
| **D11** | **Escalamiento condicional a censo:** al cerrar el piloto se evalúa el tiempo medio por entrevista/tag para decidir si escalar al censo completo de los 80 videos (64 restantes, error muestral = 0) o a una muestra intermedia. | Toma la decisión de esfuerzo con evidencia empírica de tiempo y tasa de error real. |

---

## 4. Criterios de cierre del piloto

1. 16 de 16 entrevistas del `manifest_piloto.json` (100 % de sus tags elegibles) anotadas en `gold/` mediante la app Streamlit.
2. Verificación SHA-256 sin desviaciones frente a `CodeCursos/Resultados/{Consolidado,Diario,Audios}/`.
3. Ejecución limpia de Capa A (censal, 80 videos) + Capa B (piloto) en `metricas/` y generación de `reporte/informe_piloto.md` con:
   - Precisión, Recall y F1 (ponderados por palabras elegibles y por tag) para Bloque B, Bloque A y combinado, más sensibilidad por `mixto`.
   - Desglose cuantitativo de causas raíz (`head(60)`, normalización, LLM, diarización).
   - Tiempo medio por entrevista/tag y proyección de horas para completar el censo de los 64 videos restantes.
