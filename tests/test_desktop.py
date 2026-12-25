"""Exercise the GUI export workflow, including its QThread and separate FAISS process."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtCore import QSettings, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog
import numpy as np
import soundfile as sf

from rvcmac.__main__ import Window
from rvcmac.assets import ASSETS, FILES
from rvcmac.i18n import ModelError
from rvcmac.jobs import Session
from rvcmac.live import Route
from rvcmac.widgets import STYLE
from test_engine import make_checkpoint


class DesktopTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")
        cls.app.setStyleSheet(STYLE)

    def setUp(self):
        prefs = TemporaryDirectory()
        self.addCleanup(prefs.cleanup)
        self.prefs = str(Path(prefs.name) / "preferences.ini")
        self.window = Window(QSettings(self.prefs, QSettings.IniFormat))
        self.window.show()
        self.app.processEvents()
        self.addCleanup(self.window.close)

    def test_language_round_trip_and_persistence(self):
        w = self.window
        self.assertEqual(w.language.currentText(), "English")
        w.language.setFocus()
        QTest.keyClick(w.language, Qt.Key_Down)
        self.assertEqual(w.language.currentText(), "简体中文")
        self.assertEqual(w.model.placeholder, "选择模型 (.pth)…")
        self.assertEqual(w.action.text(), "开始变声")
        self.assertEqual(w.backend.currentText(), "自动")
        self.assertEqual(w.wave.hint, "将音频文件拖到这里")
        self.assertEqual(w.mic_meter.name, "输入")
        self.assertEqual(w.pitch.readout.text(), "0 半音")
        w.switch(1)
        self.assertEqual(w.action.text(), "转换为 WAV…")
        with patch.object(QFileDialog, "getOpenFileName", return_value=("", "")) as choose:
            w.audio.click()
            self.assertEqual(choose.call_args.args[1], "选择文件")
            self.assertIn("*.wav", choose.call_args.args[3])
        w.close()
        reopened = Window(QSettings(self.prefs, QSettings.IniFormat))
        self.addCleanup(reopened.close)
        self.assertEqual(reopened.language.currentText(), "简体中文")
        self.assertEqual(reopened.modes.button(0).text(), "麦克风")
        reopened.language.setCurrentText("English")
        self.assertEqual(reopened.action.text(), "Start live")
        self.assertEqual(reopened.modes.button(1).text(), "Audio file")
        self.assertEqual(QSettings(self.prefs, QSettings.IniFormat).value("language"), "en")

    def test_live_session_keeps_state_across_language_switches(self):
        w = self.window
        w.accept_file(Path("示例.pth"))
        w.accept_file(Path("added_示例.index"))
        w.speaker.setValue(4)
        w.backend.setCurrentIndex(2)
        w.buffer.setCurrentIndex(2)
        w.pitch.slider.setValue(3)
        w.blend.slider.setValue(32)
        w.input.addItem("Studio Mic", 81)
        w.input.setCurrentIndex(w.input.count()-1)
        tuning = w.tuning()
        # Exercise a live session's UI without starting the audio thread.
        job = w.session = Session({}, tuning, Route(81, 82, 320))
        w.refresh()
        w.show_status("Warming up the voice…")
        w.show_details("v2", 40, "No pitch control", "CPU fallback")
        self.assertTrue(w.language.isEnabled())
        w.language.setCurrentText("简体中文")
        self.assertEqual(w.status.text(), "正在预热音色模型…")
        self.assertIn("不支持变调", w.detail.text())
        self.assertIn("已切换至 CPU", w.detail.text())
        self.assertEqual(w.pitch.readout.text(), "+3 半音")
        self.assertEqual(w.action.text(), "停止")
        w.meter(.5, .2, 87, 2)
        self.assertIn("中断 2 次", w.status.text())
        w.language.setCurrentText("English")
        self.assertEqual(w.status.text(), "Live  ·  87 ms processing  ·  2 gaps, try a larger block")
        self.assertIs(w.session, job)
        self.assertFalse(job.stop.is_set())
        self.assertEqual(w.model.path, Path("示例.pth"))
        self.assertEqual(w.index.path, Path("added_示例.index"))
        self.assertEqual(w.input.currentText(), "Studio Mic")
        self.assertEqual(w.speaker.value(), 4)
        self.assertEqual(w.backend.currentData(), "cpu")
        self.assertEqual(w.buffer.currentData(), 320)
        self.assertEqual(w.tuning(), tuning)
        w.action.click()
        w.language.setCurrentText("简体中文")
        self.assertFalse(w.action.isEnabled())
        self.assertEqual(w.status.text(), "正在停止…")
        w.finish()
        self.assertEqual(w.status.text(), "已停止")

    def test_localized_errors(self):
        ui = self.window.ui
        error = ModelError("This voice accepts speaker IDs 0 to {maximum}.", maximum=3)
        self.window.language.setCurrentText("简体中文")
        self.assertEqual(ui.error(error), "此模型支持的说话人编号为 0 至 3。")
        self.assertIn("请清除索引", ui.error("FAISS search failed. Clear the index or use a matching RVC index."))
        self.assertIn("device {1}", ui.error("device {1}"))
        self.window.language.setCurrentText("English")
        self.assertEqual(ui.error(error), str(error))

    def test_controls(self):
        w = self.window
        self.assertFalse(w.action.isEnabled())
        w.accept_file(Path("voice.pth"))
        w.accept_file(Path("voice.index"))
        self.assertTrue(w.blend.isEnabled())
        w.accept_file(Path("different.pth"))
        self.assertIsNone(w.index.path)
        self.assertFalse(w.blend.isEnabled())
        w.switch(1)
        self.assertFalse(w.action.isEnabled())
        self.assertEqual(w.action.text(), "Convert to WAV…")

    @unittest.skipUnless(all((ASSETS / path).exists() for path in FILES), "Run setup for shared weights")
    def test_export_with_ivf_index(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            voice = root / "test voice.pth"
            if "RVC_TEST_V2_MODEL" in os.environ:
                voice = Path(os.environ["RVC_TEST_V2_MODEL"])
            else:
                make_checkpoint(voice, "v2", True)
            index = root / "added test.index"
            subprocess.run([sys.executable, "-I", "-c", """
