# Plan Técnico del Piloto Formal (`B_ETAPA1_pdf2json`)

## 1. Arquitectura

El piloto formal se genera de forma determinista desde [muestreo/generar_piloto.py](file:///home/jd/Escritorio/ValidaCandi/B_ETAPA1_pdf2json/muestreo/generar_piloto.py) usando exclusivamente la biblioteca estándar de Python (`argparse`, `base64`, `hashlib`, `html`, `json`, `random`, `re`, `subprocess`, `tempfile`, `xml.etree.ElementTree`, `pathlib`) y utilidades `poppler-utils` (`pdfinfo`, `pdftoppm`, `pdftotext`, `pdfseparate`).

```text
/home/jd/Escritorio/CodeCursos/        (SOLO LECTURA)
  ├── Planes/*.pdf
  └── Resultados/Estructura/*.json
          │
          ▼  [muestreo/generar_piloto.py --seed 2026]
          ├──► muestreo/manifest_piloto.json    (versionado: hashes, 24 paginas A/B, 24 Bloque C)
          └──► muestreo/output/piloto.html      (ignorado en git: autocontenido offline)
                     │
                     ▼  [Anotacion local en navegador]
                     └──► gold/anotaciones_piloto_<anotador>.json  (entregable unico)
```

---

## 2. Optimización de peso en HTML único

Al pasar de 8 a 24 páginas (+ 48 páginas vecinas `p - 1` / `p + 1` + 24 PDFs aislados + Bloque C), usar PNG de alta resolución habría inflado el HTML por encima de 35 MB. Por ello se emplea `pdftoppm -jpeg -jpegopt quality=...`:
- Página evaluada `p`: `120 DPI`, JPEG `quality=72` (nítida y ligera).
- Contexto `p - 1` / `p + 1`: `90 DPI`, JPEG `quality=62`.
- Bloque C: `100 DPI`, JPEG `quality=65`, cacheados por `(candidato, page)`.

---

## 3. Flujo de trabajo con el colaborador

1. El colaborador clona/actualiza el repositorio `ValidaCandi`.
2. Si tiene acceso a `/home/jd/Escritorio/CodeCursos`, puede regenerar o ajustar [muestreo/generar_piloto.py](file:///home/jd/Escritorio/ValidaCandi/B_ETAPA1_pdf2json/muestreo/generar_piloto.py) en local; si solo va a anotar, basta con abrir `muestreo/output/piloto.html` enviado por el coordinador.
3. Completa su nombre en `Anotador`, revisa las 24 páginas (`PAG_01`..`PAG_24`) y los 24 fragmentos (`OMIT_01`..`OMIT_24`), y pulsa **`Descargar entregable (.json)`**.
4. Entrega el archivo `anotaciones_piloto_<anotador>.json` para ubicarlo en `B_ETAPA1_pdf2json/gold/` y calcular posteriormente las métricas e intervalos de confianza en `metricas/` y `reporte/`.
