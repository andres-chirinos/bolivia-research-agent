# NotebookLM (`nlm`) — Advanced Operations & Server Configuration

Detailed reference split from `SKILL.md` for sharing, aliases, CLI configuration, diagnostics, multi-notebook batching, pipelines, tags, and long-lived MCP server deployment.

---

## 8. Notebook Sharing

### MCP Tools

Use `notebook_share_status` to check, `notebook_share_public` to enable/disable public links, and `notebook_share_invite` for one collaborator. Use `notebook_share_batch` with `recipients=[{"email": "...", "role": "viewer|editor"}]` and `confirm=True` for multiple collaborators. For an invite error with provider code 7, Google denied permission but may not identify the cause. Check notebook ownership, the recipient address, and account or domain sharing restrictions. Public-link access changes who can open the notebook; offer it only when the user wants that access model. Use notebook URLs returned by the active profile's tools; do not rewrite their host to a fixed `notebooklm.google.com` or `notebook.google.com` domain.

### CLI Commands

```bash
# Check sharing status
nlm share status <nb-id>

# Enable/disable public link
nlm share public <nb-id>          # Enable
nlm share public <nb-id> --off    # Disable

# Invite collaborator
nlm share invite <nb-id> user@example.com
nlm share invite <nb-id> user@example.com --role editor
```

---

## 9. Aliases (UUID Shortcuts)

```bash
nlm alias set myproject abc123-def456...  # Create alias (auto-detects notebook/source)
nlm alias get myproject                    # Resolve to UUID
nlm alias list                             # List all aliases
nlm alias delete myproject                 # Remove alias

# Use aliases anywhere
nlm notebook get myproject
nlm source list myproject
nlm audio create myproject --confirm
```

---

## 10. Configuration

```bash
nlm config show                              # Show current config
nlm config get <key>                         # Get specific setting
nlm config set <key> <value>                 # Update setting
nlm config set output.format json            # Change default output

# For switching profiles, prefer the simpler command:
nlm login switch work                        # Switch default profile
```

**Available Settings:**

| Key | Default | Description |
| --- | --- | --- |
| `output.format` | `table` | Default output format (table, json) |
| `output.color` | `true` | Enable colored output |
| `output.short_ids` | `true` | Show shortened IDs |
| `auth.browser` | `auto` | Preferred browser for login (auto, chrome, arc, dia, comet, brave, edge, edge-beta, chromium, firefox, vivaldi, opera) |
| `auth.browser_path` | empty | Explicit Chromium-compatible executable; overrides discovery (`NLM_BROWSER_PATH` also supported) |
| `auth.default_profile` | `default` | Profile to use when `--profile` not specified |

---

## Diagnostics & Setup

```bash
nlm doctor                                   # Full diagnostic check
nlm setup                                    # Guided wizard: status, add MCP/skill, remove, copy setup
nlm setup list                               # Show MCP configuration status
nlm setup add json                           # Generate JSON directly for another client
nlm setup add claude-desktop                 # Setup detected Claude Desktop profile(s)
nlm setup add claude-desktop --profile 3p    # Select Relay AI / Claude 3P
nlm setup remove claude-desktop --profile 3p # Remove from Relay AI / Claude 3P
nlm setup add cursor                         # Setup MCP for Cursor
nlm setup remove cursor                      # Remove MCP from Cursor
```

Claude Desktop setup never creates a missing profile. If both regular and Relay AI/3P profiles exist, select one with `--profile regular|3p|both` or answer the prompt. Fully quit the selected Claude profile before setup; the CLI refuses to write while its executable is running. The wizard installs MCP configuration at app/user scope by default. GitHub Copilot uses the VS Code user profile in the wizard; the direct command without `--scope user` targets the workspace. Existing configs and skill folders are backed up before edits or removals.

---

## 11. Skill Management

```bash
nlm skill list                              # Show installation status
nlm skill update                            # Update all outdated skills
nlm skill update <tool>                     # Update specific skill (e.g., claude-code)
nlm skill install <tool>                    # Install skill
nlm skill uninstall <tool>                  # Uninstall skill
nlm skill package                           # ~/Downloads/nlm-skill.zip for Claude Desktop / claude.ai
```

**Verb-first aliases:** `nlm update skill`, `nlm list skills`, `nlm install skill`.

---

## Output Formats

| Flag | Description |
| --- | --- |
| (none) | Rich table (human-readable) |
| `--json` | JSON output (for parsing) |
| `--quiet` | IDs only (for piping) |
| `--title` | "ID: Title" format |
| `--url` | "ID: URL" format (sources only) |
| `--full` | All columns/details |

