# Blueprint Definitivo: data-shield-mcp (Guía de Construcción)

Este documento es la especificación técnica y de implementación **exhaustiva** para construir el servidor MCP (Model Context Protocol) en Python llamado **data-shield-mcp** utilizando el SDK v2 de MCP. 
Cualquier desarrollador o agente de IA debe ser capaz de reproducir el servidor exacto leyendo este documento.

El objetivo del servidor es ejecutar código en un Jupyter Notebook local, conectándose al `.venv` del proyecto de análisis de datos, y actuando como un **escudo** que sanitiza salidas masivas (imágenes, tablas) antes de enviarlas al LLM, pero guardando el resultado completo en el archivo `.ipynb` para revisión humana.

---

## 1. Estructura del Proyecto

El servidor debe configurarse como un paquete de Python empaquetable con `hatchling`. La estructura exacta de archivos debe ser:

```text
data_shield_mcp/
├── pyproject.toml
└── data_shield_mcp/
    ├── __init__.py
    ├── __main__.py
    ├── fair.py
    ├── kernel.py
    ├── sanitizer.py
    └── server.py
```

### Configuración de `pyproject.toml`
Debe definir el proyecto, las dependencias (`mcp[cli]>=2.1.1`, `jupyter-client>=8.10.0`, `nbformat>=5.11.1`, `python-dotenv`) y, críticamente, configurar `hatchling` para exponer un binario y reconocer el paquete:

```toml
[project]
name = "data-shield-mcp"
version = "1.3.0"
requires-python = ">=3.10"
dependencies = ["jupyter-client>=8.10.0", "mcp[cli]>=1.2.0", "nbformat>=5.10.0", "python-dotenv>=1.0.0"]

[project.scripts]
dataShield-mcp = "data-shield-mcp.server:mcp.run"

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["data-shield-mcp"]
```
*(Nota: `ipykernel` NO debe estar en las dependencias de producción, es responsabilidad del entorno de datos del usuario).*

---

## 2. Entrypoint y Soporte de Entornos Efímeros (`__main__.py`)

Para permitir que el servidor sea ejecutado tanto nativamente como mediante comandos efímeros de `uv` (ej. `uv run --with "mcp[cli]" mcp run data-shield-mcp/__main__.py`), el archivo `__main__.py` **debe inyectar dinámicamente** las rutas del proyecto en `sys.path`.

**Implementación Obligatoria:**
1. Obtener la raíz del proyecto a partir de `Path(__file__)` e insertarla en `sys.path[0]`.
2. Buscar la carpeta `.venv/lib/python*/site-packages` dentro de esa raíz usando `glob`, e inyectar también ese directorio en `sys.path[0]`.
3. Solo después de estos pasos, ejecutar `from data-shield-mcp.server import mcp` y llamar a `mcp.run()`.

---

## 3. Gestión del Kernel (`kernel.py`)

Esta es la pieza más compleja a nivel de concurrencia. Debe envolver `jupyter_client.KernelManager`.

**Requisitos Arquitectónicos:**
*   **Inicialización Diferida (Lazy):** `KernelManager` se instancia vacío en el `lifespan`. Recién arranca al ejecutarse la primera herramienta cuando el servidor MCP intercepta dinámicamente el `workspace_root` del cliente.
*   **Comando del Kernel:** Se debe sobrescribir explícitamente el comando nativo de Jupyter para forzar la delegación al `.venv` del proyecto cliente. En versiones modernas esto requiere modificar `spec.argv` directo en memoria:
    ```python
    from jupyter_client.kernelspec import KernelSpec

    self._km = JupyterKM()
    self._km._kernel_spec = KernelSpec(
        display_name='Python 3 (.venv)',
        language='python',
        argv=[str(venv_python), '-m', 'ipykernel_launcher', '-f', '{connection_file}']
    )
    ```
*   **Asincronía Real:** Como `jupyter_client` bloquea el hilo principal, todas las llamadas (`start_kernel`, `wait_for_ready`, `get_iopub_msg`) deben ejecutarse dentro de `await asyncio.to_thread(...)`.
*   **Ejecución (`execute`)**:
    1. Enviar el código con `msg_id = kc.execute(code)`.
    2. Entrar en un bucle `while True` iterando sobre `kc.get_iopub_msg`.
    3. **Timeouts:** Llevar control manual con `deadline = loop.time() + timeout`. Si expira, lanzar un `TimeoutError`.
    4. **Filtro de Mensajes:** Solo procesar mensajes donde `msg['parent_header'].get('msg_id') == msg_id`.
    5. **Finalización:** Romper el bucle cuando llega un mensaje de `msg_type == 'status'` y `execution_state == 'idle'`.
    6. **Recolección:** Traducir los mensajes de la terminal a formato dict para nbformat.

