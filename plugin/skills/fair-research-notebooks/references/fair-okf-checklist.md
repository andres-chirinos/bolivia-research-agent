# Rúbrica FAIR (100 Puntos) y Especificación de Empaquetado

Evaluación determinística ejecutada por `audit_fair_notebook` (`data-shield-mcp`) y `scripts/fair_notebook_tools.py audit`.

---

## 1. Matriz de 14 Controles FAIR (25 pts por pilar)

| Código | Pilar | Puntos | Criterio Verificado | Cómo Corregir si Falla |
| :--- | :---: | :---: | :--- | :--- |
| `F1` | **F** | 8 | `metadata.fair` contiene `id`, `title`, `description >= 20` no genéricos | Invocar `set_fair_metadata(id=..., title=..., description=...)` |
| `F2` | **F** | 6 | `keywords` ≥ 2 y `research_question` o `methodology` sustantivos | Declarar palabras clave y pregunta/diseño metodológico real |
| `F3` | **F** | 6 | `spatial` (`ISO 3166-2:BO` válido), `temporal` o `skos` no-boilerplate | Añadir `spatial={'country': 'BO', 'regions': ['BO-L']}`, `temporal` o URIs `skos` |
| `F4` | **F** | 5 | Narrativa Markdown sustantiva (`>= 120` chars fuera de plantilla) con `#` y ≥ 2 `##` | Redactar hallazgos, diseño y análisis reales |
| `A1` | **A** | 10 | Verificación AST: cero rutas locales (`/home/`, `/Users/`, `/tmp/`, `expanduser()`, `Path.home()`) | Sustituir por `../data/...`, URLs HTTPS o tríadas DataMesh |
| `A2` | **A** | 8 | Referencias portables en AST/string literals (tríada `'a:b:c'`, `https://`, `../data/`, `./`) o `sources` | Declarar fuentes reales en `sources` y rutas relativas desde `notebooks/` |
| `A3` | **A** | 7 | Formatos abiertos (`parquet`, `csv`, `tsv`, `json`, `geojson`, `duckdb`, `sqlite`, `datapackage`) | Evitar formatos propietarios cerrados |
| `I1` | **I** | 9 | `metadata.fair.sources` no vacío con localizador verificable (`url`, `triad` o `doi`) | Registrar tríadas DataMesh, DOIs o URLs exactas en `sources` |
| `I2` | **I** | 8 | Anclaje semántico/ontológico explícito (`skos`, `wd:Q`, `schema.org`, `purl.obolibrary.org`, `BO-`) | Anclar variables a Wikidata, OBO (`embl-ebi-ols`) o `ISO 3166-2:BO` |
| `I3` | **I** | 8 | `nbformat >= 4` + verificación AST previa de esquema (`.info()`, `.dtypes`, `.columns`, `LIMIT 1`, `dm.get()`) | Inspeccionar esquemas explícitamente vía código real (no solo comentarios) |
| `R1` | **R** | 7 | Licencia SPDX abierta válida (`CC-BY-4.0`, `MIT`, etc.) y `authors` no por defecto | Configurar licencia SPDX abierta y autores reales |
| `R2` | **R** | 7 | Celdas de código ejecutadas, `0` outputs de `error` y `execution_count` estrictamente creciente `1..N` | Ejecutar `verify_reproducibility()` (reinicio + ejecución `0..N-1`) |
| `R3` | **R** | 6 | AST limpio: semilla/versiones/`ipympl` declarados, cero `print(df*)` y cero `except: pass` | Declarar `SEED`, versiones o `%matplotlib ipympl`; evaluar `df` al final |
| `R4` | **R** | 5 | Sección Markdown sustantiva (`>= 20` chars reales) sobre interpretación, limitaciones o validez | Redactar conclusiones y amenazas a la validez concretas |

**Umbral FAIR:** `score >= 75` **y** `0` celdas con error.

---

## 2. Estructura del Bundle Exportado

```text
<bundle_dir>/
├── index.md                # Descriptor OKF/ODKF v0.2 (frontmatter YAML + lineage SHA-256)
├── datapackage.json        # Frictionless DataPackage v2.0 con hashes, x-policy y Table Schema
├── datapackage.yaml        # Equivalente YAML consumido por DataMesh contracts[]
├── execution_manifest.json # Contratos verificables inputs -> notebook/celdas -> outputs + falsificación
├── ro-crate-metadata.json  # Manifiesto RO-Crate 1.1 JSON-LD
├── CITATION.cff            # Cita académica estándar (CFF 1.2.0)
├── log.md                  # Bitácora cronológica inversa OKF (## YYYY-MM-DD: ...)
├── environment.json        # Versiones de Python y librerías del kernel
├── notebooks/
│   └── <notebook>.ipynb    # Cuaderno ejecutado (bit-a-bit idéntico cuando existe en disco)
└── data/
    └── <recursos...>       # Tablas/archivos allow_all (nunca microdatos zero_microdata/deny)
```

---

## 3. Reglas Críticas de Validación (`verify-bundle`)

1. Todos los timestamps (`generated.at`, `lineage.updated_at`, `sources[].last_modified`) usan **ISO 8601 UTC explícito** (`YYYY-MM-DDTHH:MM:SSZ`), nunca fechas sueltas sin hora ni zona.
2. El archivo `log.md` conserva encabezados `## YYYY-MM-DD: ...` en orden más reciente primero.
3. Todo recurso `allow_all` declarado en `datapackage.json`, `datapackage.yaml`, `ro-crate-metadata.json`, `index.md` y `execution_manifest.json` debe existir y coincidir bit a bit con su huella `sha256:<hex>` y `bytes` (Tamper D check).
4. Recursos con `x-policy` `zero_microdata` o `deny` se registran solo por metadatos y jamás se copian físicamente al bundle.
