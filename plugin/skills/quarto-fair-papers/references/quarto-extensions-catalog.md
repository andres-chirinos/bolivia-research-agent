# Catálogo de Extensiones Quarto para Artículos Científicos FAIR

Guía de formatos académicos y extensiones recomendadas para proyectos `type: manuscript` generados por `quarto-fair-papers`.

---

## 1. Formatos Editoriales (`quarto-journals/*`)

| Perfil `--journal` | Extensión Quarto | Formato de salida | Comando de instalación |
| :--- | :--- | :--- | :--- |
| `default` | *(nativo)* | `html`, `pdf`, `jats` | *(incluido en Quarto)* |
| `arxiv` | `quarto-journals/arxiv` | `arxiv-pdf` | `quarto add quarto-journals/arxiv` |
| `joss` | `quarto-journals/joss` | `joss-pdf` | `quarto add quarto-journals/joss` |
| `plos` | `quarto-journals/plos` | `plos-pdf` | `quarto add quarto-journals/plos` |
| `elsevier` | `quarto-journals/elsevier` | `elsevier-pdf` | `quarto add quarto-journals/elsevier` |
| `springer` | `quarto-journals/springer` | `springer-pdf` | `quarto add quarto-journals/springer` |

---

## 2. Extensiones Complementarias y Compilación

- **Zoom interactivo en figuras:** `quarto add quarto-ext/lightbox`
- **Inclusión trazable de código:** `quarto add quarto-ext/include-code-files`
- **Render reproducible con freeze:** `execute: freeze: auto` evita re-ejecuciones accidentales de celdas costosas al renderizar; el cuaderno fuente debe quedar previamente ejecutado y verificado (`verify_reproducibility` + `execution_manifest.json`).
- **Compilación multiformato:**
  ```bash
  quarto render
  quarto render --to arxiv-pdf
  quarto render --to jats
  ```
