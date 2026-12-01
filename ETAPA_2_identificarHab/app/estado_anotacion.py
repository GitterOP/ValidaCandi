"""Logica pura de estado, validacion y persistencia JSON para la app Etapa 2."""

from __future__ import annotations

import copy
from datetime import datetime, timezone
from pathlib import Path
import sys
from typing import Any

_ETAPA_DIR = Path(__file__).resolve().parents[1]
if str(_ETAPA_DIR) not in sys.path:
    sys.path.insert(0, str(_ETAPA_DIR))

from core.validacion_esquemas import (
    ETIQUETAS_VALIDAS,
    MOTIVOS_NO_DETERMINABLE,
    EsquemaInvalidoError,
    iterar_tags_manifest,
    validar_anotacion,
)


def videos_ordenados_para_ui(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    """Devuelve las entrevistas del manifest ordenadas segun ``orden_anotacion``."""
    return sorted(manifest.get("videos", []), key=lambda v: int(v.get("orden_anotacion", 0)))


def crear_estado_inicial(manifest: dict[str, Any]) -> tuple[dict[str, dict[str, Any]], dict[str, float]]:
    """Construye el estado inicial vacio de anotaciones y tiempos por entrevista."""
    anotaciones: dict[str, dict[str, Any]] = {}
    tiempos: dict[str, float] = {}
    for video in videos_ordenados_para_ui(manifest):
        tiempos[video["video_uid"]] = 0.0
        for tag in video.get("tags", []):
            mc_default = {clip["clip_uid"]: False for clip in tag.get("microclips", [])}
            anotaciones[tag["tag_uid"]] = {
                "etiqueta": "",
                "microclips_es_candidato": mc_default,
                "motivo_no_determinable": "",
                "notas": "",
                "completado": False,
                "updated_at_utc": "",
            }
    return anotaciones, tiempos


def acumular_tiempo_video(
    videos_tiempo_seg: dict[str, float],
    video_uid: str,
    delta_s: float,
    tope_s: float = 900.0,
) -> float:
    """Acumula tiempo efectivo en la entrevista actual respetando tope de inactividad."""
    if delta_s <= 0:
        return float(videos_tiempo_seg.get(video_uid, 0.0))
    actual = float(videos_tiempo_seg.get(video_uid, 0.0))
    nuevo = round(actual + min(float(delta_s), float(tope_s)), 2)
    videos_tiempo_seg[video_uid] = nuevo
    return nuevo


def validar_tag_para_completar(
    tag_meta: dict[str, Any],
    anot_tag: dict[str, Any],
) -> tuple[bool, str]:
    """Verifica si la anotacion de un hablante cumple la rubrica v1.0."""
    etiqueta = str(anot_tag.get("etiqueta") or "")
    if etiqueta not in ETIQUETAS_VALIDAS:
        return False, "Selecciona una categoria para este hablante."

    if etiqueta == "mixto":
        mc_map = anot_tag.get("microclips_es_candidato", {})
        microclips = tag_meta.get("microclips", [])
        if len(microclips) >= 2:
            vals = [bool(mc_map.get(c["clip_uid"], False)) for c in microclips]
            if all(vals) or not any(vals):
                return (
                    False,
                    "En 'Mixto', marca al menos un micro-clip como candidato y al menos uno como no candidato.",
                )

    if etiqueta == "no_determinable":
        motivo = str(anot_tag.get("motivo_no_determinable") or "")
        if motivo not in MOTIVOS_NO_DETERMINABLE:
            return False, "Selecciona un motivo para 'No determinable'."
        if motivo == "otro" and not str(anot_tag.get("notas") or "").strip():
            return False, "Explica brevemente el motivo en 'Notas'."

    return True, ""


def video_esta_completo(
    video_meta: dict[str, Any],
    anotaciones: dict[str, dict[str, Any]],
) -> bool:
    """Indica si todos los hablantes elegibles de una entrevista estan completos."""
    tags = video_meta.get("tags", [])
    if not tags:
        return False
    return all(bool(anotaciones.get(t["tag_uid"], {}).get("completado", False)) for t in tags)


def calcular_progreso(
    manifest: dict[str, Any],
    anotaciones: dict[str, dict[str, Any]],
) -> dict[str, int]:
    """Calcula conteos de entrevistas completas y hablantes anotados."""
    videos = videos_ordenados_para_ui(manifest)
    total_videos = len(videos)
    videos_completos = sum(1 for v in videos if video_esta_completo(v, anotaciones))
    total_tags = sum(len(v.get("tags", [])) for v in videos)
    tags_anotados = sum(
        1
        for _, tag in iterar_tags_manifest(manifest)
        if bool(anotaciones.get(tag["tag_uid"], {}).get("completado", False))
    )
    return {
        "total_videos": total_videos,
        "videos_completos": videos_completos,
        "total_tags": total_tags,
        "tags_anotados": tags_anotados,
    }


def siguiente_video_pendiente_idx(
    videos_ord: list[dict[str, Any]],
    anotaciones: dict[str, dict[str, Any]],
    idx_actual: int,
) -> int:
    """Encuentra el indice de la siguiente entrevista con hablantes pendientes."""
    n = len(videos_ord)
    if n == 0:
        return 0
    for offset in range(1, n + 1):
        cand = (idx_actual + offset) % n
        if not video_esta_completo(videos_ord[cand], anotaciones):
            return cand
    return idx_actual


def construir_payload_exportacion(
    manifest: dict[str, Any],
    anotador: str,
    anotaciones: dict[str, dict[str, Any]],
    videos_tiempo_seg: dict[str, float],
    version_guia: str = "1.0",
    version_app: str = "1.0",
) -> dict[str, Any]:
    """Construye el diccionario JSON exportable conforme a ``data-model.md``."""
    progreso = calcular_progreso(manifest, anotaciones)
    payload = {
        "version_esquema": "1.0",
        "version_guia": version_guia,
        "version_app": version_app,
        "sha256_manifest": manifest["sha256_manifest"],
        "fase": manifest["fase"],
        "anotador": (anotador or "anon").strip() or "anon",
        "fecha_exportacion_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "progreso": progreso,
        "videos_tiempo_seg": {k: round(float(v), 2) for k, v in sorted(videos_tiempo_seg.items())},
        "anotaciones": copy.deepcopy(anotaciones),
    }
    validar_anotacion(payload, manifest=manifest, exigir_completo=False)
    return payload


def importar_y_fusionar_anotacion(
    payload_importado: dict[str, Any],
    manifest: dict[str, Any],
    anotaciones_actuales: dict[str, dict[str, Any]],
    tiempos_actuales: dict[str, float],
) -> tuple[dict[str, dict[str, Any]], dict[str, float], str]:
    """Valida e importa un archivo JSON de progreso, fusionandolo con el estado actual."""
    validar_anotacion(payload_importado, manifest=manifest, exigir_completo=False)

    if payload_importado.get("sha256_manifest") != manifest.get("sha256_manifest"):
        raise EsquemaInvalidoError(
            "El archivo importado corresponde a un manifest distinto (sha256_manifest no coincide)."
        )

    nuevas_anot, nuevos_tiempos = crear_estado_inicial(manifest)
    for k, v in anotaciones_actuales.items():
        if k in nuevas_anot:
            nuevas_anot[k] = copy.deepcopy(v)
    for k, v in tiempos_actuales.items():
        if k in nuevos_tiempos:
            nuevos_tiempos[k] = float(v)

    for tuid, item in payload_importado.get("anotaciones", {}).items():
        if tuid in nuevas_anot:
            nuevas_anot[tuid] = copy.deepcopy(item)

    for vuid, seg in payload_importado.get("videos_tiempo_seg", {}).items():
        if vuid in nuevos_tiempos:
            nuevos_tiempos[vuid] = float(seg)

    anotador = str(payload_importado.get("anotador") or "jd").strip() or "jd"
    return nuevas_anot, nuevos_tiempos, anotador
