"""Validacion de esquemas para manifests y entregables de anotacion (Etapa 2)."""

from __future__ import annotations

import re
from typing import Any

from core.hashes import sha256_manifest_canonico

FASES_VALIDAS = {"piloto", "censo_restante", "censo"}
ESTRATOS_VALIDOS = {"A", "B", "CENSO"}
POSICIONES_VALIDAS = {"inicio", "medio", "fin"}
ETIQUETAS_VALIDAS = {"candidato", "otro", "mixto", "no_determinable"}
MOTIVOS_NO_DETERMINABLE = {
    "audio_inaudible",
    "solo_ruido_musica",
    "voz_irreconocible",
    "otro",
}

_PATRON_VIDEO_UID = re.compile(r"^VID_\d{2,}$")
_PATRON_TAG_UID = re.compile(r"^VID_\d{2,}__T\d{2,}$")


class EsquemaInvalidoError(ValueError):
    """Excepcion lanzada cuando un JSON incumple el contrato de datos."""


def validar_manifest(manifest: dict[str, Any], verificar_hash: bool = True) -> None:
    """Valida estructura, unicidad e integridad SHA-256 de un manifest Etapa 2."""
    if not isinstance(manifest, dict):
        raise EsquemaInvalidoError("El manifest debe ser un objeto JSON.")

    for campo in ("version_esquema", "fase", "semilla", "parametros", "resumen_muestra", "videos"):
        if campo not in manifest:
            raise EsquemaInvalidoError(f"Falta el campo obligatorio '{campo}' en manifest.")

    if manifest["fase"] not in FASES_VALIDAS:
        raise EsquemaInvalidoError(f"Fase invalida en manifest: {manifest['fase']!r}")

    videos = manifest["videos"]
    if not isinstance(videos, list) or not videos:
        raise EsquemaInvalidoError("'videos' debe ser una lista no vacia.")

    video_uids: set[str] = set()
    tag_uids: set[str] = set()
    clip_uids: set[str] = set()

    for idx_v, video in enumerate(videos):
        if not isinstance(video, dict):
            raise EsquemaInvalidoError(f"Video #{idx_v} no es un objeto JSON.")
        for campo in (
            "video_uid",
            "orden_anotacion",
            "stem",
            "candidato_id",
            "candidato_nombre",
            "estrato",
            "tags",
        ):
            if campo not in video:
                raise EsquemaInvalidoError(f"Video #{idx_v}: falta '{campo}'.")

        vuid = video["video_uid"]
        if not isinstance(vuid, str) or not _PATRON_VIDEO_UID.match(vuid):
            raise EsquemaInvalidoError(f"video_uid invalido: {vuid!r}")
        if vuid in video_uids:
            raise EsquemaInvalidoError(f"video_uid duplicado: {vuid}")
        video_uids.add(vuid)

        if video["estrato"] not in ESTRATOS_VALIDOS:
            raise EsquemaInvalidoError(f"{vuid}: estrato invalido {video['estrato']!r}")

        tags = video["tags"]
        if not isinstance(tags, list) or not tags:
            raise EsquemaInvalidoError(f"{vuid}: 'tags' debe ser una lista no vacia.")

        for tag in tags:
            if not isinstance(tag, dict):
                raise EsquemaInvalidoError(f"{vuid}: tag invalido.")
            for campo in (
                "tag_uid",
                "alias_ui",
                "speaker_tag",
                "n_interv_ge10",
                "palabras_ge10",
                "pred_speaker_name",
                "pred_es_candidato",
                "microclips",
            ):
                if campo not in tag:
                    raise EsquemaInvalidoError(f"{vuid}: falta '{campo}' en tag.")

            tuid = tag["tag_uid"]
            if not isinstance(tuid, str) or not _PATRON_TAG_UID.match(tuid) or not tuid.startswith(f"{vuid}__"):
                raise EsquemaInvalidoError(f"tag_uid invalido: {tuid!r}")
            if tuid in tag_uids:
                raise EsquemaInvalidoError(f"tag_uid duplicado: {tuid}")
            tag_uids.add(tuid)

            if tag["pred_es_candidato"] not in (0, 1):
                raise EsquemaInvalidoError(f"{tuid}: pred_es_candidato debe ser 0 o 1.")

            microclips = tag["microclips"]
            if not isinstance(microclips, list) or not microclips:
                raise EsquemaInvalidoError(f"{tuid}: 'microclips' debe ser una lista no vacia.")

            for clip in microclips:
                if not isinstance(clip, dict):
                    raise EsquemaInvalidoError(f"{tuid}: microclip invalido.")
                for campo in ("clip_uid", "posicion", "t_inicio", "t_fin", "archivo_clip"):
                    if campo not in clip:
                        raise EsquemaInvalidoError(f"{tuid}: falta '{campo}' en microclip.")
                cuid = clip["clip_uid"]
                if not isinstance(cuid, str) or not cuid.startswith(f"{tuid}__"):
                    raise EsquemaInvalidoError(f"clip_uid invalido: {cuid!r}")
                if cuid in clip_uids:
                    raise EsquemaInvalidoError(f"clip_uid duplicado: {cuid}")
                clip_uids.add(cuid)
                if clip["posicion"] not in POSICIONES_VALIDAS:
                    raise EsquemaInvalidoError(f"{cuid}: posicion invalida {clip['posicion']!r}")
                if clip["archivo_clip"] != f"{cuid}.mp3":
                    raise EsquemaInvalidoError(
                        f"{cuid}: archivo_clip esperado '{cuid}.mp3', obtenido {clip['archivo_clip']!r}"
                    )

    refs = manifest.get("referencias_voz")
    if refs is not None:
        if not isinstance(refs, dict):
            raise EsquemaInvalidoError("'referencias_voz' debe ser un diccionario por candidato_id.")
        for cid, par_ref in refs.items():
            if not isinstance(par_ref, dict) or not any(k in par_ref for k in ("externo", "local")):
                raise EsquemaInvalidoError(
                    f"referencias_voz[{cid!r}] debe incluir 'externo' y/o 'local'."
                )
            for tipo in ("externo", "local"):
                if tipo not in par_ref:
                    continue
                ent = par_ref[tipo]
                if not isinstance(ent, dict):
                    raise EsquemaInvalidoError(f"referencias_voz[{cid!r}][{tipo!r}] invalido.")
                arch = ent.get("archivo_clip")
                fuente = ent.get("fuente_etiqueta")
                dur = ent.get("duracion")
                if not isinstance(arch, str) or not arch.endswith(".mp3"):
                    raise EsquemaInvalidoError(
                        f"referencias_voz[{cid!r}][{tipo!r}]: archivo_clip invalido {arch!r}."
                    )
                if not isinstance(fuente, str) or not fuente.strip():
                    raise EsquemaInvalidoError(
                        f"referencias_voz[{cid!r}][{tipo!r}]: fuente_etiqueta requerida."
                    )
                if not isinstance(dur, (int, float)) or float(dur) <= 0:
                    raise EsquemaInvalidoError(
                        f"referencias_voz[{cid!r}][{tipo!r}]: duracion invalida {dur!r}."
                    )

    if verificar_hash:
        esperado = manifest.get("sha256_manifest")
        if not isinstance(esperado, str) or len(esperado) != 64:
            raise EsquemaInvalidoError("sha256_manifest ausente o invalido.")
        calculado = sha256_manifest_canonico(manifest)
        if esperado != calculado:
            raise EsquemaInvalidoError(
                f"sha256_manifest no coincide (esperado {esperado[:12]}, calculado {calculado[:12]})."
            )


