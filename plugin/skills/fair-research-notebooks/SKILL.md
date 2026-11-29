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
   - **CLI standalone:** `python3 <skill_dir>/scripts/fair_notebook_tools.py init notebooks/estudio.ipynb --template fair_bolivia --title "..." --question "..." --description "..." --spatial '{"country":"BO","regions":["BO-L"]}'`.
3. Registra autores, palabras clave, cobertura espacial (`ISO 3166-2:BO`: `BO-C`, `BO-H`, `BO-B`, `BO-L`, `BO-O`, `BO-N`, `BO-P`, `BO-S`, `BO-T`), ventana temporal y licencia SPDX válida vía `set_fair_metadata(...)` o `fair_notebook_tools.py set-metadata ... --spatial '{"country":"BO","regions":["BO-L"]}'`.

### Fase 2: Literatura y Anclaje Semántico (`science` + `notebooklm`)
1. Recupera literatura primaria con las skills de `science` (`literature-search-openalex`, `pubmed-database`, `literature-search-europepmc`, `literature-search-arxiv`, `literature-search-biorxiv`).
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
1. Ejecuta `verify_reproducibility()` (o `python3 <skill_dir>/scripts/fair_notebook_tools.py execute notebooks/estudio.ipynb` en CLI) para verificar ejecución limpia monotónica `1..N`.
2. Audita el cumplimiento FAIR con `audit_fair_notebook()` (verificación AST anti-gaming real: prohíbe concatenaciones ocultas de rutas, comentarios `#`, plantillas sin editar, `print(df)`, `except: pass` silencioso y licencias inválidas):
   - **Findable (25 pts):** identidad (`id`, `title`, `description >= 20`), `keywords >= 2` + pregunta/metodología, cobertura espacial (`ISO 3166-2:BO`) / temporal o SKOS, estructura Markdown sustantiva (`#` + `>= 2` `##` + `>= 120` chars reales).
   - **Accessible (25 pts):** cero rutas locales AST (`/home/`, `/Users/`, `/tmp/`, `expanduser()`, `Path.home()`), referencias portables, formatos abiertos (`parquet`, `csv`, `json`, `geojson`, `duckdb`).
   - **Interoperable (25 pts):** fuentes estructuradas con localizador verificable (`url`, `triad` o `doi`), anclajes semánticos/ontológicos no-boilerplate, verificación previa de esquema y `nbformat >= 4`.
   - **Reusable (25 pts):** licencia SPDX abierta + autores no por defecto, ejecución limpia monotónica sin errores, semilla/versiones/`ipympl` sin `print(df)` ni `except: pass`, sección sustantiva de interpretación/limitaciones/validez.
   - Umbral recomendado: **`>= 75/100`** y `0` celdas con error.

### Fase 6: Revisión Adversa (`scientific-critic`) y Empaquetado Verificable (`execution_manifest.json`)
1. Antes de cerrar resultados, somete el notebook a revisión crítica (`scientific-critic-agent` / `inspect_notebook_for_critic` / `critic_audit.py audit-notebook notebooks/estudio.ipynb --json`) para detectar fuga de datos, sesgo post-hoc, tamaños muestrales débiles o violaciones de `x-policy`.
2. Exporta el bundle completo declarando explícitamente `inputs` y `outputs` verificables:
   - **MCP:** `export_fair_bundle(output_dir="fair_bundles/mi-estudio", data_files=["data/resultado.parquet"], input_files=[...], output_files=[...])`
   - **CLI standalone:** `python3 <skill_dir>/scripts/fair_notebook_tools.py export notebooks/estudio.ipynb --out fair_bundles/mi-estudio --data data/resultado.parquet --input ... --output ...`
3. Artefactos generados:
   - `index.md` (OKF/ODKF v0.2 con frontmatter YAML, `contracts`, `skos`, `lineage` y timestamps UTC)
   - `datapackage.json` y `datapackage.yaml` (Frictionless DataPackage con SHA-256, Table Schema y cumplimiento estricto `x-policy`: recursos `zero_microdata`/`deny` nunca copian microdatos al bundle)
   - `execution_manifest.json` (`inputs -> ejecución kernel/celdas con SHA-256 -> outputs -> falsification_summary`, incluyendo preservación bit-a-bit de `notebooks/<archivo>.ipynb` cuando el origen es un archivo existente)
   - `ro-crate-metadata.json` (Research Object Crate 1.1 JSON-LD)
   - `CITATION.cff` (Citation File Format 1.2.0)
   - `log.md` (bitácora OKF cronológica inversa) y `environment.json`
4. Verifica integridad criptográfica y consistencia cruzada (detecta manipulación en `datapackage.yaml`, `ro-crate-metadata.json`, `index.md` y `execution_manifest.json`):
   ```bash
   python3 <skill_dir>/scripts/fair_notebook_tools.py verify-bundle fair_bundles/mi-estudio --json
   # Opcional si datamesh está instalado:
   datamesh validate fair_bundles/mi-estudio
   ```

### Fase 7: Manuscrito Científico Reproducible con Quarto (`quarto-fair-papers`)
1. Genera el paper Quarto sobre el cuaderno ejecutado y su bundle FAIR (`export_quarto_manuscript` o `quarto_paper_tools.py scaffold`) usando `project: type: manuscript`, embeds verificables `{{< embed notebooks/... >}}`, bloques interactivos `{ojs}` para DataMesh y bibliografía BibTeX (`references.bib`).
2. Audita el manuscrito con el agente crítico (`critic_audit.py audit-paper`) antes de publicar.

---

## 2. Referencia Rápida de Herramientas

| Operación | Herramienta MCP (`data-shield-mcp`) | Comando CLI (`<skill_dir>/scripts/fair_notebook_tools.py`) |
| :--- | :--- | :--- |
| Inicializar cuaderno FAIR | `create_notebook(filename, template="fair_bolivia")` | `init <out.ipynb> --template fair_bolivia --title "..."` |
| Fijar metadatos FAIR | `set_fair_metadata(...)` | `set-metadata <nb.ipynb> --title "..." --spatial '{"country":"BO","regions":["BO-L"]}'` |
| Auditar puntaje FAIR (AST) | `audit_fair_notebook()` | `audit <nb.ipynb> --min-score 75 --json` |
| Re-ejecución limpia | `verify_reproducibility()` | `execute <nb.ipynb> --json` |
| Exportar paquete FAIR | `export_fair_bundle(...)` | `export <nb.ipynb> --out <dir> --data ... --input ... --output ...` |
| Verificar hashes y contrato | *(incluido al exportar)* | `verify-bundle <bundle_dir> --json` |
| Exportar paper Quarto | `export_quarto_manuscript(...)` | *(ver `quarto-fair-papers` / `quarto_paper_tools.py`)* |

---

## 3. Documentación Complementaria

- **[references/fair-okf-checklist.md](references/fair-okf-checklist.md)**: Rúbrica detallada de los 14 controles FAIR (100 pts), remediación y contratos OKF/RO-Crate/`CITATION.cff`.
- **[references/science-plugin-interoperability.md](references/science-plugin-interoperability.md)**: Matriz de integración entre las 48 skills de Antigravity `science` y `bolivia-research-agent`.
