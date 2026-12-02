"""Calculo de metricas de identidad (Precision, Recall, F1) y sensibilidad mixto."""

from __future__ import annotations

from typing import Any


def fraccion_candidato_tag(
    tag_meta: dict[str, Any],
    anot_tag: dict[str, Any],
    modo_mixto: str = "fraccional",
) -> float | None:
    """Calcula la proporcion gold de candidato foco para un tag.

    Returns:
        Valor en ``[0.0, 1.0]`` o ``None`` si es ``no_determinable``.
    """
    etiqueta = str(anot_tag.get("etiqueta") or "")
    if etiqueta == "no_determinable":
        return None
    if etiqueta == "candidato":
        return 1.0
    if etiqueta == "otro":
        return 0.0
    if etiqueta == "mixto":
        pred_ec = int(tag_meta.get("pred_es_candidato", 0))
        if modo_mixto == "optimista":
            return 1.0 if pred_ec == 1 else 0.0
        if modo_mixto == "estricto":
            # Estricto: cualquier mezcla se penaliza frente a la prediccion de general.py
            return 0.0 if pred_ec == 1 else 1.0

        mc_map = anot_tag.get("microclips_es_candidato", {})
        clips = tag_meta.get("microclips", [])
        if clips and isinstance(mc_map, dict):
            n_cand = sum(1 for c in clips if bool(mc_map.get(c["clip_uid"], False)))
            if 0 < n_cand < len(clips):
                return float(n_cand) / float(len(clips))
        return 0.5
    raise ValueError(f"Etiqueta desconocida para calculo de metricas: {etiqueta!r}")


def calcular_confusion_tag(
    pred_es_candidato: int,
    fraccion_gold: float,
    peso: float,
) -> tuple[float, float, float, float]:
    """Retorna ``(tp, fp, fn, tn)`` ponderado por ``peso``."""
    p_pos = float(peso) * float(fraccion_gold)
    p_neg = float(peso) * (1.0 - float(fraccion_gold))
    if int(pred_es_candidato) == 1:
        return p_pos, p_neg, 0.0, 0.0
    return 0.0, 0.0, p_pos, p_neg


def metricas_desde_confusion(tp: float, fp: float, fn: float, tn: float) -> dict[str, float | None]:
    """Calcula Precision, Recall, F1 y Exactitud a partir de ``(tp, fp, fn, tn)``."""
    total = tp + fp + fn + tn
    precision = tp / (tp + fp) if (tp + fp) > 0 else None
    recall = tp / (tp + fn) if (tp + fn) > 0 else None
    if precision is not None and recall is not None and (precision + recall) > 0:
        f1 = 2.0 * precision * recall / (precision + recall)
    elif precision == 0.0 or recall == 0.0:
        f1 = 0.0
    else:
        f1 = None
    exactitud = (tp + tn) / total if total > 0 else None
    return {
        "precision": round(precision, 6) if precision is not None else None,
        "recall": round(recall, 6) if recall is not None else None,
        "f1": round(f1, 6) if f1 is not None else None,
        "exactitud": round(exactitud, 6) if exactitud is not None else None,
        "tp": round(tp, 3),
        "fp": round(fp, 3),
        "fn": round(fn, 3),
        "tn": round(tn, 3),
    }


def agregar_metricas_grupo(
    filas_tags: list[dict[str, Any]],
    filas_videos: list[dict[str, Any]],
    modo_mixto: str = "fraccional",
) -> dict[str, Any]:
    """Agrega metricas en vistas ``palabras_ge10``, ``tags`` y a nivel entrevista."""
    evaluables = [r for r in filas_tags if r["gold_etiqueta"] != "no_determinable"]

    tp_w = fp_w = fn_w = tn_w = 0.0
    tp_t = fp_t = fn_t = tn_t = 0.0

    for row in evaluables:
        frac = row["fraccion_map"][modo_mixto]
        pred = int(row["pred_es_candidato"])
        pal = float(row["palabras_ge10"])

        cw = calcular_confusion_tag(pred, frac, pal)
        tp_w += cw[0]
        fp_w += cw[1]
        fn_w += cw[2]
        tn_w += cw[3]

        ct = calcular_confusion_tag(pred, frac, 1.0)
        tp_t += ct[0]
        fp_t += ct[1]
        fn_t += ct[2]
        tn_t += ct[3]

    n_videos = len(filas_videos)
    n_perfectos = sum(1 for v in filas_videos if v["video_perfecto"])
    n_severos = sum(1 for v in filas_videos if v["error_severo_500w"])

    return {
        "n_videos": n_videos,
        "n_tags_totales": len(filas_tags),
        "n_tags_evaluables": len(evaluables),
        "n_tags_no_determinables": len(filas_tags) - len(evaluables),
        "palabras_ge10": metricas_desde_confusion(tp_w, fp_w, fn_w, tn_w),
        "tags": metricas_desde_confusion(tp_t, fp_t, fn_t, tn_t),
        "nivel_entrevista": {
            "n_videos_perfectos": n_perfectos,
            "pct_videos_perfectos": round(100.0 * n_perfectos / n_videos, 2) if n_videos else None,
            "n_videos_error_severo_500w": n_severos,
            "pct_videos_error_severo_500w": round(100.0 * n_severos / n_videos, 2) if n_videos else None,
        },
    }