def iterar_tags_manifest(manifest: dict[str, Any]) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """Retorna pares ``(video_meta, tag_meta)`` para todos los tags del manifest."""
    salida: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for video in manifest.get("videos", []):
        for tag in video.get("tags", []):
            salida.append((video, tag))
    return salida


def validar_anotacion(
    anotacion: dict[str, Any],
    manifest: dict[str, Any] | None = None,
    exigir_completo: bool = False,
) -> None:
    """Valida el entregable JSON de anotaciones humanas de la Etapa 2."""
    if not isinstance(anotacion, dict):
        raise EsquemaInvalidoError("La anotacion debe ser un objeto JSON.")

    for campo in ("version_esquema", "sha256_manifest", "anotador", "anotaciones"):
        if campo not in anotacion:
            raise EsquemaInvalidoError(f"Falta el campo obligatorio '{campo}' en anotacion.")

    if not isinstance(anotacion["anotaciones"], dict):
        raise EsquemaInvalidoError("'anotaciones' debe ser un diccionario por tag_uid.")

    tags_manifest: dict[str, dict[str, Any]] = {}
    if manifest is not None:
        if anotacion["sha256_manifest"] != manifest.get("sha256_manifest"):
            raise EsquemaInvalidoError(
                "El sha256_manifest de la anotacion no coincide con el manifest activo."
            )
        tags_manifest = {tag["tag_uid"]: tag for _, tag in iterar_tags_manifest(manifest)}

    for tuid, item in anotacion["anotaciones"].items():
        if tags_manifest and tuid not in tags_manifest:
            raise EsquemaInvalidoError(f"tag_uid desconocido en anotacion: {tuid}")
        if not isinstance(item, dict):
            raise EsquemaInvalidoError(f"{tuid}: entrada de anotacion invalida.")

        completado = bool(item.get("completado", False))
        etiqueta = str(item.get("etiqueta") or "")
        motivo = str(item.get("motivo_no_determinable") or "")
        notas = str(item.get("notas") or "")
        mc_map = item.get("microclips_es_candidato", {})

        if exigir_completo and not completado:
            raise EsquemaInvalidoError(f"{tuid}: tag pendiente o incompleto.")

        if completado:
            if etiqueta not in ETIQUETAS_VALIDAS:
                raise EsquemaInvalidoError(f"{tuid}: etiqueta invalida {etiqueta!r}")

            if etiqueta == "mixto":
                if not isinstance(mc_map, dict) or not mc_map:
                    raise EsquemaInvalidoError(f"{tuid}: 'mixto' requiere 'microclips_es_candidato'.")
                valores = [bool(v) for v in mc_map.values()]
                if tags_manifest:
                    esperados = {c["clip_uid"] for c in tags_manifest[tuid]["microclips"]}
                    if set(mc_map.keys()) != esperados:
                        raise EsquemaInvalidoError(
                            f"{tuid}: llaves de microclips_es_candidato no coinciden con el manifest."
                        )
                if len(valores) >= 2 and (all(valores) or not any(valores)):
                    raise EsquemaInvalidoError(
                        f"{tuid}: si marca 'mixto' con >=2 clips debe haber al menos un si y un no."
                    )

            if etiqueta == "no_determinable":
                if motivo not in MOTIVOS_NO_DETERMINABLE:
                    raise EsquemaInvalidoError(f"{tuid}: motivo_no_determinable invalido {motivo!r}")
                if motivo == "otro" and not notas.strip():
                    raise EsquemaInvalidoError(f"{tuid}: motivo 'otro' requiere una nota explicativa.")
        elif etiqueta and etiqueta not in ETIQUETAS_VALIDAS:
            raise EsquemaInvalidoError(f"{tuid}: etiqueta invalida {etiqueta!r}")

    if exigir_completo and tags_manifest:
        faltantes = set(tags_manifest.keys()) - set(anotacion["anotaciones"].keys())
        if faltantes:
            raise EsquemaInvalidoError(f"Faltan {len(faltantes)} tags en el archivo de anotacion.")
