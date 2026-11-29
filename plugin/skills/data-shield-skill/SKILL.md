---
name: data-shield-skill
description: >-
  Instrucciones y procedimientos técnicos para crear, manipular, ejecutar, auditar,
  exportar manuscritos Quarto y empaquetar bajo estándares FAIR notebooks de Jupyter (.ipynb)
  a través del servidor data-shield-mcp (22 herramientas). Enseña el uso de cada herramienta
  del MCP, la gestión del kernel, la inspección para el agente crítico, la exportación
  OKF/DataPackage/RO-Crate/execution_manifest y la generación de papers Quarto.
---

# Habilidad: data-shield-skill

Esta habilidad proporciona el protocolo operativo y técnico para interactuar con notebooks de Jupyter (`.ipynb`) mediante el servidor **`data-shield-mcp`** (22 herramientas y 2 recursos MCP), garantizando ejecución en un entorno local aislado, protección estricta de la ventana de contexto, trazabilidad FAIR (`execution_manifest.json`) y publicación científica con Quarto.

---

## 1. Principios de Aislamiento y Protección de Contexto

1. **Ubicación Forzosa de Notebooks:**
   - Todos los notebooks (`*.ipynb`) deben residir obligatoriamente en el subdirectorio `notebooks/` de la raíz del proyecto.
   - Dicho directorio debe estar excluido en `.gitignore` y las reglas de ignorado del cliente (`.antigravityignore`, `.cursorignore`, etc.) para evitar que el LLM intente indexar o leer el JSON crudo del notebook.
   - Si la carpeta `notebooks/` no existe en el proyecto cliente, créala con el comando de sistema `mkdir -p notebooks` antes de inicializar el notebook con el MCP.

2. **Prohibición de Manipulación Directa de Archivos:**
   - **NUNCA** leas, crees ni edites archivos `.ipynb` mediante herramientas genéricas de lectura o edición de texto (`read_file`, `view_file`, `edit_file`, `write_file`), comandos de shell (`cat`, `echo`, `sed`) o scripts independientes fuera del MCP/CLI FAIR.
   - Toda interacción con el contenido y la ejecución del notebook debe realizarse **exclusivamente a través de las herramientas del servidor `data-shield-mcp`** (incluyendo `inspect_notebook_for_critic` para auditoría adversa en modo solo lectura).

3. **Directorio de Ejecución y Rutas Relativas:**
   - El kernel de Jupyter ejecuta el código situándose directamente en el directorio del notebook (`notebooks/`), emulando el comportamiento interactivo de editores como VS Code.
   - Para cargar datos o interactuar con archivos del proyecto, utiliza siempre rutas relativas referenciadas desde `notebooks/` (por ejemplo, `pd.read_csv('../data/archivo.csv')` o `Path('../data/archivo.csv')`).
   - Mantén el código reproducible y limpio; evita código condicional dinámico para resolver rutas (`BASE_DIR = ... if ...`).

4. **Visualización Segura de DataFrames:**
   - **NUNCA** uses la función `print()` para mostrar DataFrames completos (ej. `print(df)`), ya que esto vuelca texto plano masivo no estructurado.
   - Deja siempre la variable sola en la última línea de la celda de código (ej. simplemente `df`) para que Jupyter devuelva el objeto de manera nativa. El sanitizador de `data-shield-mcp` interceptará la salida, truncando tablas a 5 filas iniciales y 5 finales con un resumen intermedio, salvaguardando los tokens.
   - Para inspecciones preliminares o conteos, usa métodos selectivos como `df.head()`, `df.info()`, `df.shape` o `df.describe()`.

5. **Gráficos Interactivos con `ipympl`:**
   - Para generar figuras interactivas sin volcar pesadas cadenas en Base64 al contexto, utiliza el backend `%matplotlib ipympl` (o `%matplotlib widget`).
   - Decláralo una única vez en la primera celda de configuración/imports del notebook.
   - Emplea siempre `fig, ax = plt.subplots()` y finaliza con `plt.show()`.
   - Cierra figuras previas con `plt.close('all')` o `plt.close(fig)` durante análisis iterativos para no saturar la memoria del kernel.
   - El servidor `data-shield-mcp` interceptará los widgets y gráficos retornando la confirmación `[Gráfico renderizado localmente]`, manteniendo el widget interactivo vivo en el archivo físico para el usuario.

---

## 2. Entorno Virtual y Manejo de Dependencias

- **Detección del Entorno:** El proyecto cliente debe contar con un entorno virtual `.venv` en su raíz que contenga `ipykernel` instalado. No intentes recrear o reactivar el entorno (`source .venv/bin/activate` o `virtualenv`).
- **Gestión con `uv`:** Si el análisis requiere paquetes adicionales que no estén presentes, instálalos ejecutando en la terminal:
  ```bash
  uv add <nombre_del_paquete>
  ```
