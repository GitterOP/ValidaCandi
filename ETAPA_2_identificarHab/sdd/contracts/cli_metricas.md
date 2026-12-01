# Contrato CLI — Cálculo de Métricas (Etapa 2)

Cubre `ETAPA_2_identificarHab/metricas/calcular_metricas.py`. Se ejecuta en local (solo lectura sobre `/home/jd/Escritorio/CodeCursos`).

---

## Firma CLI

```bash
python ETAPA_2_identificarHab/metricas/calcular_metricas.py \
  --manifest ETAPA_2_identificarHab/muestreo/manifest_piloto.json \
  --anotacion ETAPA_2_identificarHab/gold/anot_jd_2026-12-01_n072.json \
  --salida-tags-csv ETAPA_2_identificarHab/metricas/resultados_piloto_tags.csv \
  --salida-videos-csv ETAPA_2_identificarHab/metricas/resultados_piloto_videos.csv \
  --salida-json ETAPA_2_identificarHab/metricas/resumen_piloto.json \
  --semilla-bootstrap 20261201 \
  --n-bootstrap 10000
```

---

## Argumentos

| Bandera | Tipo | Requerido | Default | Descripción |
|:--------|:-----|:---------:|:--------|:------------|
| `--manifest` | `Path` | Sí | — | Ruta al manifest de la muestra |
| `--anotacion` | `Path` | Sí | — | Ruta al JSON exportado por la app Streamlit |
| `--repo-fuente` | `Path` | No | *(leído del manifest)* | Override opcional de `CodeCursos` |
| `--salida-tags-csv` | `Path` | No | `ETAPA_2_identificarHab/metricas/resultados_piloto_tags.csv` | Métricas y causa raíz por tag |
| `--salida-videos-csv` | `Path` | No | `ETAPA_2_identificarHab/metricas/resultados_piloto_videos.csv` | Métricas agregadas por entrevista |
| `--salida-json` | `Path` | No | `ETAPA_2_identificarHab/metricas/resumen_piloto.json` | Resumen completo (Capa A, Capa B, IC, causas raíz, proyección censo) |
| `--semilla-bootstrap` | `int` | No | `20261201` | Semilla fija para bootstrap por clúster de entrevista |
| `--n-bootstrap` | `int` | No | `10000` | Réplicas bootstrap ($B$) |
| `--permitir-incompleto` | `flag` | No | `False` | Permite corrida parcial marcando `parcial=true` |
| `--permitir-obsoletos` | `flag` | No | `False` | Permite continuar si algún hash de `CodeCursos` cambió |

---

## Precondiciones
1. `manifest` y `anotacion` son válidos según `sdd/data-model.md`.
2. `anotacion["sha256_manifest"] == manifest["sha256_manifest"]`.
3. Todos los tags del manifest están completos (salvo `--permitir-incompleto`).
4. Todos los `sha256_csv`, `sha256_json` y `sha256_wav` del manifest coinciden con `CodeCursos` (salvo `--permitir-obsoletos`).

---

## Postcondiciones y códigos de salida
- **`0` (éxito):** genera `resultados_piloto_tags.csv`, `resultados_piloto_videos.csv` y `resumen_piloto.json`; imprime resumen en texto plano sin emojis.
- **`1` (error de trazabilidad/esquema):** desacople de `sha256_manifest`, esquema inválido o cambio en insumos de `CodeCursos` sin `--permitir-obsoletos`.
- **`2` (piloto incompleto):** existen tags sin anotar y no se pasó `--permitir-incompleto`.
