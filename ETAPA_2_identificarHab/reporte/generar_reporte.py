"""Generador de informe Markdown para la validacion de la Etapa 2."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    etapa_dir = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description="Genera informe Markdown de Etapa 2.")
    parser.add_argument("--resumen", type=Path, required=True)
    parser.add_argument("--tags-csv", type=Path, required=True)
    parser.add_argument("--videos-csv", type=Path, required=True)
    parser.add_argument(
        "--salida",
        type=Path,
        default=etapa_dir / "reporte" / "informe_piloto.md",
    )
    return parser.parse_args(argv)


def _fmt_pct(valor: float | None) -> str:
    if valor is None:
        return "N/D"
    return f"{100.0 * float(valor):.2f}%"


def _fmt_ic(valor: float | None, ic: list[float] | None) -> str:
    if valor is None:
        return "N/D"
    if not ic or len(ic) != 2:
        return _fmt_pct(valor)
    return f"{100.0 * float(valor):.2f}% [{100.0 * ic[0]:.2f}%, {100.0 * ic[1]:.2f}%]"


def _leer_csv(ruta: Path) -> list[dict[str, str]]:
    with ruta.open("r", encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def construir_informe_markdown(
    resumen: dict[str, Any],
    filas_tags: list[dict[str, str]],
    filas_videos: list[dict[str, str]],
) -> str:
    traz = resumen["trazabilidad"]
    capa_a = resumen["capa_a_censal"]
    capa_b = resumen["capa_b_metricas"]
    causas = resumen.get("causas_raiz", {})
    proy = resumen.get("esfuerzo_y_proyeccion_censo", {})

    lineas: list[str] = [
        "# Informe de Validacion — Etapa 2: Identificacion de Hablantes (`general.py`)",
        "",
        "## 1. Ficha tecnica y trazabilidad",
        "",
        "| Elemento | Valor |",
        "|:---------|:------|",
        f"| Fecha de calculo | `{traz['fecha_calculo_utc']}` |",
        f"| `sha256_manifest` | `{traz['sha256_manifest']}` |",
        f"| Archivo de anotacion | `{traz['archivo_anotacion']}` |",
        f"| `sha256_anotacion` | `{traz['sha256_anotacion']}` |",
        f"| Anotador / guia | `{traz.get('anotador', '')}` / `v{traz.get('version_guia', '1.0')}` |",
        f"| Fuentes `CodeCursos` intactas | `{'Si' if traz.get('fuentes_validadas_ok') else 'No'}` |",
        f"| Corrida parcial | `{'Si' if traz.get('parcial') else 'No'}` |",
        f"| Bootstrap | B = {traz.get('n_bootstrap', 10000)} (semilla `{traz.get('semilla_bootstrap', 20261201)}`) |",
        f"| Tiempo total / medio por entrevista | {proy.get('tiempo_total_piloto_min', 0.0)} min ({proy.get('media_por_video_seg', 0.0)} s/video, {proy.get('media_por_tag_seg', 0.0)} s/tag) |",
        "",
        "---",
        "",
        "## 2. Auditoria censal automatica (Capa A — 80 entrevistas)",
        "",
        "| Indicador | Valor |",
        "|:----------|:------|",
        f"| Entrevistas procesadas | {capa_a['total_archivos']} ({capa_a['total_intervenciones']} intervenciones) |",
        f"| Pares `(video, Speaker_Tag)` totales / no vacios | {capa_a['total_pares_tag']} / {capa_a['total_pares_no_vacios']} |",
        f"| Tags elegibles para Paso 4 (`>= 10` pal.) | {capa_a['total_pares_elegibles']} ({capa_a['total_pares_elegibles_cand']} marcados `Es_Candidato == 1`) |",
        f"| Tags solo `< 10` palabras (excluidos en Paso 4) | {capa_a['total_pares_solo_lt10']} |",
        f"| Tags vacios (`\"\"`) | {capa_a['archivos_con_tag_vacio']} archivos ({capa_a['interv_tag_vacio']} interv., {capa_a['palabras_tag_vacio']} pal.) |",
        f"| Archivos con tags exclusivos tras bloque 60 (`head(60)`) | {capa_a['archivos_after60']} ({capa_a['tags_after60_elegibles']} tags elegibles, {capa_a['palabras_after60_elegibles']} pal.) |",
        f"| Archivos con tags sin mapear | {capa_a['archivos_con_unmapped']} ({capa_a['tags_unmapped_ge100w']} tags `>= 100` pal., {capa_a['palabras_unmapped_ge100w']} pal.) |",
        f"| Archivos con `> 1` tag `Es_Candidato == 1` | {capa_a['archivos_multi_cand_tag']} |",
        f"| Filas `Es_Candidato == 1` descartadas por filtro rol Paso 4 | {capa_a['filas_cand_filtradas_rol']} |",
        "",
        "---",
        "",
        "## 3. Resultados primarios (Capa B)",
        "",
        "| Grupo | Vista | Precision [IC 95 %] | Recall [IC 95 %] | F1 [IC 95 %] | Exactitud [IC 95 %] |",
        "|:------|:------|:--------------------|:-----------------|:-------------|:--------------------|",
    ]

    for clave, nombre_g in (("bloque_b", "Bloque B (aleatorio)"), ("bloque_a", "Bloque A (riesgo)"), ("combinado", "Combinado")):
        g = capa_b.get(clave)
        if not g:
            continue
        ic_g = g.get("ic95", {})
        for vista_k, vista_lbl in (("palabras_ge10", "Palabras (>=10)"), ("tags", "Tags")):
            m = g[vista_k]
            ic_v = ic_g.get(vista_k, {})
            lineas.append(
                f"| {nombre_g} | {vista_lbl} | "
                f"{_fmt_ic(m['precision'], ic_v.get('precision'))} | "
                f"{_fmt_ic(m['recall'], ic_v.get('recall'))} | "
                f"{_fmt_ic(m['f1'], ic_v.get('f1'))} | "
                f"{_fmt_ic(m['exactitud'], ic_v.get('exactitud'))} |"
            )

    comb_ent = capa_b["combinado"]["nivel_entrevista"]
    lineas.extend(
        [
            "",
            f"- **Nivel entrevista (combinado):** {comb_ent['n_videos_perfectos']}/{capa_b['combinado']['n_videos']} "
            f"entrevistas sin error ({comb_ent['pct_videos_perfectos']}%) | "
            f"Error severo (`>= 500` palabras FP o FN): {comb_ent['n_videos_error_severo_500w']} "
            f"({comb_ent['pct_videos_error_severo_500w']}%).",
            "",
            "### Sensibilidad por tratamiento de tags `mixto` (Combinado, vista palabras)",
            "",
            "| Escenario | Precision | Recall | F1 |",
            "|:----------|:----------|:-------|:---|",
        ]
    )

    sens = capa_b["combinado"].get("sensibilidad_mixto", {})
    for esc in ("fraccional", "optimista", "estricto"):
        if esc not in sens:
            continue
        mp = sens[esc].get("palabras_ge10", sens[esc])
        lineas.append(
            f"| `{esc}` | {_fmt_pct(mp['precision'])} | {_fmt_pct(mp['recall'])} | {_fmt_pct(mp['f1'])} |"
        )

    lineas.extend(
        [
            "",
            "---",
            "",
            "## 4. Desglose de causas raiz",
            "",
            "| Causa raiz | Tags | Palabras (`>= 10` pal./interv.) |",
            "|:-----------|-----:|--------------------------------:|",
        ]
    )
    for causa, info in sorted(causas.items(), key=lambda kv: -kv[1]["palabras_ge10"]):
        lineas.append(f"| `{causa}` | {info['n_tags']} | {info['palabras_ge10']} |")

    peores_tags = sorted(
        [r for r in filas_tags if float(r.get("fp_palabras") or 0) + float(r.get("fn_palabras") or 0) > 0],
        key=lambda r: -(float(r.get("fp_palabras") or 0) + float(r.get("fn_palabras") or 0)),
    )[:10]

    lineas.extend(
        [
            "",
            "---",
            "",
            "## 5. Casos criticos y proyeccion hacia censo completo",
            "",
        ]
    )
    if peores_tags:
        lineas.extend(
            [
                "| Video | Tag | Pred | Gold | FP pal. | FN pal. | Causa raiz |",
                "|:------|:----|:----:|:-----|--------:|--------:|:-----------|",
            ]
        )
        for r in peores_tags:
            lineas.append(
                f"| `{r['stem']}` | `{r['speaker_tag']}` | {r['pred_es_candidato']} | "
                f"`{r['gold_etiqueta']}` | {r['fp_palabras']} | {r['fn_palabras']} | `{r['causa_raiz']}` |"
            )
    else:
        lineas.append("No se registraron discrepancias con perdida o contaminacion de palabras en este lote.")

    lineas.extend(
        [
            "",
            f"- **Proyeccion censo ({proy.get('videos_restantes_censo', 0)} videos / {proy.get('tags_restantes_censo', 0)} tags restantes):** "
            f"~{proy.get('horas_estimadas_restantes_por_video', 0.0)} h (estimacion por entrevista) / "
            f"~{proy.get('horas_estimadas_restantes_por_tag', 0.0)} h (estimacion por tag).",
            "",
        ]
    )
    return "\n".join(lineas)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    for p in (args.resumen, args.tags_csv, args.videos_csv):
        if not p.is_file():
            print(f"ERROR: No existe el archivo requerido: {p}")
            return 1

    with args.resumen.open("r", encoding="utf-8") as fh:
        resumen = json.load(fh)
    filas_tags = _leer_csv(args.tags_csv)
    filas_videos = _leer_csv(args.videos_csv)

    contenido = construir_informe_markdown(resumen, filas_tags, filas_videos)
    args.salida.parent.mkdir(parents=True, exist_ok=True)
    args.salida.write_text(contenido, encoding="utf-8")
    print(f"Informe generado en: {args.salida}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