- **Recarga en Memoria:** Tras instalar un paquete nuevo con `uv add`, ejecuta la herramienta `restart_kernel` para que las nuevas librerías queden disponibles para el proceso de Python en ejecución.

---

## 3. Catálogo de Herramientas MCP (`data-shield-mcp` — 22 Herramientas)

### Tabla de Referencia Rápida de Invocación

| # | Herramienta | Parámetros Principales | Alias Compatibles | Ejemplo de Invocación JSON |
| :- | :--- | :--- | :--- | :--- |
| 1 | `create_notebook` | `filename="analisis.ipynb"`, `template="blank"`, `title?`, `research_question?`, `license?` | `notebook_name`, `name` | `{"filename": "estudio.ipynb", "template": "fair_bolivia", "title": "Calidad del Aire"}` |
| 2 | `add_and_execute_cell` | `code: str` | `source`, `content` | `{"code": "import pandas as pd\ndf = pd.read_csv('../data/data.csv')\ndf"}` |
| 3 | `edit_and_execute_cell` | `cell_index: int`, `new_code: str` | `index`, `code`, `source`, `content` | `{"cell_index": 2, "new_code": "df.describe()"}` |
| 4 | `add_markdown_cell` | `markdown_text: str` | `text`, `content`, `source` | `{"markdown_text": "## 1. Análisis Exploratorio"}` |
| 5 | `edit_markdown_cell` | `cell_index: int`, `new_markdown_text: str` | `index`, `markdown_text`, `text`, `content`, `source` | `{"cell_index": 0, "new_markdown_text": "# Reporte Estadístico"}` |
| 6 | `insert_cell` | `cell_index: int`, `cell_type="code"`, `source: str`, `execute=False` | `index`, `type`, `code`, `content`, `markdown_text`, `text` | `{"cell_index": 1, "cell_type": "code", "source": "df.head()", "execute": true}` |
| 7 | `execute_cell` | `cell_index: int` | `index` | `{"cell_index": 3}` |
| 8 | `read_cell` | `cell_index: int` | `index` | `{"cell_index": 2}` |
| 9 | `read_notebook_status` | *(ninguno)* | — | `{}` |
| 10 | `move_cell` | `source_index: int`, `target_index: int` | `from_index`, `src`, `to_index`, `dst` | `{"source_index": 4, "target_index": 2}` |
| 11 | `delete_cell` | `cell_index: int` | `index` | `{"cell_index": 5}` |
| 12 | `clear_all_outputs` | *(ninguno)* | — | `{}` |
| 13 | `inspect_memory` | *(ninguno)* | — | `{}` |
| 14 | `run_scratchpad_code` | `code: str` | `source`, `content` | `{"code": "df.shape"}` |
| 15 | `restart_kernel` | *(ninguno)* | — | `{}` |
| 16 | `interrupt_kernel` | *(ninguno)* | — | `{}` |
| 17 | `set_fair_metadata` | `id?`, `title?`, `description?`, `authors?`, `license?`, `keywords?`, `research_question?`, `methodology?`, `spatial?`, `temporal?`, `skos?`, `sources?`, `science_skills_used?` | — | `{"title": "Estudio ICA", "license": "CC-BY-4.0", "keywords": ["bolivia", "ica"]}` |
| 18 | `audit_fair_notebook` | `output_format="markdown"` (`"markdown"` \| `"json"`) | — | `{"output_format": "markdown"}` |
| 19 | `export_fair_bundle` | `output_dir?`, `data_files?`, `input_files?`, `output_files?`, `resource_policies?`, `falsification_report?`, `include_env=True` | — | `{"output_dir": "fair_bundles/estudio-ica", "data_files": ["data/resumen.csv"]}` |
| 20 | `verify_reproducibility` | *(ninguno)* | — | `{}` |
| 21 | `inspect_notebook_for_critic` | `notebook_path?`, `include_code=True`, `include_outputs=True`, `max_output_chars=1200` | `path` | `{"notebook_path": "notebooks/estudio.ipynb"}` |
| 22 | `export_quarto_manuscript` | `output_dir?`, `journal="default"`, `notebook_path?`, `bundle_dir?`, `embed_cells?`, `bibliography?`, `include_datamesh_ojs=True` | — | `{"output_dir": "papers/estudio", "journal": "plos", "bundle_dir": "fair_bundles/estudio"}` |

Recursos MCP expuestos: `info://mcp` y `fair://schema`.

> [!TIP]
> Todas las herramientas del servidor aceptan alias semánticos y toleran argumentos adicionales sin error (`extra='ignore'`). Para llamadas sin parámetros requeridos, basta con enviar un objeto JSON vacío `{}`.

