# `bolivia-research-agent` — Complemento FAIR, DataMesh, Quarto y Crítico Científico Multi-Herramienta

Suite modular de **agentes, skills, herramientas CLI cero-dependencias y servidores MCP** compatible con **Antigravity**, **Claude Code**, **Gemini CLI**, **Cursor**, **OpenCode** y **Codex CLI**, diseñada para **complementar el plugin oficial `science`** (literatura académica, ontologías biomédicas, quimioinformática y genómica) con:

1. **Investigación verificable y reproducible en Jupyter Notebooks (`data-shield-mcp`, 22 herramientas):** Protección estricta de la ventana de contexto (`ipympl`, truncado de DataFrames, scratchpad invisible) junto con plantillas FAIR (`fair_bolivia`, `imrad`), auditoría AST anti-gaming (`0–100`), verificación limpia `1..N`, preservación bit-a-bit del `.ipynb` y manifiesto explícito **`inputs -> ejecución -> outputs`** (`execution_manifest.json`).
2. **Acceso federado a datos soberanos de Bolivia (`datosbolivia.github.io` + `datamesh`):** Descubrimiento vía `/.well-known/datamesh.json` y `/llms.txt`, inspección de contratos `datapackage.yaml`/`json` con resolución de `resolved_path`, consultas DuckDB SQL con tríadas canónicas y cumplimiento estricto de `x-policy` (`allow_all` / `zero_microdata` / `deny`).
3. **Manuscritos científicos reproducibles con Quarto (`quarto-fair-papers`):** Generación y verificación de proyectos Quarto (`project: type: manuscript`) sobre los cuadernos ejecutados, con extensiones académicas (`arxiv`, `joss`, `plos`, `elsevier`, `springer`), transclusión verificable `{{< embed >}}`, bloques interactivos `{ojs}` de DataMesh y `references.bib`.
4. **Agente Crítico Científico Adversarial (`scientific-critic-agent` + `scientific-critic`):** Revisión adversa independiente en solo lectura (`inspect_notebook_for_critic`, `critic_audit.py` y cálculo secuencial POPPER Vovk–Wang `evalue-check`) para detectar fuga de datos, rutas locales, trucos anti-auditoría, citas huérfanas o drift SHA-256 antes de publicar.
5. **Salidas científicas FAIR y OKF/ODKF v0.2:** Paquetes autocontenidos con `index.md` (OKF v0.2), `datapackage.json`/`yaml` (SHA-256 + Table Schema + `x-policy`), `execution_manifest.json`, `ro-crate-metadata.json` (1.1), `CITATION.cff` (1.2.0), `log.md` y `environment.json`.
6. **Memoria bibliográfica externa (`notebooklm`) e Ingeniería de Software (DDD, Hexagonal, SOLID, TDD).**

---

## 1. Complementariedad con Antigravity `science`

`bolivia-research-agent` **no duplica** las 48 habilidades del plugin `science`; las integra en un flujo científico verificable:

| Etapa | Antigravity `science` | `bolivia-research-agent` |
| :--- | :--- | :--- |
| **Literatura y Deep Research** | `literature-search-openalex`, `pubmed-database`, `literature-search-europepmc`, `literature-search-arxiv`, `literature-search-biorxiv`, `embl-ebi-ols` | `fair-deep-research` (pistas paralelas acotadas + `deep_research_dossier.py`), `notebooklm` (memoria persistente), `research-methodology`, `agent-guardrails` |
| **Datos Empíricos de Bolivia** | — | `datosbolivia-datamesh` (`datamesh-mcp`, SDK/CLI y `datosbolivia_cli.py` cero-dependencias) |
| **Análisis Reproducible** | `uv`, `credentials`, dominios científicos (`rdkit-general`, `pubchem-database`, etc.) | `data-shield-mcp` + `data-shield-skill` (notebooks aislados en `notebooks/`) |
| **Validación Adversa** | — | `scientific-critic-agent` + `scientific-critic` (`critic_audit.py`, `evalue-check`) |
| **Resultados FAIR y Papers** | — | `fair-research-notebooks`, `okf-knowledge-base`, `quarto-fair-papers` (OKF v0.2, RO-Crate 1.1, `execution_manifest.json`, Quarto `type: manuscript`) |

---

## 2. Catálogo de Agentes Especializados (`plugin/agents/`, 6 Agentes)

