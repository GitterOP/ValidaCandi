"""Genera clips de referencia locales (fuera del piloto) y externos (YouTube) para validacion humana."""

from __future__ import annotations

import argparse
import base64
import html as html_lib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from typing import Any

_ETAPA_DIR = Path(__file__).resolve().parents[1]
if str(_ETAPA_DIR) not in sys.path:
    sys.path.insert(0, str(_ETAPA_DIR))

from core.hashes import sha256_archivo
from core.io_consolidado import (
    CANDIDATOS_DISPLAY_ACCENT,
    cargar_palabras_diario,
    duracion_wav_segundos,
    extraer_texto_ventana,
    leer_csv_consolidado,
)

REPO_FUENTE_DEFAULT = Path("/home/jd/Escritorio/CodeCursos")
MANIFEST_PILOTO_DEFAULT = _ETAPA_DIR / "muestreo" / "manifest_piloto.json"
DIR_SALIDA_DEFAULT = _ETAPA_DIR / "muestreo" / "clips" / "referencias_revision"

REFERENCIAS_LOCALES: dict[str, dict[str, Any]] = {
    "1_keiko": {"stem": "3_1_keiko", "id_intervencion": 70, "t_inicio": 2756.3, "t_fin": 2768.3},
    "2_rla": {"stem": "14_2_rla", "id_intervencion": 94, "t_inicio": 2395.01, "t_fin": 2407.01},
    "3_carlosal": {"stem": "27_3_carlosal", "id_intervencion": 21, "t_inicio": 250.1, "t_fin": 262.1},
    "4_chau": {"stem": "32_4_chau", "id_intervencion": 49, "t_inicio": 863.4, "t_fin": 875.4},
    "5_jorgeni": {"stem": "42_5_jorgeni", "id_intervencion": 59, "t_inicio": 1093.18, "t_fin": 1105.18},
    "6_robertosa": {"stem": "53_6_robertosa", "id_intervencion": 45, "t_inicio": 1355.3, "t_fin": 1367.3},
    "7_cesara": {"stem": "61_7_cesara", "id_intervencion": 53, "t_inicio": 785.1, "t_fin": 797.1},
    "8_cerron": {"stem": "72_8_cerron", "id_intervencion": 36, "t_inicio": 1026.15, "t_fin": 1038.15},
}

REFERENCIAS_EXTERNAS: dict[str, list[dict[str, Any]]] = {
    "1_keiko": [
        {"video_id": "4SeCW9dr5gw", "t_inicio": 60.0, "t_fin": 72.0},
        {"video_id": "MkPp6zkLeww", "t_inicio": 25.0, "t_fin": 37.0},
    ],
    "2_rla": [
        {"video_id": "doDu4LM8lfA", "t_inicio": 15.0, "t_fin": 27.0},
        {"video_id": "_ySamWlyzD8", "t_inicio": 45.0, "t_fin": 57.0},
    ],
    "3_carlosal": [
        {"video_id": "M4igg3TyEPc", "t_inicio": 27.0, "t_fin": 39.0},
        {"video_id": "HlJpmWOGm_w", "t_inicio": 35.0, "t_fin": 47.0},
    ],
    "4_chau": [
        {"video_id": "_qFHEYHE3Es", "t_inicio": 37.0, "t_fin": 49.0},
        {"video_id": "wGMgrp1QdjU", "t_inicio": 180.0, "t_fin": 192.0},
    ],
    "5_jorgeni": [
        {"video_id": "0Tw1T6nU_YI", "t_inicio": 18.0, "t_fin": 30.0},
        {"video_id": "ChVR-HP5vtI", "t_inicio": 45.0, "t_fin": 57.0},
    ],
    "6_robertosa": [
        {"video_id": "1ML7XfA4xXU", "t_inicio": 15.0, "t_fin": 27.0},
        {"video_id": "uIK6kgVnprY", "t_inicio": 35.0, "t_fin": 47.0},
    ],
    "7_cesara": [
        {"video_id": "8HPdPyTAZUk", "t_inicio": 51.0, "t_fin": 63.0},
        {"video_id": "9L1wSjmp3dg", "t_inicio": 12.0, "t_fin": 24.0},
    ],
    "8_cerron": [
        {"video_id": "yEycEqTovro", "t_inicio": 30.0, "t_fin": 42.0},
        {"video_id": "5IvGSKBuc08", "t_inicio": 45.0, "t_fin": 57.0},
    ],
}


