# Rúbrica FAIR (100 Puntos) y Especificación de Empaquetado

Evaluación determinística ejecutada por `audit_fair_notebook` (`data-shield-mcp`) y `scripts/fair_notebook_tools.py audit`.

---

## 1. Matriz de 14 Controles FAIR (25 pts por pilar)

| Código | Pilar | Puntos | Criterio Verificado | Cómo Corregir si Falla |
| :--- | :---: | :---: | :--- | :--- |
| `F1` | **F** | 8 | `metadata.fair` contiene `id`, `title`, `description` no vacíos | Invocar `set_fair_metadata(id=..., title=..., description=...)` |
| `F2` | **F** | 6 | `keywords` ≥ 2 y `research_question` o `methodology` presentes | Declarar palabras clave y pregunta/diseño metodológico |
| `F3` | **F** | 6 | `spatial`, `temporal` o `skos` presentes | Añadir `spatial={'country': 'BO', ...}`, `temporal` o URIs `skos` |
| `F4` | **F** | 5 | Narrativa Markdown con título `#` y al menos 2 secciones `##` | Estructurar secciones claras antes de celdas de código |
| `A1` | **A** | 10 | Cero rutas absolutas locales (`/home/...`, `/Users/...`, `C:\Users\`) | Sustituir por `../data/...`, URLs HTTPS o tríadas DataMesh |
| `A2` | **A** | 8 | Referencias portables (tríada `'a:b:c'`, `https://`, `../data/`, `./`) o `sources` | Declarar fuentes en `sources` y rutas relativas desde `notebooks/` |
| `A3` | **A** | 7 | Formatos abiertos (`parquet`, `csv`, `tsv`, `json`, `geojson`, `duckdb`, `sqlite`, `datapackage`) | Evitar formatos propietarios cerrados |
| `I1` | **I** | 9 | `metadata.fair.sources` no vacío con `url`, `triad` o `title` | Registrar tríadas DataMesh, DOIs o URLs exactas en `sources` |
| `I2` | **I** | 8 | Anclaje semántico/ontológico (`skos`, `wd:Q`, `schema.org`, `purl.obolibrary.org`, `BO-`, `okf`) | Anclar variables a Wikidata, OBO (`embl-ebi-ols`) o `ISO 3166-2:BO` |
| `I3` | **I** | 8 | `nbformat >= 4` + evidencia de verificación previa de esquema (`.info()`, `.dtypes`, `.columns`, `LIMIT 1`, `dm.get()`) | Inspeccionar esquemas explícitamente antes de transformar o agregar |
| `R1` | **R** | 7 | `license` y `authors` explícitos en `metadata.fair` | Configurar licencia SPDX (ej. `CC-BY-4.0`) y autores |
| `R2` | **R** | 7 | Celdas de código ejecutadas, `0` outputs de `error` y `execution_count` estrictamente creciente | Ejecutar `verify_reproducibility()` (reinicio + ejecución `0..N-1`) |
| `R3` | **R** | 6 | Semilla/versiones/`ipympl` declarados y cero `print(df)` | Declarar `SEED`, versiones o `%matplotlib ipympl`; evaluar `df` al final |
| `R4` | **R** | 5 | Sección Markdown documentando interpretación, limitaciones o amenazas a la validez | Añadir sección final de interpretación y validez metodológica |

**Umbral FAIR:** `score >= 75` **y** `0` celdas con error.

---

## 2. Estructura del Bundle Exportado

```text
<bundle_dir>/
├── index.md                # Descriptor OKF/ODKF v0.2 (frontmatter YAML + lineage SHA-256)
├── datapackage.json        # Frictionless DataPackage v2.0 con hashes y Table Schema
├── datapackage.yaml        # Equivalente YAML consumido por DataMesh contracts[]
├── ro-crate-metadata.json  # Manifiesto RO-Crate 1.1 JSON-LD
├── CITATION.cff            # Cita académica estándar (CFF 1.2.0)
├── log.md                  # Bitácora cronológica inversa OKF (## YYYY-MM-DD: ...)
├── environment.json        # Versiones de Python y librerías del kernel
├── notebooks/
│   └── <notebook>.ipynb    # Cuaderno ejecutado con metadata.fair embebida
└── data/
    └── <recursos...>       # Tablas/archivos empaquetados con suma SHA-256 verificable
```

---

## 3. Reglas Críticas de Validación (`verify-bundle`)

1. Todos los timestamps (`generated.at`, `lineage.updated_at`, `sources[].last_modified`) usan **ISO 8601 UTC explícito** (`YYYY-MM-DDTHH:MM:SSZ`), nunca fechas sueltas sin hora ni zona.
2. El archivo `log.md` conserva encabezados `## YYYY-MM-DD: ...` en orden más reciente primero.
3. Todo recurso declarado en `datapackage.json` debe existir dentro del directorio del bundle y coincidir bit a bit con su huella `sha256:<hex>`.
