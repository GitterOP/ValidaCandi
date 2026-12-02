"""Pruebas unitarias de esquemas, hashes SHA-256 y carga ZIP para Etapa 2."""

from __future__ import annotations

import copy
import io
from pathlib import Path
import sys
import zipfile

import pytest

_ETAPA_DIR = Path(__file__).resolve().parents[1]
if str(_ETAPA_DIR) not in sys.path:
    sys.path.insert(0, str(_ETAPA_DIR))

from app.cargador_clips import (
    autodetectar_manifest_desde_zip,
    extraer_zip_y_verificar,
)
from core.hashes import sha256_bytes, sha256_manifest_canonico
from core.validacion_esquemas import (
    EsquemaInvalidoError,
    validar_anotacion,
    validar_manifest,
)


def _manifest_sintetico() -> dict:
    m = {
        "version_esquema": "1.0",
        "fase": "piloto",
        "fecha_generacion": "2026-12-01T20:00:00Z",
        "semilla": 20261201,
        "repositorio_fuente": "/tmp/fake",
        "parametros": {"min_palabras_intervencion": 10},
        "resumen_muestra": {"total_videos": 1, "bloque_b": 1, "bloque_a": 0, "total_tags_elegibles": 1, "total_microclips": 2},
        "videos": [
            {
                "video_uid": "VID_01",
                "orden_anotacion": 1,
                "stem": "1_1_keiko",
                "video_id": 1,
                "candidato_id": "1_keiko",
                "candidato_nombre": "Keiko Fujimori",
                "estrato": "B",
                "criterio_seleccion": "aleatorio_simple_sin_reemplazo",
                "riesgos_detectados": [],
                "csv_relpath": "Resultados/Consolidado/1_1_keiko.csv",
                "json_relpath": "Resultados/Diario/1_1_keiko.json",
                "wav_relpath": "Resultados/Audios/1_1_keiko.wav",
                "sha256_csv": "a" * 64,
                "sha256_json": "b" * 64,
                "sha256_wav": "c" * 64,
                "duracion_audio_s": 120.0,
                "n_intervenciones_total": 4,
                "n_tags_elegibles": 1,
                "tags": [
                    {
                        "tag_uid": "VID_01__T01",
                        "alias_ui": "Hablante 1",
                        "speaker_tag": "SPEAKER_01",
                        "n_interv_total": 2,
                        "n_interv_ge10": 2,
                        "palabras_total": 40,
                        "palabras_ge10": 40,
                        "first_block_idx": 1,
                        "pred_speaker_name": "Keiko Fujimori",
                        "pred_es_candidato": 1,
                        "microclips": [
                            {
                                "clip_uid": "VID_01__T01__M1",
                                "posicion": "inicio",
                                "id_intervencion": 1,
                                "t_inicio": 10.0,
                                "t_fin": 20.0,
                                "duracion": 10.0,
                                "texto_clip": "Texto uno.",
                                "archivo_clip": "VID_01__T01__M1.mp3",
                                "sha256_clip": None,
                            },
                            {
                                "clip_uid": "VID_01__T01__M2",
                                "posicion": "fin",
                                "id_intervencion": 3,
                                "t_inicio": 50.0,
                                "t_fin": 60.0,
                                "duracion": 10.0,
                                "texto_clip": "Texto dos.",
                                "archivo_clip": "VID_01__T01__M2.mp3",
                                "sha256_clip": None,
                            },
                        ],
                    }
                ],
            }
        ],
    }
    m["sha256_manifest"] = sha256_manifest_canonico(m)
    return m


def test_hash_canonico_invariante_a_sha256_clip() -> None:
    m1 = _manifest_sintetico()
    m2 = copy.deepcopy(m1)
    m2["videos"][0]["tags"][0]["microclips"][0]["sha256_clip"] = "1" * 64
    m2["videos"][0]["tags"][0]["microclips"][1]["sha256_clip"] = "2" * 64
    assert sha256_manifest_canonico(m1) == sha256_manifest_canonico(m2)
    validar_manifest(m2, verificar_hash=True)


