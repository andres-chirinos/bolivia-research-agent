# `bolivia-research-agent` — Complemento FAIR, `datosbolivia.github.io` y `datamesh` para Antigravity `science`

Suite modular de **agentes, skills, herramientas CLI y servidores MCP** para **Antigravity** diseñada para **complementar el plugin oficial `science`** (literatura académica, ontologías biomédicas, quimioinformática y genómica) con:

1. **Investigación estructurada y reproducible en Jupyter Notebooks (`data-shield-mcp`, 20 herramientas):** Protección estricta de la ventana de contexto (truncado de DataFrames, gráficos interactivos `%matplotlib ipympl` y scratchpad invisible) junto con plantillas FAIR (`fair_bolivia`, `imrad`), verificación limpia de arriba a abajo, auditoría determinística de 100 puntos y exportación criptográfica.
2. **Acceso federado a datos soberanos de Bolivia (`datosbolivia.github.io` + `datamesh`):** Descubrimiento vía `/.well-known/datamesh.json` y `/llms.txt` (27 nodos federados: Censo 2024, SNIS, BCB, INE, ASFI, MEFP/SIGEP, ANH/YPFB, CNDC, SENAMHI, Red MoniCA, sismos, geodatos, elecciones, comercio exterior y mercado P2P), consultas DuckDB SQL con tríadas canónicas y respeto a políticas `x-policy`.
3. **Salidas científicas FAIR y OKF/ODKF v0.2:** Generación y verificación de paquetes autocontenidos con `index.md` (OKF v0.2), `datapackage.json` / `datapackage.yaml` (Frictionless con hashes SHA-256 y Table Schema inferido), `ro-crate-metadata.json` (RO-Crate 1.1), `CITATION.cff`, `log.md` y `environment.json`.
4. **Memoria bibliográfica externa (`notebooklm`):** Organización e interrogación persistente de literatura científica recuperada con las skills de `science`.
5. **Ingeniería de Software (DDD, Arquitectura Hexagonal, SOLID y TDD):** Agentes y habilidades preservadas para llevar hallazgos analíticos a software de producción robusto.

---

## 1. Complementariedad con Antigravity `science`

`bolivia-research-agent` **no duplica** las 48 habilidades del plugin `science`; las integra en un flujo de investigación de extremo a extremo:

| Etapa | Antigravity `science` | `bolivia-research-agent` |
| :--- | :--- | :--- |
| **Literatura y Ontologías** | `literature-search-openalex`, `literature-search-pubmed`, `literature-search-europepmc`, `literature-search-arxiv`, `literature-search-biorxiv`, `embl-ebi-ols` | `notebooklm` (memoria persistente), `research-methodology`, `agent-guardrails` |
| **Datos Empíricos de Bolivia** | — | `datosbolivia-datamesh` (`datamesh-mcp`, SDK/CLI y `datosbolivia_cli.py` cero-dependencias) |
| **Análisis Reproducible** | `uv`, `credentials`, dominios científicos (`rdkit-general`, `pubchem-database`, etc.) | `data-shield-mcp` + `data-shield-skill` (notebooks aislados en `notebooks/`) |
| **Resultados FAIR** | — | `fair-research-notebooks` + `okf-knowledge-base` (auditoría 0–100, OKF v0.2, DataPackage, RO-Crate 1.1, `CITATION.cff`, SHA-256) |

---

## 2. Catálogo de Agentes Especializados

