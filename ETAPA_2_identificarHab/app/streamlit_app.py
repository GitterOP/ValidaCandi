"""Aplicacion de anotacion humana (Streamlit) para la Etapa 2: Identificacion de Hablantes."""

from __future__ import annotations

import base64
from datetime import datetime, timezone
import html as html_lib
import json
from pathlib import Path
import sys
import tempfile
import time
from typing import Any

import streamlit as st
import streamlit.components.v1 as components

_ETAPA_DIR = Path(__file__).resolve().parents[1]
if str(_ETAPA_DIR) not in sys.path:
    sys.path.insert(0, str(_ETAPA_DIR))

from app.cargador_clips import (
    DIR_CLIPS_LOCAL_DEFAULT,
    autodetectar_manifest_desde_zip,
    descargar_clips_desde_url,
    descubrir_manifests_disponibles,
    extraer_zip_y_verificar,
    verificar_directorio_clips,
)
from app.estado_anotacion import (
    acumular_tiempo_video,
    calcular_progreso,
    construir_payload_exportacion,
    crear_estado_inicial,
    importar_y_fusionar_anotacion,
    siguiente_video_pendiente_idx,
    validar_tag_para_completar,
    video_esta_completo,
    videos_ordenados_para_ui,
)

VERSION_GUIA = "1.0"
VERSION_APP = "1.0"

OPCIONES_ETIQUETA = [
    "",
    "candidato",
    "otro",
    "mixto",
    "no_determinable",
]

ETIQUETAS_TEXTO = {
    "": "Sin evaluar",
    "candidato": "Candidato foco",
    "otro": "Otro hablante",
    "mixto": "Mixto (dos voces en el mismo hablante)",
    "no_determinable": "No determinable",
}

MOTIVOS_TEXTO = {
    "": "Selecciona un motivo...",
    "audio_inaudible": "Audio inaudible o muy cortado",
    "solo_ruido_musica": "Solo musica, cortina o ruido sin habla",
    "voz_irreconocible": "Voz irreconocible sin contexto suficiente",
    "otro": "Otro motivo (explicar en notas)",
}

POSICION_TEXTO = {
    "inicio": "Inicio",
    "medio": "Medio",
    "fin": "Fin",
}


@st.cache_resource
def _obtener_manifests_cached() -> list[dict[str, Any]]:
    return descubrir_manifests_disponibles()


@st.cache_resource
def _descargar_clips_desde_secrets(
    url: str,
    token: str,
    sha_manifest: str,
) -> tuple[str | None, list[str]]:
    manifests = _obtener_manifests_cached()
    manifest = next((m for m in manifests if m["sha256_manifest"] == sha_manifest), manifests[0])
    dir_cache = Path(tempfile.gettempdir()) / "validacandi_etapa2_clips" / sha_manifest[:16]
    ok, errores = descargar_clips_desde_url(url, token or None, manifest, dir_cache)
    return (str(dir_cache) if ok else None), errores


def _render_reproductor_microclip(
    ruta_mp3: Path,
    clip_uid: str,
    duracion_s: float,
    bg_color: str = "#f8fafc",
    border_color: str = "#d0d7de",
) -> None:
    """Renderiza reproductor HTML5 compacto con controles -3s, +3s y velocidad."""
    audio_b64 = base64.b64encode(ruta_mp3.read_bytes()).decode("ascii")
    dur_lim = max(12.0, float(duracion_s) + 1.0)
    html = f"""
    <div style="border:1.5px solid {border_color};border-radius:8px;padding:8px 12px;background:{bg_color};">
      <audio id="player_{clip_uid}" controls style="width:100%;height:34px;">
        <source src="data:audio/mp3;base64,{audio_b64}" type="audio/mpeg" />
      </audio>
      <div style="display:flex;gap:6px;align-items:center;margin-top:6px;flex-wrap:wrap;font-family:sans-serif;font-size:12px;">
        <button type="button" onclick="const a=document.getElementById('player_{clip_uid}');a.currentTime=Math.max(0,a.currentTime-3);" style="padding:3px 8px;border:1px solid #cbd5e1;border-radius:5px;background:#fff;color:#0f172a;cursor:pointer;">-3 s</button>
        <button type="button" onclick="const a=document.getElementById('player_{clip_uid}');a.currentTime=Math.min(a.duration||{dur_lim:.1f},a.currentTime+3);" style="padding:3px 8px;border:1px solid #cbd5e1;border-radius:5px;background:#fff;color:#0f172a;cursor:pointer;">+3 s</button>
        <span style="margin-left:6px;color:#475569;">Vel:</span>
        <button type="button" onclick="document.getElementById('player_{clip_uid}').playbackRate=0.75;" style="padding:3px 7px;border:1px solid #cbd5e1;border-radius:5px;background:#fff;color:#0f172a;cursor:pointer;">0.75x</button>
        <button type="button" onclick="document.getElementById('player_{clip_uid}').playbackRate=1.0;" style="padding:3px 7px;border:1px solid #cbd5e1;border-radius:5px;background:#fff;color:#0f172a;cursor:pointer;">1.0x</button>
        <button type="button" onclick="document.getElementById('player_{clip_uid}').playbackRate=1.25;" style="padding:3px 7px;border:1px solid #cbd5e1;border-radius:5px;background:#fff;color:#0f172a;cursor:pointer;">1.25x</button>
        <button type="button" onclick="document.getElementById('player_{clip_uid}').playbackRate=1.5;" style="padding:3px 7px;border:1px solid #cbd5e1;border-radius:5px;background:#fff;color:#0f172a;cursor:pointer;">1.5x</button>
      </div>
    </div>
    """
    components.html(html, height=94)


def _sincronizar_local_storage(sha_manifest: str, payload_json: str) -> None:
    """Guarda respaldo automatico en localStorage del navegador."""
    key = f"validacandi_etapa2_{sha_manifest[:16]}"
    payload_seguro = json.dumps(payload_json)
    js = f"""
    <script>
      try {{
        window.localStorage.setItem({json.dumps(key)}, {payload_seguro});
      }} catch (e) {{}}
    </script>
    """
    components.html(js, height=0)


def _render_recuperacion_local_storage(sha_manifest: str) -> None:
    """Boton JS para descargar el ultimo respaldo guardado en localStorage."""
    key = f"validacandi_etapa2_{sha_manifest[:16]}"
    html = f"""
    <div style="font-family:sans-serif;font-size:12px;">
      <button type="button" onclick="
        const raw = window.localStorage.getItem({json.dumps(key)});
        if (!raw) {{ alert('No hay respaldo guardado en este navegador para este lote.'); return; }}
        const blob = new Blob([raw], {{type: 'application/json'}});
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = 'respaldo_etapa2_{sha_manifest[:8]}.json';
        a.click();
        URL.revokeObjectURL(url);
      " style="width:100%;padding:6px 10px;border:1px solid #cbd5e1;border-radius:6px;background:#f8fafc;color:#0f172a;cursor:pointer;font-size:12px;">
        Descargar respaldo localStorage
      </button>
    </div>
    """
    components.html(html, height=42)


def _iniciar_session_state(manifest: dict[str, Any]) -> None:
    sha = manifest["sha256_manifest"]
    if st.session_state.get("sha256_manifest") == sha:
        return
    anot_init, tiempos_init = crear_estado_inicial(manifest)
    st.session_state["sha256_manifest"] = sha
    st.session_state["anotador"] = st.session_state.get("anotador", "jd")
    st.session_state["anotaciones"] = anot_init
    st.session_state["videos_tiempo_seg"] = tiempos_init
    st.session_state["video_idx"] = 0
    st.session_state["t_inicio_video"] = time.monotonic()
    st.session_state["videos_completos_previos"] = 0
    st.session_state["dir_clips_activo"] = None


def _aplicar_tiempo_actual(video_uid: str) -> None:
    t0 = st.session_state.get("t_inicio_video")
    if t0 is not None:
        ahora = time.monotonic()
        acumular_tiempo_video(st.session_state["videos_tiempo_seg"], video_uid, ahora - t0)
        st.session_state["t_inicio_video"] = ahora


def _cambiar_video(nuevo_idx: int, video_uid_actual: str) -> None:
    _aplicar_tiempo_actual(video_uid_actual)
    st.session_state["video_idx"] = nuevo_idx
    st.session_state["t_inicio_video"] = time.monotonic()


def _resolver_dir_clips(
    manifest: dict[str, Any],
    zip_subido: Any | None,
) -> tuple[Path | None, list[str]]:
    sha = manifest["sha256_manifest"]
    dir_tmp = Path(tempfile.gettempdir()) / "validacandi_etapa2_clips" / sha[:16]

    if zip_subido is not None:
        zip_key = f"{sha}:{zip_subido.name}:{zip_subido.size}"
        if st.session_state.get("ultimo_zip_extraido") == zip_key:
            ok_prev, _ = verificar_directorio_clips(manifest, dir_tmp)
            if ok_prev:
                st.session_state["dir_clips_activo"] = str(dir_tmp)
                return dir_tmp, []
        zip_bytes = zip_subido.getvalue()
        ok_zip, err_zip = extraer_zip_y_verificar(zip_bytes, manifest, dir_tmp)
        if ok_zip:
            st.session_state["ultimo_zip_extraido"] = zip_key
            st.session_state["dir_clips_activo"] = str(dir_tmp)
            return dir_tmp, []
        return None, err_zip

    dir_activo = st.session_state.get("dir_clips_activo")
    if dir_activo:
        p = Path(dir_activo)
        ok, _ = verificar_directorio_clips(manifest, p)
        if ok:
            return p, []

    ok_tmp, _ = verificar_directorio_clips(manifest, dir_tmp)
    if ok_tmp:
        st.session_state["dir_clips_activo"] = str(dir_tmp)
        return dir_tmp, []

    ok_local, _ = verificar_directorio_clips(manifest, DIR_CLIPS_LOCAL_DEFAULT)
    if ok_local:
        st.session_state["dir_clips_activo"] = str(DIR_CLIPS_LOCAL_DEFAULT)
        return DIR_CLIPS_LOCAL_DEFAULT, []

    try:
        zip_url = st.secrets.get("CLIPS_ZIP_URL", "")
        zip_token = st.secrets.get("CLIPS_ZIP_TOKEN", "")
    except Exception:
        zip_url = ""
        zip_token = ""

    if zip_url:
        dir_str, errores_url = _descargar_clips_desde_secrets(zip_url, zip_token, sha)
        if dir_str:
            st.session_state["dir_clips_activo"] = dir_str
            return Path(dir_str), []
        return None, errores_url

    return None, ["Sube el paquete ZIP de micro-clips (ej. clips_piloto.zip) para comenzar."]


def _guardar_tarjeta_tag(tag_meta: dict[str, Any], anot_tag: dict[str, Any], etiqueta: str, motivo: str, notas: str, mc_vals: dict[str, bool]) -> None:
    anot_tag["etiqueta"] = etiqueta
    anot_tag["motivo_no_determinable"] = motivo if etiqueta == "no_determinable" else ""
    anot_tag["notas"] = notas
    anot_tag["microclips_es_candidato"] = dict(mc_vals)
    ok_tag, _ = validar_tag_para_completar(tag_meta, anot_tag)
    anot_tag["completado"] = ok_tag
    anot_tag["updated_at_utc"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def main() -> None:
    st.set_page_config(
        page_title="ValidaCandi — Etapa 2: Identificacion de Hablantes",
        layout="wide",
    )

    manifests = _obtener_manifests_cached()
    if not manifests:
        st.error("No se encontraron manifests validos en ETAPA_2_identificarHab/muestreo/.")
        st.stop()

    with st.sidebar:
        st.title("Etapa 2 — Hablantes")
        st.caption("Validacion de identidad del candidato foco")

        zip_subido = st.file_uploader(
            "Subir ZIP de micro-clips (clips_piloto.zip / clips_ampliacion.zip)",
            type=["zip"],
            key="uploader_zip_etapa2",
        )

        if zip_subido is not None:
            zip_digest = f"{zip_subido.name}:{zip_subido.size}"
            if st.session_state.get("ultimo_zip_autodetectado") != zip_digest:
                manifest_auto = autodetectar_manifest_desde_zip(zip_subido.getvalue(), manifests)
                if manifest_auto is not None:
                    st.session_state["lote_activo_sel"] = manifest_auto["sha256_manifest"]
                    st.session_state["ultimo_zip_autodetectado"] = zip_digest
                else:
                    st.error("El ZIP subido no coincide con ningun manifest disponible.")
        else:
            st.session_state.pop("ultimo_zip_autodetectado", None)

        if len(manifests) > 1:
            etiquetas_m = {
                m["sha256_manifest"]: (
                    f"{m['fase']} ({m['resumen_muestra']['total_videos']} videos, "
                    f"{m['resumen_muestra']['total_tags_elegibles']} hablantes)"
                )
                for m in manifests
            }
            shas = list(etiquetas_m.keys())
            if st.session_state.get("lote_activo_sel") not in shas:
                st.session_state["lote_activo_sel"] = shas[0]
            sha_elegido = st.selectbox(
                "Lote activo",
                options=shas,
                key="lote_activo_sel",
                format_func=lambda s: etiquetas_m[s],
            )
            manifest = next(m for m in manifests if m["sha256_manifest"] == sha_elegido)
        else:
            manifest = manifests[0]

    _iniciar_session_state(manifest)
    dir_clips, errores_clips = _resolver_dir_clips(manifest, zip_subido)

    videos_ord = videos_ordenados_para_ui(manifest)
    anotaciones = st.session_state["anotaciones"]
    tiempos = st.session_state["videos_tiempo_seg"]
    progreso = calcular_progreso(manifest, anotaciones)

    with st.sidebar:
        if dir_clips is None:
            for err in errores_clips[:4]:
                st.warning(err)
        else:
            st.success(f"Micro-clips verificados (SHA-256 OK)")

        st.divider()
        st.metric(
            "Entrevistas completas",
            f"{progreso['videos_completos']} / {progreso['total_videos']}",
        )
        st.progress(
            progreso["videos_completos"] / max(1, progreso["total_videos"]),
            text=f"Hablantes anotados: {progreso['tags_anotados']} / {progreso['total_tags']}",
        )

        idx_actual = int(st.session_state["video_idx"])
        idx_actual = max(0, min(idx_actual, len(videos_ord) - 1))
        st.session_state["video_idx"] = idx_actual
        video_actual = videos_ord[idx_actual]

        def _fmt_video(i: int) -> str:
            v = videos_ord[i]
            est = "[OK]" if video_esta_completo(v, anotaciones) else "[..]"
            return f"{est} {v['video_uid']} - {v['candidato_nombre']} ({v['n_tags_elegibles']} hab.)"

        nuevo_idx = st.selectbox(
            "Entrevista",
            options=list(range(len(videos_ord))),
            index=idx_actual,
            format_func=_fmt_video,
        )
        if nuevo_idx != idx_actual:
            _cambiar_video(nuevo_idx, video_actual["video_uid"])
            st.rerun()

        if st.button("Ir a siguiente pendiente", use_container_width=True):
            sig_idx = siguiente_video_pendiente_idx(videos_ord, anotaciones, idx_actual)
            _cambiar_video(sig_idx, video_actual["video_uid"])
            st.rerun()

        st.info(f"Buscando a: **{video_actual['candidato_nombre']}**")

        st.divider()
        st.subheader("Exportar / Importar")

        payload_export = construir_payload_exportacion(
            manifest=manifest,
            anotador=st.session_state["anotador"],
            anotaciones=anotaciones,
            videos_tiempo_seg=tiempos,
            version_guia=VERSION_GUIA,
            version_app=VERSION_APP,
        )
        fecha_hoy = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        anot_limpio = (st.session_state["anotador"] or "anon").strip().replace(" ", "_")
        nombre_json = f"anot_{anot_limpio}_{fecha_hoy}_n{progreso['total_tags']:03d}.json"
        payload_str = json.dumps(payload_export, indent=2, ensure_ascii=False)

        st.download_button(
            label="Exportar JSON (.json)",
            data=payload_str.encode("utf-8"),
            file_name=nombre_json,
            mime="application/json",
            use_container_width=True,
        )

        json_subido = st.file_uploader("Importar progreso (.json)", type=["json"], key="uploader_json_etapa2")
        if json_subido is not None:
            digest_up = f"{json_subido.name}:{json_subido.size}"
            if st.session_state.get("ultimo_json_importado") != digest_up:
                try:
                    data_in = json.loads(json_subido.getvalue().decode("utf-8"))
                    nuevas_anot, nuevos_tiempos, nuevo_anotador = importar_y_fusionar_anotacion(
                        data_in,
                        manifest,
                        anotaciones,
                        tiempos,
                    )
                    st.session_state["anotaciones"] = nuevas_anot
                    st.session_state["videos_tiempo_seg"] = nuevos_tiempos
                    st.session_state["anotador"] = nuevo_anotador
                    st.session_state["ultimo_json_importado"] = digest_up
                    st.success("Progreso importado correctamente.")
                    st.rerun()
                except Exception as exc:
                    st.error(f"No se pudo importar el JSON: {exc}")

        _render_recuperacion_local_storage(manifest["sha256_manifest"])

    # Panel principal
    if dir_clips is None:
        st.header("Cargar micro-clips de la Etapa 2")
        st.info(
            "Para iniciar la anotacion, sube el archivo ZIP generado por recortar_clips.py "
            "(por ejemplo clips_piloto.zip) desde la barra lateral izquierda."
        )
        st.stop()

    video_actual = videos_ord[st.session_state["video_idx"]]
    vuid = video_actual["video_uid"]
    completo_video = video_esta_completo(video_actual, anotaciones)
    estado_txt = "Completa" if completo_video else "Pendiente"

    col_h1, col_h2 = st.columns([3, 1])
    with col_h1:
        st.subheader(f"{vuid} — Candidato foco: {video_actual['candidato_nombre']}")
        st.caption(
            f"Hablantes en esta entrevista: {video_actual['n_tags_elegibles']} | "
            f"Estado entrevista: {estado_txt}"
        )
    with col_h2:
        c_prev, c_next = st.columns(2)
        with c_prev:
            if st.button("Anterior", disabled=(st.session_state["video_idx"] == 0), use_container_width=True):
                _cambiar_video(st.session_state["video_idx"] - 1, vuid)
                st.rerun()
        with c_next:
            if st.button(
                "Siguiente",
                disabled=(st.session_state["video_idx"] >= len(videos_ord) - 1),
                use_container_width=True,
            ):
                _cambiar_video(st.session_state["video_idx"] + 1, vuid)
                st.rerun()

    previos_comp = int(st.session_state.get("videos_completos_previos", 0))
    if progreso["videos_completos"] > previos_comp and progreso["videos_completos"] % 2 == 0:
        st.info(
            f"Completaste {progreso['videos_completos']} entrevistas. "
            "Recuerda descargar una copia JSON desde la barra lateral."
        )
    st.session_state["videos_completos_previos"] = progreso["videos_completos"]

    nombre_cand = video_actual["candidato_nombre"]
    par_refs = manifest.get("referencias_voz", {}).get(video_actual["candidato_id"], {})
    if par_refs:
        with st.expander(f"Referencias de voz de {nombre_cand} (Externo y Local)", expanded=True):
            st.markdown(
                "<div style='background:#fefce8;border:1px solid #eab308;border-radius:6px;"
                "padding:6px 10px;margin-bottom:10px;font-size:13px;color:#713f12;'>"
                "<strong>Panel de referencia:</strong> escucha estas voces reales de "
                f"<strong>{html_lib.escape(nombre_cand)}</strong> para comparar (no se anotan)."
                "</div>",
                unsafe_allow_html=True,
            )
            col_ext, col_loc = st.columns(2)
            with col_ext:
                ext = par_refs.get("externo")
                if ext:
                    canal_txt = html_lib.escape(str(ext.get("canal") or "YouTube"))
                    st.markdown(
                        "<div style='background:#eff6ff;border-left:4px solid #3b82f6;"
                        "padding:6px 10px;border-radius:6px;margin-bottom:6px;font-size:13px;color:#1e3a8a;'>"
                        f"<span style='background:#1d4ed8;color:#fff;padding:1px 6px;border-radius:4px;"
                        f"font-size:11px;font-weight:600;'>EXTERNO</span> "
                        f"YouTube ({canal_txt}) — {ext['t_inicio']:.0f}s a {ext['t_fin']:.0f}s ({ext['duracion']:.1f} s)"
                        "</div>",
                        unsafe_allow_html=True,
                    )
                    ruta_ext = dir_clips / ext["archivo_clip"]
                    if ruta_ext.is_file():
                        _render_reproductor_microclip(
                            ruta_ext,
                            f"ref_ext_{vuid}",
                            ext["duracion"],
                            bg_color="#eff6ff",
                            border_color="#3b82f6",
                        )
                    else:
                        st.warning(f"Falta audio externo: {ext['archivo_clip']}")
            with col_loc:
                loc = par_refs.get("local")
                if loc:
                    st.markdown(
                        "<div style='background:#ecfdf5;border-left:4px solid #10b981;"
                        "padding:6px 10px;border-radius:6px;margin-bottom:6px;font-size:13px;color:#065f46;'>"
                        "<span style='background:#047857;color:#fff;padding:1px 6px;border-radius:4px;"
                        "font-size:11px;font-weight:600;'>LOCAL</span> "
                        f"Entrevista fuera del piloto — {loc['t_inicio']:.1f}s a {loc['t_fin']:.1f}s ({loc['duracion']:.1f} s)"
                        "</div>",
                        unsafe_allow_html=True,
                    )
                    ruta_loc = dir_clips / loc["archivo_clip"]
                    if ruta_loc.is_file():
                        _render_reproductor_microclip(
                            ruta_loc,
                            f"ref_loc_{vuid}",
                            loc["duracion"],
                            bg_color="#ecfdf5",
                            border_color="#10b981",
                        )
                    else:
                        st.warning(f"Falta audio local: {loc['archivo_clip']}")
                    if loc.get("texto"):
                        st.markdown(
                            "<div style='background:#ecfdf5;border:1px solid #a7f3d0;border-radius:6px;"
                            f"padding:6px 8px;margin-top:4px;font-size:12px;color:#064e3b;'>"
                            f"{html_lib.escape(str(loc['texto']))}</div>",
                            unsafe_allow_html=True,
                        )

    with st.expander("Guia rapida de anotacion (Rubrica v1.0)", expanded=False):
        st.markdown(
            f"- **Es {nombre_cand}:** todas las muestras escuchadas pertenecen a la voz real de "
            f"**{nombre_cand}** (incluye declaraciones reales de archivo).\n"
            "- **Otro hablante:** todas las muestras pertenecen a otra persona (periodista, moderador, otro candidato o imitador).\n"
            f"- **Mixto ({nombre_cand} + otro):** el mismo hablante mezcla voz de {nombre_cand} y de otra persona; marca abajo en que micro-clips habla {nombre_cand}.\n"
            "- **No determinable:** audio inaudible o imposible de identificar con certeza; indica el motivo."
        )

    for tag_meta in video_actual["tags"]:
        tuid = tag_meta["tag_uid"]
        anot_tag = anotaciones[tuid]
        ok_tag, msg_err = validar_tag_para_completar(tag_meta, anot_tag)
        badge = "[OK]" if ok_tag else "[PENDIENTE]"

        with st.container(border=True):
            st.markdown(
                f"#### {html_lib.escape(tag_meta['alias_ui'])} {badge} "
                f"<span style='color:#64748b;font-size:13px;font-weight:normal;'>"
                f"({len(tag_meta['microclips'])} muestra(s) de audio)</span>",
                unsafe_allow_html=True,
            )

            cols_clips = st.columns(len(tag_meta["microclips"]))
            for col_c, clip in zip(cols_clips, tag_meta["microclips"]):
                cuid = clip["clip_uid"]
                pos_lbl = POSICION_TEXTO.get(clip["posicion"], clip["posicion"])
                with col_c:
                    st.markdown(f"**{pos_lbl}** ({clip['duracion']:.1f} s)")
                    ruta_mp3 = dir_clips / clip["archivo_clip"]
                    if ruta_mp3.is_file():
                        _render_reproductor_microclip(ruta_mp3, cuid, clip["duracion"])
                    else:
                        st.error(f"Falta archivo {clip['archivo_clip']}")
                    texto_seguro = html_lib.escape(str(clip.get("texto_clip") or ""))
                    st.markdown(
                        f"<div style='font-size:13px;color:#1e293b;background:#f8fafc;"
                        f"border:1px solid #e2e8f0;border-radius:6px;padding:8px;margin-top:4px;'>"
                        f"{texto_seguro}</div>",
                        unsafe_allow_html=True,
                    )

            st.write("")
            etiqueta_actual = anot_tag.get("etiqueta", "")
            if etiqueta_actual not in OPCIONES_ETIQUETA:
                etiqueta_actual = ""

            etiquetas_dinamicas = {
                "": "Sin evaluar",
                "candidato": f"Es {nombre_cand}",
                "otro": "Otro hablante",
                "mixto": f"Mixto ({nombre_cand} + otro)",
                "no_determinable": "No determinable",
            }
            nueva_etiqueta = st.radio(
                f"Identidad de {tag_meta['alias_ui']} (buscando a {nombre_cand})",
                options=OPCIONES_ETIQUETA,
                index=OPCIONES_ETIQUETA.index(etiqueta_actual),
                format_func=lambda op: etiquetas_dinamicas[op],
                horizontal=True,
                key=f"rad_{tuid}",
            )

            mc_vals = dict(anot_tag.get("microclips_es_candidato", {}))
            if nueva_etiqueta == "mixto":
                st.caption(
                    f"Marca en cuales micro-clips habla {nombre_cand} "
                    "(dejalo en blanco si la mezcla ocurre dentro de todos los clips):"
                )
                cols_chk = st.columns(len(tag_meta["microclips"]))
                for col_k, clip in zip(cols_chk, tag_meta["microclips"]):
                    cuid = clip["clip_uid"]
                    pos_lbl = POSICION_TEXTO.get(clip["posicion"], clip["posicion"])
                    with col_k:
                        mc_vals[cuid] = st.checkbox(
                            f"{pos_lbl}: habla {nombre_cand}",
                            value=bool(mc_vals.get(cuid, False)),
                            key=f"chk_{tuid}_{cuid}",
                        )

            nuevo_motivo = anot_tag.get("motivo_no_determinable", "")
            if nueva_etiqueta == "no_determinable":
                if nuevo_motivo not in MOTIVOS_TEXTO:
                    nuevo_motivo = ""
                motivos_keys = list(MOTIVOS_TEXTO.keys())
                nuevo_motivo = st.selectbox(
                    "Motivo (no determinable)",
                    options=motivos_keys,
                    index=motivos_keys.index(nuevo_motivo),
                    format_func=lambda k: MOTIVOS_TEXTO[k],
                    key=f"mot_{tuid}",
                )

            nueva_nota = st.text_input(
                "Notas opcionales",
                value=str(anot_tag.get("notas") or ""),
                key=f"nota_{tuid}",
                placeholder="Ej. imitacion, voz de archivo, debate con varios candidatos...",
            )

            cambio = (
                nueva_etiqueta != anot_tag.get("etiqueta", "")
                or nuevo_motivo != anot_tag.get("motivo_no_determinable", "")
                or nueva_nota != str(anot_tag.get("notas") or "")
                or mc_vals != anot_tag.get("microclips_es_candidato", {})
            )
            if cambio:
                _aplicar_tiempo_actual(vuid)
                _guardar_tarjeta_tag(tag_meta, anot_tag, nueva_etiqueta, nuevo_motivo, nueva_nota, mc_vals)
                st.rerun()

            if nueva_etiqueta and not ok_tag:
                st.warning(msg_err)

    # Respaldo automatico en localStorage tras cada renderizado
    payload_ls = construir_payload_exportacion(
        manifest=manifest,
        anotador=st.session_state["anotador"],
        anotaciones=anotaciones,
        videos_tiempo_seg=tiempos,
        version_guia=VERSION_GUIA,
        version_app=VERSION_APP,
    )
    _sincronizar_local_storage(manifest["sha256_manifest"], json.dumps(payload_ls, ensure_ascii=False))


if __name__ == "__main__":
    main()
