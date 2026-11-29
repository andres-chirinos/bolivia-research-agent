# Referencia Técnica: DataMesh MCP, CLI y Python SDK

Especificación de referencia basada en `datosbolivia/datamesh` (`v0.2.0`/`v0.2.1`).

---

## 1. Herramientas MCP (`datamesh-mcp`)

| Herramienta | Parámetros | Propósito |
| :--- | :--- | :--- |
| `datamesh_discover_catalogs` | `catalog_url?` | Lista nodos federados en `llms.txt` configurados o URL específica. |
| `datamesh_search_catalog` | `keyword`, `catalog_url?` | Busca Data Products por título, descripción o dominio. |
| `datamesh_get_dataproduct` | `uri` | Lee el manifiesto OKF v0.2, dimensiones, contratos y linaje de un nodo. |
| `datamesh_query_resource` | `resource_uri`, `filters?`, `limit?` | Consulta tabular simple sobre CSV/TSV (bloquea rutas locales privadas por SSRF). |
| `datamesh_sql_query` | `sql_query`, `sql?` | Ejecuta ANSI SQL vía DuckDB resolviendo tríadas `'catalogo:dataset:recurso'`. |
| `query_sql` | `sql`, `sql_query?` | Alias de `datamesh_sql_query`. |
| `read_resource` | `uri` | Lee recurso remoto o cacheado (Parquet, CSV, ZIP) con DuckDB. |
| `datamesh_discover_endpoint` | `url` | Inspecciona `/.well-known/datamesh.json` y especificaciones de auth. |
| `datamesh_harvest_ckan` | `url`, `query?`, `limit?` | Cosecha metadatos de portales CKAN hacia paquetes OKF v0.2. |
| `datamesh_get_lineage` | `dataset_id?`, `catalog_url?` | Consulta el grafo DAG de procedencia y derivaciones. |
| `datamesh_handshake` | `did?`, `public_key?`, `challenge?`, `signature?`, `dataset_policy?` | Evalúa identidad `did:github:<user>` o Ed25519 y política efectiva (`x-policy`). |
| `datamesh_read_concept_body` | `uri` | Lee el cuerpo Markdown (metodología, joins, notas) de un concepto OKF. |
| `datamesh_get_knowledge_graph` | `catalog_url?` | Extrae el grafo semántico de nodos y enlaces cruzados del catálogo. |

---

## 2. Comandos CLI (`datamesh`)

```bash
# Descubrimiento y búsqueda
datamesh discover https://datosbolivia.github.io
datamesh catalog [url]
datamesh search <keyword> [url]
datamesh get <uri_o_url>

# Consultas DuckDB / tabulares
datamesh query <resource_uri> --filter col=val --limit 10
datamesh sql "SELECT ... FROM 'bolivia:dataset:recurso' LIMIT 10" --engine duckdb

# Empaquetado FAIR / OKF v0.2 y linaje
datamesh package-create <slug> -f data/tabla.parquet --title "..." --desc "..." --source "..." -o datapackage.yaml
datamesh package-link datapackage.yaml -r <recurso> -c <columna> --concept <uri> --map "VAL=Etiqueta:concepts/x.md"
datamesh package-explain datapackage.yaml -o concepts
datamesh align datapackage.yaml
datamesh lineage [target] --format mermaid
datamesh publish <bundle_dir> -t local -d ./out

# Cosecha CKAN y servidores
datamesh harvest-ckan <url_ckan> -q "..." -l 50 -o ./bundles
datamesh mcp-serve
datamesh serve --host 0.0.0.0 --port 8000
```

---

## 3. Fachada Python SDK (`import datamesh as dm`)

```python
import datamesh as dm

# Descubrimiento y validación de contratos
disc = dm.discover_endpoint("https://datosbolivia.github.io")
cat = dm.discover()
hits = dm.search("censo")
node = dm.get("https://datosbolivia.github.io/raw/nodes/censo-2024/index.md")

# Consulta ANSI SQL y conversión a DataFrame
res = dm.sql("SELECT * FROM 'bolivia:air_quality:calidad_aire' LIMIT 5")
df = dm.to_df(res)

# Empaquetado y linaje
pkg = dm.create_datapackage(
    name="mi-estudio-fair",
    title="Estudio Reproducible",
    files=["../data/resultado.parquet"],
    output_file="../datapackage.yaml",
    sources=["bolivia:air_quality:calidad_aire"],
)
dag = dm.lineage()
report = dm.validate("./mi_bundle")
```
