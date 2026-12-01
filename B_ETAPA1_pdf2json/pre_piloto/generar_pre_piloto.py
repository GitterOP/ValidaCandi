"""Generador reproducible del pre-piloto HTML para B_ETAPA1_pdf2json.

Lee en modo estrictamente solo lectura los PDFs de Planes/ y los JSONs de
Resultados/Estructura/ en CodeCursos, genera manifest_pre_piloto.json con
trazabilidad SHA-256 y construye un archivo HTML estatico autocontenido
para la revision visual lado a lado.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import html
import json
import random
import re
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_SOURCE_DIR = Path("/home/jd/Escritorio/CodeCursos")
BASE_DIR = Path(__file__).resolve().parent
DEFAULT_MANIFEST_PATH = BASE_DIR / "manifest_pre_piloto.json"
DEFAULT_OUT_DIR = BASE_DIR / "output"

BLOQUE_A_CANDIDATOS = {"2_rla", "4_chau", "7_cesara", "8_cerron"}
BLOQUE_B_CANDIDATOS = {"1_keiko", "3_carlosal", "5_jorgeni", "6_robertosa"}

_TABLE_SEP_RE = re.compile(r"^\s*\|?(?:\s*:?-{2,}:?\s*\|)+\s*(?:\s*:?-{2,}:?\s*)?\|?\s*$")


def sha256_archivo(ruta: Path) -> str:
    """Calcula el hash SHA-256 hexadecimal de un archivo leyendo por bloques."""
    hasher = hashlib.sha256()
    with ruta.open("rb") as fh:
        while True:
            bloque = fh.read(65536)
            if not bloque:
                break
            hasher.update(bloque)
    return hasher.hexdigest()


def obtener_total_paginas(ruta_pdf: Path) -> int:
    """Obtiene el numero total de paginas de un PDF usando pdfinfo."""
    try:
        res = subprocess.run(
            ["pdfinfo", str(ruta_pdf)],
            check=True,
            capture_output=True,
            text=True,
        )
    except (subprocess.CalledProcessError, FileNotFoundError) as exc:
        raise RuntimeError(f"Error ejecutando pdfinfo sobre {ruta_pdf}: {exc}") from exc

    for linea in res.stdout.splitlines():
        if linea.startswith("Pages:"):
            return int(linea.split(":", 1)[1].strip())
    raise RuntimeError(f"No se pudo determinar el numero de paginas en {ruta_pdf}")


def renderizar_pagina_base64(ruta_pdf: Path, pagina: int, dpi: int = 140) -> str:
    """Renderiza una pagina de PDF a PNG usando pdftoppm y la retorna como data URI."""
    with tempfile.TemporaryDirectory() as tmpdir:
        prefijo = Path(tmpdir) / "page"
        try:
            subprocess.run(
                [
                    "pdftoppm",
                    "-png",
                    "-r",
                    str(dpi),
                    "-f",
                    str(pagina),
                    "-l",
                    str(pagina),
                    "-singlefile",
                    str(ruta_pdf),
                    str(prefijo),
                ],
                check=True,
                capture_output=True,
                text=True,
            )
        except (subprocess.CalledProcessError, FileNotFoundError) as exc:
            raise RuntimeError(
                f"Error ejecutando pdftoppm en {ruta_pdf} pagina {pagina}: {exc}"
            ) from exc

        png_path = Path(f"{prefijo}.png")
        if not png_path.exists():
            raise RuntimeError(f"pdftoppm no genero la imagen esperada: {png_path}")

        b64 = base64.b64encode(png_path.read_bytes()).decode("ascii")
        return f"data:image/png;base64,{b64}"


def renderizar_pagina_jpeg_base64(
    ruta_pdf: Path,
    pagina: int,
    dpi: int = 120,
    quality: int = 78,
) -> str:
    """Renderiza una pagina de PDF a JPEG comprimido usando pdftoppm y la retorna como data URI."""
    with tempfile.TemporaryDirectory() as tmpdir:
        prefijo = Path(tmpdir) / "page"
        try:
            subprocess.run(
                [
                    "pdftoppm",
                    "-jpeg",
                    "-jpegopt",
                    f"quality={quality}",
                    "-r",
                    str(dpi),
                    "-f",
                    str(pagina),
                    "-l",
                    str(pagina),
                    "-singlefile",
                    str(ruta_pdf),
                    str(prefijo),
                ],
                check=True,
                capture_output=True,
                text=True,
            )
        except (subprocess.CalledProcessError, FileNotFoundError) as exc:
            raise RuntimeError(
                f"Error ejecutando pdftoppm -jpeg en {ruta_pdf} pagina {pagina}: {exc}"
            ) from exc

        jpg_path = Path(f"{prefijo}.jpg")
        if not jpg_path.exists():
            raise RuntimeError(f"pdftoppm no genero la imagen JPEG esperada: {jpg_path}")

        b64 = base64.b64encode(jpg_path.read_bytes()).decode("ascii")
        return f"data:image/jpeg;base64,{b64}"


def _dividir_fila_markdown(linea: str) -> list[str]:
    """Divide una fila de tabla Markdown en celdas ya escapadas en HTML."""
    s = linea.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [celda.strip() for celda in s.split("|")]


def _es_fila_tabla_candidata(linea: str) -> bool:
    """Indica si una linea contiene separadores de tabla Markdown."""
    s = linea.strip()
    return "|" in s and len(s) >= 3


def render_markdown_safe(texto: str) -> str:
    """Escapa HTML primero y luego convierte tablas Markdown y parrafos a HTML seguro."""
    if not texto:
        return '<p class="empty-chunk">(texto vacio)</p>'

    escapado = html.escape(texto, quote=True)
    lineas = escapado.splitlines()
    salida: list[str] = []
    buffer_parrafo: list[str] = []
    idx = 0
    total = len(lineas)

    def flush_parrafo() -> None:
        if buffer_parrafo:
            contenido = "<br>".join(buffer_parrafo)
            salida.append(f"<p>{contenido}</p>")
            buffer_parrafo.clear()

    while idx < total:
        linea = lineas[idx]
        if (
            idx + 1 < total
            and _es_fila_tabla_candidata(linea)
            and _TABLE_SEP_RE.match(lineas[idx + 1])
        ):
            flush_parrafo()
            headers = _dividir_fila_markdown(linea)
            idx += 2  # Saltar encabezado y linea separadora
            filas: list[list[str]] = []
            while idx < total and _es_fila_tabla_candidata(lineas[idx]):
                filas.append(_dividir_fila_markdown(lineas[idx]))
                idx += 1

            num_cols = max([len(headers)] + [len(f) for f in filas]) if filas else len(headers)
            th_cells = "".join(
                f"<th>{headers[c] if c < len(headers) else ''}</th>"
                for c in range(num_cols)
            )
            tbody_rows = []
            for fila in filas:
                tds = "".join(
                    f"<td>{fila[c] if c < len(fila) else ''}</td>"
                    for c in range(num_cols)
                )
                tbody_rows.append(f"<tr>{tds}</tr>")
            tabla_html = (
                '<div class="table-wrap"><table class="md-table">'
                f"<thead><tr>{th_cells}</tr></thead>"
                f"<tbody>{''.join(tbody_rows)}</tbody>"
                "</table></div>"
            )
            salida.append(tabla_html)
            continue

        if linea.strip() == "":
            flush_parrafo()
        else:
            buffer_parrafo.append(linea)
        idx += 1

    flush_parrafo()
    return "\n".join(salida) if salida else '<p class="empty-chunk">(texto vacio)</p>'


def _seleccionar_pagina_bloque_a(
    candidato: str,
    chunks: list[dict[str, Any]],
    total_paginas: int,
    rng: random.Random,
) -> tuple[int, str]:
    """Selecciona 1 pagina de zona de riesgo para los candidatos del Bloque A."""
    paginas_presentes = {
        c.get("location", {}).get("page")
        for c in chunks
        if c.get("location", {}).get("page") is not None
    }

    if candidato == "2_rla":
        paginas_tabla = sorted(
            {
                c["location"]["page"]
                for c in chunks
                if c.get("location", {}).get("page") is not None
                and "|" in (c.get("content", {}).get("raw_text") or "")
            }
        )
        if paginas_tabla:
            return rng.choice(paginas_tabla), "pagina_con_tabla_markdown"

    elif candidato == "4_chau":
        paginas_lote = sorted(
            {
                c["location"]["page"]
                for c in chunks
                if c.get("location", {}).get("page") is not None
                and c["location"]["page"] > 1
                and (c["location"]["page"] - 1) % 15 == 0
                and c.get("location", {}).get("section") == "Sin Sección"
            }
        )
        if paginas_lote:
            return rng.choice(paginas_lote), "frontera_lote_15_sin_seccion"

    elif candidato == "7_cesara":
        ausentes = [p for p in range(1, total_paginas + 1) if p not in paginas_presentes]
        max_len_por_pag: dict[int, int] = {}
        for c in chunks:
            p = c.get("location", {}).get("page")
            if p is not None:
                largo = len(c.get("content", {}).get("raw_text") or "")
                if largo > max_len_por_pag.get(p, 0):
                    max_len_por_pag[p] = largo
        candidatas_multipagina = [p for p in ausentes if max_len_por_pag.get(p - 1, 0) > 2000]
        if candidatas_multipagina:
            return candidatas_multipagina[0], "pagina_ausente_con_posible_colapso_multipagina"
        if ausentes:
            return ausentes[0], "pagina_ausente_en_location"

    elif candidato == "8_cerron":
        ausentes = [p for p in range(1, total_paginas + 1) if p not in paginas_presentes]
        if ausentes:
            return ausentes[0], "pagina_ausente_y_codificacion_heredada"
        paginas_tabla = sorted(
            {
                c["location"]["page"]
                for c in chunks
                if c.get("location", {}).get("page") is not None
                and "|" in (c.get("content", {}).get("raw_text") or "")
            }
        )
        if paginas_tabla:
            return rng.choice(paginas_tabla), "fallback_pagina_con_tabla"

    # Fallback determinista en caso de que cambien los insumos
    return rng.randint(1, total_paginas), "fallback_aleatorio"


def _resumen_vecino(chunk: dict[str, Any] | None) -> dict[str, Any] | None:
    """Construye un resumen acotado de un chunk vecino para el contexto del Bloque C."""
    if chunk is None:
        return None
    raw = (chunk.get("content", {}).get("raw_text") or "").strip()
    snippet = raw[:240] + ("..." if len(raw) > 240 else "")
    return {
        "temp_chunk_id": chunk.get("temp_chunk_id", ""),
        "page": chunk.get("location", {}).get("page"),
        "snippet": snippet,
    }


def _descubrir_pares(source_dir: Path) -> list[tuple[str, Path, Path]]:
    """Descubre los pares (candidato, pdf_path, json_path) en modo solo lectura."""
    planes_dir = source_dir / "Planes"
    est_dir = source_dir / "Resultados" / "Estructura"
    if not planes_dir.is_dir() or not est_dir.is_dir():
        raise FileNotFoundError(
            f"No se encontraron Planes/ y Resultados/Estructura/ en {source_dir}"
        )

    pares: list[tuple[str, Path, Path]] = []
    for pdf_path in sorted(planes_dir.glob("*.pdf")):
        candidato = pdf_path.stem
        json_path = est_dir / f"{candidato}.json"
        if not json_path.is_file():
            raise FileNotFoundError(f"Falta el JSON correspondiente para {pdf_path}: {json_path}")
        pares.append((candidato, pdf_path, json_path))

    if not pares:
        raise RuntimeError(f"No se encontraron archivos PDF en {planes_dir}")
    return pares


def construir_muestra_pre_piloto(
    source_dir: Path,
    seed: int = 42,
    dpi: int = 140,
) -> dict[str, Any]:
    """Genera el manifest reproducible del pre-piloto (Bloques A, B y C)."""
    rng = random.Random(seed)
    pares = _descubrir_pares(source_dir)

    insumos_sha256: dict[str, str] = {}
    paginas_seleccionadas: list[dict[str, Any]] = []
    candidatos_chunks: dict[str, list[dict[str, Any]]] = {}
    total_paginas_map: dict[str, int] = {}

    for candidato, pdf_path, json_path in pares:
        pdf_rel = f"Planes/{pdf_path.name}"
        json_rel = f"Resultados/Estructura/{json_path.name}"
        insumos_sha256[pdf_rel] = sha256_archivo(pdf_path)
        insumos_sha256[json_rel] = sha256_archivo(json_path)

        total_paginas = obtener_total_paginas(pdf_path)
        total_paginas_map[candidato] = total_paginas
        with json_path.open("r", encoding="utf-8") as fh:
            data = json.load(fh)
        chunks = data.get("knowledge_chunks", [])
        candidatos_chunks[candidato] = chunks

        if candidato in BLOQUE_A_CANDIDATOS:
            estrato = "A"
            pagina, criterio = _seleccionar_pagina_bloque_a(
                candidato, chunks, total_paginas, rng
            )
        else:
            estrato = "B"
            pagina = rng.randint(1, total_paginas)
            criterio = "aleatorio_simple_uniforme"

        num_directos = sum(
            1 for c in chunks if c.get("location", {}).get("page") == pagina
        )
        paginas_seleccionadas.append(
            {
                "candidato": candidato,
                "pdf_relpath": pdf_rel,
                "json_relpath": json_rel,
                "page": pagina,
                "total_pages_pdf": total_paginas,
                "estrato": estrato,
                "criterio_seleccion": criterio,
                "num_chunks_directos": num_directos,
            }
        )

    rng.shuffle(paginas_seleccionadas)
    for idx, entry in enumerate(paginas_seleccionadas, start=1):
        entry["page_uid"] = f"PAG_{idx:02d}"

    # Bloque C: hasta 2 chunks < 10 palabras por candidato
    bloque_c: list[dict[str, Any]] = []
    omit_idx = 1
    for candidato, _, _ in pares:
        chunks = candidatos_chunks[candidato]
        indices_lt10 = [
            i
            for i, c in enumerate(chunks)
            if len((c.get("content", {}).get("raw_text") or "").split()) < 10
        ]
        k = min(2, len(indices_lt10))
        elegidos = sorted(rng.sample(indices_lt10, k)) if k > 0 else []
        for pos in elegidos:
            chunk = chunks[pos]
            raw_text = chunk.get("content", {}).get("raw_text") or ""
            loc = chunk.get("location", {})
            prev_c = chunks[pos - 1] if pos > 0 else None
            next_c = chunks[pos + 1] if pos + 1 < len(chunks) else None
            bloque_c.append(
                {
                    "item_uid": f"OMIT_{omit_idx:02d}",
                    "candidato": candidato,
                    "temp_chunk_id": chunk.get("temp_chunk_id", ""),
                    "page": loc.get("page"),
                    "section": loc.get("section", "Sin Sección"),
                    "column": loc.get("column", "Cuerpo General"),
                    "word_count": len(raw_text.split()),
                    "raw_text": raw_text,
                    "prev_chunk": _resumen_vecino(prev_c),
                    "next_chunk": _resumen_vecino(next_c),
                }
            )
            omit_idx += 1

    manifest_sin_sha: dict[str, Any] = {
        "manifest_version": "1.0-prepiloto",
        "created_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seed": seed,
        "dpi": dpi,
        "source_dir": str(source_dir),
        "insumos_sha256": insumos_sha256,
        "paginas": [
            {
                "page_uid": p["page_uid"],
                "candidato": p["candidato"],
                "pdf_relpath": p["pdf_relpath"],
                "json_relpath": p["json_relpath"],
                "page": p["page"],
                "total_pages_pdf": p["total_pages_pdf"],
                "estrato": p["estrato"],
                "criterio_seleccion": p["criterio_seleccion"],
                "num_chunks_directos": p["num_chunks_directos"],
            }
            for p in paginas_seleccionadas
        ],
        "bloque_c": bloque_c,
    }

    canon = json.dumps(manifest_sin_sha, sort_keys=True, ensure_ascii=False).encode("utf-8")
    manifest_sin_sha["manifest_sha256"] = hashlib.sha256(canon).hexdigest()
    return manifest_sin_sha


def _serializar_chunk_ui(chunk: dict[str, Any]) -> dict[str, Any]:
    """Prepara un chunk para la UI del HTML con renderizado seguro."""
    loc = chunk.get("location", {})
    raw = chunk.get("content", {}).get("raw_text") or ""
    return {
        "temp_chunk_id": chunk.get("temp_chunk_id", ""),
        "page": loc.get("page"),
        "section": loc.get("section", "Sin Sección"),
        "column": loc.get("column", "Cuerpo General"),
        "word_count": len(raw.split()),
        "raw_text": raw,
        "html_rendered": render_markdown_safe(raw),
    }


def extraer_bbox_pagina(ruta_pdf: Path, pagina: int) -> dict[str, Any]:
    """Extrae cajas de palabras seleccionables de una pagina usando pdftotext -bbox."""
    try:
        res = subprocess.run(
            ["pdftotext", "-bbox", "-f", str(pagina), "-l", str(pagina), str(ruta_pdf), "-"],
            check=True,
            capture_output=True,
            text=True,
        )
    except (subprocess.CalledProcessError, FileNotFoundError) as exc:
        raise RuntimeError(f"Error ejecutando pdftotext -bbox en {ruta_pdf} p.{pagina}: {exc}") from exc

    try:
        root = ET.fromstring(res.stdout)
    except ET.ParseError:
        return {"width": 595.0, "height": 842.0, "boxes": []}

    width = 595.0
    height = 842.0
    boxes: list[list[float]] = []

    for elem in root.iter():
        tag = elem.tag.rsplit("}", 1)[-1]
        if tag == "page":
            try:
                width = float(elem.attrib.get("width", width))
                height = float(elem.attrib.get("height", height))
            except ValueError:
                pass
        elif tag == "word":
            try:
                x_min = round(float(elem.attrib["xMin"]), 1)
                y_min = round(float(elem.attrib["yMin"]), 1)
                x_max = round(float(elem.attrib["xMax"]), 1)
                y_max = round(float(elem.attrib["yMax"]), 1)
                if x_max > x_min and y_max > y_min:
                    boxes.append([x_min, y_min, x_max, y_max])
            except (KeyError, ValueError):
                continue

    return {"width": round(width, 2), "height": round(height, 2), "boxes": boxes}


def extraer_texto_plano_pagina(ruta_pdf: Path, pagina: int) -> str:
    """Extrae el texto plano de una pagina del PDF con pdftotext."""
    try:
        res = subprocess.run(
            ["pdftotext", "-f", str(pagina), "-l", str(pagina), str(ruta_pdf), "-"],
            check=True,
            capture_output=True,
            text=True,
        )
        return res.stdout.strip()
    except (subprocess.CalledProcessError, FileNotFoundError) as exc:
        raise RuntimeError(f"Error ejecutando pdftotext en {ruta_pdf} p.{pagina}: {exc}") from exc


def extraer_pagina_pdf_base64(ruta_pdf: Path, pagina: int) -> str:
    """Extrae una sola pagina del PDF con pdfseparate y la retorna en base64 ASCII."""
    with tempfile.TemporaryDirectory() as tmpdir:
        out_pdf = Path(tmpdir) / "page.pdf"
        try:
            subprocess.run(
                ["pdfseparate", "-f", str(pagina), "-l", str(pagina), str(ruta_pdf), str(out_pdf)],
                check=True,
                capture_output=True,
                text=True,
            )
        except (subprocess.CalledProcessError, FileNotFoundError) as exc:
            raise RuntimeError(
                f"Error ejecutando pdfseparate en {ruta_pdf} p.{pagina}: {exc}"
            ) from exc

        if not out_pdf.is_file():
            raise RuntimeError(f"pdfseparate no genero el PDF esperado: {out_pdf}")
        return base64.b64encode(out_pdf.read_bytes()).decode("ascii")


def generar_html_pre_piloto(
    manifest: dict[str, Any],
    source_dir: Path,
    dpi: int = 140,
) -> str:
    """Construye el string HTML completo y autocontenido del pre-piloto."""
    json_cache: dict[str, list[dict[str, Any]]] = {}
    paginas_ui: list[dict[str, Any]] = []

    for entry in manifest["paginas"]:
        json_rel = entry["json_relpath"]
        if json_rel not in json_cache:
            with (source_dir / json_rel).open("r", encoding="utf-8") as fh:
                json_cache[json_rel] = json.load(fh).get("knowledge_chunks", [])

        chunks = json_cache[json_rel]
        pagina = int(entry["page"])
        total_pages_pdf = int(entry["total_pages_pdf"])
        chunks_pagina = [
            _serializar_chunk_ui(c)
            for c in chunks
            if c.get("location", {}).get("page") == pagina
        ]
        chunks_prev = (
            [
                _serializar_chunk_ui(c)
                for c in chunks
                if c.get("location", {}).get("page") == pagina - 1
            ]
            if pagina > 1
            else []
        )
        chunks_next = (
            [
                _serializar_chunk_ui(c)
                for c in chunks
                if c.get("location", {}).get("page") == pagina + 1
            ]
            if pagina < total_pages_pdf
            else []
        )

        pdf_path = source_dir / entry["pdf_relpath"]
        img_data_uri = renderizar_pagina_base64(pdf_path, pagina, dpi=dpi)
        prev_img_data_uri = (
            renderizar_pagina_base64(pdf_path, pagina - 1, dpi=dpi)
            if pagina > 1
            else None
        )
        next_img_data_uri = (
            renderizar_pagina_base64(pdf_path, pagina + 1, dpi=dpi)
            if pagina < total_pages_pdf
            else None
        )
        bbox = extraer_bbox_pagina(pdf_path, pagina)
        prev_bbox = extraer_bbox_pagina(pdf_path, pagina - 1) if pagina > 1 else None
        next_bbox = (
            extraer_bbox_pagina(pdf_path, pagina + 1)
            if pagina < total_pages_pdf
            else None
        )
        plain_text = extraer_texto_plano_pagina(pdf_path, pagina)
        prev_plain_text = (
            extraer_texto_plano_pagina(pdf_path, pagina - 1) if pagina > 1 else ""
        )
        next_plain_text = (
            extraer_texto_plano_pagina(pdf_path, pagina + 1)
            if pagina < total_pages_pdf
            else ""
        )
        pdf_b64 = extraer_pagina_pdf_base64(pdf_path, pagina)

        # Se omiten deliberadamente estrato y criterio_seleccion para evitar sesgo
        paginas_ui.append(
            {
                "page_uid": entry["page_uid"],
                "candidato": entry["candidato"],
                "page": pagina,
                "total_pages_pdf": total_pages_pdf,
                "image_data_uri": img_data_uri,
                "prev_image_data_uri": prev_img_data_uri,
                "next_image_data_uri": next_img_data_uri,
                "bbox": bbox,
                "prev_bbox": prev_bbox,
                "next_bbox": next_bbox,
                "plain_text": plain_text,
                "prev_plain_text": prev_plain_text,
                "next_plain_text": next_plain_text,
                "pdf_b64": pdf_b64,
                "chunks": chunks_pagina,
                "prev_page_chunks": chunks_prev,
                "next_page_chunks": chunks_next,
            }
        )

    bloque_c_ui: list[dict[str, Any]] = []
    total_pages_cache: dict[str, int] = {}
    bc_page_cache: dict[tuple[str, int], dict[str, Any]] = {}

    for it in manifest["bloque_c"]:
        candidato = it["candidato"]
        pdf_path = source_dir / "Planes" / f"{candidato}.pdf"
        if candidato not in total_pages_cache:
            total_pages_cache[candidato] = obtener_total_paginas(pdf_path)

        pg = it.get("page")
        if pg is not None:
            pg_int = int(pg)
            cache_key = (candidato, pg_int)
            if cache_key not in bc_page_cache:
                bc_page_cache[cache_key] = {
                    "image_data_uri": renderizar_pagina_jpeg_base64(pdf_path, pg_int, dpi=120, quality=78),
                    "bbox": extraer_bbox_pagina(pdf_path, pg_int),
                    "plain_text": extraer_texto_plano_pagina(pdf_path, pg_int),
                }
            cached = bc_page_cache[cache_key]
        else:
            cached = {"image_data_uri": None, "bbox": None, "plain_text": ""}

        bloque_c_ui.append(
            {
                **it,
                "total_pages_pdf": total_pages_cache[candidato],
                "image_data_uri": cached["image_data_uri"],
                "bbox": cached["bbox"],
                "plain_text": cached["plain_text"],
            }
        )

    app_data = {
        "manifest_version": manifest["manifest_version"],
        "manifest_sha256": manifest["manifest_sha256"],
        "seed": manifest["seed"],
        "paginas": paginas_ui,
        "bloque_c": bloque_c_ui,
    }

    app_data_json = json.dumps(app_data, ensure_ascii=False).replace("</", "<\\/")

    return _HTML_TEMPLATE.replace("__APP_DATA_JSON__", app_data_json)


_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>ValidaCandi - Pre-Piloto Etapa B1 (PDF a JSON)</title>
  <style>
    :root {
      --bg: #f4f6f9;
      --surface: #ffffff;
      --border: #d8dee6;
      --text: #1b2430;
      --muted: #5b6777;
      --primary: #1d4ed8;
      --primary-soft: #eff6ff;
      --ok: #15803d;
      --ok-soft: #dcfce7;
      --warn: #b45309;
      --warn-soft: #fef3c7;
      --danger: #b91c1c;
      --danger-soft: #fee2e2;
      --mono: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      --sans: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: var(--sans);
      background: var(--bg);
      color: var(--text);
      line-height: 1.45;
    }
    .topbar {
      position: sticky;
      top: 0;
      z-index: 50;
      background: #0f172a;
      color: #f8fafc;
      padding: 10px 18px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      border-bottom: 1px solid #1e293b;
    }
    .brand {
      display: flex;
      flex-direction: column;
      gap: 2px;
    }
    .brand h1 {
      margin: 0;
      font-size: 16px;
      font-weight: 600;
    }
    .brand small {
      color: #94a3b8;
      font-size: 12px;
    }
    .tabs {
      display: flex;
      gap: 8px;
      align-items: center;
    }
    .tab-btn {
      border: 1px solid #334155;
      background: #1e293b;
      color: #cbd5e1;
      padding: 7px 14px;
      border-radius: 6px;
      cursor: pointer;
      font-size: 13px;
      font-weight: 500;
    }
    .tab-btn.active {
      background: var(--primary);
      border-color: var(--primary);
      color: #ffffff;
    }
    .actions {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      align-items: center;
    }
    .btn {
      border: 1px solid #475569;
      background: #1e293b;
      color: #f8fafc;
      padding: 6px 10px;
      border-radius: 6px;
      font-size: 12px;
      cursor: pointer;
    }
    .btn:hover { background: #334155; }
    .btn-primary { background: var(--primary); border-color: var(--primary); }
    .btn-primary:hover { background: #1e40af; }
    .btn-danger { background: #7f1d1d; border-color: #991b1b; }
    .btn-danger:hover { background: #991b1b; }
    .btn-light {
      background: var(--surface);
      color: var(--text);
      border: 1px solid var(--border);
    }
    .btn-light:hover { background: #f1f5f9; }
    .status-bar {
      background: var(--surface);
      border-bottom: 1px solid var(--border);
      padding: 8px 18px;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      font-size: 13px;
    }
    .pill-strip {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      align-items: center;
    }
    .page-pill {
      border: 1px solid var(--border);
      background: #fff;
      color: var(--text);
      padding: 4px 10px;
      border-radius: 999px;
      cursor: pointer;
      font-size: 12px;
      font-weight: 500;
    }
    .page-pill.active {
      background: var(--primary);
      color: #fff;
      border-color: var(--primary);
    }
    .page-pill.done {
      border-color: var(--ok);
      background: var(--ok-soft);
      color: var(--ok);
    }
    .page-pill.active.done {
      background: var(--ok);
      color: #fff;
    }
    .save-indicator {
      color: var(--ok);
      font-size: 12px;
      font-weight: 500;
    }
    .container {
      padding: 16px 18px 40px;
      max-width: 1700px;
      margin: 0 auto;
    }
    .hidden { display: none !important; }

    /* Split view paginas */
    .split-grid {
      display: grid;
      grid-template-columns: minmax(360px, 47%) minmax(420px, 53%);
      gap: 16px;
      align-items: start;
    }
    @media (max-width: 1050px) {
      .split-grid { grid-template-columns: 1fr; }
    }
    .panel {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 8px;
      overflow: hidden;
    }
    .pdf-panel {
      position: sticky;
      top: 108px;
    }
    @media (max-width: 1050px) {
      .pdf-panel { position: static; }
    }
    .panel-header {
      padding: 10px 14px;
      background: #f8fafc;
      border-bottom: 1px solid var(--border);
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      font-size: 13px;
      font-weight: 600;
    }
    .zoom-controls {
      display: flex;
      gap: 4px;
      flex-wrap: wrap;
    }
    .zoom-btn {
      border: 1px solid var(--border);
      background: #fff;
      color: var(--text);
      padding: 3px 8px;
      border-radius: 4px;
      font-size: 12px;
      cursor: pointer;
    }
    .zoom-btn.active {
      background: var(--primary-soft);
      border-color: var(--primary);
      color: var(--primary);
      font-weight: 600;
    }
    .pdf-viewport {
      max-height: calc(100vh - 180px);
      overflow: auto;
      background: #475569;
      padding: 12px;
      text-align: center;
    }
    .pdf-img {
      background: #fff;
      box-shadow: 0 2px 10px rgba(0, 0, 0, 0.25);
      display: inline-block;
      height: auto;
    }
    .pdf-img.fit { width: 100%; max-width: 100%; }
    .pdf-context-bar {
      padding: 7px 14px;
      background: #f1f5f9;
      border-bottom: 1px solid var(--border);
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 6px;
      font-size: 12px;
    }
    .context-banner {
      padding: 8px 12px;
      background: var(--warn-soft);
      color: var(--warn);
      border-bottom: 1px solid #f59e0b;
      font-size: 12.5px;
      font-weight: 600;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
    }

    .right-stack {
      display: flex;
      flex-direction: column;
      gap: 14px;
    }
    .chunk-list {
      padding: 12px 14px;
      display: flex;
      flex-direction: column;
      gap: 12px;
    }
    .chunk-card {
      border: 1px solid var(--border);
      border-radius: 6px;
      background: #fff;
      overflow: hidden;
    }
    .chunk-meta {
      padding: 7px 10px;
      background: #f8fafc;
      border-bottom: 1px solid var(--border);
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      font-size: 12px;
    }
    .meta-tags {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      align-items: center;
    }
    .tag {
      display: inline-block;
      padding: 2px 7px;
      border-radius: 4px;
      background: #e2e8f0;
      color: #1e293b;
      font-size: 11px;
      font-weight: 500;
    }
    .tag-id {
      font-family: var(--mono);
      background: #dbeafe;
      color: #1e3a8a;
    }
    .tag-warn {
      background: var(--warn-soft);
      color: var(--warn);
    }
    .chunk-body {
      padding: 10px 12px;
      font-size: 13.5px;
      overflow-x: auto;
    }
    .chunk-body p { margin: 0 0 8px; }
    .chunk-body p:last-child { margin-bottom: 0; }
    .empty-chunk { color: var(--muted); font-style: italic; }
    .raw-box {
      margin-top: 8px;
      padding: 8px 10px;
      background: #0f172a;
      color: #e2e8f0;
      font-family: var(--mono);
      font-size: 12px;
      white-space: pre-wrap;
      word-break: break-word;
      border-radius: 4px;
    }
    .table-wrap {
      overflow-x: auto;
      margin: 6px 0;
    }
    table.md-table {
      border-collapse: collapse;
      width: 100%;
      font-size: 12.5px;
    }
    table.md-table th,
    table.md-table td {
      border: 1px solid #cbd5e1;
      padding: 5px 7px;
      text-align: left;
      vertical-align: top;
    }
    table.md-table th {
      background: #f1f5f9;
      font-weight: 600;
    }
    .notice-empty {
      padding: 12px;
      border: 1px dashed #94a3b8;
      border-radius: 6px;
      background: #f8fafc;
      font-size: 13px;
      color: var(--muted);
    }
    details.context-box {
      margin: 0 14px 12px;
      border: 1px solid var(--border);
      border-radius: 6px;
      background: #f8fafc;
      padding: 8px 10px;
    }
    details.context-box summary {
      cursor: pointer;
      font-size: 12.5px;
      font-weight: 600;
      color: #334155;
    }
    .rubric-body {
      padding: 14px;
      display: flex;
      flex-direction: column;
      gap: 12px;
    }
    .rubric-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(220px, 1fr));
      gap: 12px;
    }
    @media (max-width: 700px) {
      .rubric-grid { grid-template-columns: 1fr; }
    }
    .field label {
      display: block;
      font-size: 12.5px;
      font-weight: 600;
      margin-bottom: 4px;
      color: #1e293b;
    }
    .field select,
    .field textarea {
      width: 100%;
      border: 1px solid #cbd5e1;
      border-radius: 6px;
      padding: 7px 9px;
      font-family: var(--sans);
      font-size: 13px;
      background: #fff;
      color: var(--text);
    }
    .field textarea {
      min-height: 68px;
      resize: vertical;
    }
    .rubric-footer {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      padding-top: 6px;
      border-top: 1px solid var(--border);
    }
    .check-done {
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 13.5px;
      font-weight: 600;
      cursor: pointer;
    }
    .check-done input {
      width: 17px;
      height: 17px;
    }

    /* Bloque C */
    .filter-bar {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 10px 14px;
      margin-bottom: 14px;
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
      align-items: center;
    }
    .filter-bar select {
      border: 1px solid #cbd5e1;
      border-radius: 6px;
      padding: 5px 8px;
      font-size: 13px;
    }
    .omit-grid {
      display: grid;
      grid-template-columns: repeat(auto-fill, minmax(460px, 1fr));
      gap: 12px;
    }
    @media (max-width: 540px) {
      .omit-grid { grid-template-columns: 1fr; }
    }
    .omit-card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 12px 14px;
      display: flex;
      flex-direction: column;
      gap: 10px;
    }
    .omit-card.reviewed {
      border-left: 4px solid var(--ok);
    }
    .omit-text-box {
      padding: 10px 12px;
      background: #f8fafc;
      border: 1px solid #e2e8f0;
      border-radius: 6px;
      font-family: var(--mono);
      font-size: 13px;
      white-space: pre-wrap;
      word-break: break-word;
    }
    .cat-pills {
      display: grid;
      grid-template-columns: repeat(2, 1fr);
      gap: 6px;
    }
    .cat-btn {
      border: 1px solid var(--border);
      background: #fff;
      color: var(--text);
      padding: 7px 8px;
      border-radius: 6px;
      font-size: 12px;
      text-align: left;
      cursor: pointer;
    }
    .cat-btn.selected {
      background: var(--primary-soft);
      border-color: var(--primary);
      color: var(--primary);
      font-weight: 600;
    }
    .neighbor-box {
      font-size: 12px;
      color: var(--muted);
      background: #f8fafc;
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 8px;
    }
    .neighbor-box p { margin: 4px 0; }
    .chunk-card.chunk-done {
      border-left: 4px solid var(--ok);
    }
    .chunk-eval {
      padding: 9px 12px;
      background: #f8fafc;
      border-top: 1px solid var(--border);
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .chunk-eval-row {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 6px;
      font-size: 12px;
    }
    .chunk-eval-label {
      font-weight: 600;
      color: #334155;
      min-width: 92px;
    }
    .pill-group {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
    }
    .pill-opt {
      border: 1px solid #cbd5e1;
      background: #fff;
      color: var(--text);
      padding: 5px 10px;
      border-radius: 6px;
      font-size: 12px;
      cursor: pointer;
      text-align: left;
    }
    .pill-opt:hover { background: #f1f5f9; }
    .pill-opt.selected {
      background: var(--primary-soft);
      border-color: var(--primary);
      color: var(--primary);
      font-weight: 600;
    }
    .pill-opt.selected-ok {
      background: var(--ok-soft);
      border-color: var(--ok);
      color: var(--ok);
      font-weight: 600;
    }
    .pill-opt.selected-warn {
      background: var(--warn-soft);
      border-color: #d97706;
      color: var(--warn);
      font-weight: 600;
    }
    .pill-opt.selected-bad {
      background: var(--danger-soft);
      border-color: var(--danger);
      color: var(--danger);
      font-weight: 600;
    }
    .chunk-note-input {
      width: 100%;
      border: 1px solid #cbd5e1;
      border-radius: 5px;
      padding: 5px 8px;
      font-size: 12px;
      font-family: var(--sans);
    }
    .rubric-question {
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 10px 12px;
      background: #fafbfc;
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .rubric-q-title {
      font-size: 13px;
      font-weight: 600;
      color: #0f172a;
    }
    .sub-checks {
      display: flex;
      flex-wrap: wrap;
      gap: 14px;
      font-size: 12.5px;
      color: #334155;
    }
    .sub-checks label {
      display: flex;
      align-items: center;
      gap: 6px;
      cursor: pointer;
    }
    .pdf-stage {
      position: relative;
      display: inline-block;
      background: #fff;
      box-shadow: 0 2px 10px rgba(0, 0, 0, 0.25);
    }
    .pdf-stage.fit {
      width: 100%;
      max-width: 100%;
    }
    .pdf-img-stage {
      display: block;
      width: 100%;
      height: auto;
    }
    .bbox-overlay {
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
      pointer-events: none;
    }
    .bbox-overlay rect {
      fill: rgba(37, 99, 235, 0.22);
      stroke: rgba(29, 78, 216, 0.48);
      stroke-width: 0.6;
    }
    .bbox-legend {
      padding: 6px 12px;
      background: #eff6ff;
      color: #1e3a8a;
      border-bottom: 1px solid #bfdbfe;
      font-size: 12px;
    }
    .pdf-embed-frame {
      width: 100%;
      height: calc(100vh - 230px);
      min-height: 520px;
      border: 0;
      background: #fff;
      display: block;
    }
    .btn-toggle-on {
      background: #1d4ed8;
      border-color: #1d4ed8;
      color: #fff;
      font-weight: 600;
    }
  </style>
</head>
<body>
  <header class="topbar">
    <div class="brand">
      <h1>ValidaCandi - Pre-Piloto Etapa B1 (PDF a JSON)</h1>
      <small id="metaBanner"></small>
    </div>
    <div class="tabs">
      <button id="tabBtnPaginas" class="tab-btn active" onclick="switchTab('paginas')">
        Paginas (8)
      </button>
      <button id="tabBtnBloqueC" class="tab-btn" onclick="switchTab('bloque_c')">
        Bloque C: Omitidos &lt;10 palabras (15)
      </button>
    </div>
    <div class="actions">
      <button class="btn btn-primary" onclick="exportarJSON()">Exportar JSON</button>
      <button class="btn" onclick="exportarCSVPaginas()">CSV Paginas</button>
      <button class="btn" onclick="exportarCSVChunks()">CSV Chunks</button>
      <button class="btn" onclick="exportarCSVBloqueC()">CSV Bloque C</button>
      <label class="btn" style="display:inline-block;">
        Importar JSON
        <input type="file" id="importInput" accept=".json,application/json" style="display:none" onchange="importarJSON(event)">
      </label>
      <button class="btn btn-danger" onclick="reiniciarAnotaciones()">Reiniciar</button>
    </div>
  </header>

  <div class="status-bar">
    <div id="pagePills" class="pill-strip"></div>
    <div style="display:flex; gap:14px; align-items:center;">
      <span id="progressSummary"></span>
      <span id="saveIndicator" class="save-indicator">Guardado local listo</span>
    </div>
  </div>

  <main class="container">
    <section id="viewPaginas"></section>
    <section id="viewBloqueC" class="hidden"></section>
  </main>

  <script>
    const APP_DATA = __APP_DATA_JSON__;
    const STORAGE_KEY = "validacandi_b1_prepiloto_v02_" + APP_DATA.manifest_sha256.slice(0, 12);
    const LEGACY_STORAGE_KEY = "validacandi_b1_prepiloto_" + APP_DATA.manifest_sha256.slice(0, 12);

    const OMISION_GRADO_OPTS = [
      ["nada", "Nada (0%)", "selected-ok"],
      ["poco", "Poco (<25%)", "selected-warn"],
      ["moderado", "Moderado (25-75%)", "selected-warn"],
      ["mucho_todo", "Mucho o todo (>75%)", "selected-bad"]
    ];

    const OMISION_TIPO_OPTS = [
      ["decorativo", "Solo decorativo / formato", "selected-ok"],
      ["util", "Contenido util (propuestas, cifras, tabla)", "selected-bad"],
      ["ambos", "Ambos", "selected-warn"]
    ];

    const OMISION_CAUSA_OPTS = [
      ["fallo_extraccion", "Texto real del PDF (fallo la extraccion)", "selected-bad"],
      ["imagen_sin_ocr", "Imagen o tabla no seleccionable (requeria OCR)", "selected-warn"],
      ["ambos", "Ambos", "selected-bad"]
    ];

    const COMPRENSION_OPTS = [
      ["si_completo", "Si, completamente", "selected-ok"],
      ["si_detalles", "Si, con detalles menores", "selected-warn"],
      ["no", "No, se pierden o distorsionan propuestas", "selected-bad"]
    ];

    const CHUNK_TIENE_TABLA_OPTS = [
      ["no", "No", "selected"],
      ["si", "Si", "selected"]
    ];

    const CHUNK_TABLA_CALIDAD_OPTS = [
      ["intacta", "Intacta", "selected-ok"],
      ["legible_detalles", "Legible con detalles", "selected-warn"],
      ["rota", "Rota / desordenada", "selected-bad"]
    ];

    const CHUNK_TEXTO_OPTS = [
      ["bien", "Bien", "selected-ok"],
      ["defectos_menores", "Defectos menores", "selected-warn"],
      ["error_grave", "Error grave", "selected-bad"]
    ];

    const BLOQUE_C_CATEGORIAS = [
      ["ruido_titulo", "Ruido o titulo aislado (bien descartado)", "selected-ok"],
      ["propuesta_perdida", "Propuesta o meta valida perdida (<10 palabras)", "selected-bad"],
      ["fragmento_partido", "Fragmento partido de oracion o tabla", "selected-warn"],
      ["dudoso_ver_pdf", "Dudoso / incierto", "selected"]
    ];

    let state = {
      activeTab: "paginas",
      currentPageIdx: 0,
      currentBloqueCIdx: 0,
      pdfViewOffset: 0,
      pdfDisplayMode: "img",
      showBbox: false,
      showBboxC: false,
      zoomMode: "fit",
      zoomModeC: "fit",
      anotaciones: {
        paginas: {},
        chunks: {},
        bloque_c: {}
      }
    };

    const pdfBlobUrlCache = {};

    function escapeHtml(str) {
      return String(str || "")
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;");
    }

    function chunkKey(pageUid, chunkId) {
      return `${pageUid}::${chunkId}`;
    }

    function initState() {
      state.anotaciones.paginas = {};
      state.anotaciones.chunks = {};
      state.anotaciones.bloque_c = {};

      for (const p of APP_DATA.paginas) {
        state.anotaciones.paginas[p.page_uid] = {
          omision_grado: "",
          omision_tipo: "",
          omision_causa: "",
          absorbido_prev: false,
          pdf_sin_texto: false,
          comprension_global: "",
          notas: "",
          revisado: false,
          updated_at: ""
        };
        for (const c of p.chunks) {
          state.anotaciones.chunks[chunkKey(p.page_uid, c.temp_chunk_id)] = {
            page_uid: p.page_uid,
            candidato: p.candidato,
            page: p.page,
            temp_chunk_id: c.temp_chunk_id,
            word_count: c.word_count,
            tiene_tabla: "",
            calidad_tabla: "",
            calidad_texto: "",
            nota_chunk: "",
            updated_at: ""
          };
        }
      }
      for (const item of APP_DATA.bloque_c) {
        state.anotaciones.bloque_c[item.item_uid] = {
          categoria: "",
          notas: "",
          revisado: false,
          updated_at: ""
        };
      }
      try {
        const raw = localStorage.getItem(STORAGE_KEY);
        if (raw) {
          const parsed = JSON.parse(raw);
          if (parsed && parsed.manifest_sha256 === APP_DATA.manifest_sha256) {
            if (parsed.paginas) {
              for (const k of Object.keys(state.anotaciones.paginas)) {
                if (parsed.paginas[k]) Object.assign(state.anotaciones.paginas[k], parsed.paginas[k]);
              }
            }
            if (parsed.chunks) {
              for (const k of Object.keys(state.anotaciones.chunks)) {
                if (parsed.chunks[k]) Object.assign(state.anotaciones.chunks[k], parsed.chunks[k]);
              }
            }
            if (parsed.bloque_c) {
              for (const k of Object.keys(state.anotaciones.bloque_c)) {
                if (parsed.bloque_c[k]) Object.assign(state.anotaciones.bloque_c[k], parsed.bloque_c[k]);
              }
            }
          }
        } else {
          // Rescatar avance previo del Bloque C desde la clave v0.1 si existe
          const legacyRaw = localStorage.getItem(LEGACY_STORAGE_KEY);
          if (legacyRaw) {
            const legacyParsed = JSON.parse(legacyRaw);
            if (legacyParsed && legacyParsed.manifest_sha256 === APP_DATA.manifest_sha256 && legacyParsed.bloque_c) {
              for (const k of Object.keys(state.anotaciones.bloque_c)) {
                if (legacyParsed.bloque_c[k]) {
                  Object.assign(state.anotaciones.bloque_c[k], legacyParsed.bloque_c[k]);
                }
              }
            }
          }
        }
      } catch (e) {
        console.warn("No se pudo restaurar localStorage:", e);
      }
    }

    function persistState() {
      const payload = {
        schema_version: "2.0-prepiloto-anotaciones",
        manifest_sha256: APP_DATA.manifest_sha256,
        saved_at_utc: new Date().toISOString(),
        paginas: state.anotaciones.paginas,
        chunks: state.anotaciones.chunks,
        bloque_c: state.anotaciones.bloque_c
      };
      try {
        localStorage.setItem(STORAGE_KEY, JSON.stringify(payload));
        const el = document.getElementById("saveIndicator");
        el.textContent = "Guardado local: " + new Date().toLocaleTimeString();
      } catch (e) {
        document.getElementById("saveIndicator").textContent = "Error guardando en navegador";
      }
      updateStatusBar();
    }

    function isChunkDone(rec) {
      if (!rec || !rec.tiene_tabla || !rec.calidad_texto) return false;
      if (rec.tiene_tabla === "si" && !rec.calidad_tabla) return false;
      return true;
    }

    function updateStatusBar() {
      const pagDone = APP_DATA.paginas.filter(p => state.anotaciones.paginas[p.page_uid].revisado).length;
      const cDone = APP_DATA.bloque_c.filter(it => state.anotaciones.bloque_c[it.item_uid].revisado).length;
      const totalChunks = Object.keys(state.anotaciones.chunks).length;
      const chunksDone = Object.values(state.anotaciones.chunks).filter(isChunkDone).length;
      document.getElementById("progressSummary").textContent =
        `Progreso: Paginas ${pagDone}/${APP_DATA.paginas.length} | Chunks ${chunksDone}/${totalChunks} | Bloque C ${cDone}/${APP_DATA.bloque_c.length}`;

      const pillsEl = document.getElementById("pagePills");
      if (state.activeTab === "paginas") {
        pillsEl.innerHTML = APP_DATA.paginas.map((p, idx) => {
          const isDone = state.anotaciones.paginas[p.page_uid].revisado;
          const isAct = idx === state.currentPageIdx;
          return `<button class="page-pill ${isAct ? "active" : ""} ${isDone ? "done" : ""}" onclick="goToPage(${idx})">${escapeHtml(p.page_uid)} (${escapeHtml(p.candidato)} p.${p.page})</button>`;
        }).join("");
      } else {
        pillsEl.innerHTML = APP_DATA.bloque_c.map((it, idx) => {
          const isDone = state.anotaciones.bloque_c[it.item_uid].revisado;
          const isAct = idx === state.currentBloqueCIdx;
          return `<button class="page-pill ${isAct ? "active" : ""} ${isDone ? "done" : ""}" onclick="goToBloqueC(${idx})">${escapeHtml(it.item_uid)} (${escapeHtml(it.candidato)} p.${escapeHtml(it.page)})</button>`;
        }).join("");
      }
    }

    function switchTab(tab) {
      state.activeTab = tab;
      document.getElementById("tabBtnPaginas").classList.toggle("active", tab === "paginas");
      document.getElementById("tabBtnBloqueC").classList.toggle("active", tab === "bloque_c");
      document.getElementById("viewPaginas").classList.toggle("hidden", tab !== "paginas");
      document.getElementById("viewBloqueC").classList.toggle("hidden", tab !== "bloque_c");
      updateStatusBar();
      if (tab === "paginas") renderPaginasView();
      else renderBloqueCView();
    }

    function goToPage(idx) {
      state.currentPageIdx = idx;
      state.pdfViewOffset = 0;
      state.pdfDisplayMode = "img";
      state.showBbox = false;
      renderPaginasView();
      updateStatusBar();
    }

    function goToBloqueC(idx) {
      state.currentBloqueCIdx = idx;
      state.showBboxC = false;
      renderBloqueCView();
      updateStatusBar();
    }

    function setZoomC(mode) {
      state.zoomModeC = mode;
      renderBloqueCView();
    }

    function toggleBboxOverlayC() {
      state.showBboxC = !state.showBboxC;
      renderBloqueCView();
    }

    function setPdfOffset(offset) {
      state.pdfViewOffset = offset;
      if (offset !== 0) {
        state.pdfDisplayMode = "img";
      }
      renderPaginasView();
    }

    function setPdfDisplayMode(mode) {
      state.pdfDisplayMode = mode;
      if (mode === "pdf") {
        state.pdfViewOffset = 0;
      }
      renderPaginasView();
    }

    function toggleBboxOverlay() {
      state.showBbox = !state.showBbox;
      if (state.showBbox && state.pdfDisplayMode !== "img") {
        state.pdfDisplayMode = "img";
      }
      renderPaginasView();
    }

    function getPdfBlobUrl(pageUid, b64) {
      if (pdfBlobUrlCache[pageUid]) return pdfBlobUrlCache[pageUid];
      const binStr = atob(b64);
      const bytes = new Uint8Array(binStr.length);
      for (let i = 0; i < binStr.length; i++) {
        bytes[i] = binStr.charCodeAt(i);
      }
      const blob = new Blob([bytes], { type: "application/pdf" });
      const url = URL.createObjectURL(blob);
      pdfBlobUrlCache[pageUid] = url;
      return url;
    }

    function openPdfNewTab(pageUid) {
      const p = APP_DATA.paginas.find(x => x.page_uid === pageUid);
      if (!p || !p.pdf_b64) return;
      const url = getPdfBlobUrl(p.page_uid, p.pdf_b64);
      window.open(url, "_blank", "noopener");
    }

    function setZoom(mode) {
      state.zoomMode = mode;
      renderPaginasView();
    }

    function toggleRaw(domId) {
      const el = document.getElementById(domId);
      if (el) el.classList.toggle("hidden");
    }

    function updatePageField(pageUid, field, value, rerender = false) {
      const rec = state.anotaciones.paginas[pageUid];
      rec[field] = value;
      if (field === "omision_grado" && (value === "nada" || value === "")) {
        rec.omision_tipo = "";
        rec.omision_causa = "";
      }
      rec.updated_at = new Date().toISOString();
      persistState();
      if (rerender) {
        renderPaginasView();
      } else if (field === "revisado") {
        updateStatusBar();
      }
    }

    function updateChunkField(pageUid, chunkId, field, value, rerender = true) {
      const rec = state.anotaciones.chunks[chunkKey(pageUid, chunkId)];
      if (!rec) return;
      rec[field] = value;
      if (field === "tiene_tabla" && value !== "si") {
        rec.calidad_tabla = "";
      }
      rec.updated_at = new Date().toISOString();
      persistState();
      if (rerender) {
        renderPaginasView();
      }
    }

    function markAllChunksOk(pageUid) {
      const p = APP_DATA.paginas.find(x => x.page_uid === pageUid);
      if (!p) return;
      const now = new Date().toISOString();
      for (const c of p.chunks) {
        const rec = state.anotaciones.chunks[chunkKey(pageUid, c.temp_chunk_id)];
        if (!rec) continue;
        if (!rec.tiene_tabla) {
          rec.tiene_tabla = "no";
        } else if (rec.tiene_tabla === "si" && !rec.calidad_tabla) {
          rec.calidad_tabla = "intacta";
        }
        rec.calidad_texto = "bien";
        rec.updated_at = now;
      }
      persistState();
      renderPaginasView();
    }

    function renderChunkCard(c, prefix, pageUid, isCurrentPage) {
      const rawId = `${prefix}_${c.temp_chunk_id}`;
      const rec = isCurrentPage ? state.anotaciones.chunks[chunkKey(pageUid, c.temp_chunk_id)] : null;
      const doneClass = rec && isChunkDone(rec) ? "chunk-done" : "";

      let evalHtml = "";
      if (isCurrentPage && rec) {
        const tablaBtns = CHUNK_TIENE_TABLA_OPTS.map(([val, lbl, cls]) => {
          const sel = rec.tiene_tabla === val ? cls : "";
          return `<button type="button" class="pill-opt ${sel}" onclick="updateChunkField('${escapeHtml(pageUid)}', '${escapeHtml(c.temp_chunk_id)}', 'tiene_tabla', '${val}')">${lbl}</button>`;
        }).join("");

        const calidadTablaRow = rec.tiene_tabla === "si"
          ? `
            <div class="chunk-eval-row">
              <span class="chunk-eval-label">Tabla:</span>
              <div class="pill-group">
                ${CHUNK_TABLA_CALIDAD_OPTS.map(([val, lbl, cls]) => {
                  const sel = rec.calidad_tabla === val ? cls : "";
                  return `<button type="button" class="pill-opt ${sel}" onclick="updateChunkField('${escapeHtml(pageUid)}', '${escapeHtml(c.temp_chunk_id)}', 'calidad_tabla', '${val}')">${lbl}</button>`;
                }).join("")}
              </div>
            </div>
          `
          : "";

        const textoBtns = CHUNK_TEXTO_OPTS.map(([val, lbl, cls]) => {
          const sel = rec.calidad_texto === val ? cls : "";
          return `<button type="button" class="pill-opt ${sel}" onclick="updateChunkField('${escapeHtml(pageUid)}', '${escapeHtml(c.temp_chunk_id)}', 'calidad_texto', '${val}')">${lbl}</button>`;
        }).join("");

        evalHtml = `
          <div class="chunk-eval">
            <div class="chunk-eval-row">
              <span class="chunk-eval-label">Tiene tabla?</span>
              <div class="pill-group">${tablaBtns}</div>
            </div>
            ${calidadTablaRow}
            <div class="chunk-eval-row">
              <span class="chunk-eval-label">Texto:</span>
              <div class="pill-group">${textoBtns}</div>
            </div>
            <input type="text" class="chunk-note-input" placeholder="Nota breve opcional sobre este bloque..." value="${escapeHtml(rec.nota_chunk)}" oninput="updateChunkField('${escapeHtml(pageUid)}', '${escapeHtml(c.temp_chunk_id)}', 'nota_chunk', this.value, false)">
          </div>
        `;
      }

      return `
        <div class="chunk-card ${doneClass}">
          <div class="chunk-meta">
            <div class="meta-tags">
              <span class="tag tag-id">${escapeHtml(c.temp_chunk_id)}</span>
              <span class="tag">pag ${escapeHtml(c.page)}</span>
              <span class="tag">${c.word_count} palabras</span>
            </div>
            <button type="button" class="zoom-btn" onclick="toggleRaw('${escapeHtml(rawId)}')">Ver raw_text</button>
          </div>
          <div class="chunk-body">
            ${c.html_rendered}
            <pre id="${escapeHtml(rawId)}" class="raw-box hidden">${escapeHtml(c.raw_text)}</pre>
          </div>
          ${evalHtml}
        </div>
      `;
    }

    function renderPaginasView() {
      const p = APP_DATA.paginas[state.currentPageIdx];
      const rec = state.anotaciones.paginas[p.page_uid];
      const imgStyle = state.zoomMode === "fit" ? "" : `style="width:${state.zoomMode}%;"`;
      const imgClass = state.zoomMode === "fit" ? "pdf-img fit" : "pdf-img";

      const chunksHtml = p.chunks.length > 0
        ? p.chunks.map(c => renderChunkCard(c, "cur", p.page_uid, true)).join("")
        : `<div class="notice-empty">No hay bloques extraidos en el JSON para la pagina ${p.page}. Revisa los desplegables de pagina anterior (${p.page - 1}) y siguiente (${p.page + 1}) para ver si el texto quedo en otra pagina o si se perdio.</div>`;

      const prevHtml = p.page > 1
        ? `
          <details class="context-box">
            <summary>Contexto: bloques en pagina anterior (p.${p.page - 1}) [${p.prev_page_chunks.length} bloques]</summary>
            <div style="margin-top:8px; display:flex; flex-direction:column; gap:8px;">
              ${p.prev_page_chunks.length > 0
                ? p.prev_page_chunks.map(c => renderChunkCard(c, "prev", p.page_uid, false)).join("")
                : `<div class="notice-empty">La pagina ${p.page - 1} tampoco tiene bloques asignados.</div>`}
            </div>
          </details>
        `
        : "";

      const nextHtml = p.page < p.total_pages_pdf
        ? `
          <details class="context-box">
            <summary>Contexto: bloques en pagina siguiente (p.${p.page + 1}) [${p.next_page_chunks.length} bloques]</summary>
            <div style="margin-top:8px; display:flex; flex-direction:column; gap:8px;">
              ${p.next_page_chunks.length > 0
                ? p.next_page_chunks.map(c => renderChunkCard(c, "next", p.page_uid, false)).join("")
                : `<div class="notice-empty">La pagina ${p.page + 1} tampoco tiene bloques asignados.</div>`}
            </div>
          </details>
        `
        : "";

      let activeImgUri = p.image_data_uri;
      let activeBbox = p.bbox;
      let activePlainText = p.plain_text || "";
      let viewedPageNum = p.page;
      if (state.pdfViewOffset === -1 && p.prev_image_data_uri) {
        activeImgUri = p.prev_image_data_uri;
        activeBbox = p.prev_bbox;
        activePlainText = p.prev_plain_text || "";
        viewedPageNum = p.page - 1;
      } else if (state.pdfViewOffset === 1 && p.next_image_data_uri) {
        activeImgUri = p.next_image_data_uri;
        activeBbox = p.next_bbox;
        activePlainText = p.next_plain_text || "";
        viewedPageNum = p.page + 1;
      } else {
        state.pdfViewOffset = 0;
      }

      const contextBannerHtml = state.pdfViewOffset !== 0
        ? `
          <div class="context-banner">
            <span>Viendo pagina de contexto p.${viewedPageNum} (la pagina bajo evaluacion es p.${p.page})</span>
            <button type="button" class="zoom-btn" onclick="setPdfOffset(0)">Volver a p.${p.page}</button>
          </div>
        `
        : "";

      const bboxLegendHtml = (state.pdfDisplayMode === "img" && state.showBbox)
        ? `<div class="bbox-legend">Azul = texto seleccionable real del PDF (fallo la extraccion si falto). Sin azul = imagen o grafico sin capa de texto (requeria OCR).</div>`
        : "";

      let viewportContentHtml = "";
      if (state.pdfDisplayMode === "pdf") {
        const blobUrl = getPdfBlobUrl(p.page_uid, p.pdf_b64);
        viewportContentHtml = `
          <div class="bbox-legend">Modo PDF seleccionable (p.${p.page}): intenta sombrear con el mouse. Si se selecciona es texto real; si no, es imagen.</div>
          <iframe class="pdf-embed-frame" src="${blobUrl}" title="PDF seleccionable ${escapeHtml(p.candidato)} p.${p.page}"></iframe>
        `;
      } else {
        const stageStyle = state.zoomMode === "fit" ? "" : `style="width:${state.zoomMode}%;"`;
        const stageClass = state.zoomMode === "fit" ? "pdf-stage fit" : "pdf-stage";
        let svgOverlay = "";
        if (state.showBbox && activeBbox && Array.isArray(activeBbox.boxes) && activeBbox.boxes.length > 0) {
          const rects = activeBbox.boxes.map(b =>
            `<rect x="${b[0]}" y="${b[1]}" width="${(b[2] - b[0]).toFixed(1)}" height="${(b[3] - b[1]).toFixed(1)}" />`
          ).join("");
          svgOverlay = `<svg class="bbox-overlay" viewBox="0 0 ${activeBbox.width} ${activeBbox.height}" preserveAspectRatio="none">${rects}</svg>`;
        }
        viewportContentHtml = `
          <div class="pdf-viewport">
            <div class="${stageClass}" ${stageStyle}>
              <img src="${activeImgUri}" class="pdf-img-stage" alt="PDF ${escapeHtml(p.candidato)} pagina ${viewedPageNum}">
              ${svgOverlay}
            </div>
          </div>
        `;
      }

      const renderPillGroup = (fieldKey, options) => {
        return `<div class="pill-group">` + options.map(([val, lbl, cls]) => {
          const sel = rec[fieldKey] === val ? cls : "";
          return `<button type="button" class="pill-opt ${sel}" onclick="updatePageField('${escapeHtml(p.page_uid)}', '${fieldKey}', '${val}', true)">${escapeHtml(lbl)}</button>`;
        }).join("") + `</div>`;
      };

      const showOmisionDetails = rec.omision_grado && rec.omision_grado !== "nada";
      const omisionTipoHtml = showOmisionDetails
        ? `
          <div class="rubric-question">
            <div class="rubric-q-title">1b. Lo que falto, ¿era util o decorativo?</div>
            ${renderPillGroup("omision_tipo", OMISION_TIPO_OPTS)}
          </div>
          <div class="rubric-question">
            <div class="rubric-q-title">1c. Causa de lo omitido (usa "Resaltar texto real" o "PDF seleccionable")</div>
            ${renderPillGroup("omision_causa", OMISION_CAUSA_OPTS)}
          </div>
        `
        : "";

      const markAllBtn = p.chunks.length > 0
        ? `<button type="button" class="btn btn-light" onclick="markAllChunksOk('${escapeHtml(p.page_uid)}')">Marcar todos: Bien</button>`
        : "";

      const prevBtnDisabled = state.currentPageIdx === 0 ? "disabled" : "";
      const nextBtnDisabled = state.currentPageIdx === APP_DATA.paginas.length - 1 ? "disabled" : "";

      document.getElementById("viewPaginas").innerHTML = `
        <div class="split-grid">
          <div class="panel pdf-panel">
            <div class="panel-header">
              <span>${escapeHtml(p.page_uid)} | ${escapeHtml(p.candidato)} | Evaluando p.${p.page} de ${p.total_pages_pdf}</span>
              <div class="zoom-controls">
                ${[["fit","Ajustar"],["75","75%"],["100","100%"],["125","125%"],["150","150%"]].map(([m, lbl]) =>
                  `<button type="button" class="zoom-btn ${state.zoomMode === m ? "active" : ""}" onclick="setZoom('${m}')">${lbl}</button>`
                ).join("")}
              </div>
            </div>
            <div class="pdf-context-bar">
              <div class="zoom-controls">
                <button type="button" class="zoom-btn ${state.pdfViewOffset === -1 ? "active" : ""}" ${p.prev_image_data_uri ? "" : "disabled"} onclick="setPdfOffset(-1)">Anterior (p.${p.page - 1})</button>
                <button type="button" class="zoom-btn ${state.pdfViewOffset === 0 && state.pdfDisplayMode === "img" ? "active" : ""}" onclick="setPdfOffset(0)">Evaluada (p.${p.page})</button>
                <button type="button" class="zoom-btn ${state.pdfViewOffset === 1 ? "active" : ""}" ${p.next_image_data_uri ? "" : "disabled"} onclick="setPdfOffset(1)">Siguiente (p.${p.page + 1})</button>
              </div>
              <div class="zoom-controls">
                <button type="button" class="zoom-btn ${state.showBbox && state.pdfDisplayMode === "img" ? "btn-toggle-on" : ""}" onclick="toggleBboxOverlay()">Resaltar texto real</button>
                <button type="button" class="zoom-btn ${state.pdfDisplayMode === "img" ? "active" : ""}" onclick="setPdfDisplayMode('img')">Imagen</button>
                <button type="button" class="zoom-btn ${state.pdfDisplayMode === "pdf" ? "active" : ""}" onclick="setPdfDisplayMode('pdf')">PDF seleccionable</button>
                <button type="button" class="zoom-btn" onclick="openPdfNewTab('${escapeHtml(p.page_uid)}')">Abrir PDF</button>
              </div>
            </div>
            ${contextBannerHtml}
            ${bboxLegendHtml}
            ${viewportContentHtml}
            <details class="context-box" style="margin:10px 12px;">
              <summary>Ver texto plano del PDF (p.${viewedPageNum})</summary>
              <pre class="raw-box">${escapeHtml(activePlainText || "(sin texto en capa PDF)")}</pre>
            </details>
          </div>

          <div class="right-stack">
            <div class="panel">
              <div class="panel-header">
                <span>Bloques extraidos en pagina ${p.page} (${p.chunks.length} bloques)</span>
                <div style="display:flex; gap:6px; align-items:center;">
                  ${markAllBtn}
                  <button type="button" class="zoom-btn" ${prevBtnDisabled} onclick="goToPage(${state.currentPageIdx - 1})">Anterior</button>
                  <button type="button" class="zoom-btn" ${nextBtnDisabled} onclick="goToPage(${state.currentPageIdx + 1})">Siguiente</button>
                </div>
              </div>
              <div class="chunk-list">${chunksHtml}</div>
              ${prevHtml}
              ${nextHtml}
            </div>

            <div class="panel">
              <div class="panel-header">
                <span>Rubrica v0.2 - Evaluacion de pagina (${escapeHtml(p.page_uid)})</span>
              </div>
              <div class="rubric-body">
                <div class="rubric-question">
                  <div class="rubric-q-title">1a. ¿Cuanto texto visible del PDF falto en la extraccion?</div>
                  ${renderPillGroup("omision_grado", OMISION_GRADO_OPTS)}
                  <div class="sub-checks">
                    <label>
                      <input type="checkbox" ${rec.absorbido_prev ? "checked" : ""} onchange="updatePageField('${escapeHtml(p.page_uid)}', 'absorbido_prev', this.checked, false)">
                      El texto estaba completo en la pagina anterior (p-1)
                    </label>
                    <label>
                      <input type="checkbox" ${rec.pdf_sin_texto ? "checked" : ""} onchange="updatePageField('${escapeHtml(p.page_uid)}', 'pdf_sin_texto', this.checked, false)">
                      La pagina del PDF no tiene propuestas (portada / separador / en blanco)
                    </label>
                  </div>
                </div>

                ${omisionTipoHtml}

                <div class="rubric-question">
                  <div class="rubric-q-title">2. Si alguien leyera solo el texto extraido (sin ver el PDF), ¿entenderia las mismas propuestas y datos?</div>
                  ${renderPillGroup("comprension_global", COMPRENSION_OPTS)}
                </div>

                <div class="field">
                  <label for="f_notas">Notas / feedback sobre la rubrica</label>
                  <textarea id="f_notas" placeholder="Anota aqui si falto una opcion, si algo no estuvo claro o cualquier observacion..." oninput="updatePageField('${escapeHtml(p.page_uid)}', 'notas', this.value, false)">${escapeHtml(rec.notas)}</textarea>
                </div>
                <div class="rubric-footer">
                  <label class="check-done">
                    <input type="checkbox" ${rec.revisado ? "checked" : ""} onchange="updatePageField('${escapeHtml(p.page_uid)}', 'revisado', this.checked, false)">
                    Marcar pagina como revisada
                  </label>
                  <div style="display:flex; gap:8px;">
                    <button type="button" class="btn btn-light" ${prevBtnDisabled} onclick="goToPage(${state.currentPageIdx - 1})">Pagina anterior</button>
                    <button type="button" class="btn btn-primary" ${nextBtnDisabled} onclick="goToPage(${state.currentPageIdx + 1})">Siguiente pagina</button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      `;
    }

    function setBloqueCCategory(itemUid, cat) {
      const rec = state.anotaciones.bloque_c[itemUid];
      rec.categoria = cat;
      rec.revisado = Boolean(cat);
      rec.updated_at = new Date().toISOString();
      persistState();
      renderBloqueCView();
    }

    function updateBloqueCNotes(itemUid, val) {
      const rec = state.anotaciones.bloque_c[itemUid];
      rec.notas = val;
      rec.updated_at = new Date().toISOString();
      persistState();
    }

    function renderBloqueCView() {
      const it = APP_DATA.bloque_c[state.currentBloqueCIdx];
      const rec = state.anotaciones.bloque_c[it.item_uid];

      const stageStyle = state.zoomModeC === "fit" ? "" : `style="width:${state.zoomModeC}%;"`;
      const stageClass = state.zoomModeC === "fit" ? "pdf-stage fit" : "pdf-stage";
      let svgOverlay = "";
      if (state.showBboxC && it.bbox && Array.isArray(it.bbox.boxes) && it.bbox.boxes.length > 0) {
        const rects = it.bbox.boxes.map(b =>
          `<rect x="${b[0]}" y="${b[1]}" width="${(b[2] - b[0]).toFixed(1)}" height="${(b[3] - b[1]).toFixed(1)}" />`
        ).join("");
        svgOverlay = `<svg class="bbox-overlay" viewBox="0 0 ${it.bbox.width} ${it.bbox.height}" preserveAspectRatio="none">${rects}</svg>`;
      }

      const bboxLegendHtml = state.showBboxC
        ? `<div class="bbox-legend">Azul = texto seleccionable real del PDF. Sin azul = imagen o grafico sin capa de texto.</div>`
        : "";

      const viewportHtml = it.image_data_uri
        ? `
          <div class="pdf-viewport">
            <div class="${stageClass}" ${stageStyle}>
              <img src="${it.image_data_uri}" class="pdf-img-stage" alt="PDF ${escapeHtml(it.candidato)} pagina ${escapeHtml(it.page)}">
              ${svgOverlay}
            </div>
          </div>
        `
        : `<div class="notice-empty" style="margin:12px;">Este fragmento no tiene pagina asignada en el JSON.</div>`;

      const prevTxt = it.prev_chunk
        ? `<p><strong>Anterior (${escapeHtml(it.prev_chunk.temp_chunk_id)}, p.${escapeHtml(it.prev_chunk.page)}):</strong> ${escapeHtml(it.prev_chunk.snippet)}</p>`
        : "<p><strong>Anterior:</strong> (inicio del documento)</p>";
      const nextTxt = it.next_chunk
        ? `<p><strong>Siguiente (${escapeHtml(it.next_chunk.temp_chunk_id)}, p.${escapeHtml(it.next_chunk.page)}):</strong> ${escapeHtml(it.next_chunk.snippet)}</p>`
        : "<p><strong>Siguiente:</strong> (fin del documento)</p>";

      const prevBtnDisabled = state.currentBloqueCIdx === 0 ? "disabled" : "";
      const nextBtnDisabled = state.currentBloqueCIdx === APP_DATA.bloque_c.length - 1 ? "disabled" : "";

      document.getElementById("viewBloqueC").innerHTML = `
        <div class="split-grid">
          <div class="panel pdf-panel">
            <div class="panel-header">
              <span>${escapeHtml(it.item_uid)} | ${escapeHtml(it.candidato)} | Pagina ${escapeHtml(it.page)} de ${it.total_pages_pdf}</span>
              <div class="zoom-controls">
                ${[["fit","Ajustar"],["75","75%"],["100","100%"],["125","125%"],["150","150%"]].map(([m, lbl]) =>
                  `<button type="button" class="zoom-btn ${state.zoomModeC === m ? "active" : ""}" onclick="setZoomC('${m}')">${lbl}</button>`
                ).join("")}
              </div>
            </div>
            <div class="pdf-context-bar">
              <span style="color:var(--muted);">Muestra Bloque C (${state.currentBloqueCIdx + 1} de ${APP_DATA.bloque_c.length} sobre 238 fragmentos &lt;10 palabras)</span>
              <button type="button" class="zoom-btn ${state.showBboxC ? "btn-toggle-on" : ""}" onclick="toggleBboxOverlayC()">Resaltar texto real</button>
            </div>
            ${bboxLegendHtml}
            ${viewportHtml}
            <details class="context-box" style="margin:10px 12px;">
              <summary>Ver texto plano del PDF (p.${escapeHtml(it.page)})</summary>
              <pre class="raw-box">${escapeHtml(it.plain_text || "(sin texto en capa PDF)")}</pre>
            </details>
          </div>

          <div class="right-stack">
            <div class="panel">
              <div class="panel-header">
                <span>Fragmento corto descartado (${escapeHtml(it.temp_chunk_id)} | ${it.word_count} palabras)</span>
                <div style="display:flex; gap:6px;">
                  <button type="button" class="zoom-btn" ${prevBtnDisabled} onclick="goToBloqueC(${state.currentBloqueCIdx - 1})">Anterior</button>
                  <button type="button" class="zoom-btn" ${nextBtnDisabled} onclick="goToBloqueC(${state.currentBloqueCIdx + 1})">Siguiente</button>
                </div>
              </div>
              <div class="chunk-list">
                <div class="omit-text-box">${escapeHtml(it.raw_text)}</div>
              </div>
              <details class="context-box" open>
                <summary>Contexto vecino en el JSON (bloque anterior / siguiente)</summary>
                <div class="neighbor-box" style="margin-top:8px;">${prevTxt}${nextTxt}</div>
              </details>
            </div>

            <div class="panel">
              <div class="panel-header">
                <span>Evaluacion de Bloque C (${escapeHtml(it.item_uid)})</span>
                <span class="tag">${rec.revisado ? "Revisado" : "Pendiente"}</span>
              </div>
              <div class="rubric-body">
                <div class="rubric-question">
                  <div class="rubric-q-title">¿Que era este fragmento corto descartado?</div>
                  <div class="pill-group" style="flex-direction:column;">
                    ${BLOQUE_C_CATEGORIAS.map(([val, lbl, cls]) => {
                      const sel = rec.categoria === val ? cls : "";
                      return `<button type="button" class="pill-opt ${sel}" onclick="setBloqueCCategory('${escapeHtml(it.item_uid)}', '${val}')">${escapeHtml(lbl)}</button>`;
                    }).join("")}
                  </div>
                </div>
                <div class="field">
                  <label for="f_notas_c">Nota opcional</label>
                  <textarea id="f_notas_c" style="min-height:52px;" placeholder="Nota opcional..." oninput="updateBloqueCNotes('${escapeHtml(it.item_uid)}', this.value)">${escapeHtml(rec.notas)}</textarea>
                </div>
                <div class="rubric-footer">
                  <span style="font-size:12.5px; color:var(--muted);">Se marca como revisado automaticamente al elegir categoria.</span>
                  <div style="display:flex; gap:8px;">
                    <button type="button" class="btn btn-light" ${prevBtnDisabled} onclick="goToBloqueC(${state.currentBloqueCIdx - 1})">Fragmento anterior</button>
                    <button type="button" class="btn btn-primary" ${nextBtnDisabled} onclick="goToBloqueC(${state.currentBloqueCIdx + 1})">Siguiente fragmento</button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      `;
    }

    function descargarArchivo(nombre, contenido, mime) {
      const blob = new Blob([contenido], { type: mime });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = nombre;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    }

    function csvCell(val) {
      const s = String(val === null || val === undefined ? "" : val);
      return '"' + s.replace(/"/g, '""') + '"';
    }

    function exportarJSON() {
      const payload = {
        schema_version: "2.0-prepiloto-anotaciones",
        manifest_sha256: APP_DATA.manifest_sha256,
        exported_at_utc: new Date().toISOString(),
        paginas: state.anotaciones.paginas,
        chunks: state.anotaciones.chunks,
        bloque_c: state.anotaciones.bloque_c
      };
      descargarArchivo("anotaciones_pre_piloto_v02.json", JSON.stringify(payload, null, 2), "application/json;charset=utf-8");
    }

    function exportarCSVPaginas() {
      const headers = [
        "manifest_sha256","page_uid","candidato","page","revisado",
        "omision_grado","omision_tipo","omision_causa","absorbido_prev","pdf_sin_texto",
        "comprension_global","notas","updated_at"
      ];
      const rows = [headers.map(csvCell).join(",")];
      for (const p of APP_DATA.paginas) {
        const r = state.anotaciones.paginas[p.page_uid];
        rows.push([
          APP_DATA.manifest_sha256, p.page_uid, p.candidato, p.page, r.revisado,
          r.omision_grado, r.omision_tipo, r.omision_causa, r.absorbido_prev, r.pdf_sin_texto,
          r.comprension_global, r.notas, r.updated_at
        ].map(csvCell).join(","));
      }
      descargarArchivo("paginas_pre_piloto_v02.csv", "\\uFEFF" + rows.join("\\n"), "text/csv;charset=utf-8");
    }

    function exportarCSVChunks() {
      const headers = [
        "manifest_sha256","page_uid","candidato","page","temp_chunk_id",
        "word_count","tiene_tabla","calidad_tabla","calidad_texto","nota_chunk","updated_at"
      ];
      const rows = [headers.map(csvCell).join(",")];
      for (const p of APP_DATA.paginas) {
        for (const c of p.chunks) {
          const r = state.anotaciones.chunks[chunkKey(p.page_uid, c.temp_chunk_id)];
          rows.push([
            APP_DATA.manifest_sha256, p.page_uid, p.candidato, p.page, c.temp_chunk_id,
            c.word_count, r.tiene_tabla, r.calidad_tabla, r.calidad_texto, r.nota_chunk, r.updated_at
          ].map(csvCell).join(","));
        }
      }
      descargarArchivo("chunks_pre_piloto_v02.csv", "\\uFEFF" + rows.join("\\n"), "text/csv;charset=utf-8");
    }

    function exportarCSVBloqueC() {
      const headers = [
        "manifest_sha256","item_uid","candidato","temp_chunk_id","page",
        "word_count","revisado","categoria","raw_text","notas","updated_at"
      ];
      const rows = [headers.map(csvCell).join(",")];
      for (const it of APP_DATA.bloque_c) {
        const r = state.anotaciones.bloque_c[it.item_uid];
        rows.push([
          APP_DATA.manifest_sha256, it.item_uid, it.candidato, it.temp_chunk_id, it.page,
          it.word_count, r.revisado, r.categoria, it.raw_text, r.notas, r.updated_at
        ].map(csvCell).join(","));
      }
      descargarArchivo("bloque_c_pre_piloto_v02.csv", "\\uFEFF" + rows.join("\\n"), "text/csv;charset=utf-8");
    }

    function importarJSON(event) {
      const file = event.target.files[0];
      if (!file) return;
      const reader = new FileReader();
      reader.onload = function(e) {
        try {
          const parsed = JSON.parse(e.target.result);
          if (parsed.manifest_sha256 !== APP_DATA.manifest_sha256) {
            alert("El archivo importado no corresponde a este manifest_sha256.");
            return;
          }
          if (parsed.paginas) {
            for (const k of Object.keys(state.anotaciones.paginas)) {
              if (parsed.paginas[k]) Object.assign(state.anotaciones.paginas[k], parsed.paginas[k]);
            }
          }
          if (parsed.chunks) {
            for (const k of Object.keys(state.anotaciones.chunks)) {
              if (parsed.chunks[k]) Object.assign(state.anotaciones.chunks[k], parsed.chunks[k]);
            }
          }
          if (parsed.bloque_c) {
            for (const k of Object.keys(state.anotaciones.bloque_c)) {
              if (parsed.bloque_c[k]) Object.assign(state.anotaciones.bloque_c[k], parsed.bloque_c[k]);
            }
          }
          persistState();
          renderPaginasView();
          renderBloqueCView();
          alert("Anotaciones importadas correctamente.");
        } catch (err) {
          alert("Error leyendo el JSON importado: " + err.message);
        }
      };
      reader.readAsText(file, "utf-8");
      event.target.value = "";
    }

    function reiniciarAnotaciones() {
      if (!confirm("Seguro que deseas borrar todas las anotaciones guardadas localmente para este pre-piloto?")) return;
      localStorage.removeItem(STORAGE_KEY);
      initState();
      updateStatusBar();
      renderPaginasView();
      renderBloqueCView();
    }

    document.getElementById("metaBanner").textContent =
      `Semilla ${APP_DATA.seed} | Manifest ${APP_DATA.manifest_sha256.slice(0, 12)} | 100% offline`;
    initState();
    updateStatusBar();
    renderPaginasView();
  </script>
</body>
</html>
"""


