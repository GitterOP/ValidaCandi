"""Atribucion determinista de causas raiz para discrepancias en Etapa 2."""

from __future__ import annotations

import difflib
import re
import unicodedata
from typing import Any


def _normalizar_simple(texto: str) -> str:
    if not isinstance(texto, str):
        return ""
    norm = unicodedata.normalize("NFKD", texto).encode("ASCII", "ignore").decode("utf-8").lower()
    norm = re.sub(r"[^a-z0-9\s]", " ", norm)
    return re.sub(r"\s+", " ", norm).strip()


_ALIAS_CANDIDATOS: dict[str, tuple[str, ...]] = {
    "1_keiko": ("keiko", "fujimori"),
    "2_rla": ("rafael", "lopez", "aliaga", "porky"),
    "3_carlosal": ("carlos", "alvarez"),
    "4_chau": ("alfonso", "lopez", "chau", "chao"),
    "5_jorgeni": ("jorge", "nieto", "montesinos"),
    "6_robertosa": ("roberto", "sanchez"),
    "7_cesara": ("cesar", "acuna"),
    "8_cerron": ("vladimir", "cerron"),
}


_ALIAS_CLAVE: dict[str, tuple[str, ...]] = {
    "1_keiko": ("keiko", "fujimori"),
    "2_rla": ("aliaga", "porky"),
    "3_carlosal": ("alvarez",),
    "4_chau": ("chau", "chao"),
    "5_jorgeni": ("nieto", "montesinos"),
    "6_robertosa": ("sanchez",),
    "7_cesara": ("acuna",),
    "8_cerron": ("cerron",),
}


def _tokens_coinciden(a: str, b: str) -> bool:
    if len(a) <= 2 or len(b) <= 2:
        return a == b
    return difflib.SequenceMatcher(None, a, b).ratio() >= 0.75


def _menciona_al_candidato(pred_speaker_name: str, candidato_id: str, candidato_nombre: str) -> tuple[bool, int]:
    """Indica si ``pred_speaker_name`` alude al candidato y cuantos tokens coinciden."""
    pred_tokens = _normalizar_simple(pred_speaker_name).split()
    ref_tokens = list(
        dict.fromkeys(
            _ALIAS_CANDIDATOS.get(candidato_id, tuple())
            + tuple(_normalizar_simple(candidato_nombre).split())
        )
    )
    if not pred_tokens or not ref_tokens:
        return False, 0

    coincidencias = sum(
        1 for rt in ref_tokens if any(_tokens_coinciden(rt, pt) for pt in pred_tokens)
    )
    claves = _ALIAS_CLAVE.get(candidato_id, tuple(ref_tokens[-1:]))
    tiene_clave = any(
        _tokens_coinciden(ck, pt) for ck in claves for pt in pred_tokens
    )
    return (coincidencias >= 1 and (tiene_clave or coincidencias >= 2)), coincidencias


def clasificar_causa_raiz(
    tag_meta: dict[str, Any],
    gold_etiqueta: str,
    candidato_id: str,
    candidato_nombre: str,
) -> str:
    """Asigna la causa raiz determinista de un tag evaluado."""
    if gold_etiqueta == "no_determinable":
        return "no_determinable"
    if gold_etiqueta == "mixto":
        return "impureza_diarizacion"

    pred_ec = int(tag_meta.get("pred_es_candidato", 0))
    speaker_tag = str(tag_meta.get("speaker_tag") or "")
    pred_name = str(tag_meta.get("pred_speaker_name") or "")
    first_idx = int(tag_meta.get("first_block_idx", 0))

    if (pred_ec == 1 and gold_etiqueta == "candidato") or (
        pred_ec == 0 and gold_etiqueta == "otro"
    ):
        return "acierto"

    # Falso negativo: general.py puso Es_Candidato == 0 pero era el candidato foco
    if pred_ec == 0 and gold_etiqueta == "candidato":
        sin_mapear = pred_name.strip() == speaker_tag.strip()
        if sin_mapear:
            return "corte_head60" if first_idx >= 60 else "omision_llm_mapping"
        menciona, _ = _menciona_al_candidato(pred_name, candidato_id, candidato_nombre)
        if menciona:
            return "fallo_normalizacion_fn"
        return "error_llm_identidad_fn"

    # Falso positivo: general.py puso Es_Candidato == 1 pero era otro hablante
    menciona, n_coinc = _menciona_al_candidato(pred_name, candidato_id, candidato_nombre)
    if not menciona or n_coinc < 2:
        return "falso_positivo_normalizacion"
    return "falso_positivo_llm"
