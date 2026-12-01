"""Lectura de insumos de CodeCursos (Consolidado, Diario, Audios y Links) en solo lectura."""

from __future__ import annotations

from collections import defaultdict
import csv
import json
from pathlib import Path
import re
import subprocess
from typing import Any
import wave
import xml.etree.ElementTree as ET
import zipfile

CANDIDATOS_DISPLAY: dict[str, str] = {
    "1_keiko": "Keiko Fujimori",
    "2_rla": "Rafael Lopez Aliaga",
    "3_carlosal": "Carlos Alvarez",
    "4_chau": "Alfonso Lopez Chau",
    "5_jorgeni": "Jorge Nieto Montesinos",
    "6_robertosa": "Roberto Sanchez",
    "7_cesara": "Cesar Acuna",
    "8_cerron": "Vladimir Cerron",
}

CANDIDATOS_DISPLAY_ACCENT: dict[str, str] = {
    "1_keiko": "Keiko Fujimori",
    "2_rla": "Rafael López Aliaga",
    "3_carlosal": "Carlos Álvarez",
    "4_chau": "Alfonso López Chau",
    "5_jorgeni": "Jorge Nieto Montesinos",
    "6_robertosa": "Roberto Sánchez",
    "7_cesara": "César Acuña",
    "8_cerron": "Vladimir Cerrón",
}

PUNTAJES_RIESGO: dict[str, int] = {
    "unmapped_ge50w": 4,
    "low_cand_share": 3,
    "multi_cand_tag": 2,
    "tag_after60_elig": 2,
    "many_speakers_ge5": 1,
}


def _col_a_indice(ref_celda: str) -> int:
    """Convierte referencia de celda Excel (p. ej. 'B12') a indice de columna base 0."""
    letras = "".join(ch for ch in ref_celda if ch.isalpha())
    idx = 0
    for ch in letras:
        idx = idx * 26 + (ord(ch.upper()) - ord("A") + 1)
    return idx - 1


def leer_links_xlsx(ruta_xlsx: Path | str) -> dict[int, str]:
    """Lee las columnas ``ID`` y ``Candidato`` de ``Discursos/Links.xlsx`` sin dependencias externas.

    Args:
        ruta_xlsx: Ruta al archivo Excel ``Links.xlsx``.

    Returns:
        Diccionario ``{video_id: nombre_candidato}``; vacio si el archivo no existe.
    """
    path = Path(ruta_xlsx)
    if not path.is_file():
        return {}

    try:
        with zipfile.ZipFile(path, "r") as zf:
            shared_strings: list[str] = []
            if "xl/sharedStrings.xml" in zf.namelist():
                root_ss = ET.fromstring(zf.read("xl/sharedStrings.xml"))
                for si in root_ss:
                    partes = [t.text or "" for t in si.iter() if t.tag.endswith("}t")]
                    shared_strings.append("".join(partes))

            sheet_name = "xl/worksheets/sheet1.xml"
            if sheet_name not in zf.namelist():
                candidatos_sheet = sorted(
                    n for n in zf.namelist() if n.startswith("xl/worksheets/sheet") and n.endswith(".xml")
                )
                if not candidatos_sheet:
                    return {}
                sheet_name = candidatos_sheet[0]

            root_sh = ET.fromstring(zf.read(sheet_name))
    except (zipfile.BadZipFile, ET.ParseError, OSError):
        return {}

    filas: list[dict[int, str]] = []
    for row_el in root_sh.iter():
        if not row_el.tag.endswith("}row"):
            continue
        valores_fila: dict[int, str] = {}
        for celda in row_el:
            if not celda.tag.endswith("}c"):
                continue
            ref = celda.attrib.get("r", "")
            col_idx = _col_a_indice(ref) if ref else len(valores_fila)
            tipo = celda.attrib.get("t", "")
            val = ""
            if tipo == "inlineStr":
                partes = [t.text or "" for t in celda.iter() if t.tag.endswith("}t")]
                val = "".join(partes)
            else:
                v_el = next((c for c in celda if c.tag.endswith("}v")), None)
                if v_el is not None and v_el.text is not None:
                    raw_val = v_el.text
                    if tipo == "s":
                        try:
                            val = shared_strings[int(raw_val)]
                        except (ValueError, IndexError):
                            val = raw_val
                    else:
                        val = raw_val
            valores_fila[col_idx] = val.strip()
        if valores_fila:
            filas.append(valores_fila)

    if not filas:
        return {}

    encabezado = filas[0]
    col_id = next((c for c, nombre in encabezado.items() if nombre.strip().lower() == "id"), None)
    col_cand = next((c for c, nombre in encabezado.items() if nombre.strip().lower() == "candidato"), None)
    if col_id is None or col_cand is None:
        return {}

    mapeo: dict[int, str] = {}
    for fila in filas[1:]:
        raw_id = fila.get(col_id, "")
        raw_cand = fila.get(col_cand, "")
        if not raw_id or not raw_cand:
            continue
        try:
            vid_id = int(float(raw_id))
        except ValueError:
            continue
        mapeo[vid_id] = raw_cand
    return mapeo


