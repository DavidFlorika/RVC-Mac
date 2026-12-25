"""Background work for one conversion session."""
from threading import Event
import traceback

from PySide6.QtCore import QThread, Signal

from .audio import Cancelled, render
from .i18n import ModelError
from .live import stream


class Session(QThread):
    message = Signal(str)
    details = Signal(str, int, str, str)
    levels = Signal(float, float, int, int)
    progress = Signal(int)
    error = Signal(object)

    def __init__(self, settings, tuning, route=None, source=None, destination=None):
        super().__init__()
        self.settings = settings
        self.tuning = tuning
        self.route = route
        self.source, self.destination = source, destination
        self.stop = Event()
        self.saved = False

    def run(self):
        converter = None
        try:
            from .engine import Converter, Voice
            if self.stop.is_set():
                return
            converter = Converter(Voice(**self.settings))
            self.describe(converter)
            if self.stop.is_set():
                return
            if self.route:
                def notify(text):
                    self.describe(converter)
                    self.message.emit(text)
                stream(converter, self.route, lambda: self.tuning, self.stop,
                       notify, self.levels.emit)
            else:
                self.message.emit("Converting audio…")
                render(converter, self.source, self.destination, self.tuning,
                       self.stop, lambda f: self.progress.emit(round(100 * f)))
                self.describe(converter)
                self.saved = True
        except Cancelled:
            pass
        except Exception as exc:
            traceback.print_exc()
            self.error.emit(exc.with_traceback(None) if isinstance(exc, ModelError)
                            else str(exc) or type(exc).__name__)
        finally:
            if converter:
                converter.close()

    def describe(self, converter):
        backend = "Metal" if converter.device == "mps" else "CPU"
        if converter.fallback:
            backend = "CPU fallback"
        pitch = "RMVPE" if converter.pitch else "No pitch control"
        self.details.emit(converter.version, converter.rate//1000, pitch, backend)