---

## 4. Escudo de Tokens (`sanitizer.py`)

Debe recibir la lista de outputs brutos que generó `kernel.py` y retornar un único string en texto plano seguro para el LLM.

**Reglas de Filtro:**
1.  **Imágenes y Gráficos Interactivos (`image/png`, `image/jpeg`, `ipympl` / `ipywidgets`):** Si existen estas claves en `data` (incluyendo `application/vnd.jupyter.widget-view+json`, imágenes base64 en HTML o `Canvas`), ignorar el resto y retornar literalmente `"[Gráfico renderizado localmente]"`.
2.  **DataFrames (`text/html`):** Si existe `text/html`, tomar la versión de `text/plain`. Separarla por líneas. Si excede ~13 líneas, quedarse solo con las primeras 5 y últimas 5, insertando `"... [X filas omitidas] ..."` en el medio.
3.  **Streams (`stdout/stderr`):** Limitar estrictamente a 1500 caracteres totales. Si se pasa, concatenar `"...[truncado]"` al final.
4.  **Errores (`error` / traceback):** 
    *   Usar Expresiones Regulares (`re.sub(r'\x1b\[[0-9;]*m', '', line)`) para limpiar los códigos ANSI de color obligatoriamente.
    *   Limpiar las rutas absolutas del sistema operativo en el traceback usando regex para proteger la privacidad y ahorrar tokens (ej. cambiar `/home/usuario/...` por `~/...`).

---

## 5. Primitivas MCP y Estado (`server.py`)

El núcleo expone **22 Herramientas** (16 de manipulación/ejecución protegida + 4 de gobernanza y empaquetado FAIR + 1 inspección adversa para el crítico + 1 exportador Quarto Manuscript), **2 Recursos** (`info://mcp` y `fair://schema`) utilizando el SDK `mcp.server.MCPServer`. Todo error atrapado en las herramientas debe devolverse como un string (ej. `return f"Error: {e}"`) y no colgar el servidor.

**Gestión de Estado (Lifespan):**
*   Utilizar `@asynccontextmanager`. Inicializar `KernelManager()` vacío y ceder (yield) un `@dataclass AppState` con `workspace_root=None`.
*   Al cerrar la sesión (finally), ejecutar `kernel.shutdown()`.

**Captura Dinámica de Entorno (`ensure_workspace`):**
*   Toda herramienta MCP invoca `await ensure_workspace(ctx, state, require_kernel=...)` (`require_kernel=False` para lectura, metadata o exportación sin ejecución de kernel).
*   Esta función inyectable verifica capacidades (`ListRootsRequest` con timeout `2s`) y hace fallback a variables de entorno / `/proc` / `os.getcwd()`, rechazando directorios raíz del sistema o de instalación de plugins (`.antigravity`, `.claude/plugins`, `.cursor`, `.config/opencode`, `.codex`, `.gemini/extensions`).
*   Una vez que obtiene el `workspace_root` absoluto del cliente, arranca el `KernelManager` asíncronamente cuando hace falta con su CWD situado en `notebooks/` (idéntico a la ejecución nativa en VS Code).

**Tolerancia de Parámetros:**
*   Se aplica un parche a `mcp._tool_manager._tools` al final de `server.py` envolviendo `arg_model` para tolerar campos extra (`extra='ignore'` / `additionalProperties: true`) y alias semánticos enviados por distintos clientes MCP.

