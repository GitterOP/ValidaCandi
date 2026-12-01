# Modelo de Datos del Pre-Piloto (`B_ETAPA1_pdf2json`)

## 1. `manifest_pre_piloto.json`

Ubicación: `B_ETAPA1_pdf2json/pre_piloto/manifest_pre_piloto.json`.

```json
{
  "manifest_version": "1.0-prepiloto",
  "created_at_utc": "2026-12-01T19:00:00Z",
  "seed": 42,
  "dpi": 140,
  "source_dir": "/home/jd/Escritorio/CodeCursos",
  "insumos_sha256": {
    "Planes/1_keiko.pdf": "<64-hex>",
    "Resultados/Estructura/1_keiko.json": "<64-hex>"
  },
  "paginas": [
    {
      "page_uid": "PAG_01",
      "candidato": "7_cesara",
      "pdf_relpath": "Planes/7_cesara.pdf",
      "json_relpath": "Resultados/Estructura/7_cesara.json",
      "page": 22,
      "total_pages_pdf": 79,
      "estrato": "A",
      "criterio_seleccion": "pagina_ausente_con_posible_colapso_multipagina",
      "num_chunks_directos": 0
    }
  ],
  "bloque_c": [
    {
      "item_uid": "OMIT_01",
      "candidato": "1_keiko",
      "temp_chunk_id": "PRE_LLM_0000",
      "page": 1,
      "section": "Sin Sección",
      "column": "Cuerpo General",
      "word_count": 1,
      "raw_text": "<unknown>",
      "prev_chunk": null,
      "next_chunk": {
        "temp_chunk_id": "PRE_LLM_0001",
        "page": 2,
        "snippet": "..."
      }
    }
  ],
  "manifest_sha256": "<64-hex del JSON canónico sin este campo>"
}
```

---

## 2. Exportación JSON (`anotaciones_pre_piloto_v02.json`)

```json
{
  "schema_version": "2.0-prepiloto-anotaciones",
  "manifest_sha256": "<64-hex>",
  "exported_at_utc": "2026-12-01T20:00:00Z",
  "paginas": {
    "PAG_01": {
      "omision_grado": "nada|poco|moderado|mucho_todo",
      "omision_tipo": "|decorativo|util|ambos",
      "omision_causa": "|fallo_extraccion|imagen_sin_ocr|ambos",
      "absorbido_prev": false,
      "pdf_sin_texto": false,
      "comprension_global": "si_completo|si_detalles|no",
      "notas": "texto libre",
      "revisado": true,
      "updated_at": "2026-12-01T19:55:00.000Z"
    }
  },
  "chunks": {
    "PAG_01::PRE_LLM_0510": {
      "page_uid": "PAG_01",
      "candidato": "4_chau",
      "page": 151,
      "temp_chunk_id": "PRE_LLM_0510",
      "word_count": 120,
      "tiene_tabla": "no|si",
      "calidad_tabla": "|intacta|legible_detalles|rota",
      "calidad_texto": "bien|defectos_menores|error_grave",
      "nota_chunk": "texto libre",
      "updated_at": "2026-12-01T19:56:00.000Z"
    }
  },
  "bloque_c": {
    "OMIT_01": {
      "categoria": "ruido_titulo|propuesta_perdida|fragmento_partido|dudoso_ver_pdf",
      "notas": "texto libre",
      "revisado": true,
      "updated_at": "2026-12-01T19:58:00.000Z"
    }
  }
}
```

---

## 3. Exportaciones CSV

- `paginas_pre_piloto_v02.csv`: columnas `manifest_sha256,page_uid,candidato,page,revisado,omision_grado,omision_tipo,omision_causa,absorbido_prev,pdf_sin_texto,comprension_global,notas,updated_at`.
- `chunks_pre_piloto_v02.csv`: columnas `manifest_sha256,page_uid,candidato,page,temp_chunk_id,word_count,tiene_tabla,calidad_tabla,calidad_texto,nota_chunk,updated_at`.
- `bloque_c_pre_piloto_v02.csv`: columnas `manifest_sha256,item_uid,candidato,temp_chunk_id,page,word_count,revisado,categoria,raw_text,notas,updated_at`.
