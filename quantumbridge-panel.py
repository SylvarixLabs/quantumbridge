#!/usr/bin/env python3
"""Small native Qt front end for the QuantumBridge user service."""
import json
import os
from pathlib import Path
import subprocess
import sys
from PyQt6.QtCore import QProcess, QTimer
from PyQt6.QtWidgets import (QApplication, QCheckBox, QDialog, QDialogButtonBox,
                            QHBoxLayout, QLabel, QMessageBox, QPushButton,
                            QPlainTextEdit, QVBoxLayout, QWidget)

UNIT = 'quantumbridge.service'
RUNTIME = Path(os.environ.get('XDG_RUNTIME_DIR', f'/run/user/{os.getuid()}'))


class Panel(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('QuantumBridge')
        self.resize(430, 250)
        layout = QVBoxLayout(self)
        title = QLabel('JBL Quantum 950')
        font = title.font(); font.setPointSize(16); font.setBold(True); title.setFont(font)
        layout.addWidget(title)
        self.status = QLabel('Checking status…'); layout.addWidget(self.status)
        self.levels = QLabel(); layout.addWidget(self.levels)
        self.detail = QLabel(); self.detail.setWordWrap(True); layout.addWidget(self.detail)
        self.startup = QCheckBox('Start automatically when I sign in')
        self.startup.toggled.connect(self.autostart); layout.addWidget(self.startup)
        row = QHBoxLayout()
        self.toggle = QPushButton('Start'); self.toggle.clicked.connect(self.toggle_service)
        self.restart = QPushButton('Restart'); self.restart.clicked.connect(lambda: self.action('restart'))
        logs = QPushButton('View log'); logs.clicked.connect(self.view_log)
        for button in (self.toggle, self.restart, logs): row.addWidget(button)
        layout.addLayout(row)
        hint = QLabel('Use the headset disc for volume. Hold it while turning to balance Game and Chat.')
        hint.setWordWrap(True); layout.addWidget(hint)
        self.process = QProcess(self)
        self.process.finished.connect(self.finished)
        self.process.errorOccurred.connect(self.failed)
        self.active = False
        self.timer = QTimer(self); self.timer.timeout.connect(self.refresh); self.timer.start(1500)
        self.refresh()

    def refresh(self):
        if self.process.state() != QProcess.ProcessState.NotRunning:
            return
        try:
            result = subprocess.run(['systemctl', '--user', 'show', UNIT,
                                     '--property=ActiveState,MainPID,UnitFileState'],
                                    capture_output=True, text=True, timeout=2, check=True)
            properties = dict(line.split('=', 1) for line in result.stdout.splitlines() if '=' in line)
            self.active = properties.get('ActiveState') in ('active', 'activating', 'reloading')
            self.startup.blockSignals(True)
            self.startup.setChecked(properties.get('UnitFileState') == 'enabled')
            self.startup.blockSignals(False)
            state = {}
            try:
                state = json.loads((RUNTIME / 'quantumbridge-status.json').read_text())
            except (OSError, ValueError):
                pass
            current = str(state.get('pid')) == properties.get('MainPID')
            connected = self.active and current and state.get('status') == 'connected'
            self.status.setText('Connected' if connected else ('Waiting for headset' if self.active else 'Stopped'))
            if connected:
                balance = state['balance']
                game = round((100 - balance) / 2)
                self.levels.setText(f'Master volume: {state["master"]:.0f}%   ·   Game {game}% / Chat {100-game}%')
                self.detail.setText('Headset controls are ready.')
            else:
                self.levels.clear()
                self.detail.setText(('Connect the headset dongle and keep the Pro Audio profile selected.'
                                     if self.active else 'Start QuantumBridge to enable the headset controls.'))
            self.toggle.setText('Stop' if self.active else 'Start')
        except (OSError, ValueError, subprocess.SubprocessError):
            self.status.setText('Service unavailable')
            self.detail.setText('Open the log for details.')

    def action(self, *args):
        if self.process.state() != QProcess.ProcessState.NotRunning:
            return
        for widget in (self.toggle, self.restart, self.startup): widget.setEnabled(False)
        self.process.start('systemctl', ['--user', *args, UNIT])

    def toggle_service(self):
        self.action('stop' if self.active else 'start')

    def autostart(self, checked):
        self.action('enable' if checked else 'disable')

    def finished(self, code, status):
        for widget in (self.toggle, self.restart, self.startup): widget.setEnabled(True)
        if code:
            message = bytes(self.process.readAllStandardError()).decode(errors='replace').strip()
            QMessageBox.warning(self, 'QuantumBridge', message or 'The service action could not finish.')
        self.refresh()

    def failed(self, error):
        for widget in (self.toggle, self.restart, self.startup): widget.setEnabled(True)
        self.detail.setText('The service action could not start.')

    def view_log(self):
        dialog = QDialog(self); dialog.setWindowTitle('QuantumBridge log'); dialog.resize(780, 450)
        layout = QVBoxLayout(dialog); text = QPlainTextEdit(); text.setReadOnly(True)
        try:
            result = subprocess.run(['journalctl', '--user', '-u', UNIT, '-n', '80', '--no-pager'],
                                    capture_output=True, text=True, timeout=3)
            text.setPlainText(result.stdout or result.stderr)
        except (OSError, subprocess.SubprocessError) as error:
            text.setPlainText(str(error))
        layout.addWidget(text)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(dialog.reject); layout.addWidget(buttons)
        dialog.exec()


if __name__ == '__main__':
    app = QApplication(sys.argv)
    app.setApplicationName('QuantumBridge')
    panel = Panel(); panel.show()
    sys.exit(app.exec())