**Herramientas (22 indispensables):**
Todas extraen el estado usando: `state = ctx.request_context.lifespan_context`.
1.  `create_notebook(filename="analisis.ipynb", template="blank", title=None, research_question=None, license=None)`: Sanitiza `filename` aislando solo su nombre base (previniendo path traversal), lo ancla obligatoriamente a la ruta `notebooks/{safe_filename}` y lo carga/crea, opcionalmente con plantilla FAIR (`fair_bolivia` o `imrad`).
2.  `add_and_execute_cell(code)`: Añade celda al final, ejecuta, guarda salidas COMPLETAS (`cell.outputs = raw_outputs`) en archivo vía `nbformat.write`, y retorna el texto pasado por `sanitizer.py`.
3.  `edit_and_execute_cell(cell_index, new_code)`: Reemplaza fuente en índice dado, borra viejos outputs, reejecuta, guarda y retorna output saneado.
4.  `execute_cell(cell_index)`: Reejecuta la celda del índice dado sin alterar su código.
5.  `add_markdown_cell(markdown_text)`: Crea una `nbformat.v4.new_markdown_cell`, la anexa y guarda el archivo.
6.  `edit_markdown_cell(cell_index, new_markdown_text)`: Modifica el índice. Fuerza `cell_type="markdown"`. **Debe purgar explícitamente** claves `outputs` y `execution_count` si las hubiera (por si antes era código).
7.  `read_notebook_status()`: Itera las celdas. 
    *   Si es código: Imprime `━━━ Celda {i} [Código] ━━━`, el código fuente (truncado a 500 max) y su output saneado.
    *   Si es markdown: Imprime `━━━ Celda {i} [Markdown] ━━━`, el contenido markdown (truncado a 500 max). **Omite silenciosamente** la sección de output.
8.  `restart_kernel()`: Llama a `kernel.restart()` advirtiendo a la IA que se perdieron variables en memoria.
9.  `clear_all_outputs()`: Recorre el notebook y fija `cell.outputs = []` y `cell.execution_count = None` en celdas de código. Guarda disco.
10. `delete_cell(cell_index)`: Elimina la celda de la lista y guarda el archivo.
11. `insert_cell(cell_index, cell_type, source, execute)`: Inserta una celda en una posición específica y opcionalmente la ejecuta si es de código.
12. `read_cell(cell_index)`: Lee el código fuente y las salidas saneadas de una sola celda, sin tener que consultar todo el notebook.
13. `inspect_memory()`: Ejecuta silenciosamente código con `sys.getsizeof()` para listar las variables, tipos y tamaños actuales en la memoria del kernel sin ensuciar el notebook físico.
14. `interrupt_kernel()`: Llama a `kernel.interrupt()` para abortar un proceso largo o colgado sin perder las variables previamente calculadas.
15. `run_scratchpad_code(code)`: Ejecuta código en borrador y retorna el resultado saneado al LLM. No guarda absolutamente nada en el archivo `.ipynb`.
16. `move_cell(source_index, target_index)`: Extrae (pop) y reinserta (insert) una celda para reorganizar la narrativa del análisis.
17. `set_fair_metadata(...)`: Normaliza y persiste `notebook.metadata["fair"]` con identidad, pregunta, metodología, cobertura espacial/temporal, URIs SKOS y fuentes con procedencia.
18. `audit_fair_notebook(output_format="markdown")`: Evalúa 14 criterios determinísticos FAIR (0–100 puntos en F/A/I/R) sobre el notebook activo.
19. `export_fair_bundle(output_dir=None, data_files=None, input_files=None, output_files=None, resource_policies=None, falsification_report=None, include_env=True)`: Exporta paquete reproducible con `index.md` (OKF/ODKF v0.2), `datapackage.json`/`yaml` con SHA-256, `x-policy` y Table Schema, `execution_manifest.json` (`inputs -> ejecución -> outputs`), `ro-crate-metadata.json` (1.1), `CITATION.cff`, `log.md` y `environment.json`.
20. `verify_reproducibility()`: Reinicia el kernel y re-ejecuta todas las celdas de código en orden `0..N-1` verificando ejecución limpia de arriba a abajo.
21. `inspect_notebook_for_critic(notebook_path=None, include_code=True, include_outputs=True, max_output_chars=1200)`: Extrae metadatos FAIR, fuentes, celdas de código, secuencia `execution_count` y salidas numéricas truncadas en modo solo lectura para `scientific-critic-agent`.
22. `export_quarto_manuscript(output_dir=None, journal="default", notebook_path=None, bundle_dir=None, embed_cells=None, bibliography=None, include_datamesh_ojs=True)`: Genera un proyecto Quarto (`_quarto.yml` `type: manuscript`, `index.qmd` con `{{< embed >}}`, `{ojs}` DataMesh opcional, `references.bib` y extensiones `arxiv|joss|plos|elsevier|springer`) con verificación SHA-256 contra `execution_manifest.json`.

**Recursos de Información:**
*   `@mcp.resource("info://mcp")`: Devuelve un texto plano estático explicando qué hace este servidor MCP (ejecución aislada, protección de contexto y flujo FAIR).
*   `@mcp.resource("fair://schema")`: Devuelve el contrato JSON del esquema de metadata FAIR y los artefactos de paquete soportados.