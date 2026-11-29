# GEMINI.md — Bolivia FAIR Research, Quarto & Critic Suite

Context instructions for **Gemini CLI** & **Antigravity** using `bolivia-research-agent`.

Follow [`plugin/rules/AGENTS.md`](plugin/rules/AGENTS.md) as the authoritative engineering and scientific standard:

- **Scientific Skills Complementarity**: Delegate literature search (`literature-search-openalex`, `pubmed-database`, `literature-search-europepmc`, `literature-search-arxiv`, `literature-search-biorxiv`), ontologies (`embl-ebi-ols`), `uv`, and `credentials` to the `science` skill suite when present.
- **Reproducible Notebooks (`data-shield-mcp`, 22 tools)**: Keep notebooks under `notebooks/` and interact strictly through `data-shield-mcp` or `plugin/skills/fair-research-notebooks/scripts/fair_notebook_tools.py`. Use `inspect_notebook_for_critic` for read-only adversarial audits.
- **Bolivian Data Federation (`datosbolivia-datamesh`)**: Inspect `https://datosbolivia.github.io/llms.txt` and `datapackage.yaml` schemas (`x-policy` enforcement) via `datamesh-mcp` or `plugin/skills/datosbolivia-datamesh/scripts/datosbolivia_cli.py`.
- **Multi-Track Deep Research (`fair-deep-research`)**: Decompose broad investigations into 3–5 tracks (`8–12` calls each) across DataMesh, `science` literature, and primary docs using `plugin/skills/fair-deep-research/scripts/deep_research_dossier.py` (`Unresolved` section, `fair_sources.json`, `references.bib`, `--strict-critic` on empirical/restricted dossiers).
- **Adversarial Critic (`scientific-critic`)**: Audit notebooks and Quarto manuscripts using `plugin/skills/scientific-critic/scripts/critic_audit.py` and POPPER Vovk–Wang `evalue-check` before delivery.
- **Quarto FAIR Manuscripts (`quarto-fair-papers`)**: Generate `type: manuscript` Quarto projects referencing verified notebook embeds (`{{< embed >}}`), DataMesh `{ojs}` blocks, `references.bib`, and `execution_manifest.json`.