| Agente | Rol | Skills Principales |
| :--- | :--- | :--- |
| **`bolivia-research-agent`** | Investigador Senior de Datos y Ciencia FAIR | `fair-research-notebooks`, `quarto-fair-papers`, `scientific-critic`, `datosbolivia-datamesh`, `data-shield-skill`, `notebooklm`, `okf-knowledge-base` |
| **`data-shield-agent`** | Científico de Datos Senior y Estadística Matemática | `fair-research-notebooks`, `quarto-fair-papers`, `scientific-critic`, `datosbolivia-datamesh`, `data-shield-skill`, `data-research`, `agent-guardrails` |
| **`scientific-critic-agent`** | Auditor Científico Adversarial Independiente *(solo lectura)* | `scientific-critic`, `research-methodology`, `agent-guardrails`, `fair-research-notebooks`, `quarto-fair-papers`, `datosbolivia-datamesh`, `data-shield-skill` |
| **`software-architect-agent`** | Arquitectura de Software (DDD, ADRs, Calidad) | `domain-driven-design`, `documentation-and-adrs`, `keep-it-simple`, `python-code-style`, `technical-reference-comments`, `agent-guardrails` |
| **`hexagonal-implementer-agent`** *(y alias `software-engineer-agent`)* | Ingeniería Hexagonal, SOLID, TDD y Seguridad | `hexagonal-architecture`, `python-testing-patterns`, `python-code-style`, `security-review`, `python-performance-optimization`, `data-shield-skill` |

---

## 3. Catálogo de Habilidades (`plugin/skills/`, 20 Skills)

### Investigación Científica, Deep Research, Datos Bolivia, Crítico, Quarto y FAIR (11)
- **`fair-deep-research`**: Orquestación de investigación profunda multi-pista (inspirada en `google-gemini/demolab`, Apache-2.0) integrada a DataMesh, `science`, NotebookLM y Crítico Científico; incluye CLI pure-stdlib [`deep_research_dossier.py`](plugin/skills/fair-deep-research/scripts/deep_research_dossier.py) (`dossier.md`, `fair_sources.json`, `references.bib`, verificación SHA-256 y puerta `--strict-critic`).
- **`datosbolivia-datamesh`**: Descubrimiento federado en `datosbolivia.github.io`, inspección de contratos `datapackage` y consultas DuckDB SQL con `datamesh`; incluye CLI cero-dependencias [`datosbolivia_cli.py`](plugin/skills/datosbolivia-datamesh/scripts/datosbolivia_cli.py).
- **`fair-research-notebooks`**: Protocolo en 7 fases para cuadernos reproducibles y exportación verificable (`execution_manifest.json`, OKF/RO-Crate/`CITATION.cff`); incluye CLI [`fair_notebook_tools.py`](plugin/skills/fair-research-notebooks/scripts/fair_notebook_tools.py) con subcomandos `init`, `set-metadata`, `execute`, `audit`, `export`, `verify-bundle`.
- **`quarto-fair-papers`**: Andamiaje y verificación de manuscritos Quarto (`project: type: manuscript`) con extensiones (`arxiv`, `joss`, `plos`, `elsevier`, `springer`), `{{< embed >}}` y `{ojs}` DataMesh; incluye CLI [`quarto_paper_tools.py`](plugin/skills/quarto-fair-papers/scripts/quarto_paper_tools.py).
- **`scientific-critic`**: Auditoría científica adversa (AST, falsación, `x-policy`, citas huérfanas, deriva SHA-256, calibración secuencial Vovk–Wang *e-values*); incluye CLI [`critic_audit.py`](plugin/skills/scientific-critic/scripts/critic_audit.py).
- **`data-shield-skill`**: Protocolo de las 22 herramientas MCP de `data-shield-mcp`.
- **`data-research`**: Metodología agnóstica multiformato (Parquet, CSV, JSON, SQL, DuckDB).
- **`okf-knowledge-base`**: Estándar OKF v0.2 y extensión boliviana ODKF v0.2.
- **`notebooklm`**: Integración con Gemini Notebook / NotebookLM (`nlm` CLI y `notebooklm-mcp`).
- **`research-methodology`**: Diseño muestral/experimental y controles de validez.
- **`agent-guardrails`**: Reglas antialucinación, esquemas previos e integridad FAIR.

### Arquitectura e Ingeniería de Software (9)
- `domain-driven-design`, `documentation-and-adrs`, `hexagonal-architecture`, `python-code-style`, `python-testing-patterns`, `python-performance-optimization`, `security-review`, `keep-it-simple`, `technical-reference-comments`.

---

## 4. Servidores MCP Portables (`plugin/mcp_config.json`)

1. **`data-shield-mcp`** (`22` herramientas, `2` recursos `info://mcp` y `fair://schema`):
   - *Manipulación y kernel (16):* `create_notebook`, `add_and_execute_cell`, `edit_and_execute_cell`, `add_markdown_cell`, `edit_markdown_cell`, `insert_cell`, `execute_cell`, `read_cell`, `read_notebook_status`, `move_cell`, `delete_cell`, `clear_all_outputs`, `inspect_memory`, `run_scratchpad_code`, `restart_kernel`, `interrupt_kernel`.
   - *Gobernanza FAIR, Crítico y Quarto (6):* `set_fair_metadata`, `audit_fair_notebook`, `export_fair_bundle`, `verify_reproducibility`, `inspect_notebook_for_critic`, `export_quarto_manuscript`.
2. **`datamesh-mcp`** (`13` herramientas, preconfigurado con `DATAMESH_CATALOGS=https://datosbolivia.github.io/llms.txt`).
3. **`notebooklm-mcp`**: Servidor MCP de `notebooklm-mcp-cli` sobre `stdio`.

