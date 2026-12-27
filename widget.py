import logging
import sys
from datetime import datetime, timedelta
from logging.handlers import RotatingFileHandler
from pathlib import Path

from PySide6.QtCore import QObject, QRunnable, QSettings, Qt, QThreadPool, QTimer, Signal
from PySide6.QtGui import QActionGroup, QGuiApplication, QIcon
from PySide6.QtNetwork import QAbstractSocket, QLocalServer, QLocalSocket
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QFrame,
    QGraphicsOpacityEffect,
    QLabel,
    QMenu,
    QMessageBox,
    QStyle,
    QSystemTrayIcon,
    QVBoxLayout,
    QWidget,
)

import config
import deye_api
import startup
from settings import SettingsDialog

__version__ = "1.1.1"
APP_NAME = "Deye SolarFloat"
ICON_PATH = "assets/icon.ico"  # change this if your icon file lives elsewhere

SERVER_NAME = "DeyeSolarFloat-single-instance"
INTERVAL_CHOICES = (1, 2, 5, 10)  # minutes
DEFAULT_INTERVAL = 5
STALE_AFTER = timedelta(minutes=15)  # Deye's cloud normally updates every 3-5 minutes
RETRY_SECONDS = (15, 30, 60, 120)  # quick retries after a failed fetch (e.g. no network at login)

# ---- logging (the packaged app has no console, so errors go to a file) ----
config.CONFIG_DIR.mkdir(parents=True, exist_ok=True)
_handler = RotatingFileHandler(
    config.CONFIG_DIR / "app.log", maxBytes=512_000, backupCount=2, encoding="utf-8"
)
_handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
logging.basicConfig(level=logging.INFO, handlers=[_handler])


def _log_exception(exc_type, exc, tb):
    logging.error("Unhandled exception", exc_info=(exc_type, exc, tb))


sys.excepthook = _log_exception


def resource_path(rel: str) -> str:
    """Find bundled files both when running from source and inside the PyInstaller exe."""
    base = getattr(sys, "_MEIPASS", Path(__file__).parent)
    return str(Path(base) / rel)


# ---- single-instance guard ----
def already_running() -> bool:
    """If another copy is running, ask it to show itself and report True."""
    sock = QLocalSocket()
    sock.connectToServer(SERVER_NAME)
    if sock.waitForConnected(300):
        sock.write(b"show")
        sock.flush()
        sock.waitForBytesWritten(300)
        sock.disconnectFromServer()
        return True
    return False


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
        self.setWindowTitle(APP_NAME)  # shown in Alt+Tab and on the taskbar
        self.settings = QSettings("DeyeSolarFloat", "Widget")
        self._drag_offset = None
        self._job = None
        self._settings_open = False
        self.last_data = None   # last good reading
        self.last_error = None  # message from the latest failed fetch, None when healthy
        self.fail_count = 0

        self.always_on_top = self.settings.value("always_on_top", True, type=bool)
        self.interval_min = self.settings.value("refresh_minutes", DEFAULT_INTERVAL, type=int)
        if self.interval_min not in INTERVAL_CHOICES:
            self.interval_min = DEFAULT_INTERVAL

        self._apply_flags()
        self.setAttribute(Qt.WA_TranslucentBackground)

        # ---- UI ----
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

        # the four value lines live in one container so they can be dimmed together
        self.values = QWidget()
        value_layout = QVBoxLayout(self.values)
        value_layout.setContentsMargins(0, 0, 0, 0)
        value_layout.setSpacing(6)
        for label in (self.solar, self.load, self.battery, self.grid):
            value_layout.addWidget(label)
        self.dim = QGraphicsOpacityEffect(self.values)
        self.dim.setOpacity(1.0)
        self.values.setGraphicsEffect(self.dim)

        inner = QVBoxLayout(card)
        inner.setContentsMargins(18, 14, 18, 14)
        inner.setSpacing(6)
        inner.addWidget(self.values)
        inner.addWidget(self.status)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(card)

        # ---- menu + tray ----
        self.tray = None
        self.menu = self._build_menu()
        self._build_tray()

        # ---- timers ----
        self.timer = QTimer(self)  # regular refresh
        self.timer.timeout.connect(self.refresh)
        self.timer.start(self.interval_min * 60_000)

        self.retry_timer = QTimer(self)  # quick retries after a failure
        self.retry_timer.setSingleShot(True)
        self.retry_timer.timeout.connect(self.refresh)

        self.tick = QTimer(self)  # keeps "x min ago" and the stale state current
        self.tick.timeout.connect(self.update_status)
        self.tick.start(15_000)

        saved = self.settings.value("pos")
        if saved is not None:
            self.move(saved)
        self.refresh()

    # ---- window behaviour ----
    def _apply_flags(self):
        flags = Qt.Window | Qt.FramelessWindowHint  # no Qt.Tool, so it shows in Alt+Tab
        if self.always_on_top:
            flags |= Qt.WindowStaysOnTopHint
        self.setWindowFlags(flags)

    def show_widget(self):
        self.showNormal()  # also restores it if it was minimized from the taskbar
        self._ensure_on_screen()
        self.raise_()
        self.activateWindow()

    def toggle_visibility(self):
        if self.isVisible():
            self.hide()
        else:
            self.show_widget()

    def _ensure_on_screen(self):
        """If the saved position is off every screen (monitor changed), bring it back."""
        geo = self.frameGeometry()
        for screen in QApplication.screens():
            if not screen.availableGeometry().intersected(geo).isEmpty():
                return
        area = QApplication.primaryScreen().availableGeometry()
        self.move(area.right() - self.width() - 24, area.top() + 24)
        logging.info("Saved position was off-screen; moved to the primary screen")

    def set_always_on_top(self, enabled: bool):
        self.always_on_top = bool(enabled)
        self.settings.setValue("always_on_top", self.always_on_top)
        was_visible = self.isVisible()
        pos = self.pos()
        self._apply_flags()  # changing window flags hides the window
        self.move(pos)
        if was_visible:
            self.show_widget()

    # ---- menu + tray ----
    def _build_menu(self) -> QMenu:
        menu = QMenu()
        self.act_visibility = menu.addAction("Hide widget")
        self.act_visibility.triggered.connect(self.toggle_visibility)
        menu.addAction("Refresh now", self.refresh)
        menu.addSeparator()

        self.act_top = menu.addAction("Always on top")
        self.act_top.setCheckable(True)
        self.act_top.triggered.connect(self.set_always_on_top)

        interval_menu = menu.addMenu("Refresh every")
        group = QActionGroup(interval_menu)
        group.setExclusive(True)
        self.interval_actions = {}
        for minutes in INTERVAL_CHOICES:
            label = "1 minute" if minutes == 1 else f"{minutes} minutes"
            act = interval_menu.addAction(label)
            act.setCheckable(True)
            group.addAction(act)
            act.triggered.connect(lambda checked=False, m=minutes: self.set_interval(m))
            self.interval_actions[minutes] = act

        menu.addSeparator()
        menu.addAction("Settings…", self.open_settings)
        self.act_startup = menu.addAction("Start with Windows")
        self.act_startup.setCheckable(True)
        self.act_startup.triggered.connect(self.set_startup)
        menu.addSeparator()
        menu.addAction("Sign out and quit", self.sign_out)
        menu.addAction("Quit", self.quit_app)

        menu.aboutToShow.connect(self._sync_menu)
        return menu

    def _sync_menu(self):
        self.act_visibility.setText("Hide widget" if self.isVisible() else "Show widget")
        self.act_visibility.setVisible(self.tray is not None)  # never hide without a way back
        self.act_top.setChecked(self.always_on_top)
        try:
            self.act_startup.setChecked(startup.is_enabled())
        except Exception:
            logging.exception("Could not read the startup setting")
        self.interval_actions[self.interval_min].setChecked(True)

    def _build_tray(self):
        if not QSystemTrayIcon.isSystemTrayAvailable():
            logging.warning("System tray not available")
            return
        icon = QApplication.windowIcon()
        if icon.isNull():
            icon = self.style().standardIcon(QStyle.SP_ComputerIcon)
        self.tray = QSystemTrayIcon(icon, self)
        self.tray.setToolTip(f"{APP_NAME} v{__version__}")
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    def _on_tray_activated(self, reason):
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.show_widget()

    def set_interval(self, minutes: int):
        self.interval_min = minutes
        self.settings.setValue("refresh_minutes", minutes)
        self.timer.start(minutes * 60_000)
        logging.info("Refresh interval set to %s min", minutes)

    def set_startup(self, enabled: bool):
        try:
            startup.set_enabled(bool(enabled))
        except Exception:
            logging.exception("Could not change the startup setting")
            QMessageBox.warning(None, APP_NAME, "Could not change the Start with Windows setting.")

    def open_settings(self):
        if self._settings_open:
            return
        self._settings_open = True
        try:
            dlg = SettingsDialog()
            dlg.setWindowFlag(Qt.WindowStaysOnTopHint, True)
            if dlg.exec() == QDialog.Accepted:
                self.refresh()
        except Exception as e:
            logging.exception("Settings dialog failed")
            QMessageBox.warning(
                None,
                APP_NAME,
                f"Could not open Settings:\n{e}\n\nDetails were saved to:\n{config.CONFIG_DIR / 'app.log'}",
            )
        finally:
            self._settings_open = False

    def sign_out(self):
        config.clear()
        self.quit_app()

    def quit_app(self):
        if self.tray is not None:
            self.tray.hide()
        QApplication.quit()

    # ---- data ----
    def refresh(self):
        if self._job is not None:
            return  # a fetch is already running
        self.retry_timer.stop()
        self._job = FetchJob()
        self._job.signals.done.connect(self.on_data)
        self._job.signals.failed.connect(self.on_error)
        QThreadPool.globalInstance().start(self._job)

    def on_data(self, d: dict):
        self._job = None
        self.fail_count = 0
        self.last_error = None
        self.last_data = d
        self.retry_timer.stop()

        self.solar.setText(f"☀  Solar  {d['solar']:,.0f} W")
        self.load.setText(f"🏠  Load  {d['load']:,.0f} W")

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
        self.update_status()

    def on_error(self, msg: str):
        self._job = None
        self.fail_count += 1
        self.last_error = msg
        logging.error("Fetch failed (%s in a row): %s", self.fail_count, msg)
        if self.fail_count <= len(RETRY_SECONDS):
            # retry soon instead of waiting a full interval (e.g. network not up yet at login)
            self.retry_timer.start(RETRY_SECONDS[self.fail_count - 1] * 1000)
        self.update_status()

    # ---- status line + stale/offline look ----
    @staticmethod
    def _ago(age: timedelta) -> str:
        minutes = int(age.total_seconds() // 60)
        return f"{minutes} min ago" if minutes < 60 else f"{minutes // 60} h ago"

    def update_status(self):
        d = self.last_data
        offline = self.last_error is not None
        warn, normal = "#ff9f0a", "#9aa4b2"

        if d is None:
            text = "Offline · retrying…" if offline else "Loading…"
            color = warn if offline else normal
            opacity = 0.45 if offline else 1.0
        else:
            age = datetime.now() - d["updated"]
            stale = age > STALE_AFTER
            text = f"Updated {d['updated']:%I:%M %p}"
            if age >= timedelta(minutes=2):
                text += f" · {self._ago(age)}"
            if offline:
                text, color = f"Offline · {text}", warn
            elif stale:
                text, color = f"Stale · {text}", warn
            else:
                color = normal
            opacity = 0.45 if (offline or stale) else 1.0

        self.status.setText(text)
        self.status.setStyleSheet(f"color: {color};")
        self.status.setToolTip(self.last_error or "")
        self.dim.setOpacity(opacity)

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

    def closeEvent(self, e):
        if QGuiApplication.isSavingSession():  # Windows is shutting down or signing out
            e.accept()
            return
        # Alt+F4 or "Close window" on the taskbar: hide to the tray instead of exiting
        if self.tray is not None:
            e.ignore()
            self.hide()
        else:
            self.quit_app()

    def contextMenuEvent(self, e):
        self.menu.exec(e.globalPos())


if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)  # closing a dialog must not quit the app
    app.setApplicationName(APP_NAME)
    app.setWindowIcon(QIcon(resource_path(ICON_PATH)))

    logging.info("Starting %s v%s (frozen=%s)", APP_NAME, __version__, getattr(sys, "frozen", False))

    if already_running():
        logging.info("Another instance is already running; exiting")
        sys.exit(0)

    server = QLocalServer()
    if not server.listen(SERVER_NAME):
        if server.serverError() == QAbstractSocket.SocketError.AddressInUseError:
            logging.info("Another instance won the start-up race; exiting")
            sys.exit(0)
        logging.warning("Single-instance guard unavailable: %s", server.errorString())

    if not config.is_complete(config.load()):
        if SettingsDialog().exec() != QDialog.Accepted:
            sys.exit(0)

    w = SolarWidget()

    def _on_second_launch():
        conn = server.nextPendingConnection()
        if conn is not None:
            conn.disconnectFromServer()
        w.show_widget()

    server.newConnection.connect(_on_second_launch)
    app.aboutToQuit.connect(lambda: w.tray.hide() if w.tray is not None else None)

    w.show_widget()
    sys.exit(app.exec())
