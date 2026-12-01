"""Pruebas de ventanas de micro-clips, estado de anotacion y ceguera anti-sesgo."""

from __future__ import annotations

from pathlib import Path
import sys

import pytest

_ETAPA_DIR = Path(__file__).resolve().parents[1]
if str(_ETAPA_DIR) not in sys.path:
    sys.path.insert(0, str(_ETAPA_DIR))

from app.estado_anotacion import (
    acumular_tiempo_video,
    calcular_progreso,
    construir_payload_exportacion,
    crear_estado_inicial,
    importar_y_fusionar_anotacion,
    validar_tag_para_completar,
    video_esta_completo,
)
from core.hashes import sha256_manifest_canonico
from core.io_consolidado import calcular_ventana_microclip, extraer_texto_ventana
from core.validacion_esquemas import EsquemaInvalidoError


def test_calcular_ventana_microclip_reglas() -> None:
    # Intervencion corta (<= 12 s) -> completa
    assert calcular_ventana_microclip(10.0, 18.5, 100.0) == (10.0, 18.5)
    # Intervencion larga (> 12 s) -> centrada de 10 s
    assert calcular_ventana_microclip(20.0, 50.0, 100.0) == (30.0, 40.0)
    # Colapso temporal End <= Start -> ventana minima segura >= 2.0 s
    s, e = calcular_ventana_microclip(15.0, 15.0, 100.0)
    assert s == 15.0 and e == 17.0


def test_extraer_texto_ventana_con_palabras_diario() -> None:
    palabras = [
        (0.5, 1.0, "Primera"),
        (1.1, 1.5, "frase"),
        (5.0, 5.5, "Mitad"),
        (5.6, 6.0, "exacta"),
        (9.0, 9.5, "Final"),
    ]
    txt = extraer_texto_ventana(palabras, 4.8, 6.2, "Primera frase Mitad exacta Final", 0.0, 20.0)
    assert txt == "Mitad exacta"


def test_estado_progreso_exportacion_e_importacion() -> None:
    manifest = {
        "version_esquema": "1.0",
        "fase": "piloto",
        "semilla": 1,
        "parametros": {},
        "resumen_muestra": {"total_videos": 1, "bloque_b": 1, "bloque_a": 0, "total_tags_elegibles": 1, "total_microclips": 1},
        "videos": [
            {
                "video_uid": "VID_01",
                "orden_anotacion": 1,
                "stem": "1_1_keiko",
                "candidato_id": "1_keiko",
                "candidato_nombre": "Keiko Fujimori",
                "estrato": "B",
                "tags": [
                    {
                        "tag_uid": "VID_01__T01",
                        "alias_ui": "Hablante 1",
                        "speaker_tag": "SPEAKER_01",
                        "n_interv_ge10": 1,
                        "palabras_ge10": 20,
                        "pred_speaker_name": "Keiko Fujimori",
                        "pred_es_candidato": 1,
                        "microclips": [
                            {
                                "clip_uid": "VID_01__T01__M1",
                                "posicion": "inicio",
                                "t_inicio": 1.0,
                                "t_fin": 6.0,
                                "archivo_clip": "VID_01__T01__M1.mp3",
                            }
                        ],
                    }
                ],
            }
        ],
    }
    manifest["sha256_manifest"] = sha256_manifest_canonico(manifest)

    anot, tiempos = crear_estado_inicial(manifest)
    acumular_tiempo_video(tiempos, "VID_01", 1200.0, tope_s=900.0)
    assert tiempos["VID_01"] == 900.0

    anot["VID_01__T01"]["etiqueta"] = "candidato"
    ok, _ = validar_tag_para_completar(manifest["videos"][0]["tags"][0], anot["VID_01__T01"])
    assert ok is True
    anot["VID_01__T01"]["completado"] = True
    assert video_esta_completo(manifest["videos"][0], anot) is True

    prog = calcular_progreso(manifest, anot)
    assert prog == {"total_videos": 1, "videos_completos": 1, "total_tags": 1, "tags_anotados": 1}

    payload = construir_payload_exportacion(manifest, "jd", anot, tiempos)
    anot2, tiempos2 = crear_estado_inicial(manifest)
    merged, t_merged, usr = importar_y_fusionar_anotacion(payload, manifest, anot2, tiempos2)
    assert merged["VID_01__T01"]["completado"] is True
    assert t_merged["VID_01"] == 900.0
    assert usr == "jd"

    # Hash distinto debe rechazarse
    payload["sha256_manifest"] = "0" * 64
    with pytest.raises(EsquemaInvalidoError):
        importar_y_fusionar_anotacion(payload, manifest, anot2, tiempos2)


def test_streamlit_app_respeta_ceguera_anti_sesgo() -> None:
    src = (_ETAPA_DIR / "app" / "streamlit_app.py").read_text(encoding="utf-8")
    for campo_prohibido in (
        "pred_speaker_name",
        "pred_es_candidato",
        "speaker_tag",
        "criterio_seleccion",
        "riesgos_detectados",
    ):
        assert campo_prohibido not in src