---

El servidor expone estas herramientas especializadas divididas en cuatro categorías operativas:

### A. Herramientas de Inspección y Exploración Invisible (Scratchpad)
Estas herramientas permiten validar hipótesis y explorar datos sin modificar el archivo `.ipynb` ni ensuciar la narrativa final:

- **`run_scratchpad_code(code)`**:
  - *Cuándo usar:* Para exploración rápida preliminar, chequear tipos de datos, validar nombres de columnas (`df.columns`), contar nulos (`df.isna().sum()`) o ensayar una transformación compleja antes de plasmarla en el notebook.
  - *Comportamiento:* Ejecuta el código en el kernel activo pero **no lo añade** al `.ipynb`. Retorna la salida sanitizada.
- **`inspect_memory()`**:
  - *Cuándo usar:* Para conocer el estado de la memoria RAM del kernel sin tener que re-ejecutar celdas ni rastrear el historial de conversación.
  - *Comportamiento:* Devuelve un listado con los nombres de las variables de usuario definidas, su tipo de dato, tamaño en bytes y dimensión (`shape`).
- **`read_cell(cell_index)`**:
  - *Cuándo usar:* Para auditar o depurar una celda específica (su código y salida) cuando ocurre un error, en lugar de solicitar todo el notebook. Ahorra tokens significativamente.
  - *Parámetros:* `cell_index` (índice entero, basado en 0).
- **`read_notebook_status()`**:
  - *Cuándo usar:* Únicamente al inicio de una sesión o cuando se requiera revisar la estructura global completa del documento (número total de celdas, índice de cada celda y resumen de contenido).

### B. Herramientas de Edición y Estructuración del Notebook
Permiten construir un documento analítico reproducible y ordenado:

- **`create_notebook(filename="analisis.ipynb", template="blank", ...)`**:
  - *Cuándo usar:* Al inicio del trabajo para inicializar o activar un notebook en `notebooks/<filename>`. Si es nuevo, admite `template="fair_bolivia"` o `template="imrad"` para poblar la estructura FAIR inicial. Si el archivo ya existe en disco, lo carga preservando sus celdas.
  - *Parámetros:* `filename` (por defecto `analisis.ipynb`), `template`, `title`, `research_question`, `license`.
- **`add_and_execute_cell(code)`**:
  - *Cuándo usar:* Para agregar un bloque de código funcional al final del documento y ejecutarlo de inmediato en el kernel.
  - *Comportamiento:* Añade la celda al `.ipynb`, almacena la salida completa en el archivo en disco y devuelve el resultado sanitizado al modelo.
- **`add_markdown_cell(markdown_text)`**:
  - *Cuándo usar:* Para añadir contexto metodológico, títulos de sección, explicaciones teóricas e interpretaciones de resultados al final del notebook.
- **`insert_cell(cell_index, cell_type, source, execute=False)`**:
  - *Cuándo usar:* Cuando sea necesario intercalar un bloque de código o explicación en una posición intermedia sin sobrescribir las celdas existentes (por ejemplo, un `import` olvidado al inicio o una celda Markdown explicativa intermedia).
  - *Parámetros:* `cell_index` (posición 0-based), `cell_type` (`"code"` o `"markdown"`), `source` (contenido), `execute` (booleano opcional para ejecutar celdas de código).
- **`edit_and_execute_cell(cell_index, new_code)`**:
  - *Cuándo usar:* Para corregir errores lógicos, refactorizar o actualizar el código de una celda existente.
  - *Comportamiento:* Sobrescribe el código de la celda en el índice especificado, lo re-ejecuta en el kernel y actualiza sus salidas en disco.
- **`edit_markdown_cell(cell_index, new_markdown_text)`**:
  - *Cuándo usar:* Para corregir o enriquecer la narrativa o redacción de una celda Markdown existente.
- **`move_cell(source_index, target_index)`**:
  - *Cuándo usar:* Para reorganizar la secuencia lógica del notebook sin reescribir ni eliminar celdas (ej. mover un gráfico de diagnóstico junto a su conclusión).
- **`delete_cell(cell_index)`**:
  - *Cuándo usar:* Para retirar celdas redundantes, fallidas o de descarte definitivo.

### C. Herramientas de Control del Ciclo de Vida del Kernel
Permiten gestionar la estabilidad y el estado de la sesión de ejecución:

- **`execute_cell(cell_index)`**:
  - *Cuándo usar:* Para volver a correr una celda sin alterar su contenido. Indispensable para repoblar variables en memoria tras un reinicio del kernel.
- **`interrupt_kernel()`**:
  - *Cuándo usar:* Cuando una ejecución se quede colgada o en bucle infinito (ej. convergencia lenta de un estimador), deteniendo el proceso sin perder las variables previamente calculadas en memoria.
