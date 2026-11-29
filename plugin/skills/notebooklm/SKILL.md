---
name: notebooklm
description: >-
  Guía y protocolo de integración con Gemini Notebook (Google NotebookLM) mediante CLI
  (`nlm`) y servidor MCP. Funciona como memoria bibliográfica persistente del agente para
  organizar literatura recuperada con science (OpenAlex, PubMed, arXiv, EuropePMC),
  consultar citas fundamentadas y guardar notas de investigación FAIR.
---

# Gemini Notebook (`nlm`) CLI & MCP Expert

Guía operativa concisa para usar Gemini Notebook / NotebookLM vía servidor MCP (`notebooklm-mcp`) y CLI (`nlm`), integrada con el ecosistema científico de Antigravity `science` y cuadernos reproducibles FAIR.

---

## 1. Detección de Herramientas (Tool Detection)

1. **Verifica herramientas MCP activas:** `mcp__notebooklm-mcp__*`, `mcp__gemini-notebook-mcp__*` o `mcp_notebooklm_mcp_*`.
2. **Prioridad por tarea:**
   - Usa **MCP** para operaciones interactivas dentro del notebook y descargas dentro de `NOTEBOOKLM_DOWNLOAD_DIR` (`~/Downloads/gemini-notebook` por defecto).
   - Usa **CLI (`nlm`)** cuando necesites `--profile <nombre>`, escribir artefactos fuera de `NOTEBOOKLM_DOWNLOAD_DIR` o extraer URLs originales de fuentes (`nlm source list <nb-id> --json`).
   - Run `nlm --ai` o `nlm <cmd> --help` ante flags desconocidos.
3. **Multi-cuenta:** Verifica el perfil activo antes de mutar (`nlm login profile list` / MCP `profile(action="list")`, `profile(action="switch", name=...)`).

---

## 2. Reglas Críticas

1. **Autenticación:** Ejecuta `nlm login` en configuración inicial o ante sesión expirada confirmada (`stale`). No confundas errores de red (`unverified`) con credenciales expiradas; prueba `nlm auth refresh --http-only` primero.
2. **Confirmación antes de borrar o generar:** Pide aprobación explícita antes de cualquier comando destructivo (`delete` es irreversible). Las herramientas `studio_create` y `delete` requieren `--confirm` / `confirm=True`.
3. **Nunca ejecutes `nlm chat start`:** Es un REPL interactivo; usa siempre `nlm notebook query <id> "..."` o MCP `notebook_query`.
4. **Uso eficiente de tokens:** Prefiere salida por defecto o `--quiet` para capturar IDs; usa `--json` solo para parseo programático.
5. **Control de cuota:** Verifica consumo antes de cargas pesadas con `nlm usage` o MCP `usage_get()`.
6. **Grounding en Studio:** Incluye siempre en `focus_prompt`: `"Use only uploaded sources. Do not invent statistics, quotes, or examples not in the sources."`

---

## 3. Puente con `science`, Crítico Científico y Quarto FAIR

- **Ingesta desde `science`:** Tras recuperar artículos con `literature-search-openalex`, `pubmed-database`, `literature-search-europepmc`, `literature-search-arxiv` o `literature-search-biorxiv`, indexa sus URLs o PDFs en NotebookLM (`source_add`) para sintetizar antecedentes y contrastarlos con datos empíricos de `datosbolivia-datamesh`.
- **Trazabilidad en `metadata.fair` y Quarto (`quarto-fair-papers`):** Registra las URLs/DOIs originales de las fuentes y notas generadas en `metadata.fair.sources` del cuaderno Jupyter (`set_fair_metadata`), alimenta `references.bib` del manuscrito Quarto y deja que `scientific-critic` contraste cada afirmación del reporte contra las fuentes reales.

---

## 4. Comandos Esenciales (MCP & CLI)

### Autenticación y Uso de Plan
```bash
nlm login                           # Login interactivo con navegador
nlm login --check                   # Verifica sesión actual
nlm auth refresh --http-only        # Refresco sin navegador
nlm usage --json                    # Ventanas rolling (5h) y semanal (UTC)
```
MCP: `refresh_auth()`, `usage_get()`, `server_info()`, `profile(action="list|switch")`.

