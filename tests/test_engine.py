from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import subprocess
import sys
import warnings
from unittest.mock import patch

import numpy as np
import torch

from rvcmac.engine import GENERATORS, Retrieval, Voice, Converter, load_voice
from rvcmac.assets import ASSETS, FILES, verified


def make_checkpoint(path, version, f0, rate=40000):
    # Small randomly initialized networks exercise real exported RVC state dicts.
    scale = rate // 4000
    config = [513, 32, 16, 16, 32, 2, 1, 3, 0, "1", [3], [[1, 3, 5]],
              [scale, 10, 2, 2], 32, [scale * 2, 16, 4, 4], 2, 16, rate]
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", FutureWarning)
        net = GENERATORS[version, f0](*config, is_half=False)
    del net.enc_q
    torch.save({"weight": net.half().state_dict(), "config": config,
                "version": version, "f0": int(f0)}, path)


class EngineTests(unittest.TestCase):
    def setUp(self):
        torch.set_num_threads(4)
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "voice.pth"

    def test_exported_network_variants(self):
        for version, f0 in GENERATORS:
            for rate in (32000, 40000, 48000):
                with self.subTest(version=version, f0=f0, rate=rate):
                    make_checkpoint(self.path, version, f0, rate)
                    net, v, pitch, sr = load_voice(Voice(self.path, speaker=1))
                    self.assertEqual((v, pitch, sr), (version, f0, rate))
                    args = [torch.zeros(1, 20, 256 if v == "v1" else 768), torch.tensor([20])]
                    if pitch:
                        args.extend([torch.ones(1, 20, dtype=torch.long), torch.full((1, 20), 200.)])
                    with torch.inference_mode():
                        y = net.infer(*args, torch.tensor([1]), skip_head=10, return_length=10)[0]
                    self.assertEqual(y.shape, (1, 1, rate//10))
                    self.assertTrue(torch.isfinite(y).all())

    def test_reject_training_checkpoint_and_invalid_speaker(self):
        torch.save({"model": {}}, self.path)
        with self.assertRaisesRegex(ValueError, "exported"):
            load_voice(Voice(self.path))
        make_checkpoint(self.path, "v1", True)
        with self.assertRaisesRegex(ValueError, "speaker"):
            load_voice(Voice(self.path, speaker=2))

    def test_faiss_zero_distances_and_incompatible_index(self):
        path = self.path.with_suffix(".index")
        subprocess.run([sys.executable, "-I", "-c", """
import faiss, sys, numpy as np
index = faiss.IndexFlatL2(256)
index.add(np.array([np.zeros(256), np.ones(256)], dtype=np.float32))
faiss.write_index(index, sys.argv[1])
""", str(path)], check=True)
        retrieval = Retrieval(path, "v1")
        self.addCleanup(retrieval.close)
        features = torch.tensor([[[0.]*256, [0.1]*256]])
        out = retrieval.mix(features, 0.5)
        self.assertTrue(torch.isfinite(out).all())
        self.assertAlmostEqual(out[0, 0, 0].item(), 0, places=6)
        self.assertAlmostEqual(out[0, 1, 0].item(), 0.05, places=3)
        with self.assertRaisesRegex(ValueError, "768"):
            Retrieval(path, "v2")

    def test_fallback_only_in_auto(self):
        model = Converter.__new__(Converter)
        model.device = "mps"
        model.voice = Voice(self.path)
        audio = np.zeros(3200)
        with patch.object(model, "_infer", side_effect=[RuntimeError("Metal"), "ok"]), \
             patch.object(model, "_move") as move, patch("torch.mps.empty_cache"):
            self.assertEqual(model.convert(audio), "ok")
            move.assert_called_once_with("cpu")
        model.voice = Voice(self.path, device="mps")
        with self.assertRaisesRegex(RuntimeError, "Metal"):
            model._fallback(RuntimeError("Metal"))

    @unittest.skipUnless(all((ASSETS / path).exists() for path in FILES), "Run setup for shared weights")
    def test_shared_assets_and_v1_inference(self):
        for path, sha in FILES.items():
            self.assertTrue(verified(ASSETS / path, sha))
        make_checkpoint(self.path, "v1", True)
        model = Converter(Voice(self.path, device="cpu"))
        x = (np.sin(2*np.pi*200*np.arange(16000)/16000) * 0.2).astype("float32")
        with torch.inference_mode():
            _, hz = model.pitch.estimate(torch.from_numpy(x)[None], "cpu", 12)
            self.assertAlmostEqual(float(hz.median()), 400, delta=5)
        y = model.convert(x, skip=40, length=41)
        self.assertEqual(len(y), 16400)
        self.assertTrue(np.isfinite(y).all())
