# Contrato CLI — Muestreo y Recorte de Micro-Clips

Cubre los dos scripts locales de preparación en `ETAPA_2_identificarHab/muestreo/`. Ambos operan en **estricto modo solo lectura** sobre `/home/jd/Escritorio/CodeCursos` y no imprimen emojis ni caracteres Unicode especiales en stdout.

---

## 1. `muestreo/muestrear.py`

### Propósito
Validar correspondencia 1 a 1 en `CodeCursos/Resultados/{Consolidado,Diario,Audios}/`, seleccionar las entrevistas del piloto estratificado (8 Bloque B + 8 Bloque A disjuntos) o del censo, extraer hasta 3 micro-clips espaciados por tag elegible (`>= 1` intervención de `>= 10` palabras) con su extracto textual y escribir `manifest_piloto.json`.

### Firma CLI

```bash
python ETAPA_2_identificarHab/muestreo/muestrear.py \
  --repo-fuente /home/jd/Escritorio/CodeCursos \
  --salida ETAPA_2_identificarHab/muestreo/manifest_piloto.json \
  --modo piloto \
  --semilla 20261201 \
  --videos-b 1 \
  --videos-a 1 \
  --max-microclips 3 \
  --duracion-clip 10.0 \
  --duracion-max-completa 12.0
```

### Argumentos

| Bandera | Tipo | Requerido | Default | Descripción |
|:--------|:-----|:---------:|:--------|:------------|
| `--repo-fuente` | `Path` | No | `/home/jd/Escritorio/CodeCursos` | Raíz de solo lectura de `CodeCursos` |
| `--salida` | `Path` | No | `ETAPA_2_identificarHab/muestreo/manifest_piloto.json` | Ruta del manifest JSON a generar |
| `--modo` | `str` | No | `piloto` | `piloto`, `censo_restante` o `censo` |
| `--manifest-piloto` | `Path` | No | `None` | Requerido cuando `--modo censo_restante` para excluir las entrevistas ya muestreadas en piloto |
| `--semilla` | `int` | No | `20261201` | Semilla fija para reproducibilidad |
| `--videos-b` | `int` | No | `1` | Entrevistas aleatorias por candidato en piloto |
| `--videos-a` | `int` | No | `1` | Entrevistas de riesgo por candidato en piloto |
| `--max-microclips` | `int` | No | `3` | Máximo de micro-clips espaciados por tag elegible |
| `--duracion-clip` | `float` | No | `10.0` | Duración nominal del recorte centrado si la intervención dura `> duracion-max-completa` |
| `--duracion-max-completa` | `float` | No | `12.0` | Umbral por debajo del cual se conserva la intervención completa |
| `--sobrescribir` | `flag` | No | `False` | Permite sobrescribir un manifest existente |

### Precondiciones
- Existen `Consolidado/*.csv`, `Diario/*.json`, `Audios/*.wav` y `Discursos/Links.xlsx` en `--repo-fuente`.
- Cada candidato dispone de suficientes entrevistas para cubrir `videos_b + videos_a` en `--modo piloto`.
- `--salida` no existe o se pasó `--sobrescribir`.

### Postcondiciones y códigos de salida
- **`0` (éxito):** escribe el manifest conforme a `sdd/data-model.md`, con `sha256_csv`, `sha256_json`, `sha256_wav` y `sha256_manifest` calculados; `sha256_clip` inicializado en `null`.
- **`1` (error de validación de insumos):** archivos faltantes, corruptos o cuotas muestrales no alcanzables. No escribe archivo parcial.
- **`2` (error de argumentos/conflicto):** `--salida` ya existe sin `--sobrescribir` o combinación inválida de flags.

---

## 2. `muestreo/recortar_clips.py`

### Propósito
Verificar `sha256_wav` de cada entrevista del manifest, recortar los micro-clips MP3 con `ffmpeg`, actualizar `sha256_clip` en el manifest (preservando `sha256_manifest`) y empaquetar `clips_piloto.zip`.

### Firma CLI

```bash
python ETAPA_2_identificarHab/muestreo/recortar_clips.py \
  --manifest ETAPA_2_identificarHab/muestreo/manifest_piloto.json \
  --dir-clips ETAPA_2_identificarHab/muestreo/clips \
  --zip-salida ETAPA_2_identificarHab/muestreo/clips/clips_piloto.zip
```

### Argumentos

| Bandera | Tipo | Requerido | Default | Descripción |
|:--------|:-----|:---------:|:--------|:------------|
| `--manifest` | `Path` | No | `ETAPA_2_identificarHab/muestreo/manifest_piloto.json` | Manifest de entrada/actualización |
| `--repo-fuente` | `Path` | No | *(leído del manifest)* | Override opcional de la ruta a `CodeCursos` |
| `--dir-clips` | `Path` | No | `ETAPA_2_identificarHab/muestreo/clips` | Carpeta local ignorada por Git para los MP3 |
| `--zip-salida` | `Path` | No | `<dir-clips>/clips_piloto.zip` | ZIP autocontenido para subir a la app Streamlit |
| `--solo-verificar` | `flag` | No | `False` | Verifica que los MP3 existentes coincidan con `sha256_clip` sin invocar `ffmpeg` |

### Postcondiciones y códigos de salida
- **`0` (éxito):** genera todos los MP3 (`mono`, `16 kHz`, `64 kbps`, `-map_metadata -1`), actualiza `sha256_clip` sin alterar `sha256_manifest` y escribe el ZIP.
- **`1` (error de integridad):** algún `sha256_wav` o `sha256_clip` no coincide.
- **`2` (error de herramienta):** `ffmpeg` no disponible o fallo al codificar un micro-clip.
