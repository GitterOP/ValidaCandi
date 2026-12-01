"""Pruebas automatizadas para el generador del pre-piloto HTML (B_ETAPA1_pdf2json)."""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

PRE_PILOTO_DIR = Path(__file__).resolve().parents[1] / "pre_piloto"
if str(PRE_PILOTO_DIR) not in sys.path:
    sys.path.insert(0, str(PRE_PILOTO_DIR))

import generar_pre_piloto as gp  # noqa: E402


SOURCE_DIR = Path("/home/jd/Escritorio/CodeCursos")
MANIFEST_PATH = PRE_PILOTO_DIR / "manifest_pre_piloto.json"
INVENTARIO_D_PATH = PRE_PILOTO_DIR / "inventario_imagenes_bloque_d.json"
HTML_PATH = PRE_PILOTO_DIR / "output" / "pre_piloto.html"


def test_extraer_bbox_pagina_cerron_p12() -> None:
    """Verifica que pdftotext -bbox extrae cajas de texto real en 8_cerron p.12."""
    bbox = gp.extraer_bbox_pagina(SOURCE_DIR / "Planes" / "8_cerron.pdf", 12)
    assert bbox["width"] > 0
    assert bbox["height"] > 0
    assert len(bbox["boxes"]) > 30


def test_render_markdown_safe_escapes_unknown_tag() -> None:
    """Verifica que literales como <unknown> se escapen y no desaparezcan."""
    rendered = gp.render_markdown_safe("<unknown>")
    assert "&lt;unknown&gt;" in rendered
    assert "<unknown>" not in rendered


def test_render_markdown_safe_converts_table() -> None:
    """Verifica la conversion segura de tablas Markdown a HTML."""
    md = "| Col A | Col B |\n| --- | --- |\n| 1 | <valor> |"
    rendered = gp.render_markdown_safe(md)
    assert '<table class="md-table">' in rendered
    assert "<thead><tr><th>Col A</th><th>Col B</th></tr></thead>" in rendered
    assert "<td>&lt;valor&gt;</td>" in rendered


def test_construir_muestra_pre_piloto_es_determinista() -> None:
    """Verifica que la misma semilla produce exactamente los mismos items y orden."""
    m1 = gp.construir_muestra_pre_piloto(SOURCE_DIR, seed=42, dpi=140)
    m2 = gp.construir_muestra_pre_piloto(SOURCE_DIR, seed=42, dpi=140)

    assert m1["paginas"] == m2["paginas"]
    assert m1["bloque_c"] == m2["bloque_c"]
    assert m1["insumos_sha256"] == m2["insumos_sha256"]


def test_integridad_manifest_generado() -> None:
    """Valida estructura, hashes SHA-256 y tamanos muestrales del manifest."""
    assert MANIFEST_PATH.is_file()
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    insumos = manifest["insumos_sha256"]
    assert len(insumos) == 16
    assert all(re.fullmatch(r"[0-9a-f]{64}", h) for h in insumos.values())
    assert re.fullmatch(r"[0-9a-f]{64}", manifest["manifest_sha256"])

    paginas = manifest["paginas"]
    assert len(paginas) == 8
    assert len({p["candidato"] for p in paginas}) == 8
    estratos = [p["estrato"] for p in paginas]
    assert estratos.count("A") == 4
    assert estratos.count("B") == 4

    bloque_c = manifest["bloque_c"]
    assert len(bloque_c) == 15
    assert all(it["word_count"] < 10 for it in bloque_c)


def test_integridad_html_generado_y_ausencia_de_sesgo() -> None:
    """Verifica imagenes embebidas (p, p-1, p+1), escape en HTML y ocultamiento de estratos en APP_DATA."""
    assert HTML_PATH.is_file()
    html_text = HTML_PATH.read_text(encoding="utf-8")

    assert "escapeHtml(it.raw_text)" in html_text

    match = re.search(r"const APP_DATA = (\{.*?\});", html_text, flags=re.DOTALL)
    assert match is not None
    raw_app_data = match.group(1).replace("<\\/", "</")
    app_data = json.loads(raw_app_data)

    assert len(app_data["paginas"]) == 8
    assert len(app_data["bloque_c"]) == 15

    expected_imgs = 0
    for pag in app_data["paginas"]:
        assert "estrato" not in pag
        assert "criterio_seleccion" not in pag
        assert str(pag["image_data_uri"]).startswith("data:image/png;base64,")
        expected_imgs += 1
        if pag["page"] > 1:
            assert str(pag["prev_image_data_uri"]).startswith("data:image/png;base64,")
            expected_imgs += 1
        if pag["page"] < pag["total_pages_pdf"]:
            assert str(pag["next_image_data_uri"]).startswith("data:image/png;base64,")
            expected_imgs += 1
        assert isinstance(pag["prev_page_chunks"], list)
        assert isinstance(pag["next_page_chunks"], list)
        assert isinstance(pag["bbox"], dict) and pag["bbox"]["width"] > 0
        assert isinstance(pag["prev_bbox"], dict)
        assert isinstance(pag["next_bbox"], dict)
        assert isinstance(pag["pdf_b64"], str) and len(pag["pdf_b64"]) > 100
        assert isinstance(pag["plain_text"], str)

    assert html_text.count("data:image/png;base64,") == expected_imgs
    assert expected_imgs == 24

    # Verificar que Bloque C tiene vista PDF al lado, bbox y texto plano
    for it in app_data["bloque_c"]:
        assert str(it["image_data_uri"]).startswith("data:image/jpeg;base64,")
        assert isinstance(it["bbox"], dict) and it["bbox"]["width"] > 0
        assert isinstance(it["plain_text"], str)

    # Verificar que Bloque D fue removido y que las herramientas de inspeccion y Rubrica v0.2 estan presentes
    assert not INVENTARIO_D_PATH.exists()
    assert "bloque_d" not in app_data

    for marker in (
        "omision_grado",
        "omision_tipo",
        "omision_causa",
        "comprension_global",
        "markAllChunksOk",
        "exportarCSVChunks",
        "toggleBboxOverlay",
        "setPdfDisplayMode",
        "openPdfNewTab",
        "goToBloqueC",
        "toggleBboxOverlayC",
    ):
        assert marker in html_text

    for deprecated in (
        "calidad_metadatos",
        "impacto_neto",
        "Impacto neto para chunker.py",
        "texto_en_imagen",
        "viewBloqueD",
        "exportarCSVBloqueD",
    ):
        assert deprecated not in html_text
