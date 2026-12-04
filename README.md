# victory-xmem-launcher

Simple PySide6 GUI launcher for [VIctory-xmem](https://github.com/lobomfz/VIctory-xmem).

## Install

Run from anywhere (auto-detects `~/Documents/GitHub/VIctory-xmem` or prompts for the path):

```sh
curl -fsSL https://raw.githubusercontent.com/YOUR_USERNAME/victory-xmem-launcher/main/install.sh | bash
```

Or pass your `VIctory-xmem` path directly:

```sh
curl -fsSL https://raw.githubusercontent.com/YOUR_USERNAME/victory-xmem-launcher/main/install.sh | bash -s -- /path/to/VIctory-xmem
```

## Optional custom icon and background

Place your own images in `VIctory-xmem/local/`:
- `local/launcher-icon.png` (falls back to the game's `xbs_logo_480.png`)
- `local/launcher-bg.jpg`
