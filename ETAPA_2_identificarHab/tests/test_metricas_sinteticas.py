"""Pruebas sinteticas de metricas, causas raiz, bootstrap y reporte para Etapa 2."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import sys

_ETAPA_DIR = Path(__file__).resolve().parents[1]
if str(_ETAPA_DIR) not in sys.path:
    sys.path.insert(0, str(_ETAPA_DIR))

from core.hashes import sha256_archivo, sha256_manifest_canonico
from metricas.calcular_metricas import main as main_metricas
from metricas.calculo_identidad import fraccion_candidato_tag, metricas_desde_confusion
from metricas.causa_raiz import clasificar_causa_raiz
from reporte.generar_reporte import main as main_reporte


def test_causas_raiz_todas_las_categorias() -> None:
    assert (
        clasificar_causa_raiz(
            {"pred_es_candidato": 0, "speaker_tag": "SPEAKER_02", "pred_speaker_name": "SPEAKER_02", "first_block_idx": 75},
            "candidato",
            "3_carlosal",
            "Carlos Álvarez",
        )
        == "corte_head60"
    )
    assert (
        clasificar_causa_raiz(
            {"pred_es_candidato": 0, "speaker_tag": "SPEAKER_02", "pred_speaker_name": "SPEAKER_02", "first_block_idx": 12},
            "candidato",
            "3_carlosal",
            "Carlos Álvarez",
        )
        == "omision_llm_mapping"
    )
    assert (
        clasificar_causa_raiz(
            {"pred_es_candidato": 0, "speaker_tag": "SPEAKER_02", "pred_speaker_name": "Candidato Chau", "first_block_idx": 5},
            "candidato",
            "4_chau",
            "Alfonso López Chau",
        )
        == "fallo_normalizacion_fn"
    )
    assert (
        clasificar_causa_raiz(
            {"pred_es_candidato": 0, "speaker_tag": "SPEAKER_02", "pred_speaker_name": "Periodista", "first_block_idx": 5},
            "candidato",
            "4_chau",
            "Alfonso López Chau",
        )
        == "error_llm_identidad_fn"
    )
    assert (
        clasificar_causa_raiz(
            {"pred_es_candidato": 1, "speaker_tag": "SPEAKER_03", "pred_speaker_name": "Lopez Aliaga", "first_block_idx": 2},
            "otro",
            "4_chau",
            "Alfonso López Chau",
        )
        == "falso_positivo_normalizacion"
    )
    assert (
        clasificar_causa_raiz(
            {"pred_es_candidato": 1, "speaker_tag": "SPEAKER_03", "pred_speaker_name": "Alfonso López Chau", "first_block_idx": 2},
            "otro",
            "4_chau",
            "Alfonso López Chau",
        )
        == "falso_positivo_llm"
    )
    assert (
        clasificar_causa_raiz(
            {"pred_es_candidato": 1, "speaker_tag": "SPEAKER_01", "pred_speaker_name": "Keiko", "first_block_idx": 1},
            "mixto",
            "1_keiko",
            "Keiko Fujimori",
        )
        == "impureza_diarizacion"
    )


def test_fraccion_mixto_y_metricas_confusion() -> None:
    tag_meta = {
        "pred_es_candidato": 1,
        "microclips": [{"clip_uid": "M1"}, {"clip_uid": "M2"}, {"clip_uid": "M3"}],
    }
    anot = {
        "etiqueta": "mixto",
        "microclips_es_candidato": {"M1": True, "M2": True, "M3": False},
    }
    assert round(fraccion_candidato_tag(tag_meta, anot, "fraccional") or 0.0, 4) == round(2 / 3, 4)
    assert fraccion_candidato_tag(tag_meta, anot, "optimista") == 1.0
    assert fraccion_candidato_tag(tag_meta, anot, "estricto") == 0.0

    # Si mezcla interna ocurre en todos los clips (todos False o todos True), fraccional -> 0.5
    anot_blank = {"etiqueta": "mixto", "microclips_es_candidato": {"M1": False, "M2": False, "M3": False}}
    anot_all = {"etiqueta": "mixto", "microclips_es_candidato": {"M1": True, "M2": True, "M3": True}}
    assert fraccion_candidato_tag(tag_meta, anot_blank, "fraccional") == 0.5
    assert fraccion_candidato_tag(tag_meta, anot_all, "fraccional") == 0.5

    m = metricas_desde_confusion(tp=800.0, fp=200.0, fn=100.0, tn=900.0)
    assert m["precision"] == 0.8
    assert round(m["recall"] or 0.0, 4) == round(8 / 9, 4)
    assert m["exactitud"] == 0.85


def test_pipeline_metricas_y_reporte_completo(tmp_path: Path) -> None:
    repo = tmp_path / "CodeCursos"
    (repo / "Resultados" / "Consolidado").mkdir(parents=True)
    (repo / "Resultados" / "Diario").mkdir(parents=True)
    (repo / "Resultados" / "Audios").mkdir(parents=True)

    csv_path = repo / "Resultados" / "Consolidado" / "1_1_keiko.csv"
    with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["ID_Intervencion", "Start", "End", "Speaker_Tag", "Speaker_Name", "Contexto_Evento", "Text", "Es_Candidato"])
        w.writerow([0, 0.0, 10.0, "SPEAKER_01", "Keiko Fujimori", "Ctx", "uno dos tres cuatro cinco seis siete ocho nueve diez", 1])
        w.writerow([1, 12.0, 20.0, "SPEAKER_02", "Periodista", "Ctx", "pregunta uno dos tres cuatro cinco seis siete ocho nueve diez", 0])

    json_path = repo / "Resultados" / "Diario" / "1_1_keiko.json"
    json_path.write_text('{"segments": []}', encoding="utf-8")
    wav_path = repo / "Resultados" / "Audios" / "1_1_keiko.wav"
    wav_path.write_bytes(b"RIFF0000")

    manifest = {
        "version_esquema": "1.0",
        "fase": "piloto",
        "semilla": 20261201,
        "repositorio_fuente": str(repo),
        "parametros": {},
        "resumen_muestra": {"total_videos": 1, "bloque_b": 1, "bloque_a": 0, "total_tags_elegibles": 2, "total_microclips": 2},
        "videos": [
            {
                "video_uid": "VID_01",
                "orden_anotacion": 1,
                "stem": "1_1_keiko",
                "video_id": 1,
                "candidato_id": "1_keiko",
                "candidato_nombre": "Keiko Fujimori",
                "estrato": "B",
                "criterio_seleccion": "aleatorio",
                "riesgos_detectados": [],
                "csv_relpath": "Resultados/Consolidado/1_1_keiko.csv",
                "json_relpath": "Resultados/Diario/1_1_keiko.json",
                "wav_relpath": "Resultados/Audios/1_1_keiko.wav",
                "sha256_csv": sha256_archivo(csv_path),
                "sha256_json": sha256_archivo(json_path),
                "sha256_wav": sha256_archivo(wav_path),
                "duracion_audio_s": 25.0,
                "n_intervenciones_total": 2,
                "n_tags_elegibles": 2,
                "tags": [
                    {
                        "tag_uid": "VID_01__T01",
                        "alias_ui": "Hablante 1",
                        "speaker_tag": "SPEAKER_01",
                        "n_interv_total": 1,
                        "n_interv_ge10": 1,
                        "palabras_total": 10,
                        "palabras_ge10": 10,
                        "first_block_idx": 0,
                        "pred_speaker_name": "Keiko Fujimori",
                        "pred_es_candidato": 1,
                        "microclips": [
                            {"clip_uid": "VID_01__T01__M1", "posicion": "inicio", "t_inicio": 0.0, "t_fin": 10.0, "archivo_clip": "VID_01__T01__M1.mp3"}
                        ],
                    },
                    {
                        "tag_uid": "VID_01__T02",
                        "alias_ui": "Hablante 2",
                        "speaker_tag": "SPEAKER_02",
                        "n_interv_total": 1,
                        "n_interv_ge10": 1,
                        "palabras_total": 11,
                        "palabras_ge10": 11,
                        "first_block_idx": 1,
                        "pred_speaker_name": "Periodista",
                        "pred_es_candidato": 0,
                        "microclips": [
                            {"clip_uid": "VID_01__T02__M1", "posicion": "inicio", "t_inicio": 12.0, "t_fin": 20.0, "archivo_clip": "VID_01__T02__M1.mp3"}
                        ],
                    },
                ],
            }
        ],
    }
    manifest["sha256_manifest"] = sha256_manifest_canonico(manifest)
    ruta_man = tmp_path / "manifest.json"
    ruta_man.write_text(json.dumps(manifest), encoding="utf-8")

    anot = {
        "version_esquema": "1.0",
        "version_guia": "1.0",
        "version_app": "1.0",
        "sha256_manifest": manifest["sha256_manifest"],
        "anotador": "jd",
        "videos_tiempo_seg": {"VID_01": 45.0},
        "anotaciones": {
            "VID_01__T01": {
                "etiqueta": "candidato",
                "microclips_es_candidato": {"VID_01__T01__M1": True},
                "motivo_no_determinable": "",
                "notas": "",
                "completado": True,
            },
            "VID_01__T02": {
                "etiqueta": "otro",
                "microclips_es_candidato": {"VID_01__T02__M1": False},
                "motivo_no_determinable": "",
                "notas": "",
                "completado": True,
            },
        },
    }
    ruta_anot = tmp_path / "anot.json"
    ruta_anot.write_text(json.dumps(anot), encoding="utf-8")

    out_tags = tmp_path / "tags.csv"
    out_vids = tmp_path / "videos.csv"
    out_res = tmp_path / "resumen.json"
    out_rep = tmp_path / "informe.md"

    rc1 = main_metricas(
        [
            "--manifest",
            str(ruta_man),
            "--anotacion",
            str(ruta_anot),
            "--salida-tags-csv",
            str(out_tags),
            "--salida-videos-csv",
            str(out_vids),
            "--salida-json",
            str(out_res),
            "--n-bootstrap",
            "100",
        ]
    )
    assert rc1 == 0
    res_data = json.loads(out_res.read_text(encoding="utf-8"))
    assert res_data["capa_b_metricas"]["combinado"]["palabras_ge10"]["f1"] == 1.0

    rc2 = main_reporte(
        [
            "--resumen",
            str(out_res),
            "--tags-csv",
            str(out_tags),
            "--videos-csv",
            str(out_vids),
            "--salida",
            str(out_rep),
        ]
    )
    assert rc2 == 0
    rep_txt = out_rep.read_text(encoding="utf-8")
    assert "Informe de Validacion" in rep_txt
    assert "Precision [IC 95 %]" in rep_txt
    assert "Recall [IC 95 %]" in rep_txt
    assert "F1 [IC 95 %]" in rep_txt
    assert "Desglose de causas raiz" in rep_txt
    assert "Casos criticos" in rep_txt
    assert "Resumen censal" in rep_txt
    for excluido in ("Bloque B", "Bloque A", "Combinado", "Palabras (>=10)", "Exactitud", "optimista", "estricto", "Sensibilidad"):
        assert excluido not in rep_txt
