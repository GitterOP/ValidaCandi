"""Recorte determinista de micro-clips MP3 con ffmpeg y empaquetado ZIP."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

_ETAPA_DIR = Path(__file__).resolve().parents[1]
if str(_ETAPA_DIR) not in sys.path:
    sys.path.insert(0, str(_ETAPA_DIR))

from core.hashes import sha256_archivo, sha256_manifest_canonico
from core.validacion_esquemas import EsquemaInvalidoError, validar_manifest


def _iterar_clips_manifest(manifest: dict):
    for video in manifest["videos"]:
        for tag in video["tags"]:
            for clip in tag["microclips"]:
                yield video, tag, clip


def _iterar_referencias_manifest(manifest: dict):
    refs = manifest.get("referencias_voz")
    if not isinstance(refs, dict):
        return
    for cid in sorted(refs):
        par = refs[cid]
        if not isinstance(par, dict):
            continue
        for tipo in ("externo", "local"):
            ent = par.get(tipo)
            if isinstance(ent, dict) and ent.get("archivo_clip"):
                yield cid, tipo, ent


def _verificar_clips_existentes(manifest: dict, dir_clips: Path) -> int:
    errores = 0
    total = 0
    items = [
        (clip["clip_uid"], clip["archivo_clip"], clip.get("sha256_clip"))
        for _, _, clip in _iterar_clips_manifest(manifest)
    ]
    for cid, tipo, ent in _iterar_referencias_manifest(manifest):
        items.append((f"REF_{cid}_{tipo}", ent["archivo_clip"], ent.get("sha256_clip")))

    for uid, nombre, esperado in items:
        total += 1
        ruta = dir_clips / nombre
        if not esperado:
            print(f"FALLO {uid}: sha256_clip es null en el manifest.")
            errores += 1
            continue
        if not ruta.is_file():
            print(f"FALLO {uid}: falta el archivo {ruta}.")
            errores += 1
            continue
        actual = sha256_archivo(ruta)
        if actual != esperado:
            print(f"FALLO {uid}: hash distinto (esperado={esperado[:12]}, actual={actual[:12]}).")
            errores += 1

    if errores:
        print(f"Verificacion fallida: {errores} audio(s) con problemas.")
        return 1
    print(f"Verificacion exitosa: {total} audio(s) intactos en {dir_clips}.")
    return 0


def _recortar_clip_ffmpeg(
    ruta_wav: Path,
    ruta_mp3: Path,
    inicio_s: float,
    duracion_s: float,
    canales: int = 1,
    frecuencia_hz: int = 16000,
    bitrate_kbps: int = 64,
) -> None:
    cmd = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-ss",
        f"{inicio_s:.3f}",
        "-t",
        f"{duracion_s:.3f}",
        "-i",
        str(ruta_wav),
        "-ac",
        str(canales),
        "-ar",
        str(frecuencia_hz),
        "-b:a",
        f"{bitrate_kbps}k",
        "-map_metadata",
        "-1",
        str(ruta_mp3),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"ffmpeg fallo para {ruta_mp3.name}: {res.stderr.strip()}")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Recorta micro-clips MP3 desde CodeCursos y crea clips_piloto.zip."
    )
    parser.add_argument(
        "--manifest",
        type=Path,
        default=_ETAPA_DIR / "muestreo" / "manifest_piloto.json",
    )
    parser.add_argument("--repo-fuente", type=Path, default=None)
    parser.add_argument(
        "--dir-clips",
        type=Path,
        default=_ETAPA_DIR / "muestreo" / "clips",
    )
    parser.add_argument("--zip-salida", type=Path, default=None)
    parser.add_argument("--solo-verificar", action="store_true")
    parser.add_argument(
        "--catalogo-referencias",
        type=Path,
        default=None,
        help="Opcional: catalogo_referencias.json aprobado para incluir voces de referencia.",
    )
    parser.add_argument(
        "--reutilizar-existentes",
        action="store_true",
        help="Reutiliza MP3 existentes cuyo sha256_clip coincida sin re-ejecutar ffmpeg.",
    )
    return parser.parse_args(argv)


def _cargar_referencias_desde_catalogo(
    ruta_catalogo: Path,
    dir_clips: Path,
) -> dict[str, dict]:
    """Copia los MP3 aprobados de referencia a ``dir_clips`` y construye ``referencias_voz``."""
    with ruta_catalogo.open("r", encoding="utf-8") as fh:
        catalogo = json.load(fh)

    referencias_voz: dict[str, dict] = {}
    externos = catalogo.get("externos", {})
    locales = catalogo.get("locales", {})
    candidatos = sorted(set(externos.keys()) | set(locales.keys()))

    for cid in candidatos:
        par: dict[str, dict] = {}
        ext = externos.get(cid)
        if isinstance(ext, dict) and ext.get("estado") == "ok":
            src = Path(ext["ruta_absoluta"])
            if not src.is_file():
                src = ruta_catalogo.parent / ext["archivo"]
            if not src.is_file():
                raise FileNotFoundError(f"Falta referencia externa para {cid}: {src}")
            dst_name = f"ref_ext_{cid}.mp3"
            dst = dir_clips / dst_name
            shutil.copy2(src, dst)
            par["externo"] = {
                "archivo_clip": dst_name,
                "duracion": float(ext["duracion_s"]),
                "fuente_etiqueta": "Externo (YouTube)",
                "url": str(ext.get("url") or ""),
                "canal": str(ext.get("canal") or ""),
                "titulo": str(ext.get("titulo") or ""),
                "t_inicio": float(ext["t_inicio"]),
                "t_fin": float(ext["t_fin"]),
                "sha256_clip": sha256_archivo(dst),
            }

        loc = locales.get(cid)
        if isinstance(loc, dict) and loc.get("archivo"):
            src = Path(loc["ruta_absoluta"])
            if not src.is_file():
                src = ruta_catalogo.parent / loc["archivo"]
            if not src.is_file():
                raise FileNotFoundError(f"Falta referencia local para {cid}: {src}")
            dst_name = f"ref_loc_{cid}.mp3"
            dst = dir_clips / dst_name
            shutil.copy2(src, dst)
            par["local"] = {
                "archivo_clip": dst_name,
                "duracion": float(loc["duracion_s"]),
                "fuente_etiqueta": "Local (entrevista fuera del piloto)",
                "stem": str(loc.get("stem") or ""),
                "t_inicio": float(loc["t_inicio"]),
                "t_fin": float(loc["t_fin"]),
                "texto": str(loc.get("texto") or ""),
                "sha256_clip": sha256_archivo(dst),
            }

        if par:
            referencias_voz[cid] = par

    return referencias_voz


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if not args.manifest.is_file():
        print(f"ERROR: No existe el manifest: {args.manifest}")
        return 1

    try:
        with args.manifest.open("r", encoding="utf-8") as fh:
            manifest = json.load(fh)
        validar_manifest(manifest, verificar_hash=True)
    except (json.JSONDecodeError, EsquemaInvalidoError) as exc:
        print(f"ERROR: Manifest invalido: {exc}")
        return 1

    if args.solo_verificar:
        return _verificar_clips_existentes(manifest, args.dir_clips)

    if shutil.which("ffmpeg") is None:
        print("ERROR: 'ffmpeg' no esta disponible en PATH.")
        return 2

    repo_fuente = Path(args.repo_fuente or manifest["repositorio_fuente"])
    for video in manifest["videos"]:
        ruta_wav = repo_fuente / video["wav_relpath"]
        if not ruta_wav.is_file():
            print(f"ERROR: Falta WAV fuente: {ruta_wav}")
            return 1
        actual_wav = sha256_archivo(ruta_wav)
        if actual_wav != video["sha256_wav"]:
            print(
                f"ERROR de integridad: {video['wav_relpath']} cambio respecto al manifest "
                f"(esperado={video['sha256_wav'][:12]}, actual={actual_wav[:12]})."
            )
            return 1

    args.dir_clips.mkdir(parents=True, exist_ok=True)
    zip_salida = args.zip_salida or (args.dir_clips / f"clips_{manifest['fase']}.zip")
    zip_salida.parent.mkdir(parents=True, exist_ok=True)

    archivos_mp3: list[Path] = []
    reutilizados = 0
    recortados = 0
    try:
        for video, _, clip in _iterar_clips_manifest(manifest):
            ruta_wav = repo_fuente / video["wav_relpath"]
            ruta_mp3 = args.dir_clips / clip["archivo_clip"]
            esperado_clip = clip.get("sha256_clip")
            if (
                args.reutilizar_existentes
                and esperado_clip
                and ruta_mp3.is_file()
                and sha256_archivo(ruta_mp3) == esperado_clip
            ):
                archivos_mp3.append(ruta_mp3)
                reutilizados += 1
                continue

            dur = max(0.5, float(clip["t_fin"]) - float(clip["t_inicio"]))
            _recortar_clip_ffmpeg(
                ruta_wav=ruta_wav,
                ruta_mp3=ruta_mp3,
                inicio_s=float(clip["t_inicio"]),
                duracion_s=dur,
            )
            clip["sha256_clip"] = sha256_archivo(ruta_mp3)
            archivos_mp3.append(ruta_mp3)
            recortados += 1
    except Exception as exc:
        print(f"ERROR en ffmpeg: {exc}")
        return 2

    if args.catalogo_referencias is not None:
        if not args.catalogo_referencias.is_file():
            print(f"ERROR: No existe el catalogo de referencias: {args.catalogo_referencias}")
            return 1
        refs_voz = _cargar_referencias_desde_catalogo(args.catalogo_referencias, args.dir_clips)
        manifest["referencias_voz"] = refs_voz
        n_refs = sum(len(par) for par in refs_voz.values())
        manifest["resumen_muestra"]["total_referencias_voz"] = n_refs
        manifest["sha256_manifest"] = sha256_manifest_canonico(manifest)
    elif sha256_manifest_canonico(manifest) != manifest["sha256_manifest"]:
        print("ERROR interno: sha256_manifest cambio al actualizar sha256_clip.")
        return 1

    for _, _, ent in _iterar_referencias_manifest(manifest):
        ruta_ref = args.dir_clips / ent["archivo_clip"]
        if not ruta_ref.is_file():
            print(f"ERROR: Falta archivo de referencia {ruta_ref}.")
            return 1
        ent["sha256_clip"] = sha256_archivo(ruta_ref)
        archivos_mp3.append(ruta_ref)

    validar_manifest(manifest, verificar_hash=True)

    with args.manifest.open("w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2, ensure_ascii=False)

    with zipfile.ZipFile(zip_salida, "w", compression=zipfile.ZIP_STORED) as zf:
        for ruta_mp3 in archivos_mp3:
            zf.write(ruta_mp3, arcname=ruta_mp3.name)

    tamano_mb = zip_salida.stat().st_size / (1024 * 1024)
    print(
        f"Audios empaquetados: {len(archivos_mp3)} "
        f"(recortados={recortados}, reutilizados={reutilizados}, referencias={len(archivos_mp3) - recortados - reutilizados})"
    )
    print(f"ZIP generado: {zip_salida} ({tamano_mb:.2f} MB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
