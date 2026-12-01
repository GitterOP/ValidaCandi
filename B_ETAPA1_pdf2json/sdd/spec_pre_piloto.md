# Especificación del Pre-Piloto HTML (`B_ETAPA1_pdf2json`)

## 1. Propósito

Validar de forma rápida y empírica la **rúbrica v0.1** y el flujo visual de revisión lado a lado (página PDF renderizada vs. JSON extraído por [estructurador.py](file:///home/jd/Escritorio/CodeCursos/common/estructurador.py)) mediante un único archivo HTML estático local, antes de diseñar el piloto formal y decidir si se mantiene el formato HTML o se migra a Streamlit.

---

## 2. Alcance y composición de la muestra del pre-piloto

Con semilla fija `seed = 42` sobre los 8 pares `Planes/*.pdf` y `Resultados/Estructura/*.json` de `/home/jd/Escritorio/CodeCursos`:

- **Páginas (8 en total, 1 por candidato):**
  - **Bloque B (4 páginas, aleatorio simple):** 1 página aleatoria uniforme en `[1, total_paginas]` para `1_keiko`, `3_carlosal`, `5_jorgeni` y `6_robertosa`.
  - **Bloque A (4 páginas, zonas de riesgo):**
    - `2_rla`: 1 página aleatoria entre sus páginas con tabla Markdown (`|`).
    - `4_chau`: 1 página aleatoria entre sus páginas de inicio de lote (`p > 1` y `(p - 1) % 15 == 0`) etiquetadas con `section == "Sin Sección"`.
    - `7_cesara`: 1 página ausente en `location.page` cuyo chunk inmediato anterior (`p - 1`) presente evidencia de absorción multipágina (`> 2.000` caracteres; p. ej., página 22).
    - `8_cerron`: 1 página ausente en `location.page` con evidencia de pérdida real de texto y codificación heredada (p. ej., página 12).
  - El orden de presentación de las 8 páginas (`PAG_01` a `PAG_08`) se baraja aleatoriamente y **se ocultan por completo** `estrato` y `criterio_seleccion` en la interfaz HTML para evitar sesgo de anclaje.

- **Bloque C (15 fragmentos cortos `< 10` palabras):**
  - Hasta 2 fragmentos seleccionados aleatoriamente por cada candidato entre todos los chunks con `< 10` palabras (descartados por `_es_chunk_valido()` en [chunker.py](file:///home/jd/Escritorio/CodeCursos/common/chunker.py)): 1 de `2_rla` (solo posee 1 chunk `< 10` palabras) y 2 de cada uno de los 7 candidatos restantes, numerados `OMIT_01` a `OMIT_15`.

---

## 3. Requerimientos funcionales

### RF-01: Trazabilidad e integridad de insumos
- El generador debe leer `/home/jd/Escritorio/CodeCursos` en **solo lectura**, calcular el SHA-256 de los 8 PDFs y 8 JSONs y almacenarlos en `manifest_pre_piloto.json`.
- Debe calcular un `manifest_sha256` canónico para vincular de forma unívoca la persistencia en `localStorage` y las exportaciones JSON/CSV.

### RF-02: Renderizado fiel de página, inspección de capa de texto y chunks sin alteración de HTML
- La vista de página debe mostrar la imagen PNG de la página original del PDF con controles de zoom (`75 %`, `100 %`, `125 %`, `150 %`, `Ajustar`).
- Para distinguir si una omisión corresponde a texto seleccionable del PDF o a una imagen/gráfico sin texto, el visor incluye dos herramientas opcionales (apagadas por defecto para evitar sesgo):
  - Botón **`Resaltar texto real`** (capa SVG generada con `pdftotext -bbox` superpuesta en azul sobre la imagen).
  - Modo **`PDF seleccionable`** (página PDF aislada con `pdfseparate` embebida en Blob URL + botón `Abrir PDF`) y desplegable colapsado con el texto plano de `pdftotext`.
- Los fragmentos del JSON asignados a esa página (`location.page == p`) deben mostrarse con:
  - Identificador `temp_chunk_id` y metadatos de página/palabras.
  - Texto renderizado en formato legible (incluyendo tablas Markdown convertidas a tabla HTML) y un botón para alternar el `raw_text` crudo exacto.
  - Todo el texto proveniente del JSON debe escapar caracteres HTML (`<`, `>`, `&`) **antes** de formatear Markdown para garantizar que literales como `<unknown>` sean visibles.

### RF-03: Contexto de página anterior (`p - 1`) y siguiente (`p + 1`)
- Dado que [estructurador.py](file:///home/jd/Escritorio/CodeCursos/common/estructurador.py#L148) asigna `min(paginas)` a chunks que abarcan varias páginas y puede partir bloques entre páginas consecutivas, la vista de cada página debe ofrecer:
  - En el visor PDF (izquierda): selector rápido entre `Anterior (p - 1)`, `Evaluada (p)` y `Siguiente (p + 1)` con aviso visible cuando se visualiza una página de contexto.
  - En el panel JSON (derecha): paneles desplegables (`<details>`) con los chunks etiquetados en `p - 1` (si `p > 1`) y en `p + 1` (si `p < total_pages_pdf`).

### RF-04: Rúbrica v0.2 en dos niveles (lenguaje llano y condicional)

#### Nivel Página (mira al PDF completo para detectar omisiones)
1. **Grado de omisión (`omision_grado`):** `nada` (`0 %`), `poco` (`< 25 %`), `moderado` (`25 % – 75 %`), `mucho_todo` (`> 75 %`), acompañado de dos casillas auxiliares:
   - `absorbido_prev`: el texto estaba completo en la página anterior (`p - 1`).
   - `pdf_sin_texto`: la página del PDF no tiene propuestas (portada, separador o en blanco).
2. **Tipo de omisión (`omision_tipo`, condicional si `omision_grado != "nada"`):** `decorativo` (encabezado, pie de página o adorno), `util` (propuestas, metas, cifras, filas de tabla) o `ambos`.
3. **Causa de lo omitido (`omision_causa`, condicional si `omision_grado != "nada"`):** asistido por `Resaltar texto real` o `PDF seleccionable` -> `fallo_extraccion` (texto real del PDF), `imagen_sin_ocr` (imagen o tabla no seleccionable) o `ambos`.
4. **Comprensión global (`comprension_global`):** si alguien leyera solo el texto extraído de esta página, ¿entendería las mismas propuestas y datos? (`si_completo`, `si_detalles`, `no`).
- Más campo libre de **notas/observaciones** (`notas`) y casilla **Página revisada** (`revisado`).

#### Nivel Chunk (sobre cada bloque extraído en la página evaluada; incluye botón `"Marcar todos: Bien"`)
1. **¿Tiene tabla? (`tiene_tabla`):** `no` / `si`.
2. **Calidad de tabla (`calidad_tabla`, condicional si `tiene_tabla == "si"`):** `intacta`, `legible_detalles`, `rota`.
3. **Calidad del texto (`calidad_texto`):** `bien` (fiel al PDF, cifras y palabras correctas), `defectos_menores` (tildes o espaciado raro sin alterar sentido ni cifras), `error_grave` (cortes, duplicación, columnas mezcladas o cifras/negaciones alteradas).
- Más nota opcional por chunk (`nota_chunk`). No se evalúan manualmente `section` ni `column`.

### RF-05: Clasificación del Bloque C (muestra de fragmentos `< 10` palabras)
Cada ítem `OMIT_XX` (muestra de 15 sobre 238 fragmentos `< 10` palabras en el pre-piloto; muestral también en el piloto formal) se presenta en vista dividida (`split-view`) análoga al análisis de páginas: página PDF renderizada a la izquierda (con zoom, `Resaltar texto real` y texto plano colapsable) y a la derecha el texto literal del fragmento, contexto vecino (`prev_chunk` / `next_chunk`) y clasificación de 1 clic en 1 de 4 categorías:
- `ruido_titulo`: encabezado aislado, número de página, saludo, URL o `<unknown>` correctamente descartado.
- `propuesta_perdida`: propuesta política o meta concreta válida que se pierde por el filtro `< 10` palabras.
- `fragmento_partido`: trozo de una oración o tabla que quedó separado de su bloque padre.
- `dudoso_ver_pdf`: ambiguo / incierto incluso viendo la página del PDF.

### RF-06: Persistencia local y exportación/importación sin servidor
- Guardado automático en `localStorage` por `manifest_sha256` (manteniendo compatibilidad con el progreso guardado en v0.2 y migrando `bloque_c` desde v0.1).
- Botones para exportar: `anotaciones_pre_piloto_v02.json`, `paginas_pre_piloto_v02.csv`, `chunks_pre_piloto_v02.csv` y `bloque_c_pre_piloto_v02.csv` (UTF-8 con BOM y escape RFC 4180), importar un JSON previo y reiniciar con confirmación.

---

## 4. Casos límite cubiertos

- **Páginas con 0 chunks directos (`location.page == p`):** la interfaz muestra explícitamente un aviso neutro (*"No hay chunks con location.page = p en el JSON"*) y habilita el desplegable de `p - 1` para distinguir colapso multipágina de pérdida real.
- **Literales tipo XML (`<unknown>`):** se muestran literalmente escapados (`&lt;unknown&gt;`).
- **Tablas Markdown anchas:** contenedor con `overflow-x: auto` para evitar ruptura del layout split-view.

---

## 5. Criterios de cierre del pre-piloto

1. Generación reproducible de `manifest_pre_piloto.json` y `pre_piloto.html` y pruebas automatizadas en `PASSED`.
2. Revisión humana completa de las 8 páginas y 15 ítems del Bloque C con exportación JSON verificada.
3. Registro de ajustes necesarios sobre la rúbrica y la interfaz antes de especificar el piloto formal.
