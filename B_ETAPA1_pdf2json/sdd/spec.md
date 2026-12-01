# Especificación del Piloto Formal (`B_ETAPA1_pdf2json`)

## 1. Propósito

Ejecutar el piloto formal de validación de [estructurador.py](file:///home/jd/Escritorio/CodeCursos/common/estructurador.py) (`Planes/*.pdf` -> `Resultados/Estructura/*.json`) mediante una aplicación HTML estática autocontenida de carga automática (`piloto.html`) con **Rúbrica v1.0** y **un único archivo JSON entregable**.

---

## 2. Diseño muestral del piloto (`seed = 2026`)

Sobre los 8 pares `Planes/*.pdf` y `Resultados/Estructura/*.json` (752 páginas, 2.788 chunks, 238 chunks `< 10` palabras):

1. **Bloque B — Muestra aleatoria por candidato (16 páginas):**
   - 2 páginas elegidas mediante muestreo aleatorio simple sin reemplazo en `[1, total_paginas]` para cada uno de los 8 candidatos.
2. **Bloque A — Muestra dirigida a zonas de riesgo (8 páginas, disjuntas de Bloque B):**
   - 1 página por candidato excluida de las 2 elegidas en Bloque B, priorizando diversidad de fallos conocidos:
     - `4_chau`, `6_robertosa`: prioridad `frontera lote 15 con Sin Sección` -> `ausentes` -> `tablas`.
     - `7_cesara`, `8_cerron`: prioridad `ausentes en location.page` -> `tablas` -> `frontera lote 15`.
     - `1_keiko`, `2_rla`, `3_carlosal`, `5_jorgeni`: prioridad `tablas` -> `frontera lote 15` -> `ausentes`.
   - Las 24 páginas (`PAG_01` a `PAG_24`) se barajan aleatoriamente y **se ocultan** `estrato` y `criterio_seleccion` dentro de `piloto.html`.
3. **Bloque C — Muestra estratificada de chunks `< 10` palabras (24 fragmentos):**
   - Cuotas por candidato sobre los 238 chunks descartados por `_es_chunk_valido()` en [chunker.py](file:///home/jd/Escritorio/CodeCursos/common/chunker.py): `1_keiko: 3`, `2_rla: 1`, `3_carlosal: 3`, `4_chau: 4`, `5_jorgeni: 4`, `6_robertosa: 3`, `7_cesara: 4`, `8_cerron: 2` (total = 24 ítems, `OMIT_01` a `OMIT_24`).

---

## 3. Requerimientos funcionales

### RF-01: Carga automática y trazabilidad SHA-256
- [generar_piloto.py](../muestreo/generar_piloto.py) lee `/home/jd/Escritorio/CodeCursos` en **solo lectura**, registra los 16 hashes SHA-256 en [manifest_piloto.json](../muestreo/manifest_piloto.json) y embebe los datos listos en `piloto.html` para abrirse con doble clic sin subir archivos manualmente.

### RF-02: Visor PDF con inspección de capa de texto y contexto
- Imagen JPEG optimizada de la página evaluada (`120 DPI`) y páginas vecinas `p - 1` / `p + 1` (`90 DPI`) con controles de zoom (`Ajustar`, `75 %`–`150 %`).
- Herramientas opcionales (apagadas/colapsadas por defecto para evitar sesgo):
  - Botón **`Resaltar texto real`** (capa SVG generada con `pdftotext -bbox`).
  - Modo **`PDF seleccionable`** (`pdfseparate` embebido como Blob URL) + botón **`Abrir PDF`**.
  - Desplegable colapsado **`Ver texto plano del PDF`** (`pdftotext`).

### RF-03: Chunks extraídos y contexto vecino
- Tarjetas de chunks con conversión Markdown segura (`html.escape` previo a parsear tablas), toggle `Ver raw_text` y desplegables `<details>` de solo lectura para `p - 1` y `p + 1`.

### RF-04: Rúbrica v1.0 en dos niveles
- **Nivel Página:**
  - **1a. Grado de omisión (`omision_grado`):** `nada`, `poco`, `moderado`, `mucho_todo` + casillas `absorbido_prev` y `pdf_sin_texto`.
  - **1b. Tipo de omisión (`omision_tipo`, condicional si `1a != "nada"`):** `decorativo`, `util`, `ambos`.
  - **1c. Causa de lo omitido (`omision_causa`, condicional si `1a != "nada"`):** `fallo_extraccion`, `imagen_sin_ocr`, `ambos`.
  - **2. Comprensión global (`comprension_global`):** `si_completo`, `si_detalles`, `no`.
  - Campo de **notas** y checkbox **Marcar pagina como revisada**.
- **Nivel Chunk** (para cada chunk asignado a la página evaluada, más botón **`Marcar todos: Bien`**):
  - **¿Tiene tabla? (`tiene_tabla`):** `no` / `si`.
  - **Calidad de tabla (`calidad_tabla`, condicional si `tiene_tabla == "si"`):** `intacta`, `legible_detalles`, `rota`.
  - **Texto (`calidad_texto`):** `bien`, `defectos_menores`, `error_grave` + nota opcional.

### RF-05: Bloque C en vista dividida (`split-view`)
- Navegación por píldoras `OMIT_01`..`OMIT_24`, página PDF correspondiente a la izquierda (`100 DPI`, zoom, `Resaltar texto real` y texto plano colapsable) y a la derecha el fragmento `< 10` palabras, contexto vecino (`anterior`/`siguiente`), clasificación en 1 clic (`ruido_titulo`, `propuesta_perdida`, `fragmento_partido`, `dudoso_ver_pdf`) y nota opcional.

### RF-06: Identificador de anotador y único entregable JSON
- Campo `Anotador` persistido en `localStorage`.
- Un único botón de exportación en la barra superior: **`Descargar entregable (.json)`**, que genera `anotaciones_piloto_<anotador>.json` con `schema_version: "1.0-piloto-anotaciones"`, `rubrica_version: "1.0"`, `manifest_sha256`, `anotador`, `progreso`, `paginas`, `chunks` y `bloque_c`.
- Botones complementarios **`Cargar progreso (.json)`** y **`Reiniciar`**. No se muestran botones CSV en la UI.
