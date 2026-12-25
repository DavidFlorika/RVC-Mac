import tempfile
from pathlib import Path
from threading import Event
import unittest
from unittest.mock import Mock, patch

import numpy as np
import soundfile as sf

from rvcmac.audio import Cancelled, LiveProcessor, Tuning, best_offset, render
from rvcmac.live import AudioBridge, Route, stream


class Echo:
    rate = 32000

    def convert(self, samples, semitones=0, blend=0, skip=0, length=None):
        assert np.isfinite(samples).all()
        return np.repeat(samples[skip*160:(skip+length)*160], 2)


class FileTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.source = Path(temp.name) / "input with space.flac"
        self.output = self.source.with_suffix(".wav")
        self.stop = Event()

    def write(self, n):
        t = np.arange(n) / 44100
        x = np.sin(200 * 2 * np.pi * t) * 0.25
        sf.write(self.source, np.stack((x, x), axis=1), 44100)

    def test_stereo_chunk_boundaries_and_short_final_frame(self):
        for n in (1, 441, 6*44100, 6*44100+1, 13*44100+333):
            with self.subTest(samples=n):
                self.write(n)
                progress = []
                render(Echo(), self.source, self.output, Tuning(), self.stop, progress.append)
                output, sr = sf.read(self.output)
                self.assertEqual(sr, 32000)
                self.assertEqual(output.shape, (round(n * sr / 44100),))
                self.assertTrue(np.isfinite(output).all())
                self.assertEqual(progress[-1], 1)
                if n > 44100:
                    self.assertGreater(np.std(output), 0.12)
                    self.assertLess(np.max(np.abs(np.diff(output))), 0.025)

    def test_cancel_preserves_previous_output(self):
        self.write(7*44100)
        self.output.write_bytes(b"old")
        with self.assertRaises(Cancelled):
            render(Echo(), self.source, self.output, Tuning(), self.stop, lambda f: self.stop.set())
        self.assertEqual(self.output.read_bytes(), b"old")

    def test_never_replace_source(self):
        sf.write(self.output, np.zeros(1024), 16000)
        with self.assertRaisesRegex(ValueError, "preserve"):
            render(Echo(), self.output, self.output, Tuning(), self.stop, print)

    def test_silence_stays_silent(self):
        sf.write(self.source, np.zeros(1024), 16000)
        render(Echo(), self.source, self.output, Tuning(), self.stop, lambda f: None)
        self.assertFalse(sf.read(self.output)[0].any())


class LiveTests(unittest.TestCase):
    def test_sola_alignment(self):
        x = np.random.default_rng(14).normal(size=256).astype("float32")
        self.assertEqual(best_offset(x, x[42:142], 64), 42)
        self.assertEqual(best_offset(x, np.zeros(100), 64), 0)

    def test_block_size_gain_and_gate(self):
        for ms in [120, 200, 320, 480]:
            live = LiveProcessor(Echo(), ms)
            x = np.ones(ms * 16, dtype=np.float32)
            self.assertTrue(np.all(live.process(x * 1e-5, Tuning()) == 0))
            for _ in range(3):
                y = live.process(x * 0.2, Tuning(gain=6))
                self.assertEqual(len(y), ms * 32)
            self.assertAlmostEqual(float(y.mean()), 0.2 * 10**0.3, places=5)

    def test_callback_variable_sizes_and_bounded_buffer(self):
        bridge = AudioBridge(1000)
        flags = Mock(input_overflow=False, output_underflow=False)
        for i in range(1, 4):
            bridge.enqueue(np.full(100, i, dtype=np.float32))
        self.assertEqual(bridge.overruns, 1)
        result = np.empty((260, 2), dtype=np.float32)
        for a, b in [(0, 11), (11, 155), (155, 260)]:
            bridge.playback(result[a:b], b-a, None, flags)
        np.testing.assert_equal(result[:, 0], result[:, 1])
        np.testing.assert_equal(result[:, 0], np.repeat([0, 2, 3, 0], [40, 100, 100, 20]))
        self.assertEqual(bridge.underruns, 1)

    def test_simulated_devices_at_different_rates(self):
        stop, messages, levels = Event(), [], []
        flags = Mock(input_overflow=False, output_underflow=False)

        class Device:
            active = True

            def __init__(self, **kwargs):
                self.callback, self.device = kwargs["callback"], kwargs["device"]

            def __enter__(self):
                if self.device == 1:
                    for _ in range(40):
                        self.callback(np.full((1024, 1), 0.2, dtype=np.float32), 1024, None, flags)
                return self

            def __exit__(self, *args):
                self.active = False

        def meter(*args):
            levels.append(args)
            if len(levels) == 3:
                stop.set()

        with patch("rvcmac.live.microphone_access"), patch("rvcmac.live.sd") as sd:
            sd.query_devices.side_effect = [
                {"default_samplerate": 44100}, {"default_samplerate": 48000, "max_output_channels": 2}
            ]
            sd.OutputStream = sd.InputStream = Device
            stream(Echo(), Route(1, 2, 200), Tuning, stop, messages.append, meter)
        self.assertEqual(messages[-1], "Live")
        self.assertGreater(levels[-1][1], 0.15)