---

## 12. Batch Operations

### MCP Tools

```python
batch(action="query", query="What are the key findings?", notebook_names="AI Research, Dev Tools")
batch(action="add_source", source_url="https://example.com", tags="ai,research")
batch(action="create", titles="Project A, Project B, Project C")
batch(action="delete", notebook_names="Old Project", confirm=True)
batch(action="studio", artifact_type="audio", tags="research", confirm=True)
```

### CLI Commands

```bash
nlm batch query "What are the key takeaways?" --notebooks "id1,id2"
nlm batch query "Summarize" --tags "ai,research"      # Query by tag
nlm batch query "Summarize" --all                      # Query ALL notebooks
nlm batch add-source "https://..." --notebooks "id1,id2"
nlm batch create "Project A, Project B, Project C"     # Create multiple
nlm batch delete --notebooks "id1,id2" --confirm       # Delete multiple
nlm batch studio audio --tags "research"               # Generate across notebooks
```

---

## 13. Cross-Notebook Query

### MCP Tools

```python
cross_notebook_query(query="Compare approaches", notebook_names="Notebook A, Notebook B")
cross_notebook_query(query="Summarize", tags="ai,research")
cross_notebook_query(query="Everything", all=True)
```

### CLI Commands

```bash
nlm cross query "What features are discussed?" --notebooks "id1,id2"
nlm cross query "Compare approaches" --tags "ai,research"
nlm cross query "Summarize everything" --all
```

---

## 14. Pipelines

### MCP Tools

```python
pipeline(action="list")  # List available pipelines
pipeline(action="run", notebook_id="...", pipeline_name="ingest-and-podcast", input_url="https://...")
```

### CLI Commands

```bash
nlm pipeline list
nlm pipeline run ingest-and-podcast --notebook <id> --input-url "https://..."
nlm pipeline run research-and-report --notebook <id> --input-url "https://..."
nlm pipeline run multi-format --notebook <id>
nlm pipeline create my-pipeline --file pipeline.yaml
```

**Built-in pipelines:** `ingest-and-podcast`, `research-and-report`, `multi-format`. Custom YAML pipelines live in `~/.notebooklm-mcp-cli/pipelines/`.

---

## 15. Tags & Smart Select

### MCP Tools

```python
tag(action="add", notebook_id="...", tags="ai,research,llm")
tag(action="remove", notebook_id="...", tags="ai")
tag(action="list")
tag(action="select", query="ai research")
```

### CLI Commands

```bash
nlm tag add <notebook> --tags "ai,research,llm"
nlm tag add <notebook> --tags "ai" --title "My Notebook"
nlm tag remove <notebook> --tags "ai"
nlm tag list
nlm tag select "ai research"
```

---

## 16. Long-Lived MCP Server Configuration

### Conversation Cache Bounds

| Env var | Default | Purpose |
| --- | --- | --- |
| `NOTEBOOKLM_CONVERSATION_MAX_TURNS` | `50` | Max turns kept per conversation (FIFO-dropped) |
| `NOTEBOOKLM_CONVERSATION_MAX_CONVS` | `500` | Max distinct conversations cached (LRU-evicted) |
| `NOTEBOOKLM_CONVERSATION_MAX_CHARS_PER_TURN` | `100000` | Per-turn answer char cap |

### Server Startup Flags (`notebooklm-mcp`)

- `--stateless` / `--no-stateless` (default: `true`, env `NOTEBOOKLM_MCP_STATELESS`)
- `--transport http` / `--transport stdio` (default: `stdio`; `--transport http` requires `--port`, default `8000`)
- `--host <addr>` (default `127.0.0.1`; refuses external binds unless `NOTEBOOKLM_ALLOW_EXTERNAL_BIND=1`)

### Remote MCP Security

The server has no built-in endpoint authentication or TLS and uses one process-wide Google account. Never expose it directly to the public internet; place authentication, TLS, and network restrictions in front of remote deployments. `source_add(file)` requires a path already present on the server host.

---

## Common Patterns

```bash
# Pattern 1: Research -> Podcast Pipeline
nlm notebook create "AI Research 2026"
nlm alias set ai <notebook-id>
nlm research start "agentic AI trends" --notebook-id ai --mode deep
nlm research status ai --max-wait 900
nlm research import ai <task-id>
nlm audio create ai --format deep_dive --confirm
nlm studio status ai

# Pattern 2: Drive Document Sync
nlm source add <id> --drive 1KQH3eW0hMBp7WK... --type slides
nlm source stale <id>
nlm source list <id> --drive -S
nlm source sync <id> --confirm
```
