"""Calculo y verificacion determinista de hashes SHA-256."""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path
from typing import Any


def sha256_bytes(datos: bytes) -> str:
    """Calcula el hash SHA-256 hexadecimal de un bloque de bytes."""
    return hashlib.sha256(datos).hexdigest()


def sha256_archivo(ruta: Path | str, tamano_bloque: int = 1024 * 1024) -> str:
    """Calcula el SHA-256 de un archivo leyendolo por bloques.

    Args:
        ruta: Ruta al archivo en disco.
        tamano_bloque: Tamano de lectura en bytes (por defecto 1 MiB).

    Returns:
        Cadena hexadecimal de 64 caracteres.
    """
    path = Path(ruta)
    if not path.is_file():
        raise FileNotFoundError(f"No existe el archivo para calcular SHA-256: {path}")

    hasher = hashlib.sha256()
    with path.open("rb") as fh:
        while True:
            bloque = fh.read(tamano_bloque)
            if not bloque:
                break
            hasher.update(bloque)
    return hasher.hexdigest()


def sha256_manifest_canonico(manifest: dict[str, Any]) -> str:
    """Calcula el hash canonico de identidad del manifest de la Etapa 2.

    Excluye ``sha256_manifest`` en raiz y ``sha256_clip`` de cada micro-clip
    para que el identificador del diseno muestral permanezca inmutable al
    generar o regenerar los MP3.

    Args:
        manifest: Diccionario completo del manifest.

    Returns:
        Cadena hexadecimal SHA-256 de 64 caracteres.
    """
    copia = copy.deepcopy(manifest)
    copia.pop("sha256_manifest", None)
    videos = copia.get("videos")
    if isinstance(videos, list):
        for video in videos:
            if not isinstance(video, dict):
                continue
            tags = video.get("tags")
            if not isinstance(tags, list):
                continue
            for tag in tags:
                if not isinstance(tag, dict):
                    continue
                microclips = tag.get("microclips")
                if not isinstance(microclips, list):
                    continue
                for clip in microclips:
                    if isinstance(clip, dict):
                        clip.pop("sha256_clip", None)

    refs = copia.get("referencias_voz")
    if isinstance(refs, dict):
        for ref_cand in refs.values():
            if not isinstance(ref_cand, dict):
                continue
            for tipo in ("externo", "local"):
                entrada = ref_cand.get(tipo)
                if isinstance(entrada, dict):
                    entrada.pop("sha256_clip", None)

    serializado = json.dumps(
        copia,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )
    return sha256_bytes(serializado.encode("utf-8"))