def test_validacion_anotacion_mixto_y_no_determinable() -> None:
    m = _manifest_sintetico()
    base = {
        "version_esquema": "1.0",
        "sha256_manifest": m["sha256_manifest"],
        "anotador": "jd",
        "anotaciones": {
            "VID_01__T01": {
                "etiqueta": "mixto",
                "microclips_es_candidato": {
                    "VID_01__T01__M1": True,
                    "VID_01__T01__M2": False,
                },
                "motivo_no_determinable": "",
                "notas": "",
                "completado": True,
            }
        },
    }
    validar_anotacion(base, manifest=m, exigir_completo=True)

    # Mixto valido incluso si todos son True o todos False (mezcla interna en todos los clips)
    mixto_todos_true = copy.deepcopy(base)
    mixto_todos_true["anotaciones"]["VID_01__T01"]["microclips_es_candidato"]["VID_01__T01__M2"] = True
    validar_anotacion(mixto_todos_true, manifest=m, exigir_completo=True)

    mixto_todos_false = copy.deepcopy(base)
    mixto_todos_false["anotaciones"]["VID_01__T01"]["microclips_es_candidato"]["VID_01__T01__M1"] = False
    validar_anotacion(mixto_todos_false, manifest=m, exigir_completo=True)

    # Mixto invalido si faltan llaves de clip_uid respecto al manifest
    inval_mixto = copy.deepcopy(base)
    inval_mixto["anotaciones"]["VID_01__T01"]["microclips_es_candidato"] = {"OTRO": True}
    with pytest.raises(EsquemaInvalidoError):
        validar_anotacion(inval_mixto, manifest=m, exigir_completo=True)

    # no_determinable con motivo 'otro' exige nota
    inval_nd = copy.deepcopy(base)
    inval_nd["anotaciones"]["VID_01__T01"] = {
        "etiqueta": "no_determinable",
        "microclips_es_candidato": {},
        "motivo_no_determinable": "otro",
        "notas": "",
        "completado": True,
    }
    with pytest.raises(EsquemaInvalidoError):
        validar_anotacion(inval_nd, manifest=m, exigir_completo=True)


def test_zip_autodeteccion_y_verificacion_sha256(tmp_path: Path) -> None:
    m = _manifest_sintetico()
    b1 = b"mp3-falso-uno"
    b2 = b"mp3-falso-dos"
    m["videos"][0]["tags"][0]["microclips"][0]["sha256_clip"] = sha256_bytes(b1)
    m["videos"][0]["tags"][0]["microclips"][1]["sha256_clip"] = sha256_bytes(b2)

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("VID_01__T01__M1.mp3", b1)
        zf.writestr("VID_01__T01__M2.mp3", b2)
    zip_bytes = buf.getvalue()

    detectado = autodetectar_manifest_desde_zip(zip_bytes, [m])
    assert detectado is not None
    assert detectado["sha256_manifest"] == m["sha256_manifest"]

    ok, errs = extraer_zip_y_verificar(zip_bytes, m, tmp_path / "clips")
    assert ok is True
    assert errs == []

    # Corromper uno de los MP3 en disco y verificar rechazo
    (tmp_path / "clips" / "VID_01__T01__M1.mp3").write_bytes(b"corrupto")
    ok2, errs2 = extraer_zip_y_verificar(b"no-es-zip", m, tmp_path / "clips")
    assert ok2 is False
    assert errs2


def test_referencias_voz_en_manifest_y_zip(tmp_path: Path) -> None:
    m = _manifest_sintetico()
    m["referencias_voz"] = {
        "1_keiko": {
            "externo": {
                "archivo_clip": "ref_ext_1_keiko.mp3",
                "duracion": 12.0,
                "fuente_etiqueta": "Externo (YouTube)",
                "sha256_clip": None,
            },
            "local": {
                "archivo_clip": "ref_loc_1_keiko.mp3",
                "duracion": 12.0,
                "fuente_etiqueta": "Local (entrevista fuera del piloto)",
                "sha256_clip": None,
            },
        }
    }
    m["sha256_manifest"] = sha256_manifest_canonico(m)

    b1 = b"mp3-uno"
    b2 = b"mp3-dos"
    b_ext = b"mp3-ref-ext"
    b_loc = b"mp3-ref-loc"
    m["videos"][0]["tags"][0]["microclips"][0]["sha256_clip"] = sha256_bytes(b1)
    m["videos"][0]["tags"][0]["microclips"][1]["sha256_clip"] = sha256_bytes(b2)
    m["referencias_voz"]["1_keiko"]["externo"]["sha256_clip"] = sha256_bytes(b_ext)
    m["referencias_voz"]["1_keiko"]["local"]["sha256_clip"] = sha256_bytes(b_loc)

    # sha256_manifest debe seguir siendo valido aunque se rellenen los sha256_clip de referencias
    validar_manifest(m, verificar_hash=True)

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("VID_01__T01__M1.mp3", b1)
        zf.writestr("VID_01__T01__M2.mp3", b2)
        zf.writestr("ref_ext_1_keiko.mp3", b_ext)
        zf.writestr("ref_loc_1_keiko.mp3", b_loc)

    ok, errs = extraer_zip_y_verificar(buf.getvalue(), m, tmp_path / "clips_ref")
    assert ok is True
    assert errs == []
