"""RVC inference. Input is mono 16 kHz. One model frame is 10 ms."""
from dataclasses import dataclass
from pathlib import Path
import warnings

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from transformers import HubertConfig, HubertModel

from infer.module import models
from infer.rmvpe import E2E
from .assets import ASSETS
from .i18n import ModelError
from .retrieval import Retrieval

GENERATORS = {
    ("v1", True): models.SynthesizerTrnMs256NSFsid,
    ("v1", False): models.SynthesizerTrnMs256NSFsid_nono,
    ("v2", True): models.SynthesizerTrnMs768NSFsid,
    ("v2", False): models.SynthesizerTrnMs768NSFsid_nono,
}


@dataclass(frozen=True)
class Voice:
    path: Path
    index: Path | None = None
    speaker: int = 0
    device: str = "auto"


def load_weights(path):
    try:
        return torch.load(path, map_location="cpu", weights_only=True)
    except Exception as exc:
        raise ModelError("Could not read {name} as a weights-only checkpoint. "
                         "Use a trusted, exported RVC model.", name=path.name) from exc


def load_voice(voice):
    data = load_weights(voice.path)
    if not isinstance(data, dict) or not {"config", "weight"} <= data.keys():
        raise ValueError("Choose an exported RVC .pth with config and weight. "
                         "Training checkpoints such as G_ or D_ files cannot be used.")
    config = list(data["config"])
    weights = data["weight"]
    if len(config) != 18 or "emb_g.weight" not in weights:
        raise ValueError("The voice has an invalid RVC configuration or speaker table.")
    config[-3] = weights["emb_g.weight"].shape[0]
    if not 0 <= voice.speaker < config[-3]:
        raise ModelError("This voice accepts speaker IDs 0 to {maximum}.", maximum=config[-3] - 1)
    rate = models.sr2sr.get(config[-1], config[-1])
    if rate not in (32000, 40000, 48000) or np.prod(config[12]) != rate // 100:
        raise ValueError("Expected a 32, 40 or 48 kHz RVC voice with 10 ms frames.")
    version = data.get("version", "v1")
    use_pitch = bool(int(data.get("f0", 1)))
    cls = GENERATORS.get((version, use_pitch))
    if cls is None:
        raise ModelError("Unsupported RVC version {version}. Choose a v1 or v2 model.", version=version)
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", message=".*weight_norm.*", category=FutureWarning)
        net = cls(*config, is_half=False)
    del net.enc_q
    missing, _ = net.load_state_dict(weights, strict=False)
    if missing:
        raise ModelError("Incomplete voice model. Missing {key}.", key=missing[0])
    net.remove_weight_norm()
    return net.eval().float(), version, use_pitch, rate


class ContentEncoder(HubertModel):
    """RVC v1 projects encoder layer nine. V2 uses the final hidden state."""

    def __init__(self):
        folder = ASSETS / "hubert_base"
        config = HubertConfig.from_json_file(str(folder / "config.json"))
        super().__init__(config)
        self.final_proj = nn.Linear(config.hidden_size, config.classifier_proj_size)
        self.load_state_dict(load_weights(folder / "pytorch_model.bin"))
        self.float().eval()

    def features(self, samples, version):
        result = self(samples, output_hidden_states=version == "v1")
        if version == "v1":
            return self.final_proj(result.hidden_states[9])
        return result.last_hidden_state


def mel_filters():
    """HTK-spaced triangular filter bank with Slaney area normalization."""
    mel = np.linspace(np.log1p(30 / 700), np.log1p(8000 / 700), 130)
    edges = 700 * np.expm1(mel)
    hz = np.fft.rfftfreq(1024, 1 / 16000)
    ramps = edges[:, None] - hz
    widths = np.diff(edges)[:, None]
    triangles = np.minimum(-ramps[:-2] / widths[:-1], ramps[2:] / widths[1:])
    scale = 2 / (edges[2:] - edges[:-2])
    return torch.tensor(np.maximum(0, triangles) * scale[:, None], dtype=torch.float32)


