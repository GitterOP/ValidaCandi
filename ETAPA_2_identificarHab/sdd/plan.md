# Plan Arquitectónico — Etapa 2 (Piloto): Identificación de Hablantes

- **Etapa:** `ETAPA_2_identificarHab` (Piloto)
- **Especificación base:** [spec.md](spec.md)
- **Entorno de despliegue de la app:** Streamlit Community Cloud o ejecución local (`streamlit>=1.39,<2.0`)
- **Entorno de muestreo, recorte y métricas:** Ejecución local en Linux con acceso de **solo lectura** a `/home/jd/Escritorio/CodeCursos`

---

## 1. Arquitectura general del flujo

Siguiendo la arquitectura validada en la Etapa 1, el sistema separa el entorno de preparación/métricas local del entorno interactivo en Streamlit para no versionar archivos de audio en Git:

1. **Entorno local (investigador):** lee en solo lectura `Resultados/Consolidado/*.csv`, `Resultados/Diario/*.json`, `Resultados/Audios/*.wav` y `Discursos/Links.xlsx` en `/home/jd/Escritorio/CodeCursos`; selecciona las 16 entrevistas del piloto (`8 B + 8 A`), extrae los micro-clips MP3 con `ffmpeg`, actualiza `sha256_clip` en `manifest_piloto.json` y empaqueta `clips_piloto.zip`.
2. **Entorno web / local Streamlit:** lee `muestreo/manifest_*.json` desde el repositorio y recibe `clips_piloto.zip` por subida manual (`st.file_uploader`), directorio local (`muestreo/clips/`) o `st.secrets["CLIPS_ZIP_URL"]`, validando cada `sha256_clip` antes de habilitar la anotación.

```mermaid
flowchart LR
    A["CodeCursos Resultados (solo lectura)"] --> B["muestrear.py"]
    B --> C["manifest_piloto.json (Git)"]
    C --> D["recortar_clips.py + ffmpeg"]
    A --> D
    D --> E["clips_piloto.zip (fuera de Git)"]
    C --> F["App Streamlit (ZIP + SHA-256)"]
    E --> F
    F --> G["gold/anot_*.json (exportado)"]
    G --> H["calcular_metricas.py (local)"]
    C --> H
    A --> H
    H --> I["resultados_piloto_*.csv + resumen_piloto.json"]
    I --> J["generar_reporte.py"]
    J --> K["reporte/informe_piloto.md"]
```

---

## 2. Estructura de archivos de la etapa

```text
ETAPA_2_identificarHab/
├── GUIA_SDD.md                         # Decisiones cerradas de Fase 1 e índice SDD
├── sdd/
│   ├── spec.md                         # Especificación funcional, muestreo y rúbrica v1.0
│   ├── plan.md                         # Este documento arquitectónico
│   ├── data-model.md                   # Esquemas JSON y CSV
│   ├── tasks.md                        # Plan de tareas atómicas (Fase 3)
│   └── contracts/
│       ├── cli_muestrear.md            # Contrato de muestrear.py y recortar_clips.py
│       ├── cli_metricas.md             # Contrato de calcular_metricas.py
│       └── cli_reporte.md              # Contrato de generar_reporte.py
├── core/
│   ├── __init__.py
│   ├── hashes.py                       # SHA-256 en bloques y hash canónico de manifest
│   ├── io_consolidado.py               # Lectura de Consolidado/*.csv, Diario/*.json y Links.xlsx
│   └── validacion_esquemas.py          # Validadores de manifest y JSON de anotaciones
├── muestreo/
│   ├── muestrear.py                    # Muestreo estratificado (piloto o censo)
│   ├── recortar_clips.py               # Recorte de micro-clips MP3 con ffmpeg y ZIP
│   ├── manifest_piloto.json            # Versionado en Git (sin audios)
│   └── clips/                          # Ignorado en .gitignore (MP3s y ZIP)
├── app/
│   ├── streamlit_app.py                # Interfaz Streamlit agrupada por entrevista
│   ├── cargador_clips.py               # Carga vía ZIP / local / st.secrets + SHA-256
│   ├── estado_anotacion.py             # Estado en session_state, cronómetro y JSON I/O
│   └── requirements.txt                # Dependencia mínima para Streamlit Cloud
├── gold/                               # Entregables anot_*.json exportados
├── metricas/
│   ├── capa_a.py                       # Auditoría automática censal (80 CSVs)
│   ├── calculo_identidad.py            # Precisión, Recall, F1 y sensibilidad mixto
│   ├── causa_raiz.py                   # Atribución determinista de causas raíz
│   ├── inferencia.py                   # Bootstrap por clúster de video (B=10000)
│   └── calcular_metricas.py            # Orquestador CLI
├── reporte/
│   └── generar_reporte.py              # Generador de informe Markdown
├── tests/                              # Pruebas unitarias con datos sintéticos
├── requirements-dev.txt                # Dependencias locales de desarrollo
└── quickstart.md                       # Manual de uso paso a paso (Fase 5)
```

