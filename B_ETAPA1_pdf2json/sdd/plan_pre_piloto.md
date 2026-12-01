# Plan Técnico del Pre-Piloto HTML (`B_ETAPA1_pdf2json`)

## 1. Arquitectura general

El pre-piloto se implementa mediante un único script CLI reproducible, [generar_pre_piloto.py](file:///home/jd/Escritorio/ValidaCandi/B_ETAPA1_pdf2json/pre_piloto/generar_pre_piloto.py), usando **exclusivamente la biblioteca estándar de Python** junto con las herramientas de sistema `pdfinfo` y `pdftoppm` (`poppler-utils`), sin agregar dependencias externas al entorno virtual ni modificar `/home/jd/Escritorio/CodeCursos`.

```text
/home/jd/Escritorio/CodeCursos/        (SOLO LECTURA)
  ├── Planes/*.pdf
  └── Resultados/Estructura/*.json
          │
          ▼  [generar_pre_piloto.py --seed 42 --dpi 140]
          ├──► pre_piloto/manifest_pre_piloto.json   (versionado: hashes, muestra A/B/C, criterios)
          └──► pre_piloto/output/pre_piloto.html     (ignorado en git: autocontenido offline)
```

---

## 2. Decisiones de diseño

1. **Renderizado embebido en base64 (`pdftoppm -png`):**
   - Cada una de las 8 páginas muestreadas se renderiza a `140 DPI` en un directorio temporal y se embebe como `data:image/png;base64,...` dentro de `pre_piloto.html`.
   - Ventaja: el archivo HTML es completamente portable y funciona con doble clic (`file://`) sin servidores ni rutas relativas frágiles.
2. **Aislamiento anti-sesgo (`APP_DATA` vs. `manifest`):**
   - `manifest_pre_piloto.json` registra `estrato` (`A` o `B`) y `criterio_seleccion` para el análisis estadístico posterior.
   - El objeto JSON embebido dentro de `pre_piloto.html` (`APP_DATA`) omite `estrato` y `criterio_seleccion` para garantizar cegamiento durante la anotación.
3. **Renderizador Markdown seguro y autónomo (`render_markdown_safe`):**
   - Escapa primero toda cadena mediante `html.escape(texto)`.
   - Parsea bloques de tablas Markdown detectando líneas con `|` seguidas de una fila separadora (`|---|---|`).
   - El resto de párrafos mantiene saltos de línea visibles y bloques de código crudo alternables mediante un botón toggle por chunk.
4. **Diseño UX de mínima carga cognitiva (`ux-web-designer`):**
   - **Barra superior fija:** navegación entre dos pestañas (`Páginas (8)` y `Bloque C: Omitidos <10 palabras (15)`), barra de progreso en tiempo real y acciones de persistencia (`Exportar JSON`, `CSV Paginas`, `CSV Chunks`, `CSV Bloque C`, `Importar JSON`, `Reiniciar`).
   - **Vista dividida (`split-view`) en Páginas:**
     - Panel izquierdo (`position: sticky`): visor de la página PDF con selector `Anterior p-1` / `Evaluada p` / `Siguiente p+1`, zoom (`Ajustar`, `75 %`–`150 %`), botón toggle `Resaltar texto real` (capa SVG desde `pdftotext -bbox`), conmutador `Imagen` / `PDF seleccionable` (`pdfseparate` en Blob URL + `Abrir PDF`) y desplegable colapsado de texto plano (`pdftotext`).
     - Panel derecho: botón rápido `Marcar todos: Bien`, tarjetas de chunks de la página evaluada con evaluación inline de 1 clic (`tiene_tabla`, `calidad_tabla` condicional, `calidad_texto`, nota), desplegables `<details>` de solo lectura para `p - 1` y `p + 1`, y formulario de la Rúbrica v0.2 a nivel página (`1a/1b/1c Omisión` + `2 Comprensión global`) con botones pill.
   - **Vista Bloque C (`split-view` igual que Páginas):** píldoras navegables `OMIT_01`..`OMIT_15` (muestra de 15 sobre 238 fragmentos `< 10` palabras); panel izquierdo sticky con la página PDF en JPEG `120 DPI` (`pdftoppm -jpeg`), zoom, `Resaltar texto real` (`pdftotext -bbox`) y texto plano colapsable; panel derecho con el fragmento corto, contexto vecino (`prev_chunk`, `next_chunk`), botones pill de 1 clic para las 4 categorías y notas opcionales.
5. **Persistencia sin backend:**
   - Todo cambio actualiza `localStorage` bajo la clave `validacandi_b1_prepiloto_v02_<manifest_sha256[:12]>` (rescatando `bloque_c` desde `validacandi_b1_prepiloto_<manifest_sha256[:12]>` si existe).
   - La exportación CSV incluye BOM UTF-8 (`\uFEFF`) y comillas RFC 4180 para compatibilidad directa con Excel y Python `csv`/Pandas.
