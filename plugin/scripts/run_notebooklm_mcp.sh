#!/usr/bin/env sh
set -eu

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

if BIN_PATH="$(find_bin notebooklm-mcp)"; then
  exec "$BIN_PATH" --transport stdio
fi

if UVX_BIN="$(find_bin uvx)"; then
  exec "$UVX_BIN" --from notebooklm-mcp-cli notebooklm-mcp --transport stdio
fi

printf '%s\n' \
  "Error: notebooklm-mcp not found." \
  "Install with: uv tool install notebooklm-mcp-cli" \
  >&2
exit 1
