# Manual de Uso — Etapa 2: Identificación de Hablantes (`ETAPA_2_identificarHab`)

## 1. Preparar el muestreo y el paquete ZIP (solo lectura sobre `CodeCursos`)

```bash
.venv/bin/python ETAPA_2_identificarHab/muestreo/muestrear.py --sobrescribir
.venv/bin/python ETAPA_2_identificarHab/muestreo/recortar_clips.py
.venv/bin/python ETAPA_2_identificarHab/muestreo/recortar_clips.py --solo-verificar
```

Esto genera:
- `ETAPA_2_identificarHab/muestreo/manifest_piloto.json` (versionable en Git, sin audios).
- `ETAPA_2_identificarHab/muestreo/clips/clips_piloto.zip` (~22,6 MB, 337 micro-clips + 16 referencias `[Externo]`/`[Local]`, excluido de Git) listo para subir a Streamlit.

---

## 2. Ejecutar la app de anotación en Streamlit

### En local
```bash
.venv/bin/streamlit run ETAPA_2_identificarHab/app/streamlit_app.py
```

### En Streamlit Community Cloud
1. Configura el archivo principal como `ETAPA_2_identificarHab/app/streamlit_app.py` y las dependencias en `ETAPA_2_identificarHab/app/requirements.txt`.
2. Al abrir la app, sube `ETAPA_2_identificarHab/muestreo/clips/clips_piloto.zip` en el selector **Subir ZIP de micro-clips** de la barra lateral (o configura `CLIPS_ZIP_URL` en `st.secrets`).

### Flujo de anotación (Rúbrica v1.0)
- Para cada entrevista (`VID_01`..`VID_16`), puedes reproducir arriba las dos referencias de voz del candidato (**`[Externo]`** de YouTube y **`[Local]`** de una entrevista fuera del piloto), luego escuchar los 1–3 micro-clips (`Inicio`, `Medio`, `Fin`) de cada hablante (`Hablante 1`, `Hablante 2`, ...) y elegir:
  - **Es `<Candidato>`:** todas las muestras pertenecen a la voz real del candidato mostrado.
  - **Otro hablante:** todas las muestras pertenecen a otra persona (periodista, moderador, otro candidato o imitador).
  - **Mixto (`<Candidato>` + otro):** el mismo hablante mezcla voz del candidato y de otra persona (marca las casillas por micro-clip).
  - **No determinable:** audio inaudible o imposible de identificar (indica el motivo).
- Descarga periódicamente tu progreso con **Exportar JSON (.json)** y guarda el archivo final en `ETAPA_2_identificarHab/gold/`.

---

## 3. Calcular métricas y generar el informe

```bash
.venv/bin/python ETAPA_2_identificarHab/metricas/calcular_metricas.py \
  --manifest ETAPA_2_identificarHab/muestreo/manifest_piloto.json \
  --anotacion ETAPA_2_identificarHab/gold/<tu_archivo_exportado>.json

.venv/bin/python ETAPA_2_identificarHab/reporte/generar_reporte.py \
  --resumen ETAPA_2_identificarHab/metricas/resumen_piloto.json \
  --tags-csv ETAPA_2_identificarHab/metricas/resultados_piloto_tags.csv \
  --videos-csv ETAPA_2_identificarHab/metricas/resultados_piloto_videos.csv
```

---

## 4. Escalar al censo de las entrevistas restantes (opcional tras el piloto)

```bash
.venv/bin/python ETAPA_2_identificarHab/muestreo/muestrear.py \
  --modo censo_restante \
  --manifest-piloto ETAPA_2_identificarHab/muestreo/manifest_piloto.json \
  --salida ETAPA_2_identificarHab/muestreo/manifest_censo_restante.json \
  --sobrescribir
```