def _resolver_yt_dlp(ruta_arg: Path | None) -> str:
    if ruta_arg is not None and ruta_arg.is_file():
        return str(ruta_arg)
    venv_yt = _ETAPA_DIR.parent / ".venv" / "bin" / "yt-dlp"
    if venv_yt.is_file():
        return str(venv_yt)
    en_path = shutil.which("yt-dlp")
    if en_path:
        return en_path
    conda_yt = Path("/home/jd/miniconda3/bin/yt-dlp")
    if conda_yt.is_file():
        return str(conda_yt)
    raise FileNotFoundError("No se encontro yt-dlp en .venv, PATH ni en /home/jd/miniconda3/bin/yt-dlp.")


def _args_js_runtime() -> list[str]:
    if shutil.which("node") is not None:
        return ["--js-runtimes", "node"]
    return []


def _duracion_mp3(ruta_mp3: Path) -> float:
    res = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(ruta_mp3),
        ],
        capture_output=True,
        text=True,
    )
    if res.returncode == 0 and res.stdout.strip():
        return round(float(res.stdout.strip()), 3)
    return 0.0


def _recortar_audio_ffmpeg(ruta_in: Path, ruta_mp3: Path, t_inicio: float, t_fin: float) -> None:
    dur = max(1.0, float(t_fin) - float(t_inicio))
    cmd = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        f"{t_inicio:.3f}",
        "-t",
        f"{dur:.3f}",
        "-i",
        str(ruta_in),
        "-ac",
        "1",
        "-ar",
        "16000",
        "-b:a",
        "64k",
        "-map_metadata",
        "-1",
        str(ruta_mp3),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"ffmpeg fallo para {ruta_mp3.name}: {res.stderr.strip()}")


def _generar_locales(
    repo_fuente: Path,
    manifest_piloto: Path,
    dir_locales: Path,
    candidatos_filtro: set[str] | None = None,
) -> dict[str, dict[str, Any]]:
    stems_piloto: set[str] = set()
    if manifest_piloto.is_file():
        with manifest_piloto.open("r", encoding="utf-8") as fh:
            mp = json.load(fh)
        stems_piloto = {v["stem"] for v in mp.get("videos", [])}

    dir_locales.mkdir(parents=True, exist_ok=True)
    resultados: dict[str, dict[str, Any]] = {}

    for cid in sorted(REFERENCIAS_LOCALES):
        if candidatos_filtro and cid not in candidatos_filtro:
            continue
        cfg = REFERENCIAS_LOCALES[cid]
        stem = cfg["stem"]
        if stem in stems_piloto:
            raise ValueError(f"El stem local de referencia {stem} pertenece al piloto.")

        ruta_csv = repo_fuente / "Resultados" / "Consolidado" / f"{stem}.csv"
        ruta_json = repo_fuente / "Resultados" / "Diario" / f"{stem}.json"
        ruta_wav = repo_fuente / "Resultados" / "Audios" / f"{stem}.wav"

        filas = leer_csv_consolidado(ruta_csv)
        fila = next((r for r in filas if r["ID_Intervencion"] == cfg["id_intervencion"]), None)
        if fila is None:
            raise ValueError(f"No existe ID_Intervencion={cfg['id_intervencion']} en {stem}.csv")

        dur_wav = duracion_wav_segundos(ruta_wav)
        t_ini = max(0.0, float(cfg["t_inicio"]))
        t_fin = min(dur_wav, float(cfg["t_fin"]))
        palabras_diario = cargar_palabras_diario(ruta_json)
        texto = extraer_texto_ventana(
            palabras_diario=palabras_diario,
            t_inicio=t_ini,
            t_fin=t_fin,
            texto_intervencion=fila["Text"],
            interv_start=fila["Start"],
            interv_end=fila["End"],
        )

        ruta_mp3 = dir_locales / f"ref_loc_{cid}.mp3"
        _recortar_audio_ffmpeg(ruta_wav, ruta_mp3, t_ini, t_fin)
        dur_real = _duracion_mp3(ruta_mp3)

        resultados[cid] = {
            "candidato_id": cid,
            "candidato_nombre": CANDIDATOS_DISPLAY_ACCENT.get(cid, cid),
            "stem": stem,
            "id_intervencion": cfg["id_intervencion"],
            "speaker_name_origen": fila["Speaker_Name"],
            "t_inicio": t_ini,
            "t_fin": t_fin,
            "duracion_s": dur_real,
            "texto": texto,
            "archivo": str(ruta_mp3.relative_to(dir_locales.parent)),
            "ruta_absoluta": str(ruta_mp3),
            "tamano_kb": round(ruta_mp3.stat().st_size / 1024.0, 1),
            "sha256": sha256_archivo(ruta_mp3),
        }
        print(f"[LOCAL OK] {cid}: {stem} [{t_ini}-{t_fin}s] -> {ruta_mp3.name} ({dur_real}s)")

    return resultados


