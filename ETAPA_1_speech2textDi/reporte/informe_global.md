# Informe de Validacion — Etapa 1 (Global Consolidado): ASR y Diarizacion Textual


## 1. Ficha tecnica y trazabilidad

| Elemento | Valor |
|:---------|:------|
| Fecha de calculo | `2026-11-27T15:55:42-05:00` |
| `sha256_manifest` | `consolidado` |
| Archivo de anotacion | `ETAPA_1_speech2textDi/gold/pilot/anot_jd_2026-11-21_n024.json, ETAPA_1_speech2textDi/gold/final/anot_jd_2026-11-27_n032.json` |
| `sha256_anotacion` | `consolidado` |
| Version de guia | `1.0` |
| Fuentes `CodeCursos` intactas | `Si` |
| Cobertura consolidada | 56 completos, 0 no anotables (de 56) |
| Clips evaluables por estrato | Estrato B = 32, Estrato A = 24 |
| Tiempo medio / total de anotacion | 131.2 s/clip (2.04 h totales) |
| Bootstrap | B = 10000 replicas (semilla `20261119`) |

### Lotes consolidados

| Fase | n clips | Manifest | `sha256_manifest` | Anotacion | `sha256_anotacion` |
|:-----|:-------:|:---------|:------------------|:----------|:-------------------|
| `piloto` | 24 | `ETAPA_1_speech2textDi/muestreo/manifest_piloto.json` | `dadc91a0a8dc7da0cb36db43f36f7fe4f1add25849f9a87559c16cad2bd298c5` | `ETAPA_1_speech2textDi/gold/pilot/anot_jd_2026-11-21_n024.json` | `b8e7a871f3787b906e92592a36e77643fd30710ec4d2edb9363e5b75eb61e913` |
| `ampliacion_medio` | 32 | `ETAPA_1_speech2textDi/muestreo/manifest_ampliacion_medio.json` | `17f609dc1615521d7fa07a291fc815482df26fccfe24d0d03725bbc6be5096b4` | `ETAPA_1_speech2textDi/gold/final/anot_jd_2026-11-27_n032.json` | `280f13d1d28e932240392a654e5434b1685c02568bc15f6fa09b3d4de85dbe29` |

---

## 2. Resultados primarios (global y por estrato)

Todas las metricas se reportan como estimacion puntual agregada con **IC 95 % por bootstrap** remuestreando clips.

| Metrica (vista `segment` = `general.py`) | Global | Estrato B (aleatorio) | Estrato A (anclado) |
|:-----------------------------------------|:-------|:----------------------|:--------------------|
| **WER** | 1.33% [0.89%, 1.84%] | 1.41% [0.72%, 2.21%] | 1.22% [0.76%, 1.73%] |
| **WDER** | 2.90% [1.78%, 4.19%] | 2.22% [0.98%, 3.60%] | 3.83% [1.91%, 6.15%] |
| **cpWER** | 6.77% [4.44%, 9.41%] | 5.45% [2.73%, 8.53%] | 8.57% [4.85%, 13.12%] |
| **Brecha diarizacion (`cpWER - WER`)** | 5.44% [3.29%, 7.92%] | 4.04% [1.77%, 6.56%] | 7.35% [3.60%, 11.85%] |

### Distribucion del error en numero de hablantes (`ΔH = H_hip - H_ref`)

| Indicador | Valor |
|:----------|:------|
| Sesgo medio (`ΔH`) | -0.018 hablantes/clip |
| Mediana (`ΔH`) | 0.0 |
| Clips exactos (`ΔH == 0`) | 94.64% |
| Clips sobresegmentados (`ΔH > 0`) | 1.79% |
| Clips subsegmentados (`ΔH < 0`) | 3.57% |

---

## 3. Resultados secundarios y auditoria del flujo

| Indicador | Estimacion global [IC 95 %] |
|:----------|:----------------------------|
| **CER** | 0.88% [0.53%, 1.28%] |
| **Error en cifras, siglas y nombres propios** | 5.57% [2.76%, 9.07%] |
| **Fragmentacion interna `< 10` palabras** | 1.71% [0.76%, 2.89%] |

### Auditoria del puente Paso 2 -> Paso 3 (`segment` vs. `word`)

Compara la agrupacion actual de `general.py` (`segment['speaker']`) frente a la salida fina de palabras de WhisperX (`words[].speaker`).

