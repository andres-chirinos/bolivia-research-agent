# AGENTS.md — Bolivia FAIR Research, Quarto & Critic Suite

Cross-tool instructions for **Codex CLI**, **OpenCode**, **Antigravity**, and compatible AI coding harnesses (`agentskills.io`).

Full governance lives in [`plugin/rules/AGENTS.md`](plugin/rules/AGENTS.md).

## Architecture Overview

- **MCP Servers (`plugin/mcp_config.json`)**:
  - `data-shield-mcp` (`22` tools, `2` resources): context-shielded Jupyter kernel execution, AST FAIR auditing (`0–100`), cryptographic FAIR/OKF/RO-Crate/`execution_manifest.json` bundling, read-only critic inspection (`inspect_notebook_for_critic`), and Quarto manuscript export (`export_quarto_manuscript`).
  - `datamesh-mcp` (`13` tools): federated discovery & DuckDB SQL over `https://datosbolivia.github.io/llms.txt`.
  - `notebooklm-mcp`: persistent bibliography memory (`nlm`).
- **Skills (`plugin/skills/`, 20 skills)**:
  - Research & FAIR: `fair-deep-research`, `datosbolivia-datamesh`, `fair-research-notebooks`, `quarto-fair-papers`, `scientific-critic`, `data-shield-skill`, `data-research`, `okf-knowledge-base`, `notebooklm`, `research-methodology`, `agent-guardrails`.
  - Engineering: `domain-driven-design`, `hexagonal-architecture`, `documentation-and-adrs`, `python-code-style`, `python-testing-patterns`, `python-performance-optimization`, `security-review`, `keep-it-simple`, `technical-reference-comments`.
- **Multi-Harness Plugin Manifests**: `.claude-plugin/plugin.json`, `.codex-plugin/plugin.json`, `.cursor-plugin/plugin.json`, `.agents/plugins/marketplace.json`, `gemini-extension.json`, `opencode.json`, `.cursor/`, `.codex/`.
- **Agents (`plugin/agents/`, 6 agents)**:
  - `bolivia-research-agent`, `data-shield-agent`, `scientific-critic-agent` (read-only adversarial reviewer), `software-architect-agent`, `hexagonal-implementer-agent`, `software-engineer-agent`.

## Mandatory Workflow Invariants

1. Store Jupyter notebooks exclusively under `notebooks/*.ipynb` and manipulate them only via `data-shield-mcp` or `<skill_dir>/scripts/fair_notebook_tools.py`.
2. Inspect DataMesh schemas and `x-policy` (`allow_all` / `zero_microdata` / `deny`) before querying; never copy `zero_microdata` or `deny` files into bundles.
3. Require verifiable `inputs -> notebook execution -> outputs` (`execution_manifest.json`) and AST-clean code (`>= 75/100` FAIR score, monotonic execution `1..N`, no local home/tmp paths, no `print(df)`).
4. Pass independent review from `scientific-critic-agent` / `critic_audit.py` (`audit-notebook` / `audit-paper` / POPPER `evalue-check`) before finalizing results.
5. Generate Quarto scientific papers (`project: type: manuscript`) with `{{< embed >}}`, `{ojs}` DataMesh queries, `references.bib`, and verified SHA-256 hashes.
6. Run `python3 -m unittest discover -s tests -v` after code edits.
