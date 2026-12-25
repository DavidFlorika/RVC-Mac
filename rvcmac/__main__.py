"""Desktop entry point. No network access or microphone stream on startup."""
from functools import partial
from pathlib import Path
import sys

from PySide6.QtCore import Qt, QSettings, QSize, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication, QButtonGroup, QComboBox, QFileDialog, QFrame, QHBoxLayout,
    QMainWindow, QMessageBox, QProgressBar, QPushButton, QSizePolicy, QSpinBox,
    QStackedWidget, QVBoxLayout, QWidget,
)
import numpy as np
import sounddevice as sd
import soundfile as sf

from .audio import Tuning
from .i18n import LANGUAGES, Translations
from .jobs import Session
from .live import Route
from .widgets import STYLE, Control, Meter, Picker, Waveform, icon, label, row

AUDIO = (".wav", ".aiff", ".aif", ".flac", ".ogg", ".mp3")


class Combo(QComboBox):
    def paintEvent(self, event):
        super().paintEvent(event)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(QPen(QColor("#afafc8"), 1.6, Qt.SolidLine, Qt.RoundCap))
        x, y = self.width()-18, self.height()//2
        painter.drawLine(x-4, y-2, x, y+2)
        painter.drawLine(x, y+2, x+4, y-2)
        painter.end()


def panel():
    widget = QFrame()
    widget.setObjectName("panel")
    layout = QVBoxLayout(widget)
    layout.setContentsMargins(22, 21, 22, 21)
    layout.setSpacing(12)
    return widget, layout


def device_options(direction):
    try:
        devices = sd.query_devices()
        default = sd.default.device[0 if direction == "input" else 1]
    except (sd.PortAudioError, OSError):
        return []
    choices = [(d["name"], d["index"]) for d in devices if d[f"max_{direction}_channels"]]
    return sorted(choices, key=lambda choice: choice[1] != default)


