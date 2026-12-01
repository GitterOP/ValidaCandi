"""CLI principal para calculo de metricas de Etapa 2 (Capa A + Capa B + Bootstrap)."""

from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from typing import Any

_ETAPA_DIR = Path(__file__).resolve().parents[1]
if str(_ETAPA_DIR) not in sys.path:
    sys.path.insert(0, str(_ETAPA_DIR))

from core.hashes import sha256_archivo
from core.validacion_esquemas import EsquemaInvalidoError, validar_anotacion, validar_manifest
from metricas.calculo_identidad import calcular_confusion_tag, fraccion_candidato_tag, metricas_desde_confusion
from metricas.capa_a import calcular_capa_a_censal
from metricas.causa_raiz import clasificar_causa_raiz
from metricas.inferencia import proyectar_esfuerzo_censo, resumen_grupo_con_bootstrap


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Calcula metricas de identificacion de hablantes (Etapa 2)."
    )
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--anotacion", type=Path, required=True)
    parser.add_argument("--repo-fuente", type=Path, default=None)
    parser.add_argument(
        "--salida-tags-csv",
        type=Path,
        default=_ETAPA_DIR / "metricas" / "resultados_piloto_tags.csv",
    )
    parser.add_argument(
        "--salida-videos-csv",
        type=Path,
        default=_ETAPA_DIR / "metricas" / "resultados_piloto_videos.csv",
    )
    parser.add_argument(
        "--salida-json",
        type=Path,
        default=_ETAPA_DIR / "metricas" / "resumen_piloto.json",
    )
    parser.add_argument("--semilla-bootstrap", type=int, default=20261201)
    parser.add_argument("--n-bootstrap", type=int, default=10000)
    parser.add_argument("--permitir-incompleto", action="store_true")
    parser.add_argument("--permitir-obsoletos", action="store_true")
    return parser.parse_args(argv)


def _verificar_fuentes_manifest(manifest: dict[str, Any], repo_fuente: Path) -> list[str]:
    errores: list[str] = []
    for video in manifest["videos"]:
        for key_rel, key_sha in (
            ("csv_relpath", "sha256_csv"),
            ("json_relpath", "sha256_json"),
            ("wav_relpath", "sha256_wav"),
        ):
            rel = video.get(key_rel)
            esp = video.get(key_sha)
            if not rel or not esp:
                continue
            ruta = repo_fuente / rel
            if not ruta.is_file():
                errores.append(f"Falta archivo fuente: {ruta}")
                continue
            act = sha256_archivo(ruta)
            if act != esp:
                errores.append(f"Hash cambiado en {rel}")
    return errores