def _obtener_metadatos_youtube(yt_dlp_bin: str, url: str) -> dict[str, str]:
    res = subprocess.run(
        [
            yt_dlp_bin,
            "--no-warnings",
            "--no-playlist",
            *_args_js_runtime(),
            "--print",
            "%(title)s\t%(channel)s\t%(duration)s",
            url,
        ],
        capture_output=True,
        text=True,
        timeout=45,
    )
    if res.returncode == 0 and res.stdout.strip():
        partes = res.stdout.strip().splitlines()[-1].split("\t")
        return {
            "titulo": partes[0] if len(partes) > 0 else "",
            "canal": partes[1] if len(partes) > 1 else "",
            "duracion_video_s": partes[2] if len(partes) > 2 else "",
        }
    return {"titulo": "", "canal": "", "duracion_video_s": ""}


def _descargar_tramo_youtube(
    yt_dlp_bin: str,
    url: str,
    t_inicio: float,
    t_fin: float,
    ruta_mp3: Path,
) -> tuple[bool, str]:
    if ruta_mp3.exists():
        ruta_mp3.unlink()

    js_args = _args_js_runtime()
    # Intento 1: descarga directa de seccion con yt-dlp
    out_tpl = str(ruta_mp3.with_suffix(".%(ext)s"))
    cmd_sec = [
        yt_dlp_bin,
        "--no-warnings",
        "--no-playlist",
        *js_args,
        "-f",
        "bestaudio/best",
        "--download-sections",
        f"*{int(t_inicio)}-{int(t_fin)}",
        "--force-keyframes-at-cuts",
        "-x",
        "--audio-format",
        "mp3",
        "--postprocessor-args",
        "ffmpeg:-ac 1 -ar 16000 -b:a 64k -map_metadata -1",
        "-o",
        out_tpl,
        url,
    ]
    res = subprocess.run(cmd_sec, capture_output=True, text=True, timeout=120)
    if res.returncode == 0 and ruta_mp3.is_file() and ruta_mp3.stat().st_size > 1000:
        dur = _duracion_mp3(ruta_mp3)
        if dur >= 4.0:
            return True, "download-sections"

    # Intento 2 (fallback): descargar audio en temporal y recortar exactamente con ffmpeg
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_tpl = str(Path(tmpdir) / "full.%(ext)s")
        cmd_full = [
            yt_dlp_bin,
            "--no-warnings",
            "--no-playlist",
            *js_args,
            "-f",
            "bestaudio/best",
            "-o",
            tmp_tpl,
            url,
        ]
        res_full = subprocess.run(cmd_full, capture_output=True, text=True, timeout=180)
        if res_full.returncode == 0:
            descargados = list(Path(tmpdir).glob("full.*"))
            if descargados:
                _recortar_audio_ffmpeg(descargados[0], ruta_mp3, t_inicio, t_fin)
                if ruta_mp3.is_file() and _duracion_mp3(ruta_mp3) >= 4.0:
                    return True, "full-plus-ffmpeg"
        err = (res_full.stderr or res.stderr or "Error desconocido").strip()
        return False, err[:300]


