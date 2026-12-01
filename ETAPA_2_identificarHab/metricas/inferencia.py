"""Inferencia estadistica (bootstrap por cluster de video) y proyeccion de censo."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

import numpy as np

from metricas.calculo_identidad import calcular_confusion_tag, metricas_desde_confusion


def bootstrap_por_video(
    filas_tags: list[dict[str, Any]],
    n_bootstrap: int = 10000,
    semilla: int = 20261201,
    modo_mixto: str = "fraccional",
) -> dict[str, dict[str, list[float] | None]]:
    """Calcula IC 95 % por bootstrap no parametrico remuestreando entrevistas completas."""
    evaluables = [r for r in filas_tags if r["gold_etiqueta"] != "no_determinable"]
    por_video: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in evaluables:
        por_video[row["video_uid"]].append(row)

    video_uids = sorted(por_video.keys())
    n_vid = len(video_uids)
    if n_vid < 2 or n_bootstrap <= 0:
        return {
            "palabras_ge10": {"precision": None, "recall": None, "f1": None, "exactitud": None},
            "tags": {"precision": None, "recall": None, "f1": None, "exactitud": None},
        }

    # Preagregar (tp, fp, fn, tn) por entrevista para vectorizar las B replicas
    mat_w = np.zeros((n_vid, 4), dtype=np.float64)
    mat_t = np.zeros((n_vid, 4), dtype=np.float64)
    for i, vuid in enumerate(video_uids):
        for row in por_video[vuid]:
            frac = row["fraccion_map"][modo_mixto]
            pred = int(row["pred_es_candidato"])
            pal = float(row["palabras_ge10"])
            cw = calcular_confusion_tag(pred, frac, pal)
            ct = calcular_confusion_tag(pred, frac, 1.0)
            mat_w[i] += cw
            mat_t[i] += ct

    rng = np.random.default_rng(semilla)
    indices = rng.integers(0, n_vid, size=(n_bootstrap, n_vid))

    def _ic_desde_matriz(mat: np.ndarray) -> dict[str, list[float] | None]:
        sumas = mat[indices].sum(axis=1)  # (B, 4) -> tp, fp, fn, tn
        tp = sumas[:, 0]
        fp = sumas[:, 1]
        fn = sumas[:, 2]
        tn = sumas[:, 3]
        tot = tp + fp + fn + tn

        prec = np.where((tp + fp) > 0, tp / np.maximum(tp + fp, 1e-12), np.nan)
        rec = np.where((tp + fn) > 0, tp / np.maximum(tp + fn, 1e-12), np.nan)
        denom_f1 = prec + rec
        f1 = np.where(
            np.isnan(prec) | np.isnan(rec),
            np.nan,
            np.where(denom_f1 > 0, 2.0 * prec * rec / np.maximum(denom_f1, 1e-12), 0.0),
        )
        acc = np.where(tot > 0, (tp + tn) / np.maximum(tot, 1e-12), np.nan)

        salida: dict[str, list[float] | None] = {}
        for nombre, arr in (("precision", prec), ("recall", rec), ("f1", f1), ("exactitud", acc)):
            valid = arr[~np.isnan(arr)]
            if valid.size == 0:
                salida[nombre] = None
            else:
                q_low, q_hi = np.percentile(valid, [2.5, 97.5])
                salida[nombre] = [round(float(q_low), 6), round(float(q_hi), 6)]
        return salida

    return {
        "palabras_ge10": _ic_desde_matriz(mat_w),
        "tags": _ic_desde_matriz(mat_t),
    }


def proyectar_esfuerzo_censo(
    videos_tiempo_seg: dict[str, float],
    total_videos_piloto: int,
    total_tags_piloto: int,
    total_videos_corpus: int = 80,
    total_tags_corpus: int = 360,
) -> dict[str, Any]:
    """Estima tiempo promedio y horas humanas requeridas para escalar a censo completo."""
    tiempos = [float(v) for v in videos_tiempo_seg.values() if float(v) > 0]
    tiempo_total_seg = sum(tiempos)
    videos_con_tiempo = len(tiempos)
    media_video_s = float(np.mean(tiempos)) if tiempos else 0.0
    mediana_video_s = float(np.median(tiempos)) if tiempos else 0.0
    media_tag_s = (tiempo_total_seg / total_tags_piloto) if (tiempo_total_seg > 0 and total_tags_piloto > 0) else 0.0

    videos_restantes = max(0, total_videos_corpus - total_videos_piloto)
    tags_restantes = max(0, total_tags_corpus - total_tags_piloto)

    horas_rest_por_video = (videos_restantes * media_video_s) / 3600.0
    horas_rest_por_tag = (tags_restantes * media_tag_s) / 3600.0

    return {
        "videos_cronometrados": videos_con_tiempo,
        "tiempo_total_piloto_seg": round(tiempo_total_seg, 2),
        "tiempo_total_piloto_min": round(tiempo_total_seg / 60.0, 2),
        "media_por_video_seg": round(media_video_s, 2),
        "mediana_por_video_seg": round(mediana_video_s, 2),
        "media_por_tag_seg": round(media_tag_s, 2),
        "videos_restantes_censo": videos_restantes,
        "tags_restantes_censo": tags_restantes,
        "horas_estimadas_restantes_por_video": round(horas_rest_por_video, 2),
        "horas_estimadas_restantes_por_tag": round(horas_rest_por_tag, 2),
    }


def resumen_grupo_con_bootstrap(
    filas_tags: list[dict[str, Any]],
    filas_videos: list[dict[str, Any]],
    n_bootstrap: int,
    semilla: int,
) -> dict[str, Any]:
    """Combina estimaciones puntuales, bootstrap y sensibilidad mixto para un estrato."""
    from metricas.calculo_identidad import agregar_metricas_grupo

    base = agregar_metricas_grupo(filas_tags, filas_videos, modo_mixto="fraccional")
    base["ic95"] = bootstrap_por_video(
        filas_tags, n_bootstrap=n_bootstrap, semilla=semilla, modo_mixto="fraccional"
    )
    base["sensibilidad_mixto"] = {
        "fraccional": {
            "palabras_ge10": base["palabras_ge10"],
            "tags": base["tags"],
        },
        "optimista": agregar_metricas_grupo(filas_tags, filas_videos, modo_mixto="optimista"),
        "estricto": agregar_metricas_grupo(filas_tags, filas_videos, modo_mixto="estricto"),
    }
    return base