| Metrica | Vista `segment` (`general.py`) | Vista `word` (`words[].speaker`) |
|:--------|:-------------------------------|:---------------------------------|
| **WDER** | 2.90% [1.78%, 4.19%] | 3.83% [2.61%, 5.15%] |
| **cpWER** | 6.77% [4.44%, 9.41%] | 8.28% [5.84%, 10.93%] |

### Correlacion de confianza de WhisperX vs. WER (Spearman)

| Variable de confianza | rho de Spearman | p-valor |
|:----------------------|:----------------|:--------|
| `score_medio` (palabras) | -0.3622 | 0.00609 |
| `avg_logprob_medio` (segmentos) | -0.3557 | 0.00714 |

---

## 4. Desagregacion exploratoria por candidato

> **Nota metodologica:** Con $n \le 7$ clips por candidato en la muestra consolidada, estos valores siguen siendo **exploratorios** y deben interpretarse con cautela al comparar candidatos.

| Candidato | n eval | WER | WDER (`segment`) | cpWER (`segment`) | `ΔH` medio |
|:----------|:------:|:----|:-----------------|:------------------|:-----------|
| `1_keiko` | 7 | 0.67% | 2.21% | 4.31% | -0.14 |
| `2_rla` | 7 | 1.61% | 6.14% | 13.58% | 0.00 |
| `3_carlosal` | 7 | 2.34% | 4.13% | 10.45% | -0.14 |
| `4_chau` | 7 | 1.02% | 2.47% | 5.61% | 0.00 |
| `5_jorgeni` | 7 | 0.63% | 1.17% | 2.97% | 0.00 |
| `6_robertosa` | 7 | 1.77% | 1.77% | 4.50% | 0.14 |
| `7_cesara` | 7 | 0.97% | 3.03% | 7.02% | 0.00 |
| `8_cerron` | 7 | 1.28% | 1.88% | 4.43% | 0.00 |

---

## 5. Inspeccion de los 5 peores clips

### Por WER (peores 5)

| Clip | Candidato | Estrato | WER | WDER (`seg`) | `ΔH` (`seg`) | Entidades err/ref |
|:-----|:----------|:-------:|:----|:-------------|:-------------|:-----------------|
| `M030` | `3_carlosal` | B | 6.88% | 11.27% | -1 | 2/17 |
| `M032` | `6_robertosa` | B | 6.49% | 9.29% | 1 | 1/15 |
| `M005` | `2_rla` | B | 5.56% | 0.53% | 0 | 4/8 |
| `M029` | `8_cerron` | A | 4.20% | 0.00% | 0 | 5/17 |
| `M023` | `8_cerron` | A | 3.94% | 0.00% | 0 | 1/9 |

### Por WDER (`segment`, peores 5)

| Clip | Candidato | Estrato | WDER (`seg`) | cpWER (`seg`) | WER | `ΔH` (`seg`) |
|:-----|:----------|:-------:|:-------------|:--------------|:----|:-------------|
| `M026` | `2_rla` | A | 22.88% | 46.75% | 1.30% | 0 |
| `P023` | `8_cerron` | A | 12.03% | 21.38% | 1.26% | 0 |
| `M030` | `3_carlosal` | B | 11.27% | 28.44% | 6.88% | -1 |
| `P021` | `7_cesara` | A | 11.19% | 23.45% | 1.38% | 0 |
| `P010` | `2_rla` | B | 10.81% | 22.30% | 0.68% | 0 |

---

## 6. Dimensionamiento de la muestra final y cierre de etapa

| Parametro | Valor |
|:----------|:------|
| Margen objetivo $E$ | +-3.0 pp |
| Clips Estrato B evaluados | 32 |
| Desviacion estandar $s_B$ (WER por clip en B) | 0.0184 |
| Limite superior al 80 % ($s_{\text{UCL}}$) | 0.0208 |
| **Tamano final recomendado ($n_B$)** | **2** |
| Horas adicionales estimadas de anotacion | 0.00 h |

### Registro de cierre consolidado (completar tras revision)

- **Incidencias detectadas en la guia o la app:** *(completar)*
- **Decision de cierre (evaluar si la muestra consolidada cubre el objetivo o si se activa la reserva Seguro +32):** *(completar)*