def _generar_externos(
    yt_dlp_bin: str,
    dir_externos: Path,
    candidatos_filtro: set[str] | None = None,
) -> dict[str, dict[str, Any]]:
    dir_externos.mkdir(parents=True, exist_ok=True)
    resultados: dict[str, dict[str, Any]] = {}

    for cid in sorted(REFERENCIAS_EXTERNAS):
        if candidatos_filtro and cid not in candidatos_filtro:
            continue
        candidatos_yt = REFERENCIAS_EXTERNAS[cid]
        ruta_mp3 = dir_externos / f"ref_ext_{cid}.mp3"
        exito = False
        ultimo_err = ""

        for intento in candidatos_yt:
            vid = intento["video_id"]
            url = f"https://www.youtube.com/watch?v={vid}"
            t_ini = float(intento["t_inicio"])
            t_fin = float(intento["t_fin"])
            meta = _obtener_metadatos_youtube(yt_dlp_bin, url)
            ok, detalle = _descargar_tramo_youtube(yt_dlp_bin, url, t_ini, t_fin, ruta_mp3)
            if ok:
                dur_real = _duracion_mp3(ruta_mp3)
                resultados[cid] = {
                    "candidato_id": cid,
                    "candidato_nombre": CANDIDATOS_DISPLAY_ACCENT.get(cid, cid),
                    "estado": "ok",
                    "metodo": detalle,
                    "video_id": vid,
                    "url": url,
                    "titulo": meta["titulo"],
                    "canal": meta["canal"],
                    "t_inicio": t_ini,
                    "t_fin": t_fin,
                    "duracion_s": dur_real,
                    "archivo": str(ruta_mp3.relative_to(dir_externos.parent)),
                    "ruta_absoluta": str(ruta_mp3),
                    "tamano_kb": round(ruta_mp3.stat().st_size / 1024.0, 1),
                    "sha256": sha256_archivo(ruta_mp3),
                }
                print(
                    f"[EXTERNO OK] {cid}: {vid} [{t_ini}-{t_fin}s] -> {ruta_mp3.name} "
                    f"({dur_real}s, {detalle})"
                )
                exito = True
                break
            ultimo_err = detalle
            print(f"[EXTERNO REINTENTO] {cid}: fallo {vid} ({detalle[:120]})")

        if not exito:
            resultados[cid] = {
                "candidato_id": cid,
                "candidato_nombre": CANDIDATOS_DISPLAY_ACCENT.get(cid, cid),
                "estado": "error",
                "error": ultimo_err,
            }
            print(f"[EXTERNO ERROR] {cid}: no se pudo descargar ({ultimo_err[:120]})")

    return resultados


def _render_audio_html(ruta_mp3: Path) -> str:
    b64 = base64.b64encode(ruta_mp3.read_bytes()).decode("ascii")
    return (
        '<audio controls style="width:100%;height:36px;">'
        f'<source src="data:audio/mp3;base64,{b64}" type="audio/mpeg" />'
        "</audio>"
    )


def _generar_html_revision(catalogo: dict[str, Any], ruta_html: Path) -> None:
    tarjetas: list[str] = []
    for cid in sorted(CANDIDATOS_DISPLAY_ACCENT):
        nombre = CANDIDATOS_DISPLAY_ACCENT[cid]
        loc = catalogo.get("locales", {}).get(cid)
        ext = catalogo.get("externos", {}).get(cid)

        bloque_ext = "<p style='color:#b91c1c;'>No disponible.</p>"
        if ext and ext.get("estado") == "ok":
            audio_ext = _render_audio_html(Path(ext["ruta_absoluta"]))
            bloque_ext = f"""
            <div style="font-size:13px;color:#475569;margin-bottom:6px;">
              <strong>Canal:</strong> {html_lib.escape(ext.get('canal') or 'N/D')} |
              <strong>Tramo:</strong> {ext['t_inicio']:.0f}s - {ext['t_fin']:.0f}s ({ext['duracion_s']:.1f}s) |
              <a href="{html_lib.escape(ext['url'])}" target="_blank">Abrir en YouTube</a><br/>
              <em>{html_lib.escape(ext.get('titulo') or '')}</em>
            </div>
            {audio_ext}
            """
        elif ext:
            bloque_ext = f"<p style='color:#b91c1c;'>Error: {html_lib.escape(ext.get('error', ''))}</p>"

        bloque_loc = "<p style='color:#b91c1c;'>No disponible.</p>"
        if loc:
            audio_loc = _render_audio_html(Path(loc["ruta_absoluta"]))
            bloque_loc = f"""
            <div style="font-size:13px;color:#475569;margin-bottom:6px;">
              <strong>Archivo:</strong> <code>{html_lib.escape(loc['stem'])}</code> (interv. {loc['id_intervencion']}) |
              <strong>Tramo:</strong> {loc['t_inicio']:.1f}s - {loc['t_fin']:.1f}s ({loc['duracion_s']:.1f}s)
            </div>
            {audio_loc}
            <div style="margin-top:8px;padding:8px;background:#f8fafc;border:1px solid #e2e8f0;border-radius:6px;font-size:13px;">
              {html_lib.escape(loc.get('texto') or '')}
            </div>
            """

        tarjetas.append(
            f"""
            <section style="border:1px solid #cbd5e1;border-radius:10px;padding:16px;margin-bottom:18px;background:#ffffff;">
              <h2 style="margin:0 0 12px 0;font-size:18px;color:#0f172a;">{html_lib.escape(nombre)} <code>({cid})</code></h2>
              <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px;">
                <div style="border:1px solid #e2e8f0;border-radius:8px;padding:12px;background:#f8fafc;">
                  <h3 style="margin:0 0 8px 0;font-size:15px;color:#0369a1;">Referencia Externa (YouTube fuera de CodeCursos)</h3>
                  {bloque_ext}
                </div>
                <div style="border:1px solid #e2e8f0;border-radius:8px;padding:12px;background:#f8fafc;">
                  <h3 style="margin:0 0 8px 0;font-size:15px;color:#15803d;">Referencia Local (Entrevista fuera del piloto)</h3>
                  {bloque_loc}
                </div>
              </div>
            </section>
            """
        )

    html_doc = f"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <title>Revision de Clips de Referencia — Etapa 2</title>