### Notebooks y Consultas Q&A
```bash
nlm notebook list --json
nlm notebook create "Investigación Bolivia" --json
nlm notebook describe <nb-id>
nlm notebook query <nb-id> "Pregunta sobre las fuentes"
nlm notebook query <nb-id> "Pregunta independiente" --new-conversation
```
MCP: `notebook_list`, `notebook_create`, `notebook_get`, `notebook_describe`, `notebook_query`, `notebook_query_start`, `notebook_query_status`, `notebook_rename`, `notebook_delete(confirm=True)`.

### Fuentes (Sources) y Descubrimiento Web/Drive
```bash
nlm source add <nb-id> --url "https://..."
nlm source add <nb-id> --text "Notas de contexto" --title "Notas"
nlm source add <nb-id> --file "/ruta/archivo.pdf" --wait
nlm source list <nb-id> --url        # Recupera URLs originales de fuentes web/YouTube
nlm research start "consulta" --notebook-id <nb-id> --mode fast   # o --mode deep
nlm research status <nb-id>
nlm research import <nb-id> <task-id> --cited-only
```
MCP: `source_add(source_type="url|text|file|drive")`, `source_list_drive`, `source_describe`, `source_get_content`, `source_rename`, `source_sync_drive`, `source_delete(confirm=True)`, `research_start`, `research_status`, `research_import`, `label`.

> **Nota sobre rutas de archivo:** `source_add(source_type="file")` exige que `file_path` exista en el host donde corre el servidor MCP. Extensiones soportadas: `.pdf`, `.txt`, `.md`, `.docx`, `.csv`, `.pptx`, `.epub`, imágenes y audio/video estándar.

### Notas, Chats y Generación Studio
```bash
nlm note create <nb-id> --title "Hallazgo" --content "..."
nlm note list <nb-id>
nlm chats list <nb-id>
nlm chats export <nb-id> --format md -o chat.md

# Studio (requiere --confirm / confirm=True)
nlm report create <nb-id> --format "Briefing Doc" --confirm
nlm data-table create <nb-id> "Esquema de columnas a extraer" --confirm
nlm studio status <nb-id> --json --full
nlm download report <nb-id> --output report.md
```
MCP: `note(action="create|list|update|delete")`, `chat_configure`, `chat_list`, `chat_get`, `chat_export`, `chat_save_to_note`, `studio_create(artifact_type=..., confirm=True)`, `studio_status`, `studio_revise`, `report(action="get|elements|generate")`, `download_artifact`, `download_all_artifacts`, `export_artifact`, `studio_delete(confirm=True)`.

---

## 5. Recuperación Rápida de Errores

| Error | Causa | Acción |
| :--- | :--- | :--- |
| `Cookies have expired` / `stale` | Sesión expirada | Ejecutar `nlm login` y luego MCP `refresh_auth()` |
| `Rate limit exceeded` | Cuota rolling/semanal agotada | Revisar `nlm usage` / `usage_get()`; esperar `resets_at` |
| `RPCDriftError` | Cambio interno de RPC | Ejecutar con `--debug` y aplicar `NOTEBOOKLM_RPC_OVERRIDES` |
| `File upload path not found` | Ruta local inaccesible al servidor MCP | Usar ruta accesible en el host del servidor |

---

## 6. Referencias Detalladas

Para operaciones avanzadas (compartir, alias, perfiles/configuración, diagnóstico `nlm doctor`, batch/cross-notebook, pipelines YAML, tags, caché/seguridad de servidor largo y guías de Studio), consulta:
- **[references/advanced-operations.md](references/advanced-operations.md)**
- **[references/command_reference.md](references/command_reference.md)**
- **[references/workflows.md](references/workflows.md)**
- **[references/studio-prompting-guide.md](references/studio-prompting-guide.md)**
- **[references/studio-prompt-examples.md](references/studio-prompt-examples.md)**
- **[references/troubleshooting.md](references/troubleshooting.md)**
- **[references/remote-mcp.md](references/remote-mcp.md)**