| Agente | Rol | Skills Principales |
| :--- | :--- | :--- |
| **`bolivia-research-agent`** | Investigador Senior de Datos y Ciencia FAIR | `fair-research-notebooks`, `datosbolivia-datamesh`, `data-shield-skill`, `data-research`, `notebooklm`, `research-methodology`, `agent-guardrails`, `okf-knowledge-base` |
| **`data-shield-agent`** | Científico de Datos Senior y Estadística Matemática | `fair-research-notebooks`, `datosbolivia-datamesh`, `data-shield-skill`, `data-research`, `notebooklm`, `research-methodology`, `agent-guardrails`, `okf-knowledge-base` |
| **`software-architect-agent`** | Arquitectura de Software (DDD, ADRs, Calidad) | `domain-driven-design`, `documentation-and-adrs`, `keep-it-simple`, `python-code-style`, `technical-reference-comments`, `research-methodology`, `agent-guardrails` |
| **`hexagonal-implementer-agent`** *(y alias `software-engineer-agent`)* | Ingeniería Hexagonal, SOLID, TDD y Seguridad | `hexagonal-architecture`, `python-testing-patterns`, `python-code-style`, `security-review`, `python-performance-optimization`, `keep-it-simple`, `data-shield-skill` |

---

## 3. Catálogo de Habilidades (`plugin/skills/`, 17 Skills)

### Investigación Científica, Datos Bolivia y FAIR (8)
- **`datosbolivia-datamesh`**: Descubrimiento federado en `datosbolivia.github.io`, inspección de contratos `datapackage` y consultas DuckDB SQL con `datamesh`; incluye CLI cero-dependencias [`datosbolivia_cli.py`](plugin/skills/datosbolivia-datamesh/scripts/datosbolivia_cli.py).
- **`fair-research-notebooks`**: Protocolo en 6 fases para cuadernos reproducibles y exportación de bundles FAIR/OKF/RO-Crate/`CITATION.cff`; incluye CLI standalone [`fair_notebook_tools.py`](plugin/skills/fair-research-notebooks/scripts/fair_notebook_tools.py).
- **`data-shield-skill`**: Protocolo de las 20 herramientas MCP de `data-shield-mcp` para manipular Jupyter Notebooks sin saturar el contexto.
- **`data-research`**: Metodología agnóstica multiformato (Parquet, CSV, JSON, SQL, DuckDB) y trazabilidad analítica.
- **`okf-knowledge-base`**: Estándar Open Knowledge Format (OKF v0.2) y extensión boliviana ODKF v0.2 (`skos`, `contracts`, `x-policy`, `lineage`).
- **`notebooklm`**: Integración con Gemini Notebook / NotebookLM (`nlm` CLI y `notebooklm-mcp`) como memoria bibliográfica persistente.
- **`research-methodology`**: Clasificación formal de preguntas de investigación, diseño muestral/experimental y controles de validez.
- **`agent-guardrails`**: Reglas antialucinación, verificación previa de esquemas, cita obligatoria de tríadas/DOIs e integridad FAIR.

### Arquitectura e Ingeniería de Software (9)
- `domain-driven-design`, `documentation-and-adrs`, `hexagonal-architecture`, `python-code-style`, `python-testing-patterns`, `python-performance-optimization`, `security-review`, `keep-it-simple`, `technical-reference-comments`.

---

## 4. Servidores MCP Portables (`plugin/mcp_config.json`)

Los tres servidores MCP utilizan scripts lanzadores portables en `plugin/scripts/` (`sh`) sin rutas absolutas de máquina:

1. **`data-shield-mcp`** (`20` herramientas, `2` recursos `info://mcp` y `fair://schema`):
   - *Manipulación y kernel (16):* `create_notebook` (con soporte `template="blank"|"fair_bolivia"|"imrad"`), `add_and_execute_cell`, `edit_and_execute_cell`, `add_markdown_cell`, `edit_markdown_cell`, `insert_cell`, `execute_cell`, `read_cell`, `read_notebook_status`, `move_cell`, `delete_cell`, `clear_all_outputs`, `inspect_memory`, `run_scratchpad_code`, `restart_kernel`, `interrupt_kernel`.
   - *Gobernanza FAIR (4):* `set_fair_metadata`, `audit_fair_notebook`, `export_fair_bundle`, `verify_reproducibility`.
