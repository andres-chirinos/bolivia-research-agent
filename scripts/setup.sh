#!/usr/bin/env sh
# Cross-tool installer for bolivia-research-agent across Antigravity, Claude Code,
# Gemini CLI, Cursor, OpenCode, and Codex CLI.

set -eu

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
REPO_ROOT="$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)"

TARGET="all"
WORKSPACE="${PWD}"
DRY_RUN=0

usage() {
  cat <<'EOF'
Usage: sh scripts/setup.sh [OPTIONS]

Install or preview bolivia-research-agent configuration in a target workspace
or global CLI tool config without overwriting unrelated user files.

Options:
  --target <name>     antigravity | claude | cursor | codex | opencode | gemini | all (default: all)
  --workspace <dir>   Target project workspace directory (default: current directory)
  --dry-run           Print planned actions without writing files or running installers
  --help              Show this help message
EOF
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --target)
      [ "$#" -ge 2 ] || { echo "Error: --target requires a value" >&2; exit 2; }
      TARGET="$2"
      shift 2
      ;;
    --workspace)
      [ "$#" -ge 2 ] || { echo "Error: --workspace requires a directory" >&2; exit 2; }
      WORKSPACE="$2"
      shift 2
      ;;
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    --help|-h)
      usage
      exit 0
      ;;
    *)
      echo "Error: Unknown option '$1'" >&2
      usage >&2
      exit 2
      ;;
  esac
done

case "$TARGET" in
  antigravity|claude|cursor|codex|opencode|gemini|all) ;;
  *)
    echo "Error: Invalid --target '$TARGET'" >&2
    exit 2
    ;;
esac

if [ "$DRY_RUN" -eq 0 ]; then
  mkdir -p "$WORKSPACE"
  WORKSPACE="$(CDPATH= cd -- "$WORKSPACE" && pwd)"
fi

log_step() {
  printf '%s\n' "$*"
}