class Pitch:
    def __init__(self):
        self.model = E2E(4, 1, (2, 2))
        self.model.load_state_dict(load_weights(ASSETS / "rmvpe/rmvpe.pt"))
        self.model.float().eval()
        self.filters = mel_filters()
        self.window = torch.hann_window(1024)
        self.cents = np.pad(20 * np.arange(360) + 1997.3794084376191, 4)

    def estimate(self, audio, device, semitones):
        # Keep complex STFT on CPU for Macs without complex Metal kernels.
        spectrum = torch.stft(audio, 1024, 160, window=self.window, return_complex=True)
        mel = (self.filters @ spectrum.abs()).clamp_min(1e-5).log()
        padded = F.pad(mel, (0, -mel.shape[-1] % 32))
        frames = audio.numel() // 160
        scores = self.model(padded.to(device))[0, :frames].cpu().numpy()
        # Local average over nine pitch bins surrounding each peak.
        bins = scores.argmax(axis=1)[:, None] + np.arange(9)
        local = np.take_along_axis(np.pad(scores, ((0, 0), (4, 4))), bins, axis=1)
        cents = (local * self.cents[bins]).sum(1) / local.sum(1).clip(min=1e-8)
        voiced = scores.max(axis=1) > 0.03
        hz = np.where(voiced, 10 * np.exp2(cents / 1200), 0)
        if voiced.any():
            hz[~voiced] = np.interp(np.flatnonzero(~voiced), np.flatnonzero(voiced), hz[voiced])
        hz *= 2 ** (semitones / 12)
        low, high = np.log1p(np.array([50, 1100]) / 700)
        coarse = 1 + (np.log1p(hz / 700) - low) * 254 / (high - low)
        return (torch.tensor(coarse.round().clip(1, 255), dtype=torch.long, device=device)[None],
                torch.tensor(hz, dtype=torch.float32, device=device)[None])


class Converter:
    def __init__(self, voice):
        torch.set_num_threads(4)
        self.voice = voice
        self.net, self.version, f0, self.rate = load_voice(voice)
        self.content = ContentEncoder()
        self.pitch = Pitch() if f0 else None
        self.fallback = None
        if voice.device not in ("auto", "cpu", "mps"):
            raise ValueError("Unknown compute device.")
        if voice.device == "mps" and not torch.backends.mps.is_available():
            raise ValueError("Metal is unavailable. Choose Automatic or CPU.")
        device = "cpu" if voice.device == "cpu" or not torch.backends.mps.is_available() else "mps"
        try:
            self._move(device)
        except RuntimeError as exc:
            self._fallback(exc)

        self.index = Retrieval(voice.index, self.version) if voice.index else None

    def close(self):
        if self.index:
            self.index.close()

    def _move(self, device):
        self.device = device
        self.content.to(device)
        self.net.to(device)
        if self.pitch:
            self.pitch.model.to(device)

    def _fallback(self, exc):
        if self.device != "mps" or self.voice.device != "auto":
            raise exc
        self.fallback = str(exc)
        self._move("cpu")
        torch.mps.empty_cache()

    @torch.inference_mode()
    def convert(self, samples, semitones=0, blend=0.5, skip=0, length=None):
        """Return the selected range of frames, retaining context for the encoder."""
        samples = np.ascontiguousarray(samples, dtype=np.float32)
        frames = len(samples) // 160
        if samples.ndim != 1 or frames < 4 or not np.isfinite(samples).all():
            raise ValueError("Expected finite mono audio of at least 40 ms.")
        if length is None:
            length = frames - skip
        if not 0 <= skip < skip + length <= frames or not 0 <= blend <= 1:
            raise ValueError("Invalid audio range or index blend.")
        audio = torch.from_numpy(samples[:frames * 160])[None]
        try:
            return self._infer(audio, frames, semitones, blend, skip, length)
        except RuntimeError as exc:
            self._fallback(exc)
        return self._infer(audio, frames, semitones, blend, skip, length)

    def _infer(self, audio, frames, semitones, blend, skip, length):
        feats = self.content.features(audio.to(self.device), self.version)
        if self.index and blend:
            feats = self.index.mix(feats, blend)
        # HuBERT emits one vector per 20 ms, with a partial final window.
        feats = torch.cat([feats, feats[:, -1:]], dim=1).repeat_interleave(2, dim=1)
        feats = feats[:, :frames]
        args = [feats, torch.tensor([frames], device=self.device)]
        if self.pitch:
            args.extend(self.pitch.estimate(audio, self.device, semitones))
        args.append(torch.tensor([self.voice.speaker], device=self.device))
        output = self.net.infer(*args, skip_head=skip, return_length=length)[0]
        result = output[0, 0].float().cpu().numpy()
        if len(result) != length * (self.rate // 100) or not np.isfinite(result).all():
            raise RuntimeError("The model produced invalid audio. Check the checkpoint.")
        return result
