# CLAUDE.md — Bolivia FAIR Research, Quarto & Critic Suite

Project instructions for **Claude Code** working with `bolivia-research-agent` (compatible with Antigravity `science` workflows).

See canonical domain, FAIR, DataMesh, Quarto, and anti-hallucination rules in [`plugin/rules/AGENTS.md`](plugin/rules/AGENTS.md) and root [`AGENTS.md`](AGENTS.md).

## Core Operating Constraints

1. **Notebooks (`notebooks/*.ipynb`)**: Never read, write, or edit raw `.ipynb` JSON with `Read`, `Edit`, `Write`, or shell scripts. Always use `data-shield-mcp` (22 tools, including `inspect_notebook_for_critic` and `export_quarto_manuscript`) or the pure-stdlib CLI `plugin/skills/fair-research-notebooks/scripts/fair_notebook_tools.py`.
2. **Datos Bolivia & Deep Research (`datosbolivia.github.io`, `datamesh`, `fair-deep-research`)**: Inspect live catalogs and DataPackage contracts (`x-policy`) before running DuckDB queries. For broad surveys, run bounded multi-track deep research via `plugin/skills/fair-deep-research/scripts/deep_research_dossier.py` (`dossier.md` + `fair_sources.json` + `references.bib`), never leaking `zero_microdata` or `deny` payloads.
3. **Verifiable FAIR Execution**: Record explicit `inputs -> executed cells -> outputs -> falsification_summary` inside `execution_manifest.json` alongside OKF v0.2 (`index.md`), Frictionless (`datapackage.json`/`yaml`), RO-Crate 1.1, and `CITATION.cff`.
4. **Adversarial Validation (`scientific-critic`)**: Run `scientific-critic-agent` / `plugin/skills/scientific-critic/scripts/critic_audit.py` before finalizing any study or manuscript. Zero sycophancy; resolve `BLOCKER`/`MAJOR` findings before export.
5. **Quarto Manuscripts (`quarto-fair-papers`)**: Scaffold scientific papers over executed FAIR notebooks using `export_quarto_manuscript` or `plugin/skills/quarto-fair-papers/scripts/quarto_paper_tools.py` (`project: type: manuscript`, `{{< embed >}}`, `{ojs}` DataMesh blocks, `references.bib`, and `arxiv|joss|plos|elsevier|springer` extensions).
