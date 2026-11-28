---
name: fair-research-notebooks
description: >-
  Structure scientific research inside reproducible Jupyter notebooks and produce
  FAIR (Findable, Accessible, Interoperable, Reusable) outputs packaged as OKF/ODKF v0.2,
  Frictionless DataPackage, RO-Crate 1.1, and CITATION.cff bundles. Integrates
  Antigravity science skills (literature, ontologies) with data-shield-mcp,
  datosbolivia-datamesh, and notebooklm.
---

# FAIR Research Notebooks

Guía metodológica y operativa para conducir investigaciones científicas reproducibles en cuadernos Jupyter (`notebooks/*.ipynb`) y publicar resultados **FAIR (Findable, Accessible, Interoperable, Reusable)** que complementan el ecosistema **Antigravity `science`**, **`datosbolivia.github.io`**, **`datamesh`** y **`notebooklm`**.

---

## 1. Protocolo Estructurado de Investigación en 6 Fases

### Fase 1: Diseño Metodológico (`research-methodology`)
1. Clasifica la pregunta de investigación (exploratoria, descriptiva, comparativa, relacional, causal o de mecanismo).
2. Inicializa el cuaderno con plantilla estructurada:
   - **MCP (`data-shield-mcp`):** `create_notebook(filename="estudio.ipynb", template="fair_bolivia", title="...", research_question="...", license="CC-BY-4.0")` (o `template="imrad"` para estudios agnósticos).
   - **CLI standalone:** `python3 scripts/fair_notebook_tools.py init notebooks/estudio.ipynb --template fair_bolivia --title "..." --question "..."`.
3. Registra autores, palabras clave, cobertura espacial (`ISO 3166-2:BO`), ventana temporal y licencia vía `set_fair_metadata(...)`.

### Fase 2: Literatura y Anclaje Semántico (`science` + `notebooklm`)
1. Recupera literatura primaria con las skills de `science` (`literature-search-openalex`, `literature-search-pubmed`, `literature-search-europepmc`, `literature-search-arxiv`, `literature-search-biorxiv`).
2. Mapea términos disciplinares a ontologías estándar con `embl-ebi-ols` (GO, DOID, HP, MONDO) y estándares bolivianos (`ISO 3166-2:BO`, códigos INE, CAEDEC, NANDINA, Wikidata SKOS).
3. Persiste notas, síntesis y fuentes en `notebooklm` (`nlm`) como memoria bibliográfica y cita los DOIs/URIs en `metadata.fair.sources` y `metadata.fair.skos`.

### Fase 3: Descubrimiento Soberano y Verificación de Esquemas (`datosbolivia-datamesh`)
1. Descubre catálogos con `datamesh_discover_catalogs` / `datosbolivia_cli.py`.
2. Inspecciona manifiestos y contratos antes de analizar (`datamesh_get_dataproduct`, `LIMIT 1`, `df.info()`).
3. Respeta políticas `x-policy` (`allow_all` vs `zero_microdata`).

### Fase 4: Análisis en Cuaderno con Blindaje de Contexto (`data-shield-mcp`)
1. **Reglas de oro:**
   - Todos los cuadernos residen en `notebooks/` y se manipulan exclusivamente con `data-shield-mcp` (nunca editar el JSON `.ipynb` manualmente en sesión).
   - Prueba transformaciones en `run_scratchpad_code` e inspecciona memoria con `inspect_memory` antes de fijar celdas definitivas.
   - Usa rutas portables (`../data/...`, HTTPS o tríadas `'catalogo:dataset:recurso'`); prohíbe rutas absolutas locales (`/home/...`, `/Users/...`).
   - Deja el DataFrame como última expresión (sin `print(df)`) y configura `%matplotlib ipympl` + `SEED = 42`.
   - Separa explícitamente **Hechos Observados** (números reales de las salidas) de **Interpretación / Hipótesis** y documenta limitaciones y amenazas a la validez.

### Fase 5: Reproducibilidad de Arriba a Abajo y Auditoría FAIR (0–100)
1. Ejecuta `verify_reproducibility()` (reinicia kernel y corre celdas `0..N-1` en orden estricto sin errores).
2. Audita el cumplimiento FAIR con `audit_fair_notebook()`:
   - **Findable (25 pts):** identidad (`id`, `title`, `description`), `keywords >= 2` + pregunta/metodología, cobertura espacial/temporal o SKOS, estructura Markdown (`#` + `>= 2` `##`).
   - **Accessible (25 pts):** cero rutas de usuario hardcodeadas, referencias portables, formatos abiertos (`parquet`, `csv`, `json`, `geojson`, `duckdb`).
   - **Interoperable (25 pts):** fuentes estructuradas, anclajes semánticos/ontológicos, verificación previa de esquema y `nbformat >= 4`.
   - **Reusable (25 pts):** licencia + autores, ejecución limpia monotónica sin errores, semilla/versiones/`ipympl` sin `print(df)`, sección de interpretación/limitaciones/validez.
   - Umbral recomendado: **`>= 75/100`** y `0` celdas con error.

### Fase 6: Empaquetado Criptográfico FAIR y Validación
1. Exporta el bundle completo:
   - **MCP:** `export_fair_bundle(output_dir="fair_bundles/mi-estudio", data_files=["data/resultado.parquet"])`
   - **CLI standalone:** `python3 scripts/fair_notebook_tools.py export notebooks/estudio.ipynb --out fair_bundles/mi-estudio --data data/resultado.parquet`
2. Artefactos generados:
   - `index.md` (OKF/ODKF v0.2 con frontmatter YAML, `contracts`, `skos`, `lineage` y timestamps UTC)
   - `datapackage.json` y `datapackage.yaml` (Frictionless DataPackage con SHA-256 y Table Schema inferido)
   - `ro-crate-metadata.json` (Research Object Crate 1.1 JSON-LD)
   - `CITATION.cff` (Citation File Format 1.2.0)
   - `log.md` (bitácora OKF cronológica inversa) y `environment.json`
3. Verifica integridad criptográfica y contratos:
   ```bash
   python3 scripts/fair_notebook_tools.py verify-bundle fair_bundles/mi-estudio --json
   # Opcional si datamesh está instalado:
   datamesh validate fair_bundles/mi-estudio
   ```

---

## 2. Referencia Rápida de Herramientas

| Operación | Herramienta MCP (`data-shield-mcp`) | Comando CLI (`scripts/fair_notebook_tools.py`) |
| :--- | :--- | :--- |
| Inicializar cuaderno FAIR | `create_notebook(filename, template="fair_bolivia")` | `init <out.ipynb> --template fair_bolivia --title "..."` |
| Fijar metadatos FAIR | `set_fair_metadata(...)` | *(vía MCP o flags de `init`)* |
| Auditar puntaje FAIR | `audit_fair_notebook()` | `audit <nb.ipynb> --min-score 75 --json` |
| Re-ejecución limpia | `verify_reproducibility()` | *(kernel MCP)* |
| Exportar paquete FAIR | `export_fair_bundle(...)` | `export <nb.ipynb> --out <dir> --data ...` |
| Verificar hashes y contrato | *(incluido al exportar)* | `verify-bundle <bundle_dir> --json` |

---

## 3. Documentación Complementaria

- **[references/fair-okf-checklist.md](references/fair-okf-checklist.md)**: Rúbrica detallada de los 14 controles FAIR (100 pts), remediación y contratos OKF/RO-Crate/`CITATION.cff`.
- **[references/science-plugin-interoperability.md](references/science-plugin-interoperability.md)**: Matriz de integración entre las 48 skills de Antigravity `science` y `bolivia-research-agent`.
