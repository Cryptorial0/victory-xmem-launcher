#!/usr/bin/env python3
"""Simple PySide6 GUI launcher for VIctory-xmem."""

import os
import re
import shlex
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QProcess, QProcessEnvironment, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QFileDialog,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

REPO_DIR = Path(__file__).resolve().parent
RUN_CONF = REPO_DIR / "run.conf"


def parse_run_conf(path: Path) -> tuple[list[str], dict[str, str]]:
    """Read run.conf into raw lines and a key->value dict."""
    if not path.exists():
        return [], {}
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    values: dict[str, str] = {}
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, raw_val = stripped.split("=", 1)
        key = key.strip()
        raw_val = raw_val.strip()
        if (raw_val.startswith('"') and raw_val.endswith('"')) or (
            raw_val.startswith("'") and raw_val.endswith("'")
        ):
            raw_val = raw_val[1:-1]
        values[key] = raw_val
    return lines, values


def write_run_conf(path: Path, updates: dict[str, str | None]) -> None:
    """Update run.conf in place while preserving comments and unknown keys."""
    lines, _ = parse_run_conf(path)
    remaining = dict(updates)
    new_lines: list[str] = []

    for line in lines:
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and "=" in stripped:
            key = stripped.split("=", 1)[0].strip()
            if key in remaining:
                val = remaining.pop(key)
                if val is not None:
                    formatted = f'"{val}"' if any(c in val for c in " \t'\"") else val
                    new_lines.append(f"{key}={formatted}")
                continue
        new_lines.append(line)

    for key, val in remaining.items():
        if val is not None:
            formatted = f'"{val}"' if any(c in val for c in " \t'\"") else val
            new_lines.append(f"{key}={formatted}")

    path.write_text("\n".join(new_lines) + "\n", encoding="utf-8")


