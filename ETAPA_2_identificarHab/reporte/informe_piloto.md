# Informe de Validacion — Etapa 2: Identificacion de Hablantes (`general.py`)

## 1. Ficha tecnica y trazabilidad

| Elemento | Valor |
|:---------|:------|
| Fecha de calculo | `2026-12-14T19:11:50Z` |
| Cobertura evaluada | 16 entrevistas (148 tags evaluables) |
| `sha256_manifest` | `8ecb6148754ffd4ee9f07059004cb53115965582774df69eb40f2f102e0eb6f0` |
| Archivo de anotacion | `/home/jd/Escritorio/ValidaCandi/ETAPA_2_identificarHab/gold/anot_jd_2026-12-11_n148 (2).json` |
| `sha256_anotacion` | `a76f8a5786eca89eb01fcf6c4b4a5efeea668c99087d69cf24e52531545fcf19` |
| Anotador / guia | `jd` / `v1.0` |
| Fuentes `CodeCursos` intactas | `Si` |
| Corrida parcial | `No` |
| Bootstrap | B = 10000 (semilla `20261201`) |
| Tiempo total / medio de anotacion | 106.94 min (401.03 s/video, 43.35 s/tag) |

---

## 2. Resultado principal (unificado, palabras `>= 10`, criterio `fraccional`)

| Precision [IC 95 %] | Recall [IC 95 %] | F1 [IC 95 %] |
|:--------------------|:-----------------|:-------------|
| 92.64% [85.19%, 98.68%] | 87.08% [71.38%, 96.92%] | 89.78% [79.80%, 96.22%] |

- **Conteo ponderado de palabras (`>= 10` pal./interv.):** TP = 60835.833 | FP = 4834.167 | FN = 9022.667 | TN = 49324.333.

---

## 3. Desglose de causas raiz

| Causa raiz | Tags | Palabras (`>= 10` pal./interv.) | % palabras |
|:-----------|-----:|--------------------------------:|-----------:|
| `acierto` | 135 | 96611 | 77.90% |
| `impureza_diarizacion` | 11 | 21972 | 17.72% |
| `omision_llm_mapping` | 1 | 5409 | 4.36% |
| `corte_head60` | 1 | 25 | 0.02% |

---

## 4. Casos criticos

| Video | Tag | Pred | Gold | FP pal. | FN pal. | Causa raiz |
|:------|:----|:----:|:-----|--------:|--------:|:-----------|
| `29_3_carlosal` | `SPEAKER_02` | 0 | `candidato` | 0.0 | 5409.0 | `omision_llm_mapping` |
| `38_4_chau` | `SPEAKER_09` | 1 | `mixto` | 1728.33 | 0.0 | `impureza_diarizacion` |
| `59_6_robertosa` | `SPEAKER_00` | 1 | `mixto` | 1452.67 | 0.0 | `impureza_diarizacion` |
| `70_7_cesara` | `SPEAKER_06` | 1 | `mixto` | 1211.33 | 0.0 | `impureza_diarizacion` |
| `11_2_rla` | `SPEAKER_03` | 0 | `mixto` | 0.0 | 1080.0 | `impureza_diarizacion` |
| `35_4_chau` | `SPEAKER_00` | 0 | `mixto` | 0.0 | 806.67 | `impureza_diarizacion` |
| `46_5_jorgeni` | `SPEAKER_00` | 0 | `mixto` | 0.0 | 661.0 | `impureza_diarizacion` |
| `41_5_jorgeni` | `SPEAKER_09` | 0 | `mixto` | 0.0 | 452.67 | `impureza_diarizacion` |
| `29_3_carlosal` | `SPEAKER_01` | 1 | `mixto` | 426.33 | 0.0 | `impureza_diarizacion` |
| `4_1_keiko` | `SPEAKER_07` | 0 | `mixto` | 0.0 | 300.67 | `impureza_diarizacion` |

---

## 5. Resumen censal automatico (Capa A — 80 entrevistas) y proyeccion

| Indicador | Valor |
|:----------|:------|
| Universo elegible (`>= 10` pal.) | 80 entrevistas, 360 tags (86 marcados `Es_Candidato == 1`) |
| Tags sin mapear | 35 archivos (27 tags `>= 100` pal., 14500 pal.) |
| Tags exclusivos tras bloque 60 (`head(60)`) | 32 archivos (69 tags elegibles, 8737 pal.) |
| Tags vacios y multi-tag | 33 archivos con tag vacio (170 pal.); 8 archivos con `> 1` tag candidato |

- **Proyeccion censo (64 videos / 212 tags restantes):** ~7.13 h (estimacion por entrevista) / ~2.55 h (estimacion por tag).