---

## 3. Decisiones arquitectónicas y de UX

1. **Inmutabilidad del `sha256_manifest`:** `sha256_manifest_canonico()` serializa el manifest con `sort_keys=True` excluyendo `sha256_manifest` y todos los campos `sha256_clip`. Así, `recortar_clips.py` puede poblar los hashes reales de los MP3 sin invalidar el identificador lógico del muestreo.
2. **Lectura sin dependencias pesadas en la app (`app/requirements.txt`):** la app Streamlit depende únicamente de `streamlit>=1.39,<2.0` y biblioteca estándar de Python (`zipfile`, `json`, `hashlib`, `pathlib`). Todo el procesamiento pesado (`pandas` / `openpyxl` opcionales o `csv` + `xml` estándar para `Links.xlsx`, `numpy`, `scipy`) vive en `core/`, `muestreo/` y `metricas/`.
3. **Extracción limpia de texto por micro-clip:** para cada ventana `[t_inicio, t_fin]` dentro de una intervención `[Start, End]`, `io_consolidado.py` busca en `Resultados/Diario/<stem>.json` las palabras cuyo punto medio caiga en `[t_inicio, t_fin]` (con interpolación lineal de palabras sin timestamp); si la ventana resultante no contiene palabras con timestamp válido, aplica recorte proporcional sobre `Text` del CSV.
4. **Ceguera estricta en `app/`:** aunque `manifest_piloto.json` almacena `estrato`, `criterio_seleccion`, `pred_speaker_name` y `pred_es_candidato` para permitir métricas sin releer todo `CodeCursos`, `app/streamlit_app.py` jamás renderiza esos campos ni el `speaker_tag` crudo; solo muestra `candidato_nombre`, `video_uid` y `alias_ui` (`Hablante 1`, `Hablante 2`, ...).
5. **Ergonomía de anotación para baja carga cognitiva:**
   - Barra lateral fija con: selector de manifest/carga de `clips_piloto.zip`, identificador de anotador, barra de progreso dual (`entrevistas completadas` y `hablantes anotados`), navegación entre entrevistas (con salto al siguiente pendiente), exportar/importar JSON y descarga de respaldo `localStorage`.
   - Vista principal por entrevista con tarjetas ordenadas de hablantes; cada tarjeta incluye botones en 1 clic (`Candidato`, `Otro`, `Mixto`, `No determinable`), reproductores compactos (`Inicio`, `Medio`, `Fin`) con botones `-3 s`, `+3 s` y velocidad, y recordatorio periódico cada 2 entrevistas completadas para descargar respaldo JSON.
6. **Compatibilidad directa con censo:** `muestrear.py` soporta `--modo piloto` (16 videos: 8 B + 8 A), `--modo censo_restante` (los 64 videos no incluidos en el piloto) y `--modo censo` (los 80 videos completos), produciendo el mismo esquema JSON para reutilizar exactamente la misma app y pipeline de métricas.