class VictoryLauncher(QMainWindow):
    """Main window for configuring and launching VIctory-xmem."""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("VIctory-xmem Launcher")
        self.resize(660, 620)
        self.proc: QProcess | None = None
        self.drpc_proc: QProcess | None = None
        bg_path = REPO_DIR / "local" / "launcher-bg.jpg"
        self._bg_pixmap = QPixmap(str(bg_path)) if bg_path.is_file() else QPixmap()

        root = QWidget()
        self.setCentralWidget(root)
        self.setStyleSheet(
            """
            QGroupBox, QLabel, QCheckBox {
                color: #f0f0f0;
                background: transparent;
            }
            QGroupBox {
                background-color: rgba(15, 15, 20, 175);
                border: 1px solid rgba(255, 255, 255, 45);
                border-radius: 6px;
                margin-top: 8px;
                padding-top: 10px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 10px;
                padding: 0 4px;
            }
            QLineEdit, QComboBox, QTextEdit, QPushButton, QProgressBar {
                background-color: rgba(20, 20, 28, 205);
                color: #f0f0f0;
                border: 1px solid rgba(255, 255, 255, 55);
                border-radius: 4px;
                padding: 3px 6px;
            }
            QPushButton:hover {
                background-color: rgba(45, 45, 65, 225);
            }
            """
        )
        layout = QVBoxLayout(root)

        # Game folder
        game_row = QHBoxLayout()
        game_row.addWidget(QLabel("Game Folder:"))
        self.game_edit = QLineEdit()
        game_row.addWidget(self.game_edit, 1)
        browse_btn = QPushButton("Browse...")
        browse_btn.clicked.connect(self.browse_game)
        game_row.addWidget(browse_btn)
        layout.addLayout(game_row)

        # Settings group
        settings_box = QGroupBox("Settings (saved to run.conf)")
        form = QFormLayout(settings_box)

        self.console_cb = QComboBox()
        self.console_cb.addItems(["series-x", "series-s"])
        form.addRow("Console:", self.console_cb)

        self.preset_cb = QComboBox()
        self.preset_cb.addItem("None (default)", "")
        for p in ["potato", "low", "medium", "high", "ultra"]:
            self.preset_cb.addItem(p, p)
        form.addRow("Preset:", self.preset_cb)

        self.output_cb = QComboBox()
        self.output_cb.addItem("Default", "")
        for res in ["1280x720", "1664x936", "1920x1080", "2560x1440", "3840x2160"]:
            self.output_cb.addItem(res, res)
        form.addRow("Output Resolution:", self.output_cb)

        self.fsr_cb = QComboBox()
        self.fsr_cb.addItem("Off (Native)", "0")
        for mode in ["quality", "balanced", "performance"]:
            self.fsr_cb.addItem(mode, mode)
        form.addRow("FSR 4:", self.fsr_cb)

        self.fps_cb = QComboBox()
        self.fps_cb.addItem("Default (title)", "")
        self.fps_cb.addItem("Unlimited (0)", "0")
        self.fps_cb.addItem("60 fps (16.667 ms)", "16.667")
        self.fps_cb.addItem("30 fps (33.333 ms)", "33.333")
        form.addRow("Frame Rate Limit:", self.fps_cb)

        self.panel_cb = QComboBox()
        self.panel_cb.addItems(["full", "compact", "fps", "off"])
        form.addRow("Stats Panel (F3):", self.panel_cb)

        checks_grid = QGridLayout()
        self.fullscreen_chk = QCheckBox("Borderless Fullscreen")
        self.rt_chk = QCheckBox("Ray Tracing")
        self.framegen_chk = QCheckBox("AMD Frame Gen")
        self.kbm_chk = QCheckBox("PC Keyboard & Mouse")
        self.dualsense_chk = QCheckBox("DualSense Features")
        self.skip_warm_chk = QCheckBox("Skip Pipeline Warming (VICTORY_WARM=0)")
        self.drpc_chk = QCheckBox("Discord Rich Presence")
        self.drpc_chk.toggled.connect(self._on_drpc_toggled)

        checks_grid.addWidget(self.fullscreen_chk, 0, 0)
        checks_grid.addWidget(self.rt_chk, 0, 1)
        checks_grid.addWidget(self.framegen_chk, 1, 0)
        checks_grid.addWidget(self.kbm_chk, 1, 1)
        checks_grid.addWidget(self.dualsense_chk, 2, 0)
        checks_grid.addWidget(self.skip_warm_chk, 2, 1)
        checks_grid.addWidget(self.drpc_chk, 3, 0)
        form.addRow(checks_grid)

        layout.addWidget(settings_box)

        # Action buttons
        btn_row = QHBoxLayout()
        self.play_btn = QPushButton("Play")
        self.play_btn.setMinimumHeight(36)
        self.play_btn.clicked.connect(lambda: self.run_action(["./run.sh", "play"]))

        self.warm_btn = QPushButton("Warm Pipelines")
        self.warm_btn.clicked.connect(lambda: self.run_action(["./run.sh", "warm"]))

        self.shaders_btn = QPushButton("Rebuild Shaders")
        self.shaders_btn.clicked.connect(lambda: self.run_action(["./run.sh", "shaders"]))

        self.update_btn = QPushButton("Update & Build")
        self.update_btn.clicked.connect(lambda: self.run_action(["./update.sh"]))

        self.save_btn = QPushButton("Save")
        self.save_btn.clicked.connect(self.save_config)

        self.stop_btn = QPushButton("Stop")
        self.stop_btn.setEnabled(False)
        self.stop_btn.clicked.connect(self.stop_process)

        for b in [
            self.play_btn,
            self.warm_btn,
            self.shaders_btn,
            self.update_btn,
            self.save_btn,
            self.stop_btn,
        ]:
            btn_row.addWidget(b)
        layout.addLayout(btn_row)

        # Progress bar
        prog_row = QHBoxLayout()
        self.status_label = QLabel("Idle")
        self.progress_bar = QProgressBar()
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        prog_row.addWidget(self.status_label)
        prog_row.addWidget(self.progress_bar, 1)
        layout.addLayout(prog_row)

        # Log output
        self.log_box = QTextEdit()
        self.log_box.setReadOnly(True)
        self.log_box.setPlaceholderText("Output will appear here...")
        layout.addWidget(self.log_box, 1)

        self.load_config()
        self._apply_icon()

    def _apply_icon(self) -> None:
        local_icon = REPO_DIR / "local" / "launcher-icon.png"
        if local_icon.is_file():
            self.setWindowIcon(QIcon(str(local_icon)))
            return
        game = self.game_edit.text().strip()
        if not game:
            return
        for name in ("xbs_logo_480.png", "xbs_logo_150.png", "xbs_logo_store.png"):
            icon_path = Path(game) / name
            if icon_path.is_file():
                self.setWindowIcon(QIcon(str(icon_path)))
                break

    def browse_game(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self, "Select Game Folder (containing game_scarlett_master.exe)"
        )
        if folder:
            self.game_edit.setText(folder)

    def load_config(self) -> None:
        _, vals = parse_run_conf(RUN_CONF)
        self.game_edit.setText(vals.get("GAME", ""))
        self._set_combo(self.console_cb, vals.get("CONSOLE", "series-x"))
        self._set_combo_data(self.preset_cb, vals.get("VICTORY_PRESET", ""))
        self._set_combo_data(self.output_cb, vals.get("VICTORY_OUTPUT", ""))
        fsr_val = vals.get("VICTORY_FSR_4K", "0") or "0"
        self._set_combo_data(self.fsr_cb, fsr_val)
        self._set_combo_data(self.fps_cb, vals.get("VICTORY_FRAME_INTERVAL_MS", ""))
        self._set_combo(self.panel_cb, vals.get("VICTORY_PANEL", "full"))

        self.fullscreen_chk.setChecked(vals.get("VICTORY_FULLSCREEN") == "1")
        self.rt_chk.setChecked(vals.get("VICTORY_BVH_BUILDER", "1") != "0")
        self.framegen_chk.setChecked(vals.get("VICTORY_FIDELITYFX_FRAMEGEN") == "1")
        self.kbm_chk.setChecked(vals.get("VICTORY_KBM_PC") == "1")
        self.dualsense_chk.setChecked(vals.get("VICTORY_DUALSENSE") == "1")
        self.skip_warm_chk.setChecked(vals.get("VICTORY_WARM") == "0")
        self.drpc_chk.setChecked(vals.get("LAUNCHER_DRPC", "1") != "0")

    def _set_combo(self, cb: QComboBox, value: str) -> None:
        idx = cb.findText(value)
        if idx >= 0:
            cb.setCurrentIndex(idx)

    def _set_combo_data(self, cb: QComboBox, value: str) -> None:
        idx = cb.findData(value)
        if idx >= 0:
            cb.setCurrentIndex(idx)

    def save_config(self) -> bool:
        game = self.game_edit.text().strip()
        if not game or not (Path(game) / "game_scarlett_master.exe").is_file():
            QMessageBox.warning(
                self,
                "Invalid Game Folder",
                "Select the folder containing game_scarlett_master.exe.",
            )
            return False

        updates: dict[str, str | None] = {
            "GAME": game,
            "CONSOLE": self.console_cb.currentText(),
            "VICTORY_PRESET": self.preset_cb.currentData() or None,
            "VICTORY_OUTPUT": self.output_cb.currentData() or None,
            "VICTORY_FSR_4K": self.fsr_cb.currentData() or "0",
            "VICTORY_FRAME_INTERVAL_MS": self.fps_cb.currentData() or None,
            "VICTORY_PANEL": self.panel_cb.currentText(),
            "VICTORY_FULLSCREEN": "1" if self.fullscreen_chk.isChecked() else None,
            "VICTORY_BVH_BUILDER": None if self.rt_chk.isChecked() else "0",
            "VICTORY_FIDELITYFX_FRAMEGEN": "1" if self.framegen_chk.isChecked() else None,
            "VICTORY_KBM_PC": "1" if self.kbm_chk.isChecked() else None,
            "VICTORY_DUALSENSE": "1" if self.dualsense_chk.isChecked() else None,
            "VICTORY_WARM": "0" if self.skip_warm_chk.isChecked() else None,
            "LAUNCHER_DRPC": "1" if self.drpc_chk.isChecked() else "0",
        }
        write_run_conf(RUN_CONF, updates)
        self.log_box.append(f"Saved {RUN_CONF}")
        return True

    def set_running(self, running: bool) -> None:
        for b in [self.play_btn, self.warm_btn, self.shaders_btn, self.update_btn]:
            b.setEnabled(not running)
        self.stop_btn.setEnabled(running)

    def run_action(self, cmd: list[str]) -> None:
        if self.proc is not None and self.proc.state() != QProcess.ProcessState.NotRunning:
            return
        if cmd[0] == "./run.sh" and not self.save_config():
            return

        self._last_cmd = cmd
        self._last_output = ""
        self.log_box.clear()
        self.log_box.append(f"$ {' '.join(shlex.quote(c) for c in cmd)}\n")
        self.set_running(True)

        action_name = cmd[1] if len(cmd) > 1 else cmd[0].lstrip("./")
        self.status_label.setText(f"Running: {action_name}")
        self.progress_bar.setRange(0, 0)

        self.proc = QProcess(self)
        env = QProcessEnvironment.systemEnvironment()
        env.insert("GIT_PAGER", "cat")
        self.proc.setProcessEnvironment(env)
        self.proc.setWorkingDirectory(str(REPO_DIR))
        self.proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.proc.readyReadStandardOutput.connect(self._on_output)
        self.proc.finished.connect(self._on_finished)
        self.proc.start(cmd[0], cmd[1:])

    def _on_output(self) -> None:
        if self.proc is None:
            return
        data = bytes(self.proc.readAllStandardOutput()).decode("utf-8", errors="replace")
        self._last_output += data
        self.log_box.moveCursor(self.log_box.textCursor().MoveOperation.End)
        self.log_box.insertPlainText(data)
        self.log_box.moveCursor(self.log_box.textCursor().MoveOperation.End)

        for line in data.splitlines():
            m_warm = re.search(r"(\d+)\s+of\s+(\d+),", line)
            if m_warm:
                cur, total = int(m_warm.group(1)), int(m_warm.group(2))
                if total > 0:
                    self.progress_bar.setRange(0, total)
                    self.progress_bar.setValue(min(cur, total))
                    self.status_label.setText(f"Warming: {cur}/{total}")
            elif "Compiling " in line:
                self.status_label.setText(line.strip()[:48])
            elif "Fetching" in line or "Updating" in line:
                self.status_label.setText("Updating from git...")

    def _on_finished(self, exit_code: int, _status: QProcess.ExitStatus) -> None:
        self.log_box.append(f"\n[Exited with code {exit_code}]")
        self.progress_bar.setRange(0, 100)
        self.progress_bar.setValue(100 if exit_code == 0 else 0)
        self.status_label.setText("Done" if exit_code == 0 else f"Failed ({exit_code})")
        self.set_running(False)

        if exit_code != 0:
            m = re.search(r"already running \((um-play-\d+\.scope)\)", self._last_output)
            if m:
                scope = m.group(1)
                reply = QMessageBox.question(
                    self,
                    "Already Running",
                    f"{scope} is still running in the background.\nStop it and launch again?",
                )
                if reply == QMessageBox.StandardButton.Yes:
                    subprocess.run(["systemctl", "--user", "stop", scope], check=False)
                    self.run_action(self._last_cmd)

    def stop_process(self) -> None:
        if self.proc is not None and self.proc.state() != QProcess.ProcessState.NotRunning:
            self.proc.terminate()
            self.log_box.append("\n[Sent SIGTERM]")
        subprocess.run(
            ["bash", "-c", "systemctl --user stop 'um-play-*.scope' 2>/dev/null || true"],
            check=False,
        )

    def _on_drpc_toggled(self, checked: bool) -> None:
        if checked:
            self._start_drpc()
        else:
            self._stop_drpc()

    def _start_drpc(self) -> None:
        drpc_script = REPO_DIR / "discord-rpc.py"
        if not drpc_script.is_file():
            return
        if self.drpc_proc is not None and self.drpc_proc.state() != QProcess.ProcessState.NotRunning:
            return
        self.drpc_proc = QProcess(self)
        self.drpc_proc.setWorkingDirectory(str(REPO_DIR))
        self.drpc_proc.start(sys.executable, [str(drpc_script)])

    def _stop_drpc(self) -> None:
        if self.drpc_proc is not None and self.drpc_proc.state() != QProcess.ProcessState.NotRunning:
            self.drpc_proc.terminate()
            self.drpc_proc.waitForFinished(1000)

    def closeEvent(self, event) -> None:  # type: ignore[override]
        self._stop_drpc()
        super().closeEvent(event)

    def paintEvent(self, event) -> None:  # type: ignore[override]
        super().paintEvent(event)
        if not self._bg_pixmap.isNull():
            painter = QPainter(self)
            scaled = self._bg_pixmap.scaled(
                self.size(),
                Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                Qt.TransformationMode.SmoothTransformation,
            )
            x = (self.width() - scaled.width()) // 2
            y = (self.height() - scaled.height()) // 2
            painter.drawPixmap(x, y, scaled)
            painter.fillRect(self.rect(), QColor(12, 12, 18, 165))


def main() -> int:
    app = QApplication(sys.argv)
    app.setDesktopFileName("victory-xmem")
    win = VictoryLauncher()
    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
