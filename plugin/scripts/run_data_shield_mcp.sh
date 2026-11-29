#!/usr/bin/env sh
set -eu

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
PLUGIN_ROOT="$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)"
REPO_ROOT="$(CDPATH= cd -- "$PLUGIN_ROOT/.." && pwd)"
GIT_REF="${DATA_SHIELD_GIT_REF:-}"
GIT_SPEC="git+https://github.com/andres-chirinos/bolivia-research-agent.git${GIT_REF:+@$GIT_REF}"

find_bin() {
  name="$1"
  if command -v "$name" >/dev/null 2>&1; then
    command -v "$name"
    return 0
  fi
  for candidate in \
    "$HOME/.local/bin/$name" \
    "$HOME/.cargo/bin/$name" \
    "$HOME/.pyenv/shims/$name" \
    "$HOME/.asdf/shims/$name" \
    "/opt/homebrew/bin/$name" \
    "/home/linuxbrew/.linuxbrew/bin/$name" \
    "/usr/local/bin/$name"; do
    if [ -x "$candidate" ]; then
      printf '%s\n' "$candidate"
      return 0
    fi
  done
  return 1
}

if BIN_PATH="$(find_bin data-shield-mcp)"; then
  exec "$BIN_PATH"
fi

if UV_BIN="$(find_bin uv)"; then
  if [ -f "$REPO_ROOT/pyproject.toml" ] && [ -d "$REPO_ROOT/data_shield_mcp" ]; then
    exec "$UV_BIN" run --project "$REPO_ROOT" -m data_shield_mcp
  fi
fi

if UVX_BIN="$(find_bin uvx)"; then
  exec "$UVX_BIN" --from "$GIT_SPEC" data-shield-mcp
fi

if [ -d "$REPO_ROOT/data_shield_mcp" ]; then
  PYTHONPATH="$REPO_ROOT${PYTHONPATH:+:$PYTHONPATH}"
  export PYTHONPATH
fi

if command -v python3 >/dev/null 2>&1 && python3 -c "import data_shield_mcp" >/dev/null 2>&1; then
  exec python3 -m data_shield_mcp
fi

printf '%s\n' \
  "Error: data-shield-mcp runtime not found." \
  "Install uv (https://astral.sh/uv) and run: uv tool install '$GIT_SPEC'" \
  >&2
exit 1
