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


def test_fase_ampliacion_esquema_y_autodeteccion_zip(tmp_path: Path) -> None:
    import io
    import json
    import zipfile
    from app.cargador_clips import autodetectar_manifest_desde_zip, descubrir_manifests_disponibles
    from core.hashes import sha256_bytes
    from core.validacion_esquemas import validar_manifest

    def _crear_m(fase: str, video_uid: str, stem: str, audio_bytes: bytes) -> dict:
        clip_uid = f"{video_uid}__T01__M1"
        m = {
            "version_esquema": "1.0",
            "fase": fase,
            "semilla": 20261201,
            "parametros": {},
            "resumen_muestra": {"total_videos": 1, "bloque_b": 1, "bloque_a": 0, "total_tags_elegibles": 1, "total_microclips": 1},
            "videos": [
                {
                    "video_uid": video_uid,
                    "orden_anotacion": 1,
                    "stem": stem,
                    "candidato_id": "1_keiko",
                    "candidato_nombre": "Keiko Fujimori",
                    "estrato": "B",
                    "tags": [
                        {
                            "tag_uid": f"{video_uid}__T01",
                            "alias_ui": "Hablante 1",
                            "speaker_tag": "SPEAKER_01",
                            "n_interv_ge10": 1,
                            "palabras_ge10": 15,
                            "pred_speaker_name": "Keiko Fujimori",
                            "pred_es_candidato": 1,
                            "microclips": [
                                {
                                    "clip_uid": clip_uid,
                                    "posicion": "inicio",
                                    "t_inicio": 1.0,
                                    "t_fin": 6.0,
                                    "archivo_clip": f"{clip_uid}.mp3",
                                    "sha256_clip": sha256_bytes(audio_bytes),
                                }
                            ],
                        }
                    ],
                }
            ],
        }
        m["sha256_manifest"] = sha256_manifest_canonico(m)
        return m

    m_pil = _crear_m("piloto", "VID_01", "1_1_keiko", b"audio-piloto")
    m_amp = _crear_m("ampliacion", "VID_17", "3_1_keiko", b"audio-ampliacion")
    validar_manifest(m_amp, verificar_hash=True)

    (tmp_path / "manifest_piloto.json").write_text(json.dumps(m_pil), encoding="utf-8")
    (tmp_path / "manifest_ampliacion.json").write_text(json.dumps(m_amp), encoding="utf-8")

    disponibles = descubrir_manifests_disponibles(tmp_path)
    assert [m["fase"] for m in disponibles] == ["piloto", "ampliacion"]

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("VID_17__T01__M1.mp3", b"audio-ampliacion")

    detectado = autodetectar_manifest_desde_zip(buf.getvalue(), disponibles)
    assert detectado is not None
    assert detectado["fase"] == "ampliacion"
    assert detectado["sha256_manifest"] == m_amp["sha256_manifest"]


def test_streamlit_cambio_automatico_lote_al_subir_zip_en_cloud(tmp_path: Path) -> None:
    import io
    import zipfile
    from unittest.mock import patch
    import streamlit as st
    from streamlit.testing.v1 import AppTest
    import app.cargador_clips as cc
    from core.hashes import sha256_bytes

    def _crear_m(fase: str, video_uid: str, stem: str, audio_bytes: bytes) -> dict:
        clip_uid = f"{video_uid}__T01__M1"
        m = {
            "version_esquema": "1.0",
            "fase": fase,
            "semilla": 20261201,
            "parametros": {},
            "resumen_muestra": {"total_videos": 1, "bloque_b": 1, "bloque_a": 0, "total_tags_elegibles": 1, "total_microclips": 1},
            "videos": [
                {
                    "video_uid": video_uid,
                    "orden_anotacion": 1,
                    "stem": stem,
                    "candidato_id": "1_keiko",
                    "candidato_nombre": "Keiko Fujimori",
                    "estrato": "B",
                    "n_tags_elegibles": 1,
                    "tags": [
                        {
                            "tag_uid": f"{video_uid}__T01",
                            "alias_ui": "Hablante 1",
                            "speaker_tag": "SPEAKER_01",
                            "n_interv_ge10": 1,
                            "palabras_ge10": 15,
                            "pred_speaker_name": "Keiko Fujimori",
                            "pred_es_candidato": 1,
                            "microclips": [
                                {
                                    "clip_uid": clip_uid,
                                    "posicion": "inicio",
                                    "t_inicio": 1.0,
                                    "t_fin": 6.0,
                                    "duracion": 5.0,
                                    "archivo_clip": f"{clip_uid}.mp3",
                                    "sha256_clip": sha256_bytes(audio_bytes),
                                }
                            ],
                        }
                    ],
                }
            ],
        }
        m["sha256_manifest"] = sha256_manifest_canonico(m)
        return m

    m_pil = _crear_m("piloto", "VID_01", "1_1_keiko", b"audio-piloto")
    m_amp = _crear_m("ampliacion", "VID_17", "3_1_keiko", b"audio-ampliacion")

    buf_amp = io.BytesIO()
    with zipfile.ZipFile(buf_amp, "w") as zf:
        zf.writestr("VID_17__T01__M1.mp3", b"audio-ampliacion")
    zip_bytes = buf_amp.getvalue()

    class _FakeZip:
        def __init__(self, name: str, data: bytes) -> None:
            self.name = name
            self._data = data
            self.size = len(data)

        def getvalue(self) -> bytes:
            return self._data

    tmp_root = tmp_path / "cloud_tmp"
    tmp_root.mkdir()
    no_local = tmp_path / "sin_clips_locales"

    st.cache_resource.clear()
    with (
        patch.object(cc, "DIR_CLIPS_LOCAL_DEFAULT", no_local),
        patch.object(cc, "descubrir_manifests_disponibles", return_value=[m_pil, m_amp]),
        patch("tempfile.gettempdir", return_value=str(tmp_root)),
    ):
        at = AppTest.from_file(str(_ETAPA_DIR / "app" / "streamlit_app.py"))
        at.run(timeout=15)
        assert not at.exception
        assert at.sidebar.selectbox[0].value == m_pil["sha256_manifest"]
        assert any("Sube el paquete ZIP" in w.value for w in at.sidebar.warning)

        fake_zip = _FakeZip("clips_ampliacion.zip", zip_bytes)
        with patch("streamlit.file_uploader", return_value=fake_zip):
            at.run(timeout=15)
        assert not at.exception
        assert at.sidebar.selectbox[0].value == m_amp["sha256_manifest"]
        assert any("Micro-clips verificados" in s.value for s in at.sidebar.success)
        assert any("VID_17" in h.value for h in at.subheader)
    st.cache_resource.clear()
