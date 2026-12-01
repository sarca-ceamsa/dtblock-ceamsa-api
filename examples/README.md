# Ejemplos de uso - dtblock-ceamsa-api

Este directorio contiene ejemplos de payloads JSON para interactuar con la API REST en el puerto `8000`.

## Inserción masiva (`POST /tags/bulk`)
```bash
curl -X POST http://localhost:8000/tags/bulk \
  -H "Content-Type: application/json" \
  -d @examples/bulk_tags.json
```

## Exportación CSV (`POST /tags/history/csv`)
```bash
curl -X POST http://localhost:8000/tags/history/csv \
  -H "Content-Type: application/json" \
  -d '{"tag_names": ["3_TT075"], "start": "2026-12-01T00:00:00", "end": "2026-12-01T23:59:59"}' \
  --output historico.csv
```
