# Extensión ODKF v0.2 para DataMesh Bolivia (`datosbolivia.github.io`)

**ODKF (Open Data Knowledge Format v0.2)** extiende OKF v0.2 para federar nodos de datos abiertos en `https://datosbolivia.github.io` y paquetes de investigación FAIR exportados por `bolivia-research-agent`.

---

## 1. Campos Adicionales de Frontmatter ODKF v0.2

```yaml
type: ResearchNotebook # o dataset, catalog, service, indicator, playbook
id: calidad-aire-la-paz-2025
title: Análisis de Calidad del Aire en La Paz
description: Evaluación reproducible de mediciones ICA y literatura biomédica
conformsTo: https://openknowledge.org/okf/v0.2
license: CC-BY-4.0
skos:
  - http://www.wikidata.org/entity/Q2364111   # Air Quality Index
  - http://purl.obolibrary.org/obo/DOID_2841  # Asthma (vía embl-ebi-ols)
spatial:
  country: BO
  regions: ["BO-L"]
temporal:
  start: 2024-01-01T00:00:00Z
  end: 2025-12-31T23:59:59Z
contracts:
  - type: datapackage
    path: ./datapackage.yaml
lineage:
  source:
    - triad: "bolivia:air_quality:calidad_aire"
      title: Calidad del Aire — Mediciones ICA
  transformations:
    - tool: notebooks/analisis.ipynb
      type: jupyter-notebook
      hash: sha256:<64-hex>
  version: "1.0.0"
  updated_at: "2026-11-28T17:00:00Z"
```

---

## 2. Contratos Sintácticos y Gobernanza `x-policy`

- **Contratos soportados:** `datapackage` (Frictionless `datapackage.yaml` / `datapackage.json`), `dcat` (W3C DCAT v2/v3), `openapi` (REST / Springdoc `/v3/api-docs`), `cwl` / `cli_tool` (Common Workflow Language).
- **Políticas `x-policy` en recursos:**
  - `allow_all`: acceso público irrestricto.
  - `zero_microdata`: solo agregaciones SQL (`COUNT`, `AVG`, `SUM`, `MIN`, `MAX`, `GROUP BY`); prohíbe `SELECT *` público.
  - `deny`: requiere autenticación o handshake DID (`datamesh_handshake`).

---

## 3. Comandos DataMesh para Empaquetado y Validación

```bash
# Crear y enriquecer semánticamente un datapackage.yaml
datamesh package-create mi-bundle -f data/tabla.parquet --title "..." --desc "..." --source "bolivia:censo-2024:preresultados" -o datapackage.yaml
datamesh package-link datapackage.yaml -r tabla -c departamento --concept http://www.wikidata.org/entity/Q750
datamesh package-explain datapackage.yaml -o concepts

# Validar conformidad OKF/ODKF y visualizar linaje DAG
datamesh validate .
datamesh lineage . --format mermaid
```