def duracion_wav_segundos(ruta_wav: Path | str) -> float:
    """Obtiene la duracion en segundos de un WAV en solo lectura."""
    path = Path(ruta_wav)
    if not path.is_file():
        raise FileNotFoundError(f"No existe el archivo WAV: {path}")

    try:
        with wave.open(str(path), "rb") as wf:
            frames = wf.getnframes()
            rate = wf.getframerate()
            if rate > 0:
                return float(frames) / float(rate)
    except wave.Error:
        pass

    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(path),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode == 0 and res.stdout.strip():
        return float(res.stdout.strip())
    raise ValueError(f"No se pudo determinar la duracion de {path}")


def _parse_float(valor: Any, defecto: float = 0.0) -> float:
    try:
        return float(valor)
    except (TypeError, ValueError):
        return defecto


def _parse_int(valor: Any, defecto: int = 0) -> int:
    try:
        return int(float(valor))
    except (TypeError, ValueError):
        return defecto


def leer_csv_consolidado(ruta_csv: Path | str) -> list[dict[str, Any]]:
    """Lee un CSV de ``Resultados/Consolidado/`` normalizando tipos de columna."""
    path = Path(ruta_csv)
    if not path.is_file():
        raise FileNotFoundError(f"No existe el CSV consolidado: {path}")

    contenido: list[dict[str, str]] | None = None
    for enc in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            with path.open("r", encoding=enc, newline="") as fh:
                contenido = list(csv.DictReader(fh))
            break
        except UnicodeDecodeError:
            continue

    if contenido is None:
        raise ValueError(f"No se pudo decodificar el CSV: {path}")

    filas: list[dict[str, Any]] = []
    for idx, row in enumerate(contenido):
        texto = str(row.get("Text") or "").strip()
        filas.append(
            {
                "row_idx": idx,
                "ID_Intervencion": _parse_int(row.get("ID_Intervencion"), idx),
                "Start": _parse_float(row.get("Start"), 0.0),
                "End": _parse_float(row.get("End"), 0.0),
                "Speaker_Tag": str(row.get("Speaker_Tag") or "").strip(),
                "Speaker_Name": str(row.get("Speaker_Name") or "").strip(),
                "Contexto_Evento": str(row.get("Contexto_Evento") or "").strip(),
                "Text": texto,
                "word_count": len(texto.split()),
                "Es_Candidato": 1 if _parse_int(row.get("Es_Candidato"), 0) == 1 else 0,
            }
        )
    return filas


def parsear_nombre_stem(stem: str) -> tuple[int, str]:
    """Extrae ``(video_id, candidato_id)`` desde un nombre tipo ``29_3_carlosal``."""
    partes = stem.split("_")
    if len(partes) < 3:
        raise ValueError(f"Nombre de archivo no sigue el patron <ID>_<CID>_<candidato>: {stem}")
    try:
        vid_id = int(partes[0])
    except ValueError as exc:
        raise ValueError(f"Prefijo numerico invalido en stem: {stem}") from exc
    candidato_id = f"{partes[1]}_{partes[2]}"
    return vid_id, candidato_id