def ejecutar_calculo(args: argparse.Namespace) -> int:
    if not args.manifest.is_file() or not args.anotacion.is_file():
        print("ERROR: No existe el archivo --manifest o --anotacion.")
        return 1

    try:
        with args.manifest.open("r", encoding="utf-8") as fh:
            manifest = json.load(fh)
        validar_manifest(manifest, verificar_hash=True)

        with args.anotacion.open("r", encoding="utf-8") as fh:
            anotacion = json.load(fh)
        validar_anotacion(anotacion, manifest=manifest, exigir_completo=False)
    except (json.JSONDecodeError, EsquemaInvalidoError) as exc:
        print(f"ERROR de esquema/trazabilidad: {exc}")
        return 1

    anot_map = anotacion.get("anotaciones", {})
    pendientes = [
        tag["tag_uid"]
        for video in manifest["videos"]
        for tag in video["tags"]
        if not bool(anot_map.get(tag["tag_uid"], {}).get("completado", False))
    ]
    parcial = len(pendientes) > 0
    if parcial and not args.permitir_incompleto:
        print(f"ERROR: Existen {len(pendientes)} tags pendientes. Use --permitir-incompleto para corrida parcial.")
        return 2

    repo_fuente = Path(args.repo_fuente or manifest["repositorio_fuente"])
    err_fuentes = _verificar_fuentes_manifest(manifest, repo_fuente)
    fuentes_ok = len(err_fuentes) == 0
    if not fuentes_ok and not args.permitir_obsoletos:
        print(f"ERROR de integridad en fuentes: {err_fuentes[0]}")
        return 1

    capa_a = calcular_capa_a_censal(repo_fuente)
    tiempos_video = anotacion.get("videos_tiempo_seg", {})

    filas_tags: list[dict[str, Any]] = []
    filas_videos: list[dict[str, Any]] = []
    causas_raiz: dict[str, dict[str, Any]] = defaultdict(lambda: {"n_tags": 0, "palabras_ge10": 0})

    for video in manifest["videos"]:
        vuid = video["video_uid"]
        tp_v = fp_v = fn_v = tn_v = 0.0
        pal_ge10_v = 0
        tags_eval_v = 0
        tags_erroneos_v = 0
        tags_mixtos_v = 0

        for tag in video["tags"]:
            tuid = tag["tag_uid"]
            anot_tag = anot_map.get(tuid, {})
            if not bool(anot_tag.get("completado", False)):
                continue

            gold_et = str(anot_tag.get("etiqueta") or "")
            frac_frac = fraccion_candidato_tag(tag, anot_tag, modo_mixto="fraccional")
            frac_opt = fraccion_candidato_tag(tag, anot_tag, modo_mixto="optimista")
            frac_est = fraccion_candidato_tag(tag, anot_tag, modo_mixto="estricto")

            causa = clasificar_causa_raiz(
                tag_meta=tag,
                gold_etiqueta=gold_et,
                candidato_id=video["candidato_id"],
                candidato_nombre=video["candidato_nombre"],
            )
            causas_raiz[causa]["n_tags"] += 1
            causas_raiz[causa]["palabras_ge10"] += int(tag["palabras_ge10"])

            if frac_frac is not None:
                tp_p, fp_p, fn_p, tn_p = calcular_confusion_tag(
                    tag["pred_es_candidato"], frac_frac, float(tag["palabras_ge10"])
                )
                acierto = (
                    1.0
                    if (
                        (tag["pred_es_candidato"] == 1 and gold_et == "candidato")
                        or (tag["pred_es_candidato"] == 0 and gold_et == "otro")
                    )
                    else (frac_frac if tag["pred_es_candidato"] == 1 else (1.0 - frac_frac))
                )
                tp_v += tp_p
                fp_v += fp_p
                fn_v += fn_p
                tn_v += tn_p
                pal_ge10_v += int(tag["palabras_ge10"])
                tags_eval_v += 1
                if gold_et == "mixto":
                    tags_mixtos_v += 1
                if acierto < 0.9999:
                    tags_erroneos_v += 1
            else:
                tp_p = fp_p = fn_p = tn_p = 0.0
                acierto = None

            filas_tags.append(
                {
                    "video_uid": vuid,
                    "tag_uid": tuid,
                    "stem": video["stem"],
                    "candidato_id": video["candidato_id"],
                    "estrato": video["estrato"],
                    "speaker_tag": tag["speaker_tag"],
                    "n_interv_total": tag["n_interv_total"],
                    "n_interv_ge10": tag["n_interv_ge10"],
                    "palabras_total": tag["palabras_total"],
                    "palabras_ge10": tag["palabras_ge10"],
                    "first_block_idx": tag["first_block_idx"],
                    "pred_speaker_name": tag["pred_speaker_name"],
                    "pred_es_candidato": tag["pred_es_candidato"],
                    "gold_etiqueta": gold_et,
                    "fraccion_gold_candidato": round(frac_frac, 4) if frac_frac is not None else "",
                    "motivo_no_determinable": anot_tag.get("motivo_no_determinable", ""),
                    "tp_palabras": round(tp_p, 2),
                    "fp_palabras": round(fp_p, 2),
                    "fn_palabras": round(fn_p, 2),
                    "tn_palabras": round(tn_p, 2),
                    "acierto_tag": round(acierto, 4) if acierto is not None else "",
                    "causa_raiz": causa,
                    "notas": str(anot_tag.get("notas") or ""),
                    "fraccion_map": {
                        "fraccional": frac_frac,
                        "optimista": frac_opt,
                        "estricto": frac_est,
                    },
                }
            )

        if tags_eval_v > 0 or any(r["video_uid"] == vuid for r in filas_tags):
            met_v = metricas_desde_confusion(tp_v, fp_v, fn_v, tn_v)
            filas_videos.append(
                {
                    "video_uid": vuid,
                    "stem": video["stem"],
                    "candidato_id": video["candidato_id"],
                    "estrato": video["estrato"],
                    "criterio_seleccion": video["criterio_seleccion"],
                    "n_tags_elegibles": video["n_tags_elegibles"],
                    "palabras_ge10_total": pal_ge10_v,
                    "tp_palabras": round(tp_v, 2),
                    "fp_palabras": round(fp_v, 2),
                    "fn_palabras": round(fn_v, 2),
                    "tn_palabras": round(tn_v, 2),
                    "precision_palabras": met_v["precision"] if met_v["precision"] is not None else "",
                    "recall_palabras": met_v["recall"] if met_v["recall"] is not None else "",
                    "f1_palabras": met_v["f1"] if met_v["f1"] is not None else "",
                    "tags_erroneos": tags_erroneos_v,
                    "tags_mixtos": tags_mixtos_v,
                    "video_perfecto": tags_erroneos_v == 0,
                    "error_severo_500w": (fp_v >= 500.0) or (fn_v >= 500.0),
                    "tiempo_anotacion_seg": round(float(tiempos_video.get(vuid, 0.0)), 2),
                }
            )

    # Escribir CSVs
    args.salida_tags_csv.parent.mkdir(parents=True, exist_ok=True)
    cols_tags = [
        "video_uid",
        "tag_uid",
        "stem",
        "candidato_id",
        "estrato",
        "speaker_tag",
        "n_interv_total",
        "n_interv_ge10",
        "palabras_total",
        "palabras_ge10",
        "first_block_idx",
        "pred_speaker_name",
        "pred_es_candidato",
        "gold_etiqueta",
        "fraccion_gold_candidato",
        "motivo_no_determinable",
        "tp_palabras",
        "fp_palabras",
        "fn_palabras",
        "tn_palabras",
        "acierto_tag",
        "causa_raiz",
        "notas",
    ]
    with args.salida_tags_csv.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=cols_tags)
        writer.writeheader()
        for row in filas_tags:
            writer.writerow({k: row[k] for k in cols_tags})

    args.salida_videos_csv.parent.mkdir(parents=True, exist_ok=True)
    cols_videos = [
        "video_uid",
        "stem",
        "candidato_id",
        "estrato",
        "criterio_seleccion",
        "n_tags_elegibles",
        "palabras_ge10_total",
        "tp_palabras",
        "fp_palabras",
        "fn_palabras",
        "tn_palabras",
        "precision_palabras",
        "recall_palabras",
        "f1_palabras",
        "tags_erroneos",
        "tags_mixtos",
        "video_perfecto",
        "error_severo_500w",
        "tiempo_anotacion_seg",
    ]
    with args.salida_videos_csv.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=cols_videos)
        writer.writeheader()
        for row in filas_videos:
            writer.writerow(row)

    # Resumen por estrato
    tags_b = [r for r in filas_tags if r["estrato"] == "B"]
    vids_b = [v for v in filas_videos if v["estrato"] == "B"]
    tags_a = [r for r in filas_tags if r["estrato"] == "A"]
    vids_a = [v for v in filas_videos if v["estrato"] == "A"]

    capa_b: dict[str, Any] = {
        "combinado": resumen_grupo_con_bootstrap(
            filas_tags, filas_videos, n_bootstrap=args.n_bootstrap, semilla=args.semilla_bootstrap
        )
    }
    if vids_b:
        capa_b["bloque_b"] = resumen_grupo_con_bootstrap(
            tags_b, vids_b, n_bootstrap=args.n_bootstrap, semilla=args.semilla_bootstrap + 1
        )
    if vids_a:
        capa_b["bloque_a"] = resumen_grupo_con_bootstrap(
            tags_a, vids_a, n_bootstrap=args.n_bootstrap, semilla=args.semilla_bootstrap + 2
        )

    proyeccion = proyectar_esfuerzo_censo(
        videos_tiempo_seg=tiempos_video,
        total_videos_piloto=len(filas_videos),
        total_tags_piloto=len(filas_tags),
        total_videos_corpus=capa_a["total_archivos"],
        total_tags_corpus=capa_a["total_pares_elegibles"],
    )

    resumen = {
        "trazabilidad": {
            "sha256_manifest": manifest["sha256_manifest"],
            "archivo_anotacion": str(args.anotacion),
            "sha256_anotacion": sha256_archivo(args.anotacion),
            "anotador": anotacion.get("anotador", ""),
            "version_guia": anotacion.get("version_guia", "1.0"),
            "fuentes_validadas_ok": fuentes_ok,
            "parcial": parcial,
            "n_bootstrap": args.n_bootstrap,
            "semilla_bootstrap": args.semilla_bootstrap,
            "fecha_calculo_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        },
        "capa_a_censal": capa_a,
        "capa_b_metricas": capa_b,
        "causas_raiz": {k: v for k, v in sorted(causas_raiz.items())},
        "esfuerzo_y_proyeccion_censo": proyeccion,
    }

    args.salida_json.parent.mkdir(parents=True, exist_ok=True)
    with args.salida_json.open("w", encoding="utf-8") as fh:
        json.dump(resumen, fh, indent=2, ensure_ascii=False)

    comb_pal = capa_b["combinado"]["palabras_ge10"]
    print(f"Metricas guardadas en: {args.salida_json}")
    print(
        f"Evaluados: {len(filas_videos)} entrevistas, {len(filas_tags)} tags | "
        f"Palabras_ge10 Precision={comb_pal['precision']} Recall={comb_pal['recall']} F1={comb_pal['f1']}"
    )
    return 0


def main(argv: list[str] | None = None) -> int:
    return ejecutar_calculo(parse_args(argv))


if __name__ == "__main__":
    raise SystemExit(main())
