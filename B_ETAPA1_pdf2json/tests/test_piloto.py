"""Pruebas automatizadas para el generador del piloto formal HTML (B_ETAPA1_pdf2json)."""

from __future__ import annotations

import json
import re
import sys
from collections import Counter
from pathlib import Path

MUESTREO_DIR = Path(__file__).resolve().parents[1] / "muestreo"
if str(MUESTREO_DIR) not in sys.path:
    sys.path.insert(0, str(MUESTREO_DIR))

import generar_piloto as gpil  # noqa: E402


SOURCE_DIR = Path("/home/jd/Escritorio/CodeCursos")
MANIFEST_PATH = MUESTREO_DIR / "manifest_piloto.json"
HTML_PATH = MUESTREO_DIR / "output" / "piloto.html"


def test_construir_muestra_piloto_es_determinista() -> None:
    """Verifica que la semilla 2026 genera exactamente el mismo muestreo."""
    m1 = gpil.construir_muestra_piloto(SOURCE_DIR, seed=2026, dpi=130)
    m2 = gpil.construir_muestra_piloto(SOURCE_DIR, seed=2026, dpi=130)

    assert m1["paginas"] == m2["paginas"]
    assert m1["bloque_c"] == m2["bloque_c"]
    assert m1["insumos_sha256"] == m2["insumos_sha256"]


def test_integridad_manifest_piloto() -> None:
    """Valida 16 SHA-256, 24 paginas (16 B + 8 A disjuntas) y 24 Bloque C."""
    assert MANIFEST_PATH.is_file()
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    assert manifest["manifest_version"] == "1.0-piloto"
    assert manifest["rubrica_version"] == "1.0"
    insumos = manifest["insumos_sha256"]
    assert len(insumos) == 16
    assert all(re.fullmatch(r"[0-9a-f]{64}", h) for h in insumos.values())
    assert re.fullmatch(r"[0-9a-f]{64}", manifest["manifest_sha256"])

    paginas = manifest["paginas"]
    assert len(paginas) == 24
    por_cand = Counter(p["candidato"] for p in paginas)
    assert len(por_cand) == 8
    assert all(cnt == 3 for cnt in por_cand.values())

    estratos = Counter(p["estrato"] for p in paginas)
    assert estratos["B"] == 16
    assert estratos["A"] == 8

    # Verificar que A y B no repiten pagina dentro del mismo candidato
    pares_unicos = {(p["candidato"], p["page"]) for p in paginas}
    assert len(pares_unicos) == 24

    # Verificar cuotas de Bloque C
    bloque_c = manifest["bloque_c"]
    assert len(bloque_c) == 24
    assert all(it["word_count"] < 10 for it in bloque_c)
    cuotas_reales = Counter(it["candidato"] for it in bloque_c)
    assert dict(cuotas_reales) == gpil.CUOTAS_BLOQUE_C


def test_integridad_html_piloto_y_entregable_unico() -> None:
    """Verifica HTML autocontenido, ausencia de sesgo y eliminacion de botones CSV."""
    assert HTML_PATH.is_file()
    html_text = HTML_PATH.read_text(encoding="utf-8")

    match = re.search(r"const APP_DATA = (\{.*?\});", html_text, flags=re.DOTALL)
    assert match is not None
    raw_app_data = match.group(1).replace("<\\/", "</")
    app_data = json.loads(raw_app_data)

    assert len(app_data["paginas"]) == 24
    for pag in app_data["paginas"]:
        assert "estrato" not in pag
        assert "criterio_seleccion" not in pag
        assert str(pag["image_data_uri"]).startswith("data:image/jpeg;base64,")
        assert isinstance(pag["bbox"], dict) and pag["bbox"]["width"] > 0
        assert isinstance(pag["pdf_b64"], str) and len(pag["pdf_b64"]) > 100
        assert isinstance(pag["plain_text"], str)

    assert len(app_data["bloque_c"]) == 24
    for it in app_data["bloque_c"]:
        assert str(it["image_data_uri"]).startswith("data:image/jpeg;base64,")
        assert isinstance(it["bbox"], dict) and it["bbox"]["width"] > 0
        assert isinstance(it["plain_text"], str)

    for required in (
        "exportarEntregableJSON",
        "annotatorInput",
        "toggleBboxOverlay",
        "setPdfDisplayMode",
        "goToBloqueC",
        "markAllChunksOk",
    ):
        assert required in html_text

    for forbidden in (
        "exportarCSVPaginas",
        "exportarCSVChunks",
        "exportarCSVBloqueC",
        "CSV Paginas",
        "CSV Chunks",
        "CSV Bloque C",
    ):
        assert forbidden not in html_text