class Window(QMainWindow):
    def __init__(self, settings=None):
        super().__init__()
        self.settings = settings if settings is not None else QSettings("RVC Mac", "RVC Mac")
        self.ui = Translations(self.settings.value("language", "en"))
        self.setWindowTitle("RVC Mac")
        self.setAcceptDrops(True)
        self.resize(890, 680)
        self.setMinimumWidth(790)
        self.session = self.saved = None
        self.closing = False
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(26, 20, 26, 23)
        layout.setSpacing(17)
        logo = label("")
        logo.setPixmap(icon("wave", "#87ebd5").pixmap(QSize(34, 34)))
        self.backend = self.combo("Compute device", [("Automatic", "auto"), ("Metal", "mps"), ("CPU", "cpu")])
        self.backend.setFixedWidth(140)
        self.ui.bind(partial(self.backend.setItemText, 0), "Automatic")
        self.ui.bind(self.backend.setToolTip, "Automatic tries Apple Metal first and can retry on CPU.")
        self.language = self.combo("Language", LANGUAGES)
        self.language.setFixedWidth(126)
        self.language.setCurrentIndex(self.language.findData(self.ui.code))
        self.language.currentIndexChanged.connect(self.change_language)
        layout.addLayout(row(logo, self.label("RVC Mac", "brand"), None,
                             self.label("Compute", "small"), self.backend,
                             self.label("Language", "small"), self.language))

        body = QHBoxLayout()
        body.setSpacing(16)
        body.addWidget(self.voice_panel(), 1)
        body.addWidget(self.mode_panel(), 1)
        layout.addLayout(body, 1)

        self.status = self.label("Choose an RVC voice model to begin.")
        self.status.setWordWrap(True)
        self.status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        self.progress.setTextVisible(False)
        self.progress.setFixedHeight(6)
        self.progress.hide()
        self.detail = self.label("Processing stays on this Mac.", "small")
        self.action = QPushButton()
        self.action.setMinimumWidth(182)
        self.action.clicked.connect(self.perform)
        footer = QHBoxLayout()
        messages = QVBoxLayout()
        messages.setSpacing(5)
        messages.addWidget(self.status)
        messages.addWidget(self.detail)
        messages.addWidget(self.progress)
        footer.addLayout(messages, 1)
        footer.addSpacing(18)
        footer.addWidget(self.action)
        layout.addLayout(footer)
        self.refresh()

    def change_language(self):
        code = self.language.currentData()
        self.ui.switch(code)
        self.settings.setValue("language", code)
        self.settings.sync()

    def label(self, source, style=""):
        widget = label("", style)
        self.ui.bind(widget.setText, source)
        return widget

    def combo(self, name, options=()):
        box = Combo()
        self.ui.bind(box.setAccessibleName, name)
        box.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        box.setMinimumContentsLength(6)
        box.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        for title, value in options:
            box.addItem(title, value)
        return box

    def section(self, layout, title, widget):
        group = QVBoxLayout()
        group.setSpacing(6)
        group.addWidget(self.label(title, "small"))
        group.addWidget(widget)
        layout.addLayout(group)

    def voice_panel(self):
        widget, layout = panel()
        self.speaker = QSpinBox()
        self.ui.bind(self.speaker.setAccessibleName, "Speaker ID")
        self.speaker.setRange(0, 65535)
        self.speaker.setFixedWidth(87)
        self.ui.bind(self.speaker.setToolTip, "Use 0 for a single-speaker voice.")
        layout.addLayout(row(self.label("Voice", "heading"), None, self.label("Speaker ID", "small"), self.speaker))
        self.model = Picker(self.ui, "Choose model (.pth)…")
        self.model.clicked.connect(lambda: self.choose(".pth"))
        self.section(layout, "RVC model", self.model)
        self.index = Picker(self.ui, "Choose index (.index)…")
        self.index.clicked.connect(lambda: self.choose(".index"))
        self.clear = QPushButton()
        self.ui.bind(self.clear.setText, "Clear")
        self.clear.setFixedWidth(71)
        self.clear.clicked.connect(lambda: self.select_index(None))
        group = QVBoxLayout()
        group.setSpacing(6)
        group.addWidget(self.label("Retrieval index  ·  Optional", "small"))
        group.addLayout(row(self.index, self.clear))
        layout.addLayout(group)
        layout.addSpacing(5)
        self.pitch = Control(self.ui, "Pitch", -24, 24, 0, " st")
        self.blend = Control(self.ui, "Index mix", 0, 100, 50, "%")
        self.gain = Control(self.ui, "Output gain", -24, 12, 0, " dB")
        for control in (self.pitch, self.blend, self.gain):
            layout.addStretch()
            layout.addWidget(control)
            control.changed.connect(self.tune)
        return widget

    def mode_panel(self):
        widget, layout = panel()
        self.tabs = QFrame()
        self.tabs.setObjectName("track")
        segmented = QHBoxLayout(self.tabs)
        segmented.setContentsMargins(4, 4, 4, 4)
        segmented.setSpacing(2)
        self.pages = QStackedWidget()
        self.modes = QButtonGroup(self)
        for i, (title, symbol, page) in enumerate([
            ("Microphone", "mic", self.live_page()), ("Audio file", "file", self.file_page())
        ]):
            button = QPushButton(icon(symbol), "")
            self.ui.bind(button.setText, title)
            button.setCheckable(True)
            button.setObjectName("segment")
            button.setChecked(i == 0)
            segmented.addWidget(button, 1)
            self.modes.addButton(button, i)
            self.pages.addWidget(page)
        self.modes.idClicked.connect(self.switch)
        layout.addWidget(self.tabs)
        layout.addWidget(self.pages, 1)
        return widget

    def live_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 2, 0, 0)
        layout.setSpacing(11)
        self.input = self.combo("Microphone", device_options("input"))
        self.output = self.combo("Output device", device_options("output"))
        for box in (self.input, self.output):
            if not box.count():
                box.addItem("", None)
                self.ui.bind(partial(box.setItemText, 0), "No device detected")
        self.section(layout, "Input device", self.input)
        self.section(layout, "Output device", self.output)
        self.buffer = self.combo("Processing block", [(f"{ms} ms", ms) for ms in (120, 200, 320, 480)])
        self.buffer.setCurrentIndex(1)
        self.buffer.setFixedWidth(120)
        self.ui.bind(self.buffer.setToolTip, "Increase the block size if you hear gaps.")
        layout.addLayout(row(self.label("Processing block"), None, self.buffer))
        self.gate = Control(self.ui, "Noise gate", -80, -20, -55, " dB")
        self.gate.changed.connect(self.tune)
        layout.addWidget(self.gate)
        self.mic_meter = Meter(self.ui, "Input")
        self.out_meter = Meter(self.ui, "Output")
        layout.addStretch()
        layout.addWidget(self.mic_meter)
        layout.addWidget(self.out_meter)
        headphones = label("")
        headphones.setPixmap(icon("headphones").pixmap(17, 17))
        layout.addLayout(row(headphones, self.label("Use headphones to avoid feedback.", "small"), None))
        return page

    def file_page(self):
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 2, 0, 0)
        layout.setSpacing(14)
        self.audio = Picker(self.ui, "Choose audio…")
        self.audio.clicked.connect(lambda: self.choose("audio"))
        self.section(layout, "Source recording", self.audio)
        self.wave = Waveform(self.ui)
        layout.addWidget(self.wave, 1)
        self.audio_info = self.label("WAV, FLAC, AIFF, OGG or MP3", "small")
        layout.addWidget(self.audio_info)
        layout.addWidget(self.label("Export", "heading"))
        layout.addWidget(self.label("Mono WAV  ·  16-bit PCM  ·  Model sample rate", "small"))
        self.reveal = QPushButton()
        self.ui.bind(self.reveal.setText, "Open output folder")
        self.reveal.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.saved.parent))))
        self.reveal.hide()
        layout.addWidget(self.reveal)
        return page

    def switch(self, index):
        self.pages.setCurrentIndex(index)
        self.modes.button(index).setChecked(True)
        self.refresh()

    def choose(self, kind):
        filters = {".pth": self.ui("RVC model") + " (*.pth)",
                   ".index": self.ui("FAISS index") + " (*.index)",
                   "audio": self.ui("Audio") + " (" + " ".join("*" + ext for ext in AUDIO) + ")"}
        start = str(self.model.path.parent) if self.model.path else ""
        name, _ = QFileDialog.getOpenFileName(self, self.ui("Choose a file"), start, filters[kind])
        if name:
            self.accept_file(Path(name))

    def select_index(self, path):
        self.index.select(path)
        self.refresh()

    def accept_file(self, path):
        suffix = path.suffix.lower()
        if suffix == ".pth":
            self.model.select(path)
            self.speaker.setValue(0)
            self.index.select(None)
            self.ui.bind(self.detail.setText, "Use only trusted model and index files.")
        elif suffix == ".index":
            self.index.select(path)
        elif suffix in AUDIO:
            try:
                with sf.SoundFile(path) as source:
                    if len(source) == 0:
                        raise ValueError("Choose a nonempty recording.")
                    duration = len(source) / source.samplerate
                    preview = source.read(min(len(source), source.samplerate * 30),
                                          dtype="float32", always_2d=True)
                    peaks = np.abs(preview).max(axis=1)
                    self.wave.peaks = [float(a.max()) for a in np.array_split(peaks, min(100, len(peaks)))]
                    self.wave.update()
                    info = "{duration:.1f} s  ·  {rate:,} Hz"
                    if duration > 30:
                        info += "  ·  First 30 s shown"
                    self.ui.bind(self.audio_info.setText, info, duration=duration, rate=source.samplerate)
            except (ValueError, OSError, RuntimeError) as exc:
                self.show_error(str(exc))
                return
            self.audio.select(path)
            self.reveal.hide()
            self.switch(1)
        self.refresh()

    def dragEnterEvent(self, event):
        if not self.session and event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event):
        if self.session:
            return
        paths = [Path(url.toLocalFile()) for url in event.mimeData().urls() if url.isLocalFile()]
        for path in sorted(paths, key=lambda p: p.suffix.lower() != ".pth"):
            if path.is_file():
                self.accept_file(path)
        event.acceptProposedAction()

    def tuning(self):
        return Tuning(self.pitch.value(), self.blend.value()/100, self.gain.value(), self.gate.value())

    def tune(self):
        if self.session and self.session.route:
            self.session.tuning = self.tuning()

    def refresh(self):
        live = self.pages.currentIndex() == 0
        busy = self.session is not None
        for widget in (self.tabs, self.model, self.index, self.audio, self.speaker, self.backend,
                       self.input, self.output, self.buffer):
            widget.setEnabled(not busy)
        self.clear.setEnabled(not busy and self.index.path is not None)
        for widget in (self.pitch, self.gain, self.gate):
            widget.setEnabled(live or not busy)
        self.blend.setEnabled((live or not busy) and self.index.path is not None)
        self.action.setObjectName("stop" if busy else "primary")
        self.action.style().unpolish(self.action)
        self.action.style().polish(self.action)
        self.action.setEnabled(True)
        if busy:
            self.ui.bind(self.action.setText, "Stop" if live else "Cancel")
            return
        self.ui.bind(self.action.setText, "Start live" if live else "Convert to WAV…")
        missing = ""
        if not self.model.path:
            missing = "Choose an RVC voice model to begin."
        elif live and (self.input.currentData() is None or self.output.currentData() is None):
            missing = "Connect input and output devices, then reopen RVC Mac."
        elif not live and not self.audio.path:
            missing = "Choose or drop a source recording."
        self.action.setEnabled(not missing)
        self.ui.bind(self.status.setText, missing or ("Ready for live conversion" if live else "Ready to export"))

    def perform(self):
        if self.session:
            self.session.stop.set()
            self.ui.bind(self.status.setText, "Stopping…")
            self.action.setEnabled(False)
            return
        route = destination = None
        if self.pages.currentIndex() == 0:
            route = Route(self.input.currentData(), self.output.currentData(), self.buffer.currentData())
        else:
            path = self.audio.path
            default = path.with_name(path.stem + " - RVC.wav")
            filename, _ = QFileDialog.getSaveFileName(
                self, self.ui("Save converted audio"), str(default), "WAV (*.wav)")
            if not filename:
                return
            destination = Path(filename)
            if not destination.suffix:
                destination = destination.with_suffix(".wav")
                if destination.exists():
                    self.show_error("The WAV already exists. Choose another filename.")
                    return
        settings = dict(path=self.model.path, index=self.index.path,
                        speaker=self.speaker.value(), device=self.backend.currentData())
        self.reveal.hide()
        self.progress.setValue(0)
        self.progress.setVisible(route is None)
        self.ui.bind(self.detail.setText, "The first run can take a few seconds.")
        self.ui.bind(self.status.setText, "Loading voice…")
        self.status.setToolTip("")
        job = self.session = Session(settings, self.tuning(), route, self.audio.path, destination)
        job.message.connect(self.show_status)
        job.details.connect(self.show_details)
        job.progress.connect(self.progress.setValue)
        job.levels.connect(self.meter)
        job.error.connect(self.show_error)
        job.finished.connect(self.finish)
        self.refresh()
        job.start()

    def show_status(self, message):
        if self.session and not self.session.stop.is_set():
            self.ui.bind(self.status.setText, message)

    def show_details(self, version, rate, pitch, backend):
        self.ui.bind(self.detail.setText,
                     lambda tr: f"RVC {version}  ·  {rate} kHz  ·  {tr(pitch)}  ·  {tr(backend)}")

    def meter(self, mic, out, processing, drops):
        self.mic_meter.set_level(mic)
        self.out_meter.set_level(out)
        if self.session and not self.session.stop.is_set():
            text = "Live  ·  {ms} ms processing"
            if drops:
                text += "  ·  {drops} gaps, try a larger block"
            self.ui.bind(self.status.setText, text, ms=processing, drops=drops)

    def show_error(self, text):
        if not self.closing:
            box = QMessageBox(QMessageBox.Warning, "RVC Mac", "", parent=self)
            box.setTextFormat(Qt.PlainText)
            box.setText(self.ui.error(text)[:700])
            box.setStandardButtons(QMessageBox.Ok)
            box.button(QMessageBox.Ok).setText(self.ui("OK"))
            box.exec()

    def finish(self):
        job, self.session = self.session, None
        self.progress.hide()
        self.mic_meter.set_level(0)
        self.out_meter.set_level(0)
        self.refresh()
        if job.saved:
            self.saved = job.destination
            self.ui.bind(self.status.setText, "WAV saved")
            self.status.setToolTip(str(self.saved))
            self.reveal.show()
        elif job.stop.is_set():
            self.ui.bind(self.status.setText, "Stopped" if job.route else "Export cancelled")
        job.deleteLater()
        if self.closing:
            self.close()

    def closeEvent(self, event):
        if self.session:
            self.closing = True
            self.perform()
            event.ignore()
        else:
            event.accept()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("RVC Mac")
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    window = Window()
    window.show()
    if "--smoke-test" in sys.argv:
        def check():
            import subprocess
            from .engine import torch
            print(f"Interpreter = {sys.executable}", flush=True)
            subprocess.run([sys.executable, "-I", "-c", "import faiss; print('FAISS', faiss.__version__)"],
                           check=True, timeout=20)
            print(f"RVC Mac ready. Metal available = {torch.backends.mps.is_available()}. "
                  f"Core Audio devices = {len(sd.query_devices())}", flush=True)
            window.close()
        QTimer.singleShot(250, check)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