</head>
<body style="font-family:system-ui,-apple-system,sans-serif;max-width:1180px;margin:24px auto;padding:0 16px;background:#f1f5f9;color:#0f172a;">
  <h1 style="margin-bottom:6px;">Revision de Voces de Referencia — Etapa 2</h1>
  <p style="margin-top:0;color:#475569;">
    Escucha y valida cada par de clips (~12 s): <strong>Externa</strong> (YouTube independiente de CodeCursos) y
    <strong>Local</strong> (entrevistas de CodeCursos excluidas del piloto).
  </p>
  {''.join(tarjetas)}
</body>
</html>
"""
    ruta_html.write_text(html_doc, encoding="utf-8")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Genera clips de referencia locales y externos.")
    parser.add_argument("--repo-fuente", type=Path, default=REPO_FUENTE_DEFAULT)
    parser.add_argument("--manifest-piloto", type=Path, default=MANIFEST_PILOTO_DEFAULT)
    parser.add_argument("--dir-salida", type=Path, default=DIR_SALIDA_DEFAULT)
    parser.add_argument("--yt-dlp", type=Path, default=None)
    parser.add_argument("--solo-locales", action="store_true")
    parser.add_argument("--solo-externos", action="store_true")
    parser.add_argument("--candidatos", nargs="*", default=None)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if shutil.which("ffmpeg") is None or shutil.which("ffprobe") is None:
        print("ERROR: ffmpeg y ffprobe son requeridos en PATH.")
        return 2

    filtro = set(args.candidatos) if args.candidatos else None
    args.dir_salida.mkdir(parents=True, exist_ok=True)
    catalogo_path = args.dir_salida / "catalogo_referencias.json"
    catalogo: dict[str, Any] = {"locales": {}, "externos": {}}
    if catalogo_path.is_file():
        try:
            catalogo = json.loads(catalogo_path.read_text(encoding="utf-8"))
        except Exception:
            pass

    if not args.solo_externos:
        nuevos_loc = _generar_locales(
            repo_fuente=args.repo_fuente,
            manifest_piloto=args.manifest_piloto,
            dir_locales=args.dir_salida / "locales",
            candidatos_filtro=filtro,
        )
        catalogo.setdefault("locales", {}).update(nuevos_loc)

    if not args.solo_locales:
        yt_bin = _resolver_yt_dlp(args.yt_dlp)
        nuevos_ext = _generar_externos(
            yt_dlp_bin=yt_bin,
            dir_externos=args.dir_salida / "externos",
            candidatos_filtro=filtro,
        )
        catalogo.setdefault("externos", {}).update(nuevos_ext)

    catalogo_path.write_text(json.dumps(catalogo, indent=2, ensure_ascii=False), encoding="utf-8")
    ruta_html = args.dir_salida / "revisar_referencias.html"
    _generar_html_revision(catalogo, ruta_html)

    n_loc = len(catalogo.get("locales", {}))
    n_ext_ok = sum(1 for v in catalogo.get("externos", {}).values() if v.get("estado") == "ok")
    print(f"Resumen: {n_loc}/8 locales, {n_ext_ok}/8 externos OK.")
    print(f"Catalogo: {catalogo_path}")
    print(f"Visor HTML: {ruta_html}")
    return 0 if (args.solo_locales or n_ext_ok == 8) else 1


if __name__ == "__main__":
    raise SystemExit(main())
