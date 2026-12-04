#!/usr/bin/env bash
set -euo pipefail

REPO_RAW="https://raw.githubusercontent.com/Cryptorial0/victory-xmem-launcher/main"
XMEM_REPO="https://github.com/lobomfz/VIctory-xmem.git"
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

if [ -z "$TARGET_DIR" ]; then
  DEFAULT_DIR="$HOME/Documents/GitHub/VIctory-xmem"
  if [ -t 0 ] || [ -e /dev/tty ]; then
    read -r -p "VIctory-xmem not found. Install path [$DEFAULT_DIR]: " TARGET_DIR </dev/tty || true
  fi
  TARGET_DIR="${TARGET_DIR:-$DEFAULT_DIR}"
  TARGET_DIR="${TARGET_DIR/#\~/$HOME}"
fi

# Install dependencies if VIctory-xmem needs to be cloned/built or PySide6 is missing
install_arch_deps() {
  sudo pacman -S --needed --noconfirm \
    git curl unzip tar xz python pkgconf ninja meson glslang \
    clang lld llvm mingw-w64-gcc mingw-w64-binutils rustup \
    make flex bison libdrm libxcb libxrandr libxshmfence \
    wayland wayland-protocols python-pyside6
  if ! rustup show active-toolchain >/dev/null 2>&1; then
    rustup default stable
  fi
}

if [ ! -f "$TARGET_DIR/run.sh" ]; then
  echo "Cloning VIctory-xmem into $TARGET_DIR..."
  mkdir -p "$(dirname "$TARGET_DIR")"
  if command -v pacman >/dev/null 2>&1; then
    install_arch_deps
  fi
  git clone "$XMEM_REPO" "$TARGET_DIR"
fi

TARGET_DIR="$(cd "$TARGET_DIR" && pwd)"

if [ ! -f "$TARGET_DIR/target/x86_64-pc-windows-msvc/release/victory.exe" ]; then
  echo "Building VIctory-xmem (this will take a few minutes)..."
  (
    cd "$TARGET_DIR"
    ./setup.sh
    ./setup.sh fsr4 || true
  )
fi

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
