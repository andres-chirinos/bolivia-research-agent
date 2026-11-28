#!/usr/bin/env sh
set -eu

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
REPO_ROOT="$(CDPATH= cd -- "$SCRIPT_DIR/../.." && pwd)"

find_bin() {
  name="$1"
  if command -v "$name" >/dev/null 2>&1; then
    command -v "$name"
    return 0
  fi
  for candidate in "$HOME/.local/bin/$name" "$HOME/.cargo/bin/$name" "/usr/local/bin/$name"; do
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
  exec "$UVX_BIN" --from "git+https://github.com/andres-chirinos/bolivia-research-agent.git" data-shield-mcp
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
  "Install uv (https://astral.sh/uv) and run: uv tool install git+https://github.com/andres-chirinos/bolivia-research-agent.git" \
  >&2
exit 1
