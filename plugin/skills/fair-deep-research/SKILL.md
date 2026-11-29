---
name: fair-deep-research
description: >-
  Conduct multi-track parallel deep research combining Datos Bolivia / DataMesh,
  Antigravity science literature/ontologies, and primary sources into verifiable
  FAIR dossiers (dossier.md, fair_sources.json, references.bib) ready for
  data-shield-mcp, scientific-critic, and quarto-fair-papers. Do not use for
  simple single-fact lookups.
license: Apache-2.0
metadata:
  author: "Datos Bolivia & Contributors"
  inspired_by: "https://github.com/google-gemini/demolab (skills/deep-research, Apache-2.0)"
  version: "1.0.0"
---

# FAIR Deep Research

Orchestrate parallel (or budget-bounded sequential) research tracks across Bolivian sovereign data, scholarly literature/ontologies, and primary web/regulatory sources, producing cryptographically traceable FAIR dossiers.

## Workflow (5 Phases)

1. **Orient & Decompose:**
   - Clarify scope only if genuinely ambiguous. Respond in the user's language.
   - Answer simple single-fact queries directly (`<= 2` tracks max); decompose complex or multi-angle investigations into `3–5` non-overlapping tracks (`2–3` on slower/high-thinking models):
     - **Track Datos Bolivia (`datosbolivia-datamesh`):** catalog discovery, `datapackage.yaml` schema verification, `x-policy` check.
     - **Track Literatura & Ontologías (`science` + `notebooklm`):** OpenAlex, PubMed (`pubmed-database`), EuropePMC, arXiv, bioRxiv, `embl-ebi-ols`, consolidated in `nlm`.
     - **Track Contexto Primario (Normativo/Web):** official bulletins, technical standards, legal/institutional docs.
   - Initialize track manifests:
     ```bash
     python3 <skill_dir>/scripts/deep_research_dossier.py init-tracks <research_dir> --topic "<topic>" --json
     ```

2. **Parallel Fan-Out with Graceful Fallback:**
   - Spawn concurrent read-only research subagents (using browser tools only when full reads of live/authenticated pages are needed). If subagents are unavailable in your harness, execute tracks sequentially.
   - Give every track a distinct angle, time window, source scope, and strict budget of **`8–12` searches/tool steps**.

3. **Primary Evidence & `x-policy` Discipline:**
   - Verify claims against primary sources (DataMesh contracts/CSVs, DOIs/papers, official docs) rather than search snippets; capture exact quotes, metrics, and locators (`url`, `doi`, or 3-part `triad`).
   - Enforce `x-policy`: NEVER export raw rows or microdata from `zero_microdata` or `deny` datasets; keep metadata/aggregates only.
   - When a track reaches its budget, stop and return verified partial findings plus explicit gaps instead of looping.

4. **Straggler Control & Tiered Verification:**
   - Read track results as they finish; cancel stalled stragglers once peers complete and record the incomplete track explicitly. Run at most **one** targeted follow-up pass only for critical gaps.
   - Consolidate and validate deterministically:
     ```bash
     python3 <skill_dir>/scripts/deep_research_dossier.py merge <research_dir>/tracks --out <dossier_dir> --title "<title>" --summary "<2-sentence summary>" --json
     python3 <skill_dir>/scripts/deep_research_dossier.py verify <dossier_dir> --json
     ```
   - **Tiered Critic Gate:** Deterministic verification always runs. If findings include empirical/quantitative claims, `zero_microdata`/`deny` datasets, unresolved conflicts, or precede a Jupyter FAIR notebook / Quarto paper, submit `<dossier_dir>` to `scientific-critic-agent` in a clean context and pass `--strict-critic`.

5. **Dual-Mode Synthesis & FAIR/Quarto Handoff:**
   - Outputs emitted: `dossier.md` (2-sentence summary, inline `@citekey` citations, verified evidence, governance table, mandatory `## Unresolved` section), `fair_sources.json`, `references.bib`, and `dossier_manifest.json` (SHA-256).
   - Deliver the dossier standalone for surveys/scoping, or pass `fair_sources.json` into `set_fair_metadata` (`data-shield-mcp`) and `references.bib` into `quarto-fair-papers` (`export_quarto_manuscript`).
