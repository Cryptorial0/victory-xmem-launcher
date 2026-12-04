#!/usr/bin/env bash
set -euo pipefail

REPO_RAW="https://raw.githubusercontent.com/Cryptorial0/victory-xmem-launcher/main"
TARGET_DIR="${1:-}"

if [ -z "$TARGET_DIR" ]; then
  if [ -f "./run.sh" ] && [ -f "./run.conf.default" ]; then
    TARGET_DIR="$(pwd)"
  else
    for candidate in "$HOME/Documents/GitHub/VIctory-xmem" "$HOME/Projects/VIctory-xmem" "$HOME/VIctory-xmem"; do
      if [ -f "$candidate/run.sh" ]; then
        TARGET_DIR="$candidate"
        break
      fi
    done
  fi
fi

if [ -z "$TARGET_DIR" ] || [ ! -f "$TARGET_DIR/run.sh" ]; then
  read -r -p "Path to your VIctory-xmem folder: " TARGET_DIR
  TARGET_DIR="${TARGET_DIR/#\~/$HOME}"
fi

if [ ! -f "$TARGET_DIR/run.sh" ]; then
  echo "Error: run.sh not found in '$TARGET_DIR'" >&2
  exit 1
fi

TARGET_DIR="$(cd "$TARGET_DIR" && pwd)"

if ! python3 -c "import PySide6" 2>/dev/null; then
  echo "Installing PySide6..."
  if command -v pacman >/dev/null 2>&1; then
    sudo pacman -S --needed --noconfirm python-pyside6
  elif command -v apt-get >/dev/null 2>&1; then
    sudo apt-get update && sudo apt-get install -y python3-pyside6
  elif command -v dnf >/dev/null 2>&1; then
    sudo dnf install -y python3-pyside6
  else
    python3 -m pip install --user PySide6
  fi
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" 2>/dev/null && pwd || true)"
if [ -n "$SCRIPT_DIR" ] && [ -f "$SCRIPT_DIR/victory-launcher.py" ]; then
  cp "$SCRIPT_DIR/victory-launcher.py" "$TARGET_DIR/victory-launcher.py"
  [ -f "$SCRIPT_DIR/discord-rpc.py" ] && cp "$SCRIPT_DIR/discord-rpc.py" "$TARGET_DIR/discord-rpc.py"
else
  curl -fsSL "$REPO_RAW/victory-launcher.py" -o "$TARGET_DIR/victory-launcher.py"
  curl -fsSL "$REPO_RAW/discord-rpc.py" -o "$TARGET_DIR/discord-rpc.py"
fi
chmod +x "$TARGET_DIR/victory-launcher.py" "$TARGET_DIR/discord-rpc.py"

mkdir -p "$HOME/.local/share/applications"
cat > "$HOME/.local/share/applications/victory-xmem.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=VIctory-xmem Launcher
Comment=Configure and launch VIctory-xmem
Exec=python3 "$TARGET_DIR/victory-launcher.py"
Path=$TARGET_DIR
Terminal=false
Categories=Game;
EOF

update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
kbuildsycoca6 --noincremental 2>/dev/null || true

echo "Installed to $TARGET_DIR/victory-launcher.py"
echo "Run it with: python3 \"$TARGET_DIR/victory-launcher.py\" or from your app menu."
