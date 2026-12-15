# Contrato CLI — Generación del Informe (Etapa 2)

Cubre `ETAPA_2_identificarHab/reporte/generar_reporte.py`.

---

## Firma CLI

```bash
python ETAPA_2_identificarHab/reporte/generar_reporte.py \
  --resumen ETAPA_2_identificarHab/metricas/resumen_piloto.json \
  --tags-csv ETAPA_2_identificarHab/metricas/resultados_piloto_tags.csv \
  --videos-csv ETAPA_2_identificarHab/metricas/resultados_piloto_videos.csv \
  --salida ETAPA_2_identificarHab/reporte/informe_piloto.md
```

---

## Argumentos

| Bandera | Tipo | Requerido | Default | Descripción |
|:--------|:-----|:---------:|:--------|:------------|
| `--resumen` | `Path` | Sí | — | Ruta a `resumen_piloto.json` |
| `--tags-csv` | `Path` | Sí | — | Ruta a `resultados_piloto_tags.csv` |
| `--videos-csv` | `Path` | Sí | — | Ruta a `resultados_piloto_videos.csv` |
| `--salida` | `Path` | No | `ETAPA_2_identificarHab/reporte/informe_piloto.md` | Ruta del informe Markdown generado |

---

## Contenido garantizado del informe (`reporte/informe_piloto.md`)
1. **Ficha técnica y trazabilidad:** hashes SHA-256, cobertura de entrevistas/tags evaluables y tiempo de anotación (medio/total).
2. **Resultado principal (Capa B unificado):** tabla única de Precisión, Recall y F1 con IC 95 % bootstrap en vista `palabras_ge10` bajo criterio `fraccional` para `mixto`, más conteos absolutos (`TP`, `FP`, `FN`, `TN`).
3. **Desglose de causas raíz:** impacto en número de tags, palabras (`>= 10` pal./interv.) y porcentaje por causa (`acierto`, `impureza_diarizacion`, `corte_head60`, `omision_llm_mapping`, `fallo_normalizacion_fn`, `error_llm_identidad_fn`, `falso_positivo_llm`, `falso_positivo_normalizacion`).
4. **Casos críticos:** listado de los tags con mayor pérdida o contaminación de palabras (`FP`/`FN`).
5. **Resumen censal automático (Capa A, 80 entrevistas) y proyección:** 4 indicadores clave (universo elegible, tags sin mapear, tags exclusivos post-bloque 60, tags vacíos y multi-tag) más estimación de horas humanas para auditar los 64 videos restantes.

---

## Postcondiciones y códigos de salida
- **`0` (éxito):** escribe `informe_piloto.md` en español académico y tono neutral, sin emojis en stdout.
- **`1` (error de entrada):** archivo faltante o campos requeridos ausentes en `resumen_piloto.json` o CSVs.