def parse_args() -> argparse.Namespace:
    """Configura los argumentos CLI de generar_pre_piloto.py."""
    parser = argparse.ArgumentParser(
        description="Genera manifest_pre_piloto.json y pre_piloto.html estatico autocontenido."
    )
    parser.add_argument(
        "--source-dir",
        type=Path,
        default=DEFAULT_SOURCE_DIR,
        help="Ruta de solo lectura al repositorio CodeCursos.",
    )
    parser.add_argument(
        "--manifest-path",
        type=Path,
        default=DEFAULT_MANIFEST_PATH,
        help="Ruta de salida para manifest_pre_piloto.json.",
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=DEFAULT_OUT_DIR,
        help="Directorio de salida para pre_piloto.html.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=42,
        help="Semilla fija para muestreo reproducible.",
    )
    parser.add_argument(
        "--dpi",
        type=int,
        default=140,
        help="Resolucion DPI para renderizar las paginas PDF.",
    )
    parser.add_argument(
        "--reuse-manifest",
        action="store_true",
        help="Reutiliza manifest_pre_piloto.json existente si ya existe.",
    )
    return parser.parse_args()


def main() -> None:
    """Punto de entrada principal."""
    args = parse_args()
    source_dir: Path = args.source_dir.resolve()
    manifest_path: Path = args.manifest_path.resolve()
    out_dir: Path = args.out_dir.resolve()

    if args.reuse_manifest and manifest_path.is_file():
        print(f"Reutilizando manifest existente: {manifest_path}")
        with manifest_path.open("r", encoding="utf-8") as fh:
            manifest = json.load(fh)
    else:
        print(f"Construyendo muestra pre-piloto desde: {source_dir} (seed={args.seed})")
        manifest = construir_muestra_pre_piloto(source_dir=source_dir, seed=args.seed, dpi=args.dpi)

        manifest_path.parent.mkdir(parents=True, exist_ok=True)
        with manifest_path.open("w", encoding="utf-8") as fh:
            json.dump(manifest, fh, indent=2, ensure_ascii=False)
        print(f"Manifest guardado en: {manifest_path}")

    html_content = generar_html_pre_piloto(
        manifest=manifest,
        source_dir=source_dir,
        dpi=args.dpi,
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    html_path = out_dir / "pre_piloto.html"
    html_path.write_text(html_content, encoding="utf-8")
    size_kb = html_path.stat().st_size / 1024.0
    print(f"HTML autocontenido generado en: {html_path} ({size_kb:.1f} KB)")


if __name__ == "__main__":
    main()
