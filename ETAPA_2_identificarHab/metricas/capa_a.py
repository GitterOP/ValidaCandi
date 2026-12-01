"""Auditoria censal automatica (Capa A) sobre los 80 CSVs de Resultados/Consolidado."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
from typing import Any

from core.io_consolidado import leer_csv_consolidado, parsear_nombre_stem


def calcular_capa_a_censal(
    repo_fuente: Path | str,
    min_palabras: int = 10,
) -> dict[str, Any]:
    """Calcula indicadores censales automaticos sobre ``Resultados/Consolidado/*.csv``."""
    dir_csv = Path(repo_fuente) / "Resultados" / "Consolidado"
    if not dir_csv.is_dir():
        raise FileNotFoundError(f"No existe la carpeta Consolidado: {dir_csv}")

    archivos = sorted(dir_csv.glob("*.csv"))
    total_archivos = len(archivos)
    total_intervenciones = 0
    total_pares_tag = 0
    total_pares_no_vacios = 0
    total_pares_elegibles = 0
    total_pares_elegibles_cand = 0
    total_pares_solo_lt10 = 0

    archivos_con_tag_vacio = 0
    interv_tag_vacio = 0
    palabras_tag_vacio = 0

    archivos_after60 = 0
    tags_after60_total = 0
    tags_after60_elegibles = 0
    palabras_after60_elegibles = 0

    archivos_con_unmapped = 0
    tags_unmapped_no_vacios = 0
    tags_unmapped_ge100w = 0
    palabras_unmapped_ge100w = 0

    archivos_zero_cand = 0
    archivos_multi_cand_tag = 0
    archivos_low_cand_share_25 = 0
    filas_cand_filtradas_rol = 0

    por_candidato: dict[str, dict[str, int]] = defaultdict(
        lambda: {
            "videos": 0,
            "intervenciones": 0,
            "intervenciones_cand": 0,
            "tags_elegibles": 0,
            "tags_elegibles_cand": 0,
            "palabras_total": 0,
            "palabras_cand": 0,
        }
    )

    for ruta_csv in archivos:
        _, cid = parsear_nombre_stem(ruta_csv.stem)
        filas = leer_csv_consolidado(ruta_csv)
        total_intervenciones += len(filas)

        grp: dict[str, dict[str, Any]] = defaultdict(
            lambda: {
                "n_interv": 0,
                "n_ge10": 0,
                "words": 0,
                "words_ge10": 0,
                "first_idx": 10**9,
                "names": set(),
                "es_cand": set(),
            }
        )

        tot_w_vid = 0
        cand_w_vid = 0
        cand_interv_vid = 0

        for row in filas:
            tag = row["Speaker_Tag"]
            name = row["Speaker_Name"]
            ec = row["Es_Candidato"]
            w = row["word_count"]
            g = grp[tag]
            g["n_interv"] += 1
            g["words"] += w
            g["first_idx"] = min(g["first_idx"], row["row_idx"])
            g["names"].add(name)
            g["es_cand"].add(ec)
            if w >= min_palabras:
                g["n_ge10"] += 1
                g["words_ge10"] += w

            tot_w_vid += w
            if ec == 1:
                cand_w_vid += w
                cand_interv_vid += 1
                nl = name.lower()
                if any(k in nl for k in ("moderador", "panelista", "entrevistador")):
                    filas_cand_filtradas_rol += 1

        total_pares_tag += len(grp)
        tiene_after60 = False
        tiene_unmapped = False
        cand_tags_vid = 0

        for tag, g in grp.items():
            es_cand = 1 in g["es_cand"]
            if es_cand:
                cand_tags_vid += 1

            if tag == "":
                archivos_con_tag_vacio += 1
                interv_tag_vacio += g["n_interv"]
                palabras_tag_vacio += g["words"]
                continue

            total_pares_no_vacios += 1
            if g["n_ge10"] > 0:
                total_pares_elegibles += 1
                if es_cand:
                    total_pares_elegibles_cand += 1
            else:
                total_pares_solo_lt10 += 1

            if g["first_idx"] >= 60:
                tiene_after60 = True
                tags_after60_total += 1
                if g["n_ge10"] > 0:
                    tags_after60_elegibles += 1
                    palabras_after60_elegibles += g["words_ge10"]

            if tag in g["names"]:
                tiene_unmapped = True
                tags_unmapped_no_vacios += 1
                if g["words"] >= 100:
                    tags_unmapped_ge100w += 1
                    palabras_unmapped_ge100w += g["words"]

        if tiene_after60:
            archivos_after60 += 1
        if tiene_unmapped:
            archivos_con_unmapped += 1
        if cand_tags_vid == 0:
            archivos_zero_cand += 1
        elif cand_tags_vid > 1:
            archivos_multi_cand_tag += 1
        if tot_w_vid > 0 and (cand_w_vid / tot_w_vid) < 0.25:
            archivos_low_cand_share_25 += 1

        st = por_candidato[cid]
        st["videos"] += 1
        st["intervenciones"] += len(filas)
        st["intervenciones_cand"] += cand_interv_vid
        st["tags_elegibles"] += sum(1 for t, g in grp.items() if t != "" and g["n_ge10"] > 0)
        st["tags_elegibles_cand"] += sum(
            1 for t, g in grp.items() if t != "" and g["n_ge10"] > 0 and (1 in g["es_cand"])
        )
        st["palabras_total"] += tot_w_vid
        st["palabras_cand"] += cand_w_vid

    return {
        "total_archivos": total_archivos,
        "total_intervenciones": total_intervenciones,
        "total_pares_tag": total_pares_tag,
        "total_pares_no_vacios": total_pares_no_vacios,
        "total_pares_elegibles": total_pares_elegibles,
        "total_pares_elegibles_cand": total_pares_elegibles_cand,
        "total_pares_solo_lt10": total_pares_solo_lt10,
        "archivos_con_tag_vacio": archivos_con_tag_vacio,
        "interv_tag_vacio": interv_tag_vacio,
        "palabras_tag_vacio": palabras_tag_vacio,
        "archivos_after60": archivos_after60,
        "tags_after60_total": tags_after60_total,
        "tags_after60_elegibles": tags_after60_elegibles,
        "palabras_after60_elegibles": palabras_after60_elegibles,
        "archivos_con_unmapped": archivos_con_unmapped,
        "tags_unmapped_no_vacios": tags_unmapped_no_vacios,
        "tags_unmapped_ge100w": tags_unmapped_ge100w,
        "palabras_unmapped_ge100w": palabras_unmapped_ge100w,
        "archivos_zero_cand": archivos_zero_cand,
        "archivos_multi_cand_tag": archivos_multi_cand_tag,
        "archivos_low_cand_share_25": archivos_low_cand_share_25,
        "filas_cand_filtradas_rol": filas_cand_filtradas_rol,
        "por_candidato": dict(sorted(por_candidato.items())),
    }
