# Especificación Funcional y Metodológica — Etapa 2 (Piloto): Identificación de Hablantes

- **Etapa:** `ETAPA_2_identificarHab` (Piloto)
- **Módulo fuente bajo evaluación:** [general.py](file:///home/jd/Escritorio/CodeCursos/common/general.py) (Fuente 2, Paso 3) y puente con [fragmentador_oraciones.py](file:///home/jd/Escritorio/CodeCursos/common/fragmentador_oraciones.py) (Paso 4)
- **Versión de guía congelada:** `1.0`

---

## 1. Propósito y alcance

Validar empíricamente la exactitud con la que el Paso 3 identifica al candidato foco de cada entrevista (`Es_Candidato == 1` vs. `0` en `Resultados/Consolidado/*.csv`) mediante un **piloto estratificado de 16 entrevistas** (~72 pares `(video, Speaker_Tag)` elegibles, ~176 micro-clips de audio), complementado con una **auditoría automática censal (Capa A)** sobre los 80 CSVs completos.

### Qué entra en alcance
- Corrección de la asignación binaria `Es_Candidato` por cada par `(video, Speaker_Tag)` elegible para el Paso 4 (`>= 1` intervención con `>= 10` palabras).
- Detección de mezcla de identidades dentro de un mismo `Speaker_Tag` (`mixto`) mediante muestreo temporal espaciado (inicio, medio, fin).
- Diagnóstico automático de causa raíz de falsos negativos y falsos positivos (`head(60)`, omisión de mapeo, normalización de nombres, error semántico del LLM o impureza heredada de diarización).

### Qué queda fuera de alcance
- Transcripción palabra por palabra (WER/CER) y fronteras finas entre turnos (ya validados en `ETAPA_1_speech2textDi`).
- Verificación del nombre exacto asignado en `Speaker_Name` a periodistas, panelistas u otros candidatos cuando `Es_Candidato == 0`.

---

## 2. Diseño muestral del piloto y compatibilidad con censo (`seed = 20261201`)

### 2.1 Universo elegible
Sobre las 80 entrevistas (`1_keiko` a `8_cerron`, 10 por candidato):
- Para cada entrevista se agrupan las intervenciones de `Resultados/Consolidado/<stem>.csv` por `Speaker_Tag`.
- Un tag es **elegible para anotación humana** si y solo si `Speaker_Tag != ""` y posee al menos una intervención con `len(Text.split()) >= 10` (misma regla de longitud de `es_intervencion_valida()` en Paso 4).
- Los tags vacíos (`""`, 75 intervenciones / 170 palabras en 33 archivos) y los tags con todas sus intervenciones `< 10` palabras (45 tags) quedan excluidos de la carga humana y se reportan en Capa A.

### 2.2 Estratificación de entrevistas en el piloto (`n = 16`)
Por cada uno de los 8 candidatos (`1_keiko`..`8_cerron`) se seleccionan **2 entrevistas distintas** con semilla fija `20261201`:
1. **Bloque B — Muestra aleatoria (8 entrevistas, 1/candidato):** selección aleatoria uniforme sin reemplazo entre las 10 entrevistas del candidato. Permite estimación insesgada del rendimiento global de `general.py`.
2. **Bloque A — Muestra de zonas de riesgo (8 entrevistas, 1/candidato, disjunta de Bloque B):** entre las 9 entrevistas restantes del candidato, se selecciona determinísticamente la de mayor puntaje de riesgo según la jerarquía:
   - `+4` puntos si tiene algún tag elegible sin mapear (`Speaker_Tag == Speaker_Name`) con `>= 50` palabras;
   - `+3` puntos si `pct_palabras_candidato < 35 %`;
   - `+2` puntos si tiene `> 1` `Speaker_Tag` marcado `Es_Candidato == 1`;
   - `+2` puntos si tiene algún tag elegible que aparece por primera vez en `idx >= 60` (`tag_after60_elig`);
   - `+1` punto si tiene `>= 5` tags elegibles (`many_speakers_ge5`).
   - Desempate: mayor número de palabras en tags sin mapear (`>= 50` pal.), luego mayor `n_elig_tags`, luego orden aleatorio con semilla `20261201`.
   - En cada uno de los 8 candidatos existen al menos 2 entrevistas con señales de riesgo, por lo que siempre hay al menos 1 candidata de riesgo fuera de Bloque B.

Las 16 entrevistas (`VID_01`..`VID_16`) se barajan aleatoriamente en `orden_anotacion` y dentro de cada entrevista los tags elegibles se ordenan de forma determinista con alias ciegos (`Hablante 1`, `Hablante 2`, ...). El modo `--modo censo` en el script de muestreo permite generar el manifest equivalente para los 80 videos completos (o para los 64 restantes) reutilizando exactamente el mismo esquema.

### 2.3 Selección de micro-clips por `(video, Speaker_Tag)`
Para cada tag elegible se consideran sus intervenciones con `>= 10` palabras ordenadas cronológicamente (`[i_0, ..., i_{m-1}]`):
- Si `m == 1`: se toma 1 micro-clip (`inicio`).
- Si `m == 2`: se toman 2 micro-clips (`inicio`, `fin`, índices `0` y `1`).
- Si `m >= 3`: se toman 3 micro-clips espaciados (`inicio`: `0`, `medio`: `m // 2`, `fin`: `m - 1`).
- **Ventana temporal del micro-clip:** si `End - Start <= 12.0 s`, se toma la intervención completa `[Start, End]` (mínimo `2.0 s` si hubiera colapso); si `End - Start > 12.0 s`, se toma una ventana de `10.0 s` centrada en `(Start + End) / 2`, acotada estrictamente a `[Start, End]` para no invadir intervenciones vecinas.
- **Extracto textual del micro-clip:** se extraen desde `Resultados/Diario/<stem>.json` las palabras con timestamp dentro de `[t_inicio, t_fin]` pertenecientes al rango de la intervención; si faltaran timestamps utilizables, se usa un recorte proporcional sobre `Text`.

---

## 3. Requerimientos funcionales (`RF`)

### RF-01: Muestreo determinista y trazabilidad SHA-256
- `muestreo/muestrear.py` lee `/home/jd/Escritorio/CodeCursos` en **estricto modo solo lectura**, valida correspondencia 1 a 1 entre `Consolidado/*.csv`, `Diario/*.json` y `Audios/*.wav`, calcula `sha256_csv`, `sha256_json` y `sha256_wav`, y escribe `muestreo/manifest_piloto.json` con `sha256_manifest` canónico.

### RF-02: Recorte de micro-clips y empaquetado ZIP
- `muestreo/recortar_clips.py` verifica `sha256_wav` frente al manifest, recorta cada micro-clip con `ffmpeg` en formato MP3 ligero (`mono`, `16 kHz`, `64 kbps`, `-map_metadata -1`), registra `sha256_clip` en el manifest sin alterar `sha256_manifest` y genera `muestreo/clips/clips_piloto.zip` (ignorado en Git). Soporta `--solo-verificar`.

### RF-03: Carga segura en Streamlit (ZIP, secrets o local)
- La app Streamlit (`app/streamlit_app.py`) descubre los manifests en `muestreo/manifest_*.json`, permite subir un ZIP (`st.file_uploader`), auto-detecta a qué manifest corresponde mediante los nombres y `sha256_clip` de los MP3, verifica el SHA-256 de todos los micro-clips en directorio temporal y también soporta descarga vía `st.secrets["CLIPS_ZIP_URL"]` o carga automática desde `muestreo/clips/` en ejecución local.

### RF-04: Interfaz agrupada por entrevista con ceguera anti-sesgo
- Muestra una entrevista a la vez (`VID_01`..`VID_16`), indicando **solo** el `candidato_nombre` foco (tanto en el encabezado y barra lateral como en las opciones de cada tarjeta: `Es <Nombre>`, `Otro hablante`, `Mixto (<Nombre> + otro)`) y un resumen del programa **sin** revelar `Speaker_Name`, `Es_Candidato`, `estrato`, `criterio_seleccion` ni el `Speaker_Tag` crudo.
- Incluye un panel colapsable con las **referencias de voz validadas (`[Externo]` YouTube fuera de `CodeCursos` y `[Local]` entrevista fuera del piloto)** del candidato foco para comparación auditiva rápida.
- Lista cada hablante del video como una tarjeta (`Hablante 1`, `Hablante 2`, ...) con sus 1–3 micro-clips (`Inicio`, `Medio`, `Fin`), reproductor HTML5 compacto (`-3 s`, `+3 s`, velocidad `0.75x`–`1.5x`) y el extracto de texto correspondiente.

### RF-05: Rúbrica de anotación v1.0
Para cada `tag_uid` de la entrevista, el anotador selecciona exactamente una categoría principal:
- `candidato`: todas las muestras escuchadas corresponden a la voz real del candidato foco.
- `otro`: todas las muestras escuchadas corresponden a otra persona (periodista, moderador, panelista, otro candidato, imitador o narrador).
- `mixto`: en el mismo `Hablante` conviven voces distintas (candidato y otra persona); al seleccionar `mixto` se habilitan checkboxes por micro-clip (`es_candidato` para `Inicio`, `Medio`, `Fin`) y se exige marcar al menos uno como candidato y al menos uno como no candidato (cuando hay `>= 2` micro-clips).
- `no_determinable`: imposible decidir con certeza; requiere elegir un `motivo_no_determinable` (`audio_inaudible`, `solo_ruido_musica`, `voz_irreconocible`, `otro`) y nota breve si es `otro`.
- Campo opcional `notas` por hablante y botón de confirmación por entrevista.

### RF-06: Persistencia sin base de datos y cronómetro
- Exportación de `gold/anot_<anotador>_<fecha>_n<tags>.json` con `sha256_manifest`, progreso, tiempos por entrevista (`videos_tiempo_seg`, capado a 900 s por inactividad entre interacciones) y timestamp UTC.
- Importación con validación estricta de `sha256_manifest` y fusión segura de progreso.
- Respaldo automático en `window.localStorage` del navegador y botón para descargarlo ante cierres accidentales.

### RF-07: Cálculo de métricas (Capa A + Capa B + causa raíz + bootstrap)
`metricas/calcular_metricas.py` produce:
1. **Capa A (censal sobre los 80 CSVs):** conteo de tags vacíos, tags `< 10` pal., tags exclusivamente post-bloque 60 (`head(60)`), tags sin mapear (`Speaker_Tag == Speaker_Name`), entrevistas multi-tag y tasa de exclusión del filtro de rol en Paso 4.
2. **Capa B (sobre anotaciones gold, Bloque B, Bloque A y combinado):**
   - **Vista ponderada por palabras elegibles (`palabras_ge10`):** Precisión, Recall, F1 y Exactitud de `Es_Candidato == 1`.
   - **Vista por tag y por entrevista:** Precisión, Recall, F1 a nivel `(video, Speaker_Tag)`, más `% de entrevistas perfectas` (0 tags erróneos) y `% de entrevistas con pérdida severa` (FN `>= 500` pal. o FP `>= 500` pal.).
   - **Tratamiento de `mixto`:** métrica central usando fracción empírica $f_c = (\text{micro-clips marcados candidato}) / (\text{total micro-clips del tag})$ (si `mixto` no tiene desglose, $0{,}5$), acompañada de análisis de sensibilidad: escenario optimista (contar `mixto` como acierto si coincide) y estricto (contar todo `mixto` con `Es_Candidato == 1` como impureza).
   - **Bootstrap por clúster de entrevista ($B = 10{.}000$, semilla `20261201`):** IC 95 % percentil remuestreando videos completos en Bloque B (y por separado en Bloque A) para preservar la correlación intra-entrevista.
3. **Atribución determinista de causa raíz** por tag discrepante o `mixto`:
   - `impureza_diarizacion`: etiqueta gold es `mixto`.
   - **Falsos negativos** (`pred_es_candidato == 0` cuando gold tiene voz del candidato):
     - `corte_head60`: `first_block_idx >= 60` y `pred_speaker_name == speaker_tag`.
     - `omision_llm_mapping`: `first_block_idx < 60` y `pred_speaker_name == speaker_tag`.
     - `fallo_normalizacion_fn`: `pred_speaker_name != speaker_tag`, pero al revisar el texto normalizado el LLM sí nombró al candidato o una variante reconocible no capturada por `normalizar_nombres_candidatos_csv()`.
     - `error_llm_identidad_fn`: `pred_speaker_name != speaker_tag` y el LLM asignó otro rol/persona.
   - **Falsos positivos** (`pred_es_candidato == 1` cuando gold es `otro`):
     - `falso_positivo_normalizacion` vs. `falso_positivo_llm` (según si `pred_speaker_name` realmente nombra al candidato foco o coincidió erróneamente por tokens).

### RF-08: Reporte de validación y proyección de censo
- `reporte/generar_reporte.py` genera `reporte/informe_piloto.md` en español académico con tablas de Capa A, Capa B (Bloque B insesgado, Bloque A riesgo y combinado), desglose de causas raíz, análisis de peores casos, tiempo medio de anotación por video y por tag, y proyección de horas para completar el censo de los 64 videos restantes.

---

## 4. Guía de anotación congelada v1.0 y casos límite

1. **Voz real en clip de archivo vs. imitación/cita leída:** si el audio corresponde a la voz real del candidato (aunque sea una declaración de archivo retransmitida en el programa), se marca `candidato`; si es un imitador humorístico (p. ej. Carlos Álvarez imitando a otra persona o alguien imitándolo) o un periodista leyendo una cita en tercera persona, se marca `otro` (o `candidato` si quien imita es el propio candidato foco en su rol de humorista). Registrar brevemente en `notas`.
2. **Audio telefónico, eco o ruido de estudio:** si la voz es identificable por timbre, primera persona o contexto directo de respuesta, anotar `candidato` u `otro`; usar `no_determinable` solo cuando sea genuinamente imposible saberlo.
3. **Un hablante con `mixto` en un único micro-clip:** solo marcar `mixto` si dentro del mismo micro-clip o entre los 3 micro-clips del mismo `Hablante` aparecen claramente dos personas distintas (p. ej., pregunta del periodista + respuesta del candidato pegadas).
4. **Entrevistas con muchos hablantes (p. ej. paneles o compilados):** evaluar todos los hablantes mostrados en el video; el orden aleatorio y el progreso visible por hablante permiten avanzar de forma sistemática.
5. **Segmento con `End <= Start` en CSV fuente:** el muestreador garantiza una ventana mínima segura de `2.0 s` acotada a `[0, duracion_wav]` sin fallar.
