---
name: datosbolivia-datamesh
description: >-
  Discover, inspect, verify schemas, and query Bolivian sovereign open datasets via
  datosbolivia.github.io (llms.txt, /.well-known/datamesh.json, OKF/ODKF v0.2 nodes)
  and DataMesh (MCP, CLI, DuckDB SQL, Python SDK). Use when researching Bolivia data
  (Censo 2024, SNIS, INE, BCB, ASFI, MEFP/SIGEP, ANH/YPFB, CNDC, SENAMHI, Red MoniCA,
  sismos, geodatos, elecciones, comercio exterior, P2P USDT/BOB) or pairing Bolivian
  empirical datasets with Antigravity science skills.
---

# Datos Bolivia & DataMesh Skill

Proporciona el protocolo operativo y las herramientas para descubrir, validar esquemas y consultar datos abiertos soberanos de Bolivia desde **`https://datosbolivia.github.io`** y la red **DataMesh (OKF / ODKF v0.2)**, integrándolos con los flujos científicos del plugin `science` y los cuadernos reproducibles de `data-shield-mcp`.

---

## 1. Requisitos Previos (Reutilización de `science`)

1. **`uv`:** Si necesitas instalar `datamesh` o ejecutar entornos aislados, sigue la skill `uv` del plugin `science`.
2. **Credenciales y secretos:** Para adaptadores que requieran tokens (`DATAMESH__GITHUB_TOKEN`, `DATAMESH__KAGGLE_KEY`, OAuth2/Keycloak o `NOTEBOOKLM_COOKIES`), aplica el protocolo seguro de la skill `credentials` del plugin `science` (`grep -sq "^VAR=" ~/.env`; jamás imprimas secretos en el contexto).
3. **Instalación opcional de DataMesh SDK/CLI:**
   ```bash
   uv tool install "git+https://github.com/datosbolivia/datamesh.git#subdirectory=bindings/python"
   ```

---

## 2. Detección de Superficie de Herramientas (Tool Surface)

Selecciona la superficie disponible siguiendo este orden de prioridad:

1. **Superficie 1 — MCP (`datamesh-mcp`, 13 herramientas):**
   - Preferida para descubrimiento interactivo, inspección de manifiestos y consultas SQL rápidas sin escribir scripts locales.
   - Herramientas principales: `datamesh_discover_catalogs`, `datamesh_search_catalog`, `datamesh_get_dataproduct`, `datamesh_query_resource`, `datamesh_sql_query`, `query_sql`, `read_resource`, `datamesh_discover_endpoint`, `datamesh_harvest_ckan`, `datamesh_get_lineage`, `datamesh_handshake`, `datamesh_read_concept_body`, `datamesh_get_knowledge_graph`.
2. **Superficie 2 — CLI `datamesh` y Python SDK (`import datamesh as dm`):**
   - Preferida dentro de cuadernos Jupyter (`data-shield-mcp`) para análisis reproducibles, pipelines en Pandas/Polars/DuckDB y generación de paquetes (`dm.create_datapackage`, `dm.validate`, `dm.publish`).
3. **Superficie 3 — CLI cero-dependencias (`<skill_dir>/scripts/datosbolivia_cli.py`):**
   - Siempre disponible con `python3` estándar cuando `datamesh-mcp` o `datamesh` no están instalados aún (referencia la ruta resuelta de la skill, p. ej. `python3 "$(dirname ...)/scripts/datosbolivia_cli.py"` o `<skill_dir>/scripts/datosbolivia_cli.py`). Permite consultar `/.well-known/datamesh.json`, `/llms.txt`, buscar nodos sin sensibilidad a tildes, inspeccionar contratos `datapackage.yml/yaml/json` y extraer tríadas canónicas y `resolved_path` sobre URLs relativas/contenedores ZIP.

---

## 3. Protocolo Soberano de Descubrimiento y Consulta

### Paso 1: Descubrimiento Federated (`llms.txt` y `.well-known`)
- Endpoint canónico del portal: `https://datosbolivia.github.io/llms.txt` (y compendio completo `/llms-full.txt`).
- Autodescubrimiento de capacidades y autenticación: `https://datosbolivia.github.io/.well-known/datamesh.json` y `/.well-known/okf.json`.
- Con MCP: `datamesh_discover_catalogs()` o `datamesh_search_catalog(keyword="...")`.
- Con CLI fallback:
  ```bash
  python3 <skill_dir>/scripts/datosbolivia_cli.py well-known --json
  python3 <skill_dir>/scripts/datosbolivia_cli.py search "censo" --json
  ```