- **`restart_kernel()`**:
  - *Cuándo usar:* Tras instalar nuevas dependencias con `uv add` o para purgar totalmente el estado de la RAM ante conflictos severos de variables.
- **`clear_all_outputs()`**:
  - *Cuándo usar:* Para limpiar todas las salidas del archivo `.ipynb` antes de una entrega final si se requiere un notebook limpio de ejecución.

### D. Herramientas de Gobernanza FAIR, Reproducibilidad y Empaquetado
- **`set_fair_metadata(...)`**:
  - *Cuándo usar:* Para registrar `id`, `title`, `description`, `authors`, `license`, `keywords`, `research_question`, `methodology`, `spatial`, `temporal`, `skos`, `sources` y `science_skills_used` dentro de `notebook.metadata["fair"]`.
- **`verify_reproducibility()`**:
  - *Cuándo usar:* Antes de concluir el estudio. Reinicia el kernel y re-ejecuta todas las celdas de código en orden `0..N-1` verificando cero errores y secuencia monotónica.
- **`audit_fair_notebook(output_format="markdown")`**:
  - *Cuándo usar:* Para evaluar 14 controles determinísticos FAIR (`F`, `A`, `I`, `R`; 0–100 puntos) y obtener recomendaciones concretas de mejora.
- **`export_fair_bundle(output_dir?, data_files?, input_files?, output_files?, resource_policies?, falsification_report?, include_env=True)`**:
  - *Cuándo usar:* Para generar un paquete reproducible completo con `index.md` (OKF/ODKF v0.2), `datapackage.json`/`yaml` con hashes SHA-256 (respetando `x-policy` `zero_microdata`/`deny` sin exponer microdatos), `ro-crate-metadata.json` (1.1), `CITATION.cff`, `log.md`, `environment.json` y `execution_manifest.json` (`inputs -> ejecución -> outputs`).
- **`inspect_notebook_for_critic(notebook_path?, include_code=True, include_outputs=True, max_output_chars=1200)`**:
  - *Cuándo usar:* Para que un **agente crítico independiente** (`scientific-critic-agent`) inspeccione metadatos FAIR, fuentes, código, secuencia `execution_count` y salidas numéricas sin leer JSON crudo ni base64.
- **`export_quarto_manuscript(output_dir?, journal="default", notebook_path?, bundle_dir?, embed_cells?, bibliography?, include_datamesh_ojs=True)`**:
  - *Cuándo usar:* Para generar un manuscrito científico Quarto (`_quarto.yml` con `type: manuscript`, `index.qmd` con `{{< embed >}}` hacia celdas reales del notebook, `{ojs}` DataMesh opcional, `references.bib` y extensión de journal `default|arxiv|joss|plos|elsevier|springer`).

---

## 4. Flujo de Trabajo Técnico Recomendado

Al abordar una solicitud de análisis o transformación de datos:

1. **Revisión del Contexto de Datos:**
   - Inspecciona los metadatos o esquemas existentes (ej. `contexto_datos.md` o `datamesh_get_dataproduct`) para entender tipos y nombres de columnas antes de escribir código.
2. **Validación en Borrador (Scratchpad):**
   - Utiliza `run_scratchpad_code` para validar rutas, dimensiones (`.shape`), valores faltantes o probar transformaciones complejas.
3. **Estructuración Narrativa (Markdown):**
   - Antes de cada bloque importante de código, añade una celda Markdown (`add_markdown_cell` o `insert_cell`) documentando el objetivo analítico y la justificación técnica.
4. **Ejecución y Registro (Código):**
   - Agrega la celda con `add_and_execute_cell`.
   - Si la celda genera un DataFrame, finaliza con el nombre de la variable sola para que el servidor aplique la sanitización nativa.
   - Si genera un gráfico, asegura la configuración `%matplotlib ipympl` y finaliza con `plt.show()`.
5. **Depuración Focalizada:**
   - En caso de excepción o error, consulta el detalle usando `read_cell(cell_index)` y corrige con `edit_and_execute_cell(cell_index, nuevo_codigo)`. Evita solicitar el estado general del notebook a menos que sea indispensable.
6. **Revisión Adversa, Cierre FAIR y Paper Quarto:**
   - Ejecuta `verify_reproducibility()` y `audit_fair_notebook()` (objetivo `>= 75/100`).
   - Invoca `inspect_notebook_for_critic` y solicita revisión al agente crítico (`scientific-critic-agent`) antes de empaquetar.
   - Exporta con `export_fair_bundle()` (con `execution_manifest.json`) y, si corresponde publicación científica, genera el manuscrito reproducible con `export_quarto_manuscript()`.