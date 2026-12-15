#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BAS_FILE="$SCRIPT_DIR/demo.bas"
PRG_FILE="$SCRIPT_DIR/demo.prg"
TOKENIZER="$SCRIPT_DIR/tools/bas2prg.py"

BUILD_ONLY=0
EXTRA_ARGS=()
for arg in "$@"; do
  if [[ "$arg" == "--build-only" ]]; then
    BUILD_ONLY=1
  else
    EXTRA_ARGS+=("$arg")
  fi
done

build_prg() {
  if [[ ! -f "$BAS_FILE" ]]; then
    echo "Error: $BAS_FILE not found." >&2
    exit 1
  fi

  if [[ ! -f "$PRG_FILE" || "$BAS_FILE" -nt "$PRG_FILE" ]]; then
    echo "Building $PRG_FILE from $BAS_FILE..."
    if command -v petcat >/dev/null 2>&1; then
      petcat -w2 -o "$PRG_FILE" -- "$BAS_FILE"
    elif command -v python3 >/dev/null 2>&1 && [[ -f "$TOKENIZER" ]]; then
      python3 "$TOKENIZER" "$BAS_FILE" "$PRG_FILE" --verify
    else
      echo "Error: Neither 'petcat' nor 'python3' found to build $PRG_FILE." >&2
      exit 1
    fi
  fi
}

find_vice_emulator() {
  if [[ -n "${C64_EMU:-}" ]]; then
    if [[ -x "$C64_EMU" ]]; then
      echo "$C64_EMU"
      return 0
    elif command -v "$C64_EMU" >/dev/null 2>&1; then
      command -v "$C64_EMU"
      return 0
    fi
  fi

  for bin in x64sc x64; do
    if command -v "$bin" >/dev/null 2>&1; then
      command -v "$bin"
      return 0
    fi
  done

  local candidates=(
    "/opt/homebrew/bin/x64sc"
    "/opt/homebrew/bin/x64"
    "/usr/local/bin/x64sc"
    "/usr/local/bin/x64"
    "/Applications/VICE/x64sc.app/Contents/MacOS/x64sc"
    "/Applications/x64sc.app/Contents/MacOS/x64sc"
    "/Applications/VICE/bin/x64sc"
    "/Applications/VICE/x64.app/Contents/MacOS/x64"
    "$HOME/Applications/VICE/x64sc.app/Contents/MacOS/x64sc"
    "$HOME/Applications/x64sc.app/Contents/MacOS/x64sc"
  )

  for path in "${candidates[@]}"; do
    if [[ -x "$path" ]]; then
      echo "$path"
      return 0
    fi
  done

  # Check versioned VICE folders under /Applications (e.g., /Applications/vice-arm64-gtk3-*)
  local match
  for match in /Applications/vice-*/x64sc.app/Contents/MacOS/x64sc /Applications/vice-*/bin/x64sc; do
    if [[ -x "$match" ]]; then
      echo "$match"
      return 0
    fi
  done

  return 1
}

build_prg

if [[ "$BUILD_ONLY" -eq 1 ]]; then
  echo "Build complete: $PRG_FILE"
  exit 0
fi

if EMU="$(find_vice_emulator)"; then
  echo "Launching $PRG_FILE in $EMU..."
  exec "$EMU" -pal -autostart "$PRG_FILE" ${EXTRA_ARGS[@]+"${EXTRA_ARGS[@]}"}
fi

# Fallback to macOS GUI C64 emulators if installed
if [[ -d "/Applications/VirtualC64.app" ]]; then
  echo "Launching $PRG_FILE in VirtualC64..."
  exec open -a "/Applications/VirtualC64.app" "$PRG_FILE"
fi

if [[ -d "/Applications/Denise.app" ]]; then
  echo "Launching $PRG_FILE in Denise..."
  exec open -a "/Applications/Denise.app" "$PRG_FILE"
fi

cat >&2 <<'EOF'
Error: No Commodore 64 emulator was found on this Mac.

Install VICE via Homebrew:
  brew install vice

Or download VICE for macOS from:
  https://vice-emu.sourceforge.io/

You can also point to a custom emulator binary with:
  C64_EMU=/path/to/x64sc ./launch.sh
EOF
exit 1