def perfilar_entrevista(
    ruta_csv: Path | str,
    min_palabras: int = 10,
) -> dict[str, Any]:
    """Perfil de hablantes y senales de riesgo para una entrevista de ``Consolidado/``.

    Args:
        ruta_csv: Ruta al archivo CSV de ``Resultados/Consolidado/``.
        min_palabras: Umbral de longitud de ``es_intervencion_valida`` (default 10).

    Returns:
        Diccionario con estadisticas por tag y banderas de riesgo de la entrevista.
    """
    path = Path(ruta_csv)
    stem = path.stem
    vid_id, candidato_id = parsear_nombre_stem(stem)
    filas = leer_csv_consolidado(path)

    agrupado: dict[str, dict[str, Any]] = defaultdict(
        lambda: {
            "speaker_tag": "",
            "n_interv_total": 0,
            "n_interv_ge10": 0,
            "palabras_total": 0,
            "palabras_ge10": 0,
            "first_block_idx": 10**9,
            "pred_speaker_names": [],
            "pred_es_candidato_vals": set(),
            "intervenciones_ge10": [],
        }
    )

    total_palabras = 0
    palabras_candidato = 0
    for row in filas:
        tag = row["Speaker_Tag"]
        g = agrupado[tag]
        g["speaker_tag"] = tag
        g["n_interv_total"] += 1
        g["palabras_total"] += row["word_count"]
        g["first_block_idx"] = min(g["first_block_idx"], row["row_idx"])
        g["pred_speaker_names"].append(row["Speaker_Name"])
        g["pred_es_candidato_vals"].add(row["Es_Candidato"])
        if row["word_count"] >= min_palabras:
            g["n_interv_ge10"] += 1
            g["palabras_ge10"] += row["word_count"]
            g["intervenciones_ge10"].append(row)

        total_palabras += row["word_count"]
        if row["Es_Candidato"] == 1:
            palabras_candidato += row["word_count"]

    tags_elegibles: list[dict[str, Any]] = []
    cand_tags: list[str] = []
    unmapped_words_list: list[int] = []
    has_after60_elig = False

    for tag, g in sorted(agrupado.items()):
        pred_name = g["pred_speaker_names"][0] if g["pred_speaker_names"] else tag
        pred_ec = 1 if 1 in g["pred_es_candidato_vals"] else 0
        if pred_ec == 1:
            cand_tags.append(tag)
        if tag == "" or g["n_interv_ge10"] <= 0:
            continue

        if pred_name == tag and g["palabras_total"] >= 50:
            unmapped_words_list.append(g["palabras_total"])
        if g["first_block_idx"] >= 60:
            has_after60_elig = True

        interv_ord = sorted(
            g["intervenciones_ge10"],
            key=lambda r: (r["Start"], r["ID_Intervencion"]),
        )
        tags_elegibles.append(
            {
                "speaker_tag": tag,
                "n_interv_total": g["n_interv_total"],
                "n_interv_ge10": g["n_interv_ge10"],
                "palabras_total": g["palabras_total"],
                "palabras_ge10": g["palabras_ge10"],
                "first_block_idx": g["first_block_idx"],
                "pred_speaker_name": pred_name,
                "pred_es_candidato": pred_ec,
                "intervenciones_ge10": interv_ord,
            }
        )

    pct_cand = (100.0 * palabras_candidato / total_palabras) if total_palabras > 0 else 0.0
    riesgos: list[str] = []
    if unmapped_words_list:
        riesgos.append("unmapped_ge50w")
    if pct_cand < 35.0:
        riesgos.append("low_cand_share")
    if len(cand_tags) > 1:
        riesgos.append("multi_cand_tag")
    if has_after60_elig:
        riesgos.append("tag_after60_elig")
    if len(tags_elegibles) >= 5:
        riesgos.append("many_speakers_ge5")

    puntaje_riesgo = sum(PUNTAJES_RIESGO[r] for r in riesgos)
    return {
        "stem": stem,
        "video_id": vid_id,
        "candidato_id": candidato_id,
        "n_intervenciones_total": len(filas),
        "total_palabras": total_palabras,
        "pct_palabras_candidato": round(pct_cand, 2),
        "n_tags_elegibles": len(tags_elegibles),
        "tags_elegibles": tags_elegibles,
        "tags_vacios_info": agrupado[""] if "" in agrupado else None,
        "riesgos_detectados": riesgos,
        "puntaje_riesgo": puntaje_riesgo,
        "unmapped_max_words": max(unmapped_words_list, default=0),
    }


