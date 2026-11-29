#!/usr/bin/env sh
set -eu

export DATAMESH_CATALOGS="${DATAMESH_CATALOGS:-https://datosbolivia.github.io/llms.txt}"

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

if BIN_PATH="$(find_bin datamesh)"; then
  exec "$BIN_PATH" mcp-serve
fi

if UVX_BIN="$(find_bin uvx)"; then
  exec "$UVX_BIN" --from "git+https://github.com/datosbolivia/datamesh.git#subdirectory=bindings/python" datamesh mcp-serve
fi

if command -v python3 >/dev/null 2>&1 && python3 -c "import datamesh" >/dev/null 2>&1; then
  exec python3 -m datamesh.cli mcp-serve
fi

printf '%s\n' \
  "Error: datamesh CLI/SDK not found." \
  "Install with: uv tool install 'git+https://github.com/datosbolivia/datamesh.git#subdirectory=bindings/python'" \
  "Or in your workspace: uv add 'git+https://github.com/datosbolivia/datamesh.git#subdirectory=bindings/python'" \
  >&2
exit 1