merge_json_mcp() {
  dest_file="$1"
  root_key="$2"
  mode="$3"
  if [ "$DRY_RUN" -eq 1 ]; then
    log_step "[dry-run] Would configure MCP servers in $dest_file (root key: '$root_key', mode: '$mode')"
    return 0
  fi
  python3 - "$dest_file" "$REPO_ROOT" "$root_key" "$mode" <<'PY'
import json
import sys
from pathlib import Path

dest = Path(sys.argv[1])
repo = Path(sys.argv[2]).resolve()
root_key = sys.argv[3]
mode = sys.argv[4]

dest.parent.mkdir(parents=True, exist_ok=True)
data = {}
if dest.exists():
    try:
        data = json.loads(dest.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        data = {}

if mode == "opencode":
    data.setdefault("$schema", "https://opencode.ai/config.json")
    data["instructions"] = [str(repo / "AGENTS.md"), str(repo / "plugin" / "rules" / "AGENTS.md")]
    servers = data.setdefault(root_key, {})
    servers["data-shield-mcp"] = {
        "type": "local",
        "command": ["sh", str(repo / "plugin" / "scripts" / "run_data_shield_mcp.sh")],
        "enabled": True,
    }
    servers["datamesh-mcp"] = {
        "type": "local",
        "command": ["sh", str(repo / "plugin" / "scripts" / "run_datamesh_mcp.sh")],
        "environment": {"DATAMESH_CATALOGS": "https://datosbolivia.github.io/llms.txt"},
        "enabled": True,
    }
    servers["notebooklm-mcp"] = {
        "type": "local",
        "command": ["sh", str(repo / "plugin" / "scripts" / "run_notebooklm_mcp.sh")],
        "enabled": True,
    }
else:
    if mode == "gemini":
        data.setdefault("name", "bolivia-research-agent")
        data.setdefault("version", "1.3.0")
        data.setdefault("contextFileName", "GEMINI.md")
    servers = data.setdefault(root_key, {})
    servers["data-shield-mcp"] = {
        "command": "sh",
        "args": [str(repo / "plugin" / "scripts" / "run_data_shield_mcp.sh")],
    }
    servers["datamesh-mcp"] = {
        "command": "sh",
        "args": [str(repo / "plugin" / "scripts" / "run_datamesh_mcp.sh")],
        "env": {"DATAMESH_CATALOGS": "https://datosbolivia.github.io/llms.txt"},
    }
    servers["notebooklm-mcp"] = {
        "command": "sh",
        "args": [str(repo / "plugin" / "scripts" / "run_notebooklm_mcp.sh")],
    }

dest.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
PY
  log_step "[ok] Configured $dest_file"
}

copy_file_if_missing_or_update() {
  src="$1"
  dst="$2"
  if [ "$DRY_RUN" -eq 1 ]; then
    log_step "[dry-run] Would copy $src -> $dst"
    return 0
  fi
  if [ "$src" = "$dst" ]; then
    log_step "[skip] Source and destination identical: $dst"
    return 0
  fi
  mkdir -p "$(dirname -- "$dst")"
  cp "$src" "$dst"
  log_step "[ok] Copied $dst"
}

setup_antigravity() {
  log_step "== Target: Antigravity =="
  if command -v agy >/dev/null 2>&1; then
    if [ "$DRY_RUN" -eq 1 ]; then
      log_step "[dry-run] Would run: agy plugin validate '$REPO_ROOT/plugin' --strict && agy plugin install '$REPO_ROOT/plugin'"
    else
      agy plugin validate "$REPO_ROOT/plugin" --strict
      agy plugin install "$REPO_ROOT/plugin"
    fi
  else
    log_step "[info] 'agy' CLI not found on PATH; copy or link '$REPO_ROOT/plugin' into your Antigravity plugins directory."
  fi
}

setup_claude() {
  log_step "== Target: Claude Code =="
  if [ "$DRY_RUN" -eq 1 ]; then
    log_step "[dry-run] Claude marketplace/plugin root: $REPO_ROOT (.claude-plugin/plugin.json)"
  else
    log_step "[info] Register marketplace/plugin path: claude plugin install '$REPO_ROOT'"
  fi
  merge_json_mcp "$WORKSPACE/.mcp.json" "mcpServers" "standard"
  copy_file_if_missing_or_update "$REPO_ROOT/CLAUDE.md" "$WORKSPACE/CLAUDE.md"
}

setup_gemini() {
  log_step "== Target: Gemini CLI =="
  if [ "$DRY_RUN" -eq 1 ]; then
    log_step "[dry-run] Gemini extension root: $REPO_ROOT (gemini-extension.json)"
  else
    log_step "[info] Install extension via: gemini extensions link '$REPO_ROOT'"
  fi
  merge_json_mcp "$WORKSPACE/gemini-extension.json" "mcpServers" "gemini"
  copy_file_if_missing_or_update "$REPO_ROOT/GEMINI.md" "$WORKSPACE/GEMINI.md"
}

setup_cursor() {
  log_step "== Target: Cursor =="
  merge_json_mcp "$WORKSPACE/.cursor/mcp.json" "mcpServers" "standard"
  copy_file_if_missing_or_update \
    "$REPO_ROOT/.cursor/rules/bolivia-fair-research.mdc" \
    "$WORKSPACE/.cursor/rules/bolivia-fair-research.mdc"
}

setup_opencode() {
  log_step "== Target: OpenCode =="
  merge_json_mcp "$WORKSPACE/opencode.json" "mcp" "opencode"
  copy_file_if_missing_or_update "$REPO_ROOT/AGENTS.md" "$WORKSPACE/AGENTS.md"
}

setup_codex() {
  log_step "== Target: Codex CLI =="
  copy_file_if_missing_or_update "$REPO_ROOT/AGENTS.md" "$WORKSPACE/AGENTS.md"
  codex_toml="$WORKSPACE/.codex/config.toml"
  if [ "$DRY_RUN" -eq 1 ]; then
    log_step "[dry-run] Would write Codex MCP config in $codex_toml"
    return 0
  fi
  mkdir -p "$(dirname -- "$codex_toml")"
  python3 - "$REPO_ROOT/.codex/config.toml.example" "$codex_toml" "$REPO_ROOT" <<'PY'
import sys
from pathlib import Path

src = Path(sys.argv[1]).read_text(encoding="utf-8")
dst = Path(sys.argv[2])
repo = str(Path(sys.argv[3]).resolve())
dst.write_text(src.replace("<REPO_ROOT>", repo), encoding="utf-8")
PY
  log_step "[ok] Configured $codex_toml"
}

case "$TARGET" in
  antigravity) setup_antigravity ;;
  claude)      setup_claude ;;
  gemini)      setup_gemini ;;
  cursor)      setup_cursor ;;
  opencode)    setup_opencode ;;
  codex)       setup_codex ;;
  all)
    setup_antigravity
    setup_claude
    setup_gemini
    setup_cursor
    setup_opencode
    setup_codex
    ;;
esac
