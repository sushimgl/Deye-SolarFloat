from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import (
    QApplication, QComboBox, QDialog, QDialogButtonBox, QFormLayout,
    QLabel, QLineEdit, QPushButton, QVBoxLayout,
)

import config
import deye_api

PORTAL_URL = "https://developer.deyecloud.com/"
DEFAULT_BASE_URL = "https://eu1-developer.deyecloud.com/v1.0"


DIALOG_STYLE = """
QDialog { background: #141820; }
QLabel { color: #e6e9ef; font-size: 13px; }
QLineEdit, QComboBox {
    background: #1e2430; color: #ffffff; border: 1px solid #3a4252;
    border-radius: 6px; padding: 6px; selection-background-color: #3b82f6;
}
QLineEdit:focus, QComboBox:focus { border: 1px solid #3b82f6; }
QComboBox QAbstractItemView {
    background: #1e2430; color: #ffffff; selection-background-color: #3b82f6;
}
QPushButton {
    background: #2b3446; color: #ffffff; border: 1px solid #3a4252;
    border-radius: 6px; padding: 6px 14px;
}
QPushButton:hover { background: #36415a; }
QPushButton:disabled { color: #7d8797; background: #202636; }
"""

class SettingsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        
        self.setStyleSheet(DIALOG_STYLE)
        palette = self.palette()
        palette.setColor(QPalette.Link, QColor("#6cb6ff"))  # readable link colour
        self.setPalette(palette)
        
        
        self.setWindowTitle("Deye SolarFloat - Sign in")
        self.setMinimumWidth(440)
        cfg = config.load()

        self.base_url = QLineEdit(cfg.get("base_url", DEFAULT_BASE_URL))
        self.app_id = QLineEdit(cfg.get("app_id", ""))
        self.app_secret = QLineEdit(cfg.get("app_secret", ""))
        self.app_secret.setEchoMode(QLineEdit.Password)
        self.email = QLineEdit(cfg.get("email", ""))
        self.password = QLineEdit(cfg.get("password", ""))
        self.password.setEchoMode(QLineEdit.Password)
        self.station = QComboBox()
        if cfg.get("station_id"):
            self.station.addItem(f"Station {cfg['station_id']}", cfg["station_id"])

        help_text = QLabel(
            f'Need an AppID and AppSecret? '
            f'<a href="{PORTAL_URL}">Create a free app on the Deye developer portal</a> '
            f'(tick Station Monitoring and Device Monitoring).'
        )
        help_text.setOpenExternalLinks(True)
        help_text.setWordWrap(True)

        form = QFormLayout()
        form.addRow("Base URL", self.base_url)
        form.addRow("AppID", self.app_id)
        form.addRow("AppSecret", self.app_secret)
        form.addRow("Deye email", self.email)
        form.addRow("Deye password", self.password)

        connect_btn = QPushButton("Connect and load stations")
        connect_btn.clicked.connect(self.connect_account)
        self.status = QLabel("")
        self.status.setWordWrap(True)

        self.buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        self.buttons.accepted.connect(self.save)
        self.buttons.rejected.connect(self.reject)
        self.buttons.button(QDialogButtonBox.Save).setEnabled(self.station.count() > 0)

        layout = QVBoxLayout(self)
        layout.addWidget(help_text)
        layout.addLayout(form)
        layout.addWidget(connect_btn)
        layout.addWidget(self.status)
        layout.addWidget(QLabel("Station"))
        layout.addWidget(self.station)
        layout.addWidget(self.buttons)

    def _values(self) -> dict:
        return {
            "base_url": self.base_url.text().strip(),
            "app_id": self.app_id.text().strip(),
            "app_secret": self.app_secret.text().strip(),
            "email": self.email.text().strip(),
            "password": self.password.text(),
        }

    def connect_account(self):
        cfg = self._values()
        if not all(cfg.values()):
            self.status.setText("Please fill in every field.")
            return
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            stations = deye_api.list_stations(cfg)
        except Exception as e:
            self.status.setStyleSheet("color: #ff6b6b;")
            self.status.setText(f"Could not connect: {e}")
            return
        finally:
            QApplication.restoreOverrideCursor()

        self.station.clear()
        for s in stations:
            self.station.addItem(f"{s['name']} ({s['id']})", s["id"])
        ok = self.station.count() > 0
        self.status.setStyleSheet("color: #4cd964;" if ok else "color: #ff6b6b;")
        self.status.setText("Connected." if ok else "Connected, but no stations were found.")
        self.buttons.button(QDialogButtonBox.Save).setEnabled(ok)

    def save(self):
        cfg = self._values()
        cfg["station_id"] = self.station.currentData()
        config.save(cfg)
        deye_api.reset()
        self.accept()