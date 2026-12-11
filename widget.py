import sys

from PySide6.QtCore import QObject, QRunnable, QSettings, Qt, QThreadPool, QTimer, Signal
from PySide6.QtWidgets import QApplication, QFrame, QLabel, QMenu, QVBoxLayout, QWidget
from PySide6.QtWidgets import QDialog
from settings import SettingsDialog
from config import CONFIG_DIR

import config
import deye_api
import startup
import logging

REFRESH_MS = 5 * 60 * 1000 

CONFIG_DIR.mkdir(parents=True, exist_ok=True)
logging.basicConfig(
    filename=CONFIG_DIR / "app.log",
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)


def _log_exception(exc_type, exc, tb):
    logging.error("Unhandled exception", exc_info=(exc_type, exc, tb))


sys.excepthook = _log_exception

class Signals(QObject):
    done = Signal(dict)
    failed = Signal(str)


class FetchJob(QRunnable):
    """Runs the network call off the UI thread so the widget never freezes."""

    def __init__(self):
        super().__init__()
        self.signals = Signals()

    def run(self):
        try:
            self.signals.done.emit(deye_api.fetch_summary())
        except Exception as e:
            self.signals.failed.emit(str(e))


class SolarWidget(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowFlags(
            Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.Tool
        )
        self.setAttribute(Qt.WA_TranslucentBackground)
        self._drag_offset = None
        self._job = None

        card = QFrame(self)
        card.setObjectName("card")
        card.setStyleSheet(
            """
            QFrame#card { background: rgba(20, 24, 32, 225); border-radius: 16px; }
            QLabel { color: white; font-size: 15px; background: transparent; }
            QLabel#status { color: #9aa4b2; font-size: 11px; }
            """
        )

        self.solar = QLabel("☀  Solar  —")
        self.load = QLabel("🏠  Load  —")
        self.battery = QLabel("🔋  Battery  —")
        self.grid = QLabel("⚡  Grid  —")
        self.status = QLabel("Loading…")
        self.status.setObjectName("status")

        inner = QVBoxLayout(card)
        inner.setContentsMargins(18, 14, 18, 14)
        inner.setSpacing(6)
        for label in (self.solar, self.load, self.battery, self.grid, self.status):
            inner.addWidget(label)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(card)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(REFRESH_MS)
        self.refresh()
        
        self.settings = QSettings("DeyeSolarFloat", "Widget")
        saved = self.settings.value("pos")
        if saved is not None:
            self.move(saved)

    # ---- data ----
    def refresh(self):
        if self._job is not None:
            return 
        self._job = FetchJob()
        self._job.signals.done.connect(self.on_data)
        self._job.signals.failed.connect(self.on_error)
        QThreadPool.globalInstance().start(self._job)

    def on_data(self, d: dict):
        flow = d["battery_flow"]  # + battery outputting, - battery charging
        if flow > 0:
            state = f"+ {flow:,.0f} W"
        elif flow < 0:
            state = f"- {-flow:,.0f} W"
        else:
            state = "idle"
        soc = "—" if d["soc"] is None else f"{d['soc']:.0f}%"
        self.battery.setText(f"🔋  Battery  {soc}  ({state})")

        color = "#ff5c5c" if flow > 0 else "#4cd964" if flow < 0 else "white"
        self.battery.setStyleSheet(f"color: {color};")

        grid = "—" if d["grid"] is None else f"{d['grid']:,.0f} W"
        self.grid.setText(f"⚡  Grid  {grid}")
        self.status.setText(f"Updated {d['updated']:%I:%M %p}")
        
        self._job = None
        self.solar.setText(f"☀  Solar  {d['solar']:,.0f} W")
        self.load.setText(f"🏠  Load  {d['load']:,.0f} W")
        
        color = "#4cd964" if flow < 0 else "#ff9f0a" if flow > 0 else "white"
        self.battery.setStyleSheet(f"color: {color};")

    def on_error(self, msg: str):
        self._job = None
        self.status.setText("Update failed, will retry")
        logging.error("Fetch failed: %s", msg)

    # ---- drag to move + right-click menu ----
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._drag_offset = e.globalPosition().toPoint() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, e):
        if self._drag_offset is not None and e.buttons() & Qt.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag_offset)

    def mouseReleaseEvent(self, e):
        self._drag_offset = None
        self.settings.setValue("pos", self.pos())

    def contextMenuEvent(self, e):
        menu = QMenu(self)
        menu.addAction("Refresh now", self.refresh)
        menu.addAction("Settings…", self.open_settings)
        autostart = menu.addAction("Start with Windows")
        autostart.setCheckable(True)
        autostart.setChecked(startup.is_enabled())
        autostart.toggled.connect(startup.set_enabled)
        menu.addAction("Sign out and quit", self.sign_out)
        menu.addAction("Quit", QApplication.quit)
        menu.exec(e.globalPos())

    def open_settings(self):
        try:
            dlg = SettingsDialog(self)
            dlg.setWindowFlag(Qt.WindowStaysOnTopHint, True)
            if dlg.exec() == QDialog.Accepted:
                self.refresh()
        except Exception:
            logging.exception("Settings dialog failed")

    def sign_out(self):
        config.clear()
        QApplication.quit()


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)  # closing a dialog must not quit the app
    if not config.is_complete(config.load()):
        if SettingsDialog().exec() != QDialog.Accepted:
            sys.exit(0)
    w = SolarWidget()
    w.show()
    sys.exit(app.exec())