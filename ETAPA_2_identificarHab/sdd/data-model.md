# Modelo de Datos — Etapa 2 (`ETAPA_2_identificarHab`)

## 1. `muestreo/manifest_piloto.json` (y manifests de censo)

```json
{
  "version_esquema": "1.0",
  "fase": "piloto",
  "fecha_generacion": "2026-12-01T21:30:00Z",
  "semilla": 20261201,
  "repositorio_fuente": "/home/jd/Escritorio/CodeCursos",
  "parametros": {
    "videos_b_por_candidato": 1,
    "videos_a_por_candidato": 1,
    "min_palabras_intervencion": 10,
    "max_microclips_por_tag": 3,
    "duracion_clip_s": 10.0,
    "duracion_max_completa_s": 12.0,
    "duracion_min_s": 2.0
  },
  "resumen_muestra": {
    "total_videos": 16,
    "bloque_b": 8,
    "bloque_a": 8,
    "total_tags_elegibles": 72,
    "total_microclips": 176
  },
  "videos": [
    {
      "video_uid": "VID_01",
      "orden_anotacion": 1,
      "stem": "29_3_carlosal",
      "video_id": 29,
      "candidato_id": "3_carlosal",
      "candidato_nombre": "Carlos Álvarez",
      "estrato": "A",
      "criterio_seleccion": "riesgo_prioritario:unmapped_ge50w+tag_after60_elig+low_cand_share",
      "riesgos_detectados": ["unmapped_ge50w", "tag_after60_elig", "low_cand_share"],
      "csv_relpath": "Resultados/Consolidado/29_3_carlosal.csv",
      "json_relpath": "Resultados/Diario/29_3_carlosal.json",
      "wav_relpath": "Resultados/Audios/29_3_carlosal.wav",
      "sha256_csv": "<64-hex>",
      "sha256_json": "<64-hex>",
      "sha256_wav": "<64-hex>",
      "duracion_audio_s": 2450.3,
      "n_intervenciones_total": 126,
      "n_tags_elegibles": 3,
      "tags": [
        {
          "tag_uid": "VID_01__T01",
          "alias_ui": "Hablante 1",
          "speaker_tag": "SPEAKER_02",
          "n_interv_total": 62,
          "n_interv_ge10": 51,
          "palabras_total": 5430,
          "palabras_ge10": 5380,
          "first_block_idx": 61,
          "pred_speaker_name": "SPEAKER_02",
          "pred_es_candidato": 0,
          "microclips": [
            {
              "clip_uid": "VID_01__T01__M1",
              "posicion": "inicio",
              "id_intervencion": 61,
              "t_inicio": 420.5,
              "t_fin": 430.5,
              "duracion": 10.0,
              "texto_clip": "Extracto hablado dentro de la ventana de 10 s...",
              "archivo_clip": "VID_01__T01__M1.mp3",
              "sha256_clip": "<64-hex o null>"
            }
          ]
        }
      ]
    }
  ],
  "referencias_voz": {
    "3_carlosal": {
      "externo": {
        "archivo_clip": "ref_ext_3_carlosal.mp3",
        "duracion": 12.0,
        "fuente_etiqueta": "Externo (YouTube)",
        "url": "https://www.youtube.com/watch?v=...",
        "canal": "Perú Conectado",
        "titulo": "...",
        "t_inicio": 27.0,
        "t_fin": 39.0,
        "sha256_clip": "<64-hex o null>"
      },
      "local": {
        "archivo_clip": "ref_loc_3_carlosal.mp3",
        "duracion": 12.0,
        "fuente_etiqueta": "Local (entrevista fuera del piloto)",
        "stem": "27_3_carlosal",
        "t_inicio": 250.1,
        "t_fin": 262.1,
        "texto": "Extracto hablado de referencia...",
        "sha256_clip": "<64-hex o null>"
      }
    }
  },
  "sha256_manifest": "<64-hex del JSON canónico excluyendo sha256_manifest y sha256_clip>"
}
```

### Reglas de integridad del manifest
- `fase` ∈ `{"piloto", "censo_restante", "censo"}`.
- `estrato` ∈ `{"A", "B", "CENSO"}`.
- `tag_uid` es único en todo el manifest (`^VID_\d{2,}__T\d{2,}$`).
- `clip_uid` es único y `archivo_clip == f"{clip_uid}.mp3"`.
- `pred_es_candidato` ∈ `{0, 1}`.

---

## 2. Entregable de anotación (`gold/anot_<anotador>_<fecha>_n<tags>.json`)

```json
{
  "version_esquema": "1.0",
  "version_guia": "1.0",
  "version_app": "1.0",
  "sha256_manifest": "<64-hex>",
  "fase": "piloto",
  "anotador": "jd",
  "fecha_exportacion_utc": "2026-12-01T23:00:00Z",
  "progreso": {
    "total_videos": 16,
    "videos_completos": 16,
    "total_tags": 72,
    "tags_anotados": 72
  },
  "videos_tiempo_seg": {
    "VID_01": 94.5
  },
  "anotaciones": {
    "VID_01__T01": {
      "etiqueta": "candidato",
      "microclips_es_candidato": {
        "VID_01__T01__M1": true,
        "VID_01__T01__M2": true,
        "VID_01__T01__M3": true
      },
      "motivo_no_determinable": "",
      "notas": "",
      "completado": true,
      "updated_at_utc": "2026-12-01T22:45:10Z"
    }
  }
}
```

### Reglas de validación de anotaciones
- `etiqueta` ∈ `{"candidato", "otro", "mixto", "no_determinable"}` (o `""` solo si `completado == false`).
- Si `etiqueta == "mixto"`, `microclips_es_candidato` contiene un booleano por cada `clip_uid` del tag; si el tag tiene `>= 2` micro-clips, debe contener al menos un `true` y al menos un `false`.
- Si `etiqueta == "no_determinable"`, `motivo_no_determinable` ∈ `{"audio_inaudible", "solo_ruido_musica", "voz_irreconocible", "otro"}` (y si `"otro"`, `notas` no vacío).

---

## 3. Tablas y resumen de métricas (`metricas/`)

### 3.1 `resultados_piloto_tags.csv`
Una fila por cada `tag_uid` anotado:
`video_uid,tag_uid,stem,candidato_id,estrato,speaker_tag,n_interv_total,n_interv_ge10,palabras_total,palabras_ge10,first_block_idx,pred_speaker_name,pred_es_candidato,gold_etiqueta,fraccion_gold_candidato,motivo_no_determinable,tp_palabras,fp_palabras,fn_palabras,tn_palabras,acierto_tag,causa_raiz,notas`

### 3.2 `resultados_piloto_videos.csv`
Una fila por cada `video_uid` evaluado:
`video_uid,stem,candidato_id,estrato,criterio_seleccion,n_tags_elegibles,palabras_ge10_total,tp_palabras,fp_palabras,fn_palabras,tn_palabras,precision_palabras,recall_palabras,f1_palabras,tags_erroneos,tags_mixtos,video_perfecto,error_severo_500w,tiempo_anotacion_seg`

### 3.3 `resumen_piloto.json`
Objeto JSON con cinco secciones principales:
1. `trazabilidad`: `sha256_manifest`, `archivo_anotacion`, `sha256_anotacion`, `fuentes_validadas_ok`, `parcial`, `fecha_calculo_utc`.
2. `capa_a_censal`: estadísticas exactas sobre los 80 CSVs de `CodeCursos/Resultados/Consolidado/` (archivos, intervenciones, tags totales/elegibles/vacíos/`<10` pal., tags `after60`, tags sin mapear, multi-tag, filtro de rol Paso 4).
3. `capa_b_metricas`: subobjetos `"bloque_b"`, `"bloque_a"` y `"combinado"`, cada uno con vistas `"palabras_ge10"` y `"tags"`, valores puntuales e `ic95` bootstrap ($B = 10{.}000$) de `precision`, `recall`, `f1`, `exactitud`, tasas a nivel video (`pct_videos_perfectos`, `pct_videos_error_severo_500w`) y `sensibilidad_mixto` (`fraccional`, `optimista`, `estricto`).
4. `causas_raiz`: conteo de tags y volumen de `palabras_ge10` por cada causa (`corte_head60`, `omision_llm_mapping`, `fallo_normalizacion_fn`, `error_llm_identidad_fn`, `falso_positivo_llm`, `falso_positivo_normalizacion`, `impureza_diarizacion`).
5. `esfuerzo_y_proyeccion_censo`: tiempo medio/mediana por video y por tag, y estimación de horas para los 64 videos restantes (288 tags elegibles aprox. fuera de los 16 del piloto).