---

## 5. Instalación Multi-Herramienta (`scripts/setup.sh`)

Compatible con **Antigravity**, **Claude Code** (`.claude-plugin/plugin.json`, `.mcp.json`, `CLAUDE.md`), **Gemini CLI** (`gemini-extension.json`, `GEMINI.md`), **Cursor** (`.cursor-plugin/plugin.json`, `.cursor/mcp.json`, `.cursor/rules/bolivia-fair-research.mdc`), **OpenCode** (`opencode.json`, `AGENTS.md`), **Codex CLI** (`.codex-plugin/plugin.json`, `.agents/plugins/marketplace.json`, `AGENTS.md`, `.codex/config.toml.example`) e instalador transversal `scripts/setup.sh`:

```bash
# Vista previa para todas las herramientas en el workspace actual
sh scripts/setup.sh --target all --dry-run

# Instalar en un proyecto específico para una o todas las herramientas
sh scripts/setup.sh --target claude --workspace /ruta/a/mi-investigacion
sh scripts/setup.sh --target cursor --workspace /ruta/a/mi-investigacion
sh scripts/setup.sh --target opencode --workspace /ruta/a/mi-investigacion
sh scripts/setup.sh --target codex --workspace /ruta/a/mi-investigacion
sh scripts/setup.sh --target gemini --workspace /ruta/a/mi-investigacion

# Plugin nativo de Antigravity
agy plugin validate ./plugin --strict --json
agy plugin install ./plugin
```

### Herramientas Runtime Opcionales (con `uv` y Quarto)
```bash
uv tool install "git+https://github.com/datosbolivia/datamesh.git#subdirectory=bindings/python"
uv tool install notebooklm-mcp-cli
# Para renderizar PDFs/HTML científicos desde manuscritos Quarto:
quarto add quarto-journals/plos   # o arxiv, joss, elsevier, springer
```

### Uso Directo de los CLIs Cero-Dependencias (Python 3.10+ stdlib)
```bash
python3 plugin/skills/datosbolivia-datamesh/scripts/datosbolivia_cli.py search "sismos" --json
python3 plugin/skills/fair-research-notebooks/scripts/fair_notebook_tools.py init notebooks/estudio.ipynb --template fair_bolivia --title "Estudio Bolivia" --description "Análisis reproducible"
python3 plugin/skills/fair-research-notebooks/scripts/fair_notebook_tools.py audit notebooks/estudio.ipynb --json
python3 plugin/skills/scientific-critic/scripts/critic_audit.py audit-notebook notebooks/estudio.ipynb --json
python3 plugin/skills/scientific-critic/scripts/critic_audit.py evalue-check --pvalues 0.01,0.004 --json
python3 plugin/skills/fair-research-notebooks/scripts/fair_notebook_tools.py export notebooks/estudio.ipynb --out fair_bundles/estudio
python3 plugin/skills/quarto-fair-papers/scripts/quarto_paper_tools.py scaffold fair_bundles/estudio --out papers/estudio --journal plos --include-ojs --json
python3 plugin/skills/quarto-fair-papers/scripts/quarto_paper_tools.py verify-paper papers/estudio --json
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
├── AGENTS.md / CLAUDE.md / GEMINI.md    # Instrucciones multi-herramienta
├── .mcp.json / gemini-extension.json / opencode.json
├── .claude-plugin/plugin.json
├── .codex-plugin/plugin.json            # Manifiesto nativo Codex (apunta a ./plugin/skills)
├── .cursor-plugin/plugin.json           # Manifiesto nativo Cursor (apunta a ./plugin/skills)
├── .agents/plugins/marketplace.json     # Catálogo local estilo demolab
├── .cursor/{mcp.json, rules/bolivia-fair-research.mdc}
├── .codex/config.toml.example
├── pyproject.toml                       # Paquete data-shield-mcp (v1.3.0, Python >=3.10)
├── scripts/setup.sh                     # Instalador POSIX multi-harness
├── data_shield_mcp/                     # Servidor MCP (22 herramientas, pure-stdlib FAIR + Quarto)
│   ├── fair.py                          # Auditoría AST, x-policy, execution_manifest.json, verificador Tamper D
│   ├── quarto.py                        # Manuscritos Quarto + extensiones + {ojs} DataMesh + BibTeX
│   ├── kernel.py / sanitizer.py / server.py
│   └── context/servidor_mcp_contexto.md
├── plugin/                              # Paquete oficial Plugin Antigravity (v1.3.0)
│   ├── plugin.json / mcp_config.json
│   ├── scripts/                         # Lanzadores POSIX portables para los 3 MCP servers
│   ├── agents/                          # 6 agentes (incluyendo scientific-critic-agent)
│   ├── rules/AGENTS.md
│   └── skills/                          # 20 skills + CLIs standalone cero-dependencias
└── tests/                               # Suite automatizada unittest (pure stdlib)
```
