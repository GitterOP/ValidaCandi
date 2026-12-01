# Guía Rápida — Piloto Formal Etapa B1 (`PDF -> JSON`)

Esta guía resume cómo ejecutar la anotación en local (sin servidor) y cómo regenerar o modificar el código si necesitas ajustar la herramienta.

---

## 1. Para anotar (flujo estándar)

1. Abre el archivo `B_ETAPA1_pdf2json/muestreo/output/piloto.html` haciendo **doble clic** (se abre en Chrome/Firefox, 100 % offline y con carga automática).
2. En la barra superior derecha, escribe tu nombre o iniciales en el campo **`Anotador`** (por ejemplo `juan` o `colaborador`).
3. **Pestaña `Paginas (24)` (`PAG_01` a `PAG_24`):**
   - A la izquierda ves la página original del PDF; puedes cambiar a **`Anterior`** o **`Siguiente`** para revisar cortes entre páginas.
   - Si notas que falta texto o una tabla y quieres saber si el PDF tenía texto seleccionable o era una imagen:
     - Activa **`Resaltar texto real`** (pinta en azul lo que sí es texto seleccionable del PDF).
     - O cambia a **`PDF seleccionable`** / **`Abrir PDF`** para intentar sombrear con el mouse.
   - A la derecha evalúas cada bloque extraído (`Tiene tabla?`, `Tabla`, `Texto`; si todos están bien, usa **`Marcar todos: Bien`**) y luego completas las preguntas de la página (`1a`, `1b/1c` si hubo omisión, y `2`) y marcas **`Marcar pagina como revisada`**.
4. **Pestaña `Bloque C: Omitidos <10 palabras (24)` (`OMIT_01` a `OMIT_24`):**
   - Muestra los fragmentos cortos que el flujo posterior descarta automáticamente, junto a su página PDF a la izquierda y contexto vecino a la derecha.
   - Elige la categoría que mejor describa el fragmento (`Ruido o titulo aislado`, `Propuesta o meta valida perdida`, `Fragmento partido` o `Dudoso / incierto`).
5. **Guardar y entregar:**
   - El avance se guarda automáticamente en el navegador mientras anotas.
   - Al terminar (o para respaldar tu progreso), pulsa **`Descargar entregable (.json)`**.
   - Se descargará un único archivo llamado `anotaciones_piloto_<tu_nombre>.json`. Guárdalo en `B_ETAPA1_pdf2json/gold/` (o envíaselo al coordinador).
   - Si necesitas retomar en otro navegador, usa **`Cargar progreso (.json)`**.

---

## 2. Para desarrolladores (regenerar o modificar el HTML)

Requisitos en Linux: Python 3.10+ y `poppler-utils` (`pdfinfo`, `pdftoppm`, `pdftotext`, `pdfseparate`), con el repositorio `/home/jd/Escritorio/CodeCursos` disponible en modo **solo lectura**.

```bash
# Generar manifest_piloto.json y muestreo/output/piloto.html (semilla fija 2026)
.venv/bin/python B_ETAPA1_pdf2json/muestreo/generar_piloto.py

# Regenerar solo el HTML reutilizando el manifest_piloto.json actual
.venv/bin/python B_ETAPA1_pdf2json/muestreo/generar_piloto.py --reuse-manifest

# Ejecutar pruebas automatizadas
.venv/bin/pytest B_ETAPA1_pdf2json/tests/ -v
```
