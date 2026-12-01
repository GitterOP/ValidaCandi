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
1. **Ficha técnica y trazabilidad:** hashes SHA-256, cobertura de tags y entrevistas, y tiempo de anotación (medio/total).
2. **Auditoría censal automática (Capa A, 80 CSVs):** tags vacíos, tags `< 10` pal., tags exclusivamente post-bloque 60, tags sin mapear y entrevistas multi-tag.
3. **Resultados primarios (Capa B):** Precisión, Recall, F1 y Exactitud en vistas `palabras_ge10` y `tags`, desagregados por `Bloque B` (insesgado con IC 95 % bootstrap), `Bloque A` (riesgo) y `combinado`, más tasas a nivel entrevista y análisis de sensibilidad de `mixto`.
4. **Desglose de causas raíz:** impacto en número de tags y palabras perdidas o contaminadas por causa (`corte_head60`, `omision_llm_mapping`, `fallo_normalizacion_fn`, `error_llm_identidad_fn`, `falso_positivo_llm`, `falso_positivo_normalizacion`, `impureza_diarizacion`).
5. **Análisis de casos críticos y proyección de censo:** listado de entrevistas/tags con mayor error y estimación de horas humanas para auditar los 64 videos restantes.

---

## Postcondiciones y códigos de salida
- **`0` (éxito):** escribe `informe_piloto.md` en español académico y tono neutral, sin emojis en stdout.
- **`1` (error de entrada):** archivo faltante o campos requeridos ausentes en `resumen_piloto.json` o CSVs.