### Paso 2: Schema-First Verification (Obligatorio antes de consultar)
Nunca adivines nombres de columnas, tipos ni rutas de recursos:
- Con MCP: `datamesh_get_dataproduct(uri=...)` y `datamesh_read_concept_body(uri=...)`, luego una prueba `LIMIT 1` en `datamesh_sql_query`.
- Con CLI fallback (`inspect` resuelve automáticamente URLs absolutas en `resolved_path`, incluyendo nodos dentro de archivos ZIP):
  ```bash
  python3 <skill_dir>/scripts/datosbolivia_cli.py inspect censo-2024 --with-schema --json
  python3 <skill_dir>/scripts/datosbolivia_cli.py triads sismos
  ```

### Paso 3: Consulta SQL con Tríadas Canónicas
Las tablas federadas se direccionan como `'catalogo:dataset:recurso'` (o `'dataset:recurso'` cuando el catálogo por defecto es Bolivia):
```python
import datamesh as dm

df = dm.to_df(dm.sql("""
    SELECT departamento, ROUND(AVG(magnitud), 2) AS mag_media, COUNT(*) AS n
    FROM 'bolivia:sismos:sismos'
    GROUP BY departamento
    ORDER BY n DESC
"""))
```
Para archivos en contenedor ZIP (como `censo-2024`) o contratos relativos, usa `resolved_path` entregado por `datosbolivia_cli.py inspect` / `datapackage.yaml` o las herramientas `read_resource` / `dm.resolve_resource`.

---

## 4. Gobernanza, `x-policy` y Seguridad

- **Políticas de acceso (`x-policy`):**
  - `allow_all`: acceso público sin restricciones.
  - `zero_microdata`: solo permite consultas agregadas (`COUNT`, `AVG`, `SUM`, `MIN`, `MAX`, `GROUP BY`). Bloquea `SELECT *` para identidades no autenticadas.
  - `deny`: acceso restringido; requiere autenticación o handshake.
- **Handshake DID (`datamesh_handshake`):** Permite verificar permisos efectivos mediante identidad `did:github:<usuario>` o firma Ed25519 antes de consultar nodos restringidos.
- **Protección SSRF:** Solo consulta URLs `https://` o `http://` públicas o tríadas de catálogo; nunca pases rutas locales privadas ni IPs internas a herramientas federadas remotas.

---

## 5. Puente entre Datos de Bolivia y el Plugin `science` de Antigravity

Combina evidencia empírica boliviana con habilidades científicas de `science`:

| Dominio Bolivia (`datosbolivia.github.io`) | Skill de `science` complementaria | Uso científico integrado |
| :--- | :--- | :--- |
| `snis`, `bo-mortalidad`, `censo-2024` | `pubmed-database`, `literature-search-europepmc`, `embl-ebi-ols` | Epidemiología boliviana anclada a ontologías DOID/HP y literatura médica |
| `air_quality`, `meteorologia-bolivia`, `sismos` | `literature-search-openalex`, `literature-search-arxiv`, `embl-ebi-ols` | Modelado ambiental, calidad del aire y riesgo sísmico andino |
| `geodatos`, `censo-2024`, `elecciones-bolivia` | `literature-search-openalex`, `workflow-skill-creator` | Análisis espacial y socioeconómico reproducible con códigos `ISO 3166-2:BO` e INE |
| `bcb-semanal`, `indicadores-inflacion`, `bo-comex`, `p2p-bob-exchange` | `literature-search-openalex`, `literature-search-arxiv` | Econometría, series temporales y finanzas públicas reproducibles |
| `universities-institutes`, `agetic-data`, `monitorbolivia` | `literature-search-openalex` | Cienciometría, educación superior e infraestructura digital pública |

---

## 6. Referencias Detalladas

- **[references/bolivia-catalog-domains.md](references/bolivia-catalog-domains.md)**: Mapa temático de los 27 nodos federados en `datosbolivia.github.io`.
- **[references/bolivia-standards-and-ontologies.md](references/bolivia-standards-and-ontologies.md)**: Estándares territoriales `ISO 3166-2:BO`, códigos INE, SKOS/Wikidata, CAEDEC, NANDINA y alineamiento con `embl-ebi-ols`.
- **[references/datamesh-mcp-sdk-reference.md](references/datamesh-mcp-sdk-reference.md)**: Referencia completa de las 13 herramientas `datamesh-mcp`, comandos CLI y API Python (`import datamesh as dm`).