import faiss, numpy as np, sys
faiss.omp_set_num_threads(1)
index = faiss.IndexIVFFlat(faiss.IndexFlatL2(768), 768, 4)
features = np.random.default_rng(42).normal(scale=0.1, size=(256, 768)).astype("float32")
index.train(features)
index.add(features)
faiss.write_index(index, sys.argv[1])
""", str(index)], check=True)
            src, end = root / "sample.wav", root / "result.wav"
            x = np.sin(2 * np.pi * 180 * np.arange(44100) / 44100) * 0.2
            sf.write(src, np.stack([x, x], axis=1), 44100)
            w = self.window
            w.accept_file(voice)
            w.accept_file(index)
            w.accept_file(src)
            backend = os.environ.get("RVC_TEST_DEVICE", "cpu")
            w.backend.setCurrentIndex(w.backend.findData(backend))
            errors = []
            w.show_error = errors.append
            self.assertTrue(w.action.isEnabled())
            with patch.object(QFileDialog, "getSaveFileName", return_value=(str(end), "")):
                w.action.click()
            job = w.session
            w.language.setCurrentText("简体中文")
            self.assertIs(w.session, job)
            self.assertTrue(w.language.isEnabled())
            self.assertEqual(w.action.text(), "取消")
            self.assertEqual(w.audio.path, src)
            self.assertIn("1.0 秒", w.audio_info.text())
            self.assertTrue(len(w.wave.peaks))
            deadline = time.monotonic() + 90
            while w.session and time.monotonic() < deadline:
                self.app.processEvents()
                time.sleep(.01)
            if w.session:
                w.session.stop.set()
                w.session.wait()
                self.fail("Desktop export timed out.")
            self.assertFalse(errors, errors)
            self.assertTrue(w.reveal.isVisible())
            self.assertEqual(w.saved, end)
            self.assertEqual(w.status.text(), "WAV 文件已保存")
            self.assertEqual(w.reveal.text(), "打开输出文件夹")
            w.language.setCurrentText("English")
            self.assertEqual(w.status.text(), "WAV saved")
            self.assertEqual(w.pages.currentIndex(), 1)
            y, rate = sf.read(end)
            self.assertEqual(y.shape, (rate,))
            self.assertTrue(np.isfinite(y).all())
            self.assertGreater(np.std(y), 0.0001)
            self.assertIn("Metal" if backend == "mps" else "CPU", w.detail.text())
