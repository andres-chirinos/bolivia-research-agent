---
name: quarto-fair-papers
description: >-
  Generate, verify, and render reproducible scientific manuscripts in Quarto (.qmd)
  with journal extensions (arXiv, JOSS, PLOS, Elsevier, Springer), Observable JS
  DataMesh visualizations, and cryptographic execution manifests (inputs -> notebook -> outputs)
  from verified FAIR notebooks and bundles.
---

# Quarto FAIR Papers & Extensions

Convierte cuadernos Jupyter ejecutados y paquetes **FAIR / OKF v0.2** en manuscritos científicos reproducibles con **Quarto (`type: manuscript`)**, extensiones editoriales y trazabilidad criptográfica verificable (**inputs -> ejecución -> outputs -> paper**).

---

## 1. Requisitos y Detección de Superficie

1. **Superficie MCP (`data-shield-mcp`):** `export_quarto_manuscript(output_dir?, journal="default", include_ojs=False, source_bundle?)`
2. **Superficie CLI standalone (cero dependencias externas):**
   - Desde la carpeta de esta skill: `python3 <skill_dir>/scripts/quarto_paper_tools.py ...`
   - Desde la raíz del repositorio: `python3 plugin/skills/quarto-fair-papers/scripts/quarto_paper_tools.py ...`
3. **Quarto CLI y extensiones (opcional para render PDF/HTML/JATS):**
   ```bash
   python3 <skill_dir>/scripts/quarto_paper_tools.py check-env --json
   ```

---

## 2. Flujo de Trabajo Verificable (Cuaderno FAIR -> Manuscrito Quarto)

1. **Prerrequisito de integridad:** Antes de generar el paper, ejecuta `verify-bundle` o `audit --min-score 75` sobre el cuaderno/bundle FAIR y somételo al **`scientific-critic`**.
2. **Generación del proyecto Quarto Manuscript:**
   - **MCP:** `export_quarto_manuscript(journal="arxiv", include_ojs=True)`
   - **CLI:**
     ```bash
     python3 <skill_dir>/scripts/quarto_paper_tools.py scaffold \
       fair_bundles/mi-estudio \
       --out papers/mi-estudio \
       --journal arxiv \
       --include-ojs \
       --json
     ```
3. **Artefactos generados:**
   - `_quarto.yml`: proyecto `type: manuscript`, `execute: freeze: auto`, cuaderno embebido, `bibliography: references.bib` y salidas `html`, PDF de revista (`arxiv-pdf`, `joss-pdf`, `plos-pdf`, `elsevier-pdf`, `springer-pdf`) y `jats`.
   - `index.qmd`: plantilla IMRaD con tabla verificable de **Inputs -> Notebook -> Outputs** (`SHA-256` y `x-policy`), shortcodes `{{< embed notebooks/<nb>.ipynb >}}`, citas `@citekey` reales y bloque `{ojs}` opcional con `@datosbolivia/datamesh-client`.
   - `references.bib`: generado exclusivamente desde `metadata.fair.sources` (DOIs, URLs y tríadas DataMesh).
   - `execution_manifest.json` y `extensions.md`: manifiesto criptográfico y comandos `quarto add` / `quarto render`.
4. **Verificación anti-alucinación del manuscrito (obligatoria):**
   ```bash
   python3 <skill_dir>/scripts/quarto_paper_tools.py verify-paper papers/mi-estudio --json
   ```
   Valida que **cada `@citekey` de `index.qmd` exista en `references.bib`**, que cada `{{< embed ... >}}` exista en disco y que los `SHA-256` de `execution_manifest.json` coincidan bit a bit con el cuaderno y tablas derivadas.

---

## 3. Referencias

- **[references/quarto-extensions-catalog.md](references/quarto-extensions-catalog.md)**: Catálogo de extensiones editoriales (`quarto-journals/*`, `lightbox`, `include-code-files`), bloques OJS + DataMesh y comandos de compilación.
