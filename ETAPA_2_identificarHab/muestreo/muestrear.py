"""Muestreo estratificado determinista (piloto o censo) para la Etapa 2."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import random
import sys
from typing import Any

_ETAPA_DIR = Path(__file__).resolve().parents[1]
if str(_ETAPA_DIR) not in sys.path:
    sys.path.insert(0, str(_ETAPA_DIR))

from core.hashes import sha256_archivo, sha256_manifest_canonico
from core.io_consolidado import (
    CANDIDATOS_DISPLAY_ACCENT,
    cargar_palabras_diario,
    duracion_wav_segundos,
    perfilar_entrevista,
    seleccionar_microclips_tag,
)
from core.validacion_esquemas import validar_manifest

REPO_FUENTE_DEFAULT = Path("/home/jd/Escritorio/CodeCursos")
SALIDA_DEFAULT = _ETAPA_DIR / "muestreo" / "manifest_piloto.json"


def _recolectar_entrevistas_emparejadas(
    repo_fuente: Path,
    min_palabras: int,
) -> list[dict[str, Any]]:
    """Valida correspondencia 1 a 1 en CodeCursos y perfila cada entrevista."""
    dir_csv = repo_fuente / "Resultados" / "Consolidado"
    dir_json = repo_fuente / "Resultados" / "Diario"
    dir_wav = repo_fuente / "Resultados" / "Audios"

    if not dir_csv.is_dir() or not dir_json.is_dir() or not dir_wav.is_dir():
        raise FileNotFoundError(
            "No se encontraron Resultados/Consolidado, Diario y Audios en el repositorio fuente."
        )

    csvs = sorted(dir_csv.glob("*.csv"))
    if not csvs:
        raise ValueError(f"No hay archivos CSV en {dir_csv}.")

    entrevistas: list[dict[str, Any]] = []
    for ruta_csv in csvs:
        stem = ruta_csv.stem
        ruta_json = dir_json / f"{stem}.json"
        ruta_wav = dir_wav / f"{stem}.wav"
        if not ruta_json.is_file():
            raise FileNotFoundError(f"Falta JSON Diario emparejado para {stem}: {ruta_json}")
        if not ruta_wav.is_file():
            raise FileNotFoundError(f"Falta WAV emparejado para {stem}: {ruta_wav}")

        perfil = perfilar_entrevista(ruta_csv, min_palabras=min_palabras)
        perfil["ruta_csv"] = ruta_csv
        perfil["ruta_json"] = ruta_json
        perfil["ruta_wav"] = ruta_wav
        entrevistas.append(perfil)

    return entrevistas


def _seleccionar_entrevistas_piloto(
    entrevistas: list[dict[str, Any]],
    semilla: int,
    videos_b: int,
    videos_a: int,
) -> list[tuple[dict[str, Any], str, str]]:
    """Selecciona ``videos_b`` aleatorios y ``videos_a`` de riesgo por candidato."""
    rng = random.Random(semilla)
    por_candidato: dict[str, list[dict[str, Any]]] = {}
    for ent in entrevistas:
        por_candidato.setdefault(ent["candidato_id"], []).append(ent)

    seleccionadas: list[tuple[dict[str, Any], str, str]] = []
    for cid in sorted(por_candidato):
        pool = sorted(por_candidato[cid], key=lambda e: e["stem"])
        if len(pool) < videos_b + videos_a:
            raise ValueError(
                f"Candidato {cid} solo tiene {len(pool)} entrevistas (< {videos_b + videos_a})."
            )

        elegidos_b = rng.sample(pool, videos_b)
        stems_b = {e["stem"] for e in elegidos_b}
        for ent in sorted(elegidos_b, key=lambda e: e["stem"]):
            seleccionadas.append((ent, "B", "aleatorio_simple_sin_reemplazo"))

        restantes = [e for e in pool if e["stem"] not in stems_b]
        # Orden determinista de desempate aleatorio previo a ordenar por riesgo
        desempate = {e["stem"]: rng.random() for e in restantes}
        restantes_ord = sorted(
            restantes,
            key=lambda e: (
                -e["puntaje_riesgo"],
                -e["unmapped_max_words"],
                -e["n_tags_elegibles"],
                desempate[e["stem"]],
            ),
        )
        elegidos_a = restantes_ord[:videos_a]
        for ent in elegidos_a:
            if ent["riesgos_detectados"]:
                crit = "riesgo_prioritario:" + "+".join(ent["riesgos_detectados"])
            else:
                crit = "riesgo_respaldo_sin_senales"
            seleccionadas.append((ent, "A", crit))

    return seleccionadas


def _seleccionar_entrevistas_ampliacion(
    entrevistas: list[dict[str, Any]],
    stems_excluir: set[str],
    semilla: int,
    videos_por_candidato: int,
) -> list[tuple[dict[str, Any], str, str]]:
    """Selecciona ``videos_por_candidato`` aleatorios por candidato excluyendo el piloto."""
    rng = random.Random(semilla + 31)
    por_candidato: dict[str, list[dict[str, Any]]] = {}
    for ent in entrevistas:
        if ent["stem"] not in stems_excluir:
            por_candidato.setdefault(ent["candidato_id"], []).append(ent)

    seleccionadas: list[tuple[dict[str, Any], str, str]] = []
    for cid in sorted(por_candidato):
        pool = sorted(por_candidato[cid], key=lambda e: e["stem"])
        if len(pool) < videos_por_candidato:
            raise ValueError(
                f"Candidato {cid} solo tiene {len(pool)} entrevistas restantes (< {videos_por_candidato})."
            )
        elegidos = rng.sample(pool, videos_por_candidato)
        for ent in sorted(elegidos, key=lambda e: e["stem"]):
            seleccionadas.append((ent, "B", "ampliacion_aleatoria_sin_reemplazo"))

    return seleccionadas


def construir_manifest(
    repo_fuente: Path,
    modo: str = "piloto",
    semilla: int = 20261201,
    videos_b: int = 1,
    videos_a: int = 1,
    videos_por_candidato: int = 3,
    max_microclips: int = 3,
    duracion_clip: float = 10.0,
    duracion_max_completa: float = 12.0,
    duracion_min: float = 2.0,
    min_palabras: int = 10,
    manifest_piloto_excluir: Path | None = None,
) -> dict[str, Any]:
    """Construye el manifest completo para ``piloto``, ``ampliacion``, ``censo_restante`` o ``censo``."""
    entrevistas = _recolectar_entrevistas_emparejadas(repo_fuente, min_palabras=min_palabras)
    offset_vid = 0
    sha_excluido = ""

    if modo == "piloto":
        elegidas = _seleccionar_entrevistas_piloto(
            entrevistas, semilla=semilla, videos_b=videos_b, videos_a=videos_a
        )
    elif modo == "ampliacion":
        if manifest_piloto_excluir is None or not manifest_piloto_excluir.is_file():
            raise FileNotFoundError(
                "El modo 'ampliacion' requiere --manifest-piloto con un archivo valido."
            )
        with manifest_piloto_excluir.open("r", encoding="utf-8") as fh:
            mp = json.load(fh)
        validar_manifest(mp, verificar_hash=False)
        stems_piloto = {v["stem"] for v in mp["videos"]}
        offset_vid = len(mp["videos"])
        sha_excluido = str(mp.get("sha256_manifest") or "")
        elegidas = _seleccionar_entrevistas_ampliacion(
            entrevistas,
            stems_excluir=stems_piloto,
            semilla=semilla,
            videos_por_candidato=videos_por_candidato,
        )
    elif modo == "censo":
        elegidas = [(e, "CENSO", "censo_completo") for e in sorted(entrevistas, key=lambda x: x["stem"])]
    elif modo == "censo_restante":
        if manifest_piloto_excluir is None or not manifest_piloto_excluir.is_file():
            raise FileNotFoundError(
                "El modo 'censo_restante' requiere --manifest-piloto con un archivo valido."
            )
        with manifest_piloto_excluir.open("r", encoding="utf-8") as fh:
            mp = json.load(fh)
        validar_manifest(mp, verificar_hash=False)
        stems_piloto = {v["stem"] for v in mp["videos"]}
        rest = [e for e in sorted(entrevistas, key=lambda x: x["stem"]) if e["stem"] not in stems_piloto]
        elegidas = [(e, "CENSO", "censo_restante_sin_piloto") for e in rest]
    else:
        raise ValueError(f"Modo invalido: {modo}")

    rng = random.Random(semilla + 17)
    elegidas_barajadas = list(elegidas)
    rng.shuffle(elegidas_barajadas)

    videos_out: list[dict[str, Any]] = []
    total_tags = 0
    total_microclips = 0

    for idx_v, (ent, estrato, criterio) in enumerate(elegidas_barajadas, start=1):
        video_uid = f"VID_{offset_vid + idx_v:02d}"
        stem = ent["stem"]
        ruta_csv = ent["ruta_csv"]
        ruta_json = ent["ruta_json"]
        ruta_wav = ent["ruta_wav"]

        dur_wav = duracion_wav_segundos(ruta_wav)
        palabras_diario = cargar_palabras_diario(ruta_json)

        tags_raw = list(ent["tags_elegibles"])
        if not tags_raw:
            raise ValueError(f"La entrevista {stem} no tiene tags elegibles (>= {min_palabras} pal.).")

        # Permutar el orden visible de hablantes para evitar sesgos de orden/volumen
        tags_perm = list(tags_raw)
        rng.shuffle(tags_perm)

        tags_out: list[dict[str, Any]] = []
        for idx_t, t_info in enumerate(tags_perm, start=1):
            tag_uid = f"{video_uid}__T{idx_t:02d}"
            microclips = seleccionar_microclips_tag(
                tag_info=t_info,
                tag_uid=tag_uid,
                duracion_wav=dur_wav,
                palabras_diario=palabras_diario,
                max_microclips=max_microclips,
                duracion_clip=duracion_clip,
                duracion_max_completa=duracion_max_completa,
                duracion_min=duracion_min,
            )
            total_tags += 1
            total_microclips += len(microclips)

            tags_out.append(
                {
                    "tag_uid": tag_uid,
                    "alias_ui": f"Hablante {idx_t}",
                    "speaker_tag": t_info["speaker_tag"],
                    "n_interv_total": t_info["n_interv_total"],
                    "n_interv_ge10": t_info["n_interv_ge10"],
                    "palabras_total": t_info["palabras_total"],
                    "palabras_ge10": t_info["palabras_ge10"],
                    "first_block_idx": t_info["first_block_idx"],
                    "pred_speaker_name": t_info["pred_speaker_name"],
                    "pred_es_candidato": t_info["pred_es_candidato"],
                    "microclips": microclips,
                }
            )

        cid = ent["candidato_id"]
        videos_out.append(
            {
                "video_uid": video_uid,
                "orden_anotacion": idx_v,
                "stem": stem,
                "video_id": ent["video_id"],
                "candidato_id": cid,
                "candidato_nombre": CANDIDATOS_DISPLAY_ACCENT.get(cid, cid),
                "estrato": estrato,
                "criterio_seleccion": criterio,
                "riesgos_detectados": ent["riesgos_detectados"],
                "csv_relpath": f"Resultados/Consolidado/{stem}.csv",
                "json_relpath": f"Resultados/Diario/{stem}.json",
                "wav_relpath": f"Resultados/Audios/{stem}.wav",
                "sha256_csv": sha256_archivo(ruta_csv),
                "sha256_json": sha256_archivo(ruta_json),
                "sha256_wav": sha256_archivo(ruta_wav),
                "duracion_audio_s": round(dur_wav, 3),
                "n_intervenciones_total": ent["n_intervenciones_total"],
                "n_tags_elegibles": len(tags_out),
                "tags": tags_out,
            }
        )

    resumen: dict[str, Any] = {
        "total_videos": len(videos_out),
        "bloque_b": sum(1 for v in videos_out if v["estrato"] == "B"),
        "bloque_a": sum(1 for v in videos_out if v["estrato"] == "A"),
        "total_tags_elegibles": total_tags,
        "total_microclips": total_microclips,
    }

    manifest: dict[str, Any] = {
        "version_esquema": "1.0",
        "fase": modo,
        "fecha_generacion": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "semilla": semilla,
        "repositorio_fuente": str(repo_fuente),
        "parametros": {
            "videos_b_por_candidato": videos_b if modo == "piloto" else 0,
            "videos_a_por_candidato": videos_a if modo == "piloto" else 0,
            "videos_por_candidato": videos_por_candidato if modo == "ampliacion" else 0,
            "manifest_excluido_sha256": sha_excluido,
            "min_palabras_intervencion": min_palabras,
            "max_microclips_por_tag": max_microclips,
            "duracion_clip_s": duracion_clip,
            "duracion_max_completa_s": duracion_max_completa,
            "duracion_min_s": duracion_min,
        },
        "resumen_muestra": resumen,
        "videos": videos_out,
    }
    manifest["sha256_manifest"] = sha256_manifest_canonico(manifest)
    validar_manifest(manifest, verificar_hash=True)
    return manifest


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Muestreo estratificado (piloto o censo) para validacion de Etapa 2."
    )
    parser.add_argument("--repo-fuente", type=Path, default=REPO_FUENTE_DEFAULT)
    parser.add_argument("--salida", type=Path, default=SALIDA_DEFAULT)
    parser.add_argument(
        "--modo",
        choices=["piloto", "ampliacion", "censo_restante", "censo"],
        default="piloto",
    )
    parser.add_argument("--manifest-piloto", type=Path, default=None)
    parser.add_argument("--semilla", type=int, default=20261201)
    parser.add_argument("--videos-b", type=int, default=1)
    parser.add_argument("--videos-a", type=int, default=1)
    parser.add_argument("--videos-por-candidato", type=int, default=3)
    parser.add_argument("--max-microclips", type=int, default=3)
    parser.add_argument("--duracion-clip", type=float, default=10.0)
    parser.add_argument("--duracion-max-completa", type=float, default=12.0)
    parser.add_argument("--sobrescribir", action="store_true")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    if args.salida.exists() and not args.sobrescribir:
        print(f"ERROR: Ya existe {args.salida}. Use --sobrescribir para reemplazarlo.")
        return 2
    if args.videos_b < 0 or args.videos_a < 0 or args.max_microclips < 1:
        print("ERROR: Parametros muestrales fuera de rango.")
        return 2
    if args.modo == "piloto" and (args.videos_b + args.videos_a) < 1:
        print("ERROR: El modo piloto requiere al menos 1 video por candidato.")
        return 2
    if args.modo == "ampliacion" and args.videos_por_candidato < 1:
        print("ERROR: El modo ampliacion requiere al menos 1 video por candidato.")
        return 2

    try:
        manifest = construir_manifest(
            repo_fuente=args.repo_fuente,
            modo=args.modo,
            semilla=args.semilla,
            videos_b=args.videos_b,
            videos_a=args.videos_a,
            videos_por_candidato=args.videos_por_candidato,
            max_microclips=args.max_microclips,
            duracion_clip=args.duracion_clip,
            duracion_max_completa=args.duracion_max_completa,
            manifest_piloto_excluir=args.manifest_piloto,
        )
    except Exception as exc:
        print(f"ERROR de validacion/insumos: {exc}")
        return 1

    args.salida.parent.mkdir(parents=True, exist_ok=True)
    with args.salida.open("w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2, ensure_ascii=False)

    res = manifest["resumen_muestra"]
    print(f"Manifest generado en: {args.salida}")
    print(
        f"Modo: {manifest['fase']} | Videos: {res['total_videos']} "
        f"(B={res['bloque_b']}, A={res['bloque_a']}) | "
        f"Tags elegibles: {res['total_tags_elegibles']} | "
        f"Micro-clips: {res['total_microclips']}"
    )
    print(f"sha256_manifest: {manifest['sha256_manifest']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
