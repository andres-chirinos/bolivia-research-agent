# Matriz de Interoperabilidad: Antigravity `science` + `bolivia-research-agent`

El plugin `bolivia-research-agent` **no duplica** las 48 skills especializadas del plugin `science` de Antigravity; las **orquesta y complementa** con ejecución reproducible en notebooks (`data-shield-mcp`), memoria bibliográfica (`notebooklm`), datos soberanos de Bolivia (`datosbolivia-datamesh`), empaquetado FAIR (`fair-research-notebooks`), manuscritos Quarto (`quarto-fair-papers`) y revisión adversa (`scientific-critic`).

---

## 1. Mapa de Complementariedad por Categoría

| Categoría en `science` | Skills de `science` | Aporte de `bolivia-research-agent` |
| :--- | :--- | :--- |
| **Literatura Científica** | `literature-search-openalex`, `pubmed-database`, `literature-search-europepmc`, `literature-search-arxiv`, `literature-search-biorxiv` | Almacena PDFs/URLs recuperados en `notebooklm` (`nlm`), registra DOIs en `metadata.fair.sources` y `references.bib` (`quarto-fair-papers`), y contrasta teoría vs. datos empíricos bajo auditoría `scientific-critic`. |
| **Ontologías y Vocabularios** | `embl-ebi-ols`, `quickgo-database`, `reactome-database` | Resuelve términos de enfermedades, fenotipos o procesos hacia URIs `DOID`/`HP`/`GO` y los vincula a columnas bolivianas (SNIS, calidad del aire) en `metadata.fair.skos` y `datapackage.yaml`. |
| **Salud Pública y Epidemiología** | `pubmed-database`, `clinical-trials-database`, `openfda-database`, `human-protein-atlas-database` | Cruza evidencia clínica global con registros del SNIS (`snis`), mortalidad (`bo-mortalidad`) y datos censales (`censo-2024`) respetando `zero_microdata` y anonimización. |
| **Química, Ambiente y Estructuras** | `pubchem-database`, `chembl-database`, `cheminformatics-core`, `rdkit-general`, `pymol`, `biomolecular-structure-viewer` | Analiza contaminantes atmosféricos (`air_quality` PM2.5/PM10/O₃/NO₂), datos meteorológicos (`meteorologia-bolivia`) o hidrocarburos (`bo-combustible`) en notebooks reproducibles con exportación RO-Crate. |
| **Utilidades Base de `science`** | `uv`, `credentials`, `workflow-skill-creator` | Reutilizadas directamente: `uv` para instalar `datamesh`/`data-shield-mcp`, `credentials` para manejo seguro de tokens en `~/.env`, y `workflow-skill-creator` para empaquetar flujos recurrentes. |

---

## 2. Flujos Científicos Integrados de Ejemplo

### A. Epidemiología y Calidad del Aire en Bolivia (Salud + Ambiente)
1. **Literatura y Ontologías (`science`):** Consultar `pubmed-database` y `literature-search-openalex` sobre exposición a PM2.5 y morbilidad respiratoria; mapear códigos con `embl-ebi-ols` (ej. `DOID:2841` asma, `CHEBI`/Wikidata `wd:Q5624508`).
2. **Datos Bolivianos (`datosbolivia-datamesh`):** Inspeccionar esquemas de `air_quality`, `meteorologia-bolivia`, `snis` y `censo-2024` (población municipal para normalizar tasas por 100.000 habitantes).
3. **Notebook FAIR, Crítico y Paper Quarto (`data-shield-mcp` + `scientific-critic` + `quarto-fair-papers`):** Ejecutar joins por departamento/municipio (`ISO 3166-2:BO` / código INE), graficar con `%matplotlib ipympl`, someter a falsación en `scientific-critic`, auditar `>= 75/100`, exportar bundle FAIR con `execution_manifest.json` y generar manuscrito Quarto con `{{< embed >}}`.

### B. Macroeconomía, Tipo de Cambio y Comercio Exterior Boliviano
1. **Literatura (`science` + `notebooklm`):** Buscar estudios sobre *pass-through* cambiario o brecha cambiaria en `literature-search-openalex` / `literature-search-arxiv` y consolidar notas en `notebooklm`.
2. **Datos Bolivianos (`datosbolivia-datamesh`):** Cruzar `dolares` / `p2p-bob-exchange`, `bcb-semanal`, `indicadores-inflacion` y `bo-comex` (partidas NANDINA) mediante consultas DuckDB SQL.
3. **Notebook FAIR:** Verificar reproducibilidad limpia (`verify_reproducibility`), documentar supuestos econométricos y limitaciones muestrales, y empaquetar en OKF v0.2.

### C. Riesgo Sísmico, Infraestructura Energética y Geodatos
1. **Literatura (`science`):** Consultar estudios sismológicos y de resiliencia de redes en `literature-search-openalex` / `literature-search-arxiv`.
2. **Datos Bolivianos (`datosbolivia-datamesh`):** Consultar `sismos`, `despacho-carga` (CNDC) y `geodatos` (GeoParquet / STAC).
3. **Notebook FAIR:** Exportar resultados tabulares derivados con Table Schema inferido y sumas SHA-256 verificables.
