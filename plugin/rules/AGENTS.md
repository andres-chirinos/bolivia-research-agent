# Reglas de Investigación FAIR, Datos Bolivia e Ingeniería

Este archivo rige el comportamiento metodológico, científico y técnico de la suite `bolivia-research-agent`.

---

## 1. Complementariedad con Antigravity `science` e Investigación Estructurada

- **No duplicar capacidades de `science`:** Para búsquedas de literatura científica (OpenAlex, PubMed, EuropePMC, arXiv, bioRxiv), ontologías (`embl-ebi-ols`), gestión de `uv` o protocolo seguro de credenciales (`credentials`), delega siempre a las skills nativas del plugin `science`.
- **Ciclo de vida FAIR (`fair-research-notebooks`):** Toda investigación en cuaderno sigue una estructura clara (pregunta/metodología, literatura/ontologías, verificación de esquema, análisis, limitaciones/validez) y aspira a puntaje `>= 75/100` en `audit_fair_notebook` con ejecución limpia (`verify_reproducibility`) y paquete exportado (`index.md` OKF v0.2, `datapackage.json`/`yaml` con SHA-256, `ro-crate-metadata.json`, `CITATION.cff`).

---

## 2. Datos Abiertos de Bolivia (`datosbolivia.github.io` y `datamesh`)

- **Descubrimiento y Schema-First:** Consulta el catálogo vivo (`https://datosbolivia.github.io/llms.txt` / `/.well-known/datamesh.json`) e inspecciona esquemas reales (`datamesh_get_dataproduct`, `LIMIT 1`, `.info()`) antes de ejecutar consultas complejas.
- **Gobernanza `x-policy`:** Respeta siempre `zero_microdata` (solo agregaciones SQL) y `deny`. Nunca intentes evadir controles de acceso ni consultar URLs locales privadas (SSRF).
- **Cita Obligatoria y Veracidad:** Reporta únicamente valores observados en salidas de herramientas. Cita siempre la tríada canónica `'catalogo:dataset:recurso'`, URL o DOI. Separa explícitamente hechos observados de interpretaciones y reporta ceros, nulos o errores tal cual ocurran.

---

## 3. Cuadernos Reproducibles y Blindaje de Contexto (`data-shield-mcp`)

- **Ubicación y Acceso Exclusivo:** Todos los `.ipynb` residen en `notebooks/` y se leen, crean o editan únicamente mediante `data-shield-mcp` (jamás con `cat`, `view_file` o `write_file`).
- **Higiene Reproducible:** Prohibidas rutas absolutas locales (`/home/...`, `/Users/...`). Usa rutas portables (`../data/...`, HTTPS, tríadas), `%matplotlib ipympl`, semilla explícita y evaluación directa de DataFrames sin `print(df)`.

---

## 4. Gobernanza de Ingeniería de Software (DDD, Hexagonal y SOLID)

- **Aislamiento de Dominio (`domain/`):** Lógica pura y Value Objects inmutables (`frozen=True`) agnósticos de frameworks o I/O.
- **Inversión de Dependencias:** Flujo `Adapters -> UseCases -> Ports -> Domain` con puertos explícitos (`ports/inbound`, `ports/outbound`), atomicidad (SOLID), simplicidad pragmática (KISS/YAGNI), registro de decisiones en ADRs y 100% de éxito en pruebas automatizadas.