2. **`datamesh-mcp`** (`13` herramientas, preconfigurado con `DATAMESH_CATALOGS=https://datosbolivia.github.io/llms.txt`):
   - `datamesh_discover_catalogs`, `datamesh_search_catalog`, `datamesh_get_dataproduct`, `datamesh_query_resource`, `datamesh_sql_query`, `query_sql`, `read_resource`, `datamesh_discover_endpoint`, `datamesh_harvest_ckan`, `datamesh_get_lineage`, `datamesh_handshake`, `datamesh_read_concept_body`, `datamesh_get_knowledge_graph`.
3. **`notebooklm-mcp`**: Servidor MCP de `notebooklm-mcp-cli` sobre `stdio`.

---

## 5. Instalación y Uso Rápido

### Instalación del Plugin en Antigravity
```bash
# Desde el repositorio clonado (o mediante URL directa de GitHub):
agy plugin validate ./plugin --strict
agy plugin install ./plugin
```

### Herramientas Runtime Recomendadas (con `uv`)
```bash
# Instalar DataMesh CLI/SDK (opcional para DuckDB SQL + MCP completo)
uv tool install "git+https://github.com/datosbolivia/datamesh.git#subdirectory=bindings/python"

# Instalar NotebookLM CLI/MCP (opcional para memoria bibliográfica)
uv tool install notebooklm-mcp-cli
```

### Uso Directo de los CLIs Cero-Dependencias (Python 3.10+ stdlib)
```bash
# Descubrir e inspeccionar nodos de Datos Bolivia sin dependencias externas
python3 plugin/skills/datosbolivia-datamesh/scripts/datosbolivia_cli.py well-known
python3 plugin/skills/datosbolivia-datamesh/scripts/datosbolivia_cli.py search "censo"
python3 plugin/skills/datosbolivia-datamesh/scripts/datosbolivia_cli.py inspect censo-2024 --with-schema

# Inicializar, auditar y empaquetar un cuaderno FAIR
python3 plugin/skills/fair-research-notebooks/scripts/fair_notebook_tools.py init notebooks/estudio.ipynb --template fair_bolivia --title "Estudio Bolivia"
python3 plugin/skills/fair-research-notebooks/scripts/fair_notebook_tools.py audit notebooks/estudio.ipynb --json
python3 plugin/skills/fair-research-notebooks/scripts/fair_notebook_tools.py export notebooks/estudio.ipynb --out fair_bundles/estudio
python3 plugin/skills/fair-research-notebooks/scripts/fair_notebook_tools.py verify-bundle fair_bundles/estudio --json
```

---

## 6. Verificación y Pruebas

```bash
python3 -m unittest discover -s tests -v
agy plugin validate ./plugin --strict --json
```

---

## 7. Estructura del Repositorio

```text
bolivia-research-agent/
├── README.md
├── pyproject.toml                       # Paquete data-shield-mcp (v0.2.0)
├── data_shield_mcp/                     # Servidor MCP (20 herramientas, núcleo FAIR puro stdlib)
│   ├── __init__.py
│   ├── __main__.py
│   ├── fair.py                          # Plantillas, auditoría FAIR 0-100, exportador y verificador SHA-256
│   ├── kernel.py
│   ├── sanitizer.py
│   ├── server.py
│   └── context/servidor_mcp_contexto.md
├── plugin/                              # Paquete oficial del Plugin Antigravity (v1.2.0)
│   ├── plugin.json
│   ├── mcp_config.json
│   ├── assets/logo.svg
│   ├── scripts/                         # Lanzadores POSIX portables para los 3 MCP servers
│   ├── agents/                          # 5 definiciones de agentes (3 principales + 2 alias)
│   ├── rules/AGENTS.md
│   └── skills/                          # 17 skills (incluyendo datosbolivia-datamesh y fair-research-notebooks)
└── tests/                               # Suite automatizada unittest (cero dependencias externas)
```