def calcular_ventana_microclip(
    start: float,
    end: float,
    duracion_wav: float,
    duracion_clip: float = 10.0,
    duracion_max_completa: float = 12.0,
    duracion_min: float = 2.0,
) -> tuple[float, float]:
    """Calcula ventana temporal ``(t_inicio, t_fin)`` acotada a la intervencion y al audio."""
    s = max(0.0, min(float(start), float(duracion_wav)))
    e = max(0.0, min(float(end), float(duracion_wav)))

    if e <= s:
        e = min(float(duracion_wav), s + float(duracion_min))
        if e - s < 0.5 and s > 0.0:
            s = max(0.0, e - float(duracion_min))
        return round(s, 3), round(e, 3)

    dur = e - s
    if dur <= duracion_max_completa:
        if dur < duracion_min and duracion_wav >= duracion_min:
            centro = 0.5 * (s + e)
            s_adj = max(0.0, centro - 0.5 * duracion_min)
            e_adj = min(float(duracion_wav), s_adj + duracion_min)
            if e_adj - s_adj < duracion_min:
                s_adj = max(0.0, e_adj - duracion_min)
            return round(s_adj, 3), round(e_adj, 3)
        return round(s, 3), round(e, 3)

    centro = 0.5 * (s + e)
    mitad = 0.5 * duracion_clip
    t_ini = max(s, centro - mitad)
    t_fin = min(e, t_ini + duracion_clip)
    if t_fin - t_ini < duracion_clip:
        t_ini = max(s, t_fin - duracion_clip)
    return round(t_ini, 3), round(t_fin, 3)


def _interpolar_palabras_diario(diario_data: dict[str, Any]) -> list[tuple[float, float, str]]:
    """Extrae lista de ``(start, end, word)`` interpolando timestamps ausentes por segmento."""
    resultado: list[tuple[float, float, str]] = []
    for seg in diario_data.get("segments", []):
        seg_start = _parse_float(seg.get("start"), 0.0)
        seg_end = max(seg_start, _parse_float(seg.get("end"), seg_start))
        words = seg.get("words")
        if not isinstance(words, list) or not words:
            texto = str(seg.get("text") or "").strip()
            tokens = texto.split()
            if tokens:
                paso = (seg_end - seg_start) / len(tokens)
                for idx, tok in enumerate(tokens):
                    resultado.append((seg_start + idx * paso, seg_start + (idx + 1) * paso, tok))
            continue

        tiempos: list[tuple[float, float] | None] = []
        palabras_txt: list[str] = []
        for w in words:
            txt = str(w.get("word") or "").strip()
            palabras_txt.append(txt)
            ws = w.get("start")
            we = w.get("end")
            if ws is not None and we is not None:
                ws_f = float(ws)
                we_f = max(ws_f, float(we))
                tiempos.append((ws_f, we_f))
            else:
                tiempos.append(None)

        n = len(tiempos)
        idx = 0
        while idx < n:
            if tiempos[idx] is not None:
                idx += 1
                continue
            fin = idx
            while fin + 1 < n and tiempos[fin + 1] is None:
                fin += 1
            t_izq = tiempos[idx - 1][1] if idx > 0 and tiempos[idx - 1] is not None else seg_start
            t_der = tiempos[fin + 1][0] if fin + 1 < n and tiempos[fin + 1] is not None else seg_end
            t_izq = max(t_izq, seg_start)
            t_der = max(t_der, t_izq)
            m = fin - idx + 1
            paso = (t_der - t_izq) / m if m > 0 else 0.0
            for j in range(m):
                tiempos[idx + j] = (t_izq + j * paso, t_izq + (j + 1) * paso)
            idx = fin + 1

        for (ws_f, we_f), txt in zip(tiempos, palabras_txt):  # type: ignore[arg-type]
            if txt:
                resultado.append((ws_f, we_f, txt))
    return resultado


