# victory-xmem-launcher

Simple PySide6 GUI launcher for [VIctory-xmem](https://github.com/lobomfz/VIctory-xmem), with built-in Discord Rich Presence (`discord-rpc.py`).

## Install

Run from anywhere. If `VIctory-xmem` is already cloned, it installs the GUI launcher into it. If `VIctory-xmem` is not present, it clones and builds it first (installs Arch/CachyOS build deps, runs `./setup.sh` and `./setup.sh fsr4`, then installs the launcher):

```sh
curl -fsSL https://raw.githubusercontent.com/Cryptorial0/victory-xmem-launcher/main/install.sh | bash
```

Or pass a specific `VIctory-xmem` path:

```sh
curl -fsSL https://raw.githubusercontent.com/Cryptorial0/victory-xmem-launcher/main/install.sh | bash -s -- /path/to/VIctory-xmem
```

## Optional custom icon and background

Place your own images in `VIctory-xmem/local/`:
- `local/launcher-icon.png` (falls back to the game's `xbs_logo_480.png`)
- `local/launcher-bg.jpg`