def extraer_texto_ventana(
    palabras_diario: list[tuple[float, float, str]] | None,
    t_inicio: float,
    t_fin: float,
    texto_intervencion: str,
    interv_start: float,
    interv_end: float,
) -> str:
    """Devuelve el texto hablado dentro de ``[t_inicio, t_fin]``."""
    texto_limpio = re.sub(r"\s+", " ", texto_intervencion or "").strip()
    if t_inicio <= interv_start + 0.25 and t_fin >= interv_end - 0.25:
        return texto_limpio

    if palabras_diario:
        seleccion = [
            w
            for ws, we, w in palabras_diario
            if t_inicio - 0.05 <= 0.5 * (ws + we) <= t_fin + 0.05
        ]
        if seleccion:
            return " ".join(seleccion).strip()

    tokens = texto_limpio.split()
    if not tokens or interv_end <= interv_start:
        return texto_limpio

    dur_total = interv_end - interv_start
    frac_ini = max(0.0, min(1.0, (t_inicio - interv_start) / dur_total))
    frac_fin = max(frac_ini, min(1.0, (t_fin - interv_start) / dur_total))
    i0 = int(round(frac_ini * len(tokens)))
    i1 = max(i0 + 1, int(round(frac_fin * len(tokens))))
    return " ".join(tokens[i0:i1]).strip() or texto_limpio


def cargar_palabras_diario(ruta_json: Path | str) -> list[tuple[float, float, str]]:
    """Carga e interpola palabras alineadas de ``Resultados/Diario/*.json``."""
    path = Path(ruta_json)
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    return _interpolar_palabras_diario(data)


def seleccionar_microclips_tag(
    tag_info: dict[str, Any],
    tag_uid: str,
    duracion_wav: float,
    palabras_diario: list[tuple[float, float, str]] | None,
    max_microclips: int = 3,
    duracion_clip: float = 10.0,
    duracion_max_completa: float = 12.0,
    duracion_min: float = 2.0,
) -> list[dict[str, Any]]:
    """Selecciona hasta ``max_microclips`` intervenciones espaciadas (inicio/medio/fin)."""
    intervs = tag_info["intervenciones_ge10"]
    m = len(intervs)
    if m == 0:
        return []

    if max_microclips <= 1 or m == 1:
        pares_sel = [("inicio", intervs[0])]
    elif max_microclips == 2 or m == 2:
        pares_sel = [("inicio", intervs[0]), ("fin", intervs[-1])]
    else:
        pares_sel = [("inicio", intervs[0]), ("medio", intervs[m // 2]), ("fin", intervs[-1])]

    microclips: list[dict[str, Any]] = []
    for k, (posicion, row) in enumerate(pares_sel, start=1):
        t_ini, t_fin = calcular_ventana_microclip(
            start=row["Start"],
            end=row["End"],
            duracion_wav=duracion_wav,
            duracion_clip=duracion_clip,
            duracion_max_completa=duracion_max_completa,
            duracion_min=duracion_min,
        )
        texto_clip = extraer_texto_ventana(
            palabras_diario=palabras_diario,
            t_inicio=t_ini,
            t_fin=t_fin,
            texto_intervencion=row["Text"],
            interv_start=row["Start"],
            interv_end=row["End"],
        )
        clip_uid = f"{tag_uid}__M{k}"
        microclips.append(
            {
                "clip_uid": clip_uid,
                "posicion": posicion,
                "id_intervencion": int(row["ID_Intervencion"]),
                "t_inicio": t_ini,
                "t_fin": t_fin,
                "duracion": round(max(0.0, t_fin - t_ini), 3),
                "texto_clip": texto_clip,
                "archivo_clip": f"{clip_uid}.mp3",
                "sha256_clip": None,
            }
        )
    return microclips
