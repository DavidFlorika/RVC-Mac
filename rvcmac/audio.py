"""Audio file rendering and streaming DSP, independent of the desktop window."""
from dataclasses import dataclass
from pathlib import Path
import tempfile

import numpy as np
import soundfile as sf
import soxr


@dataclass(frozen=True)
class Tuning:
    pitch: int = 0
    blend: float = 0.5
    gain: float = 0
    gate: float = -55


class Cancelled(Exception):
    pass


def fade_in(size):
    return np.sin(np.linspace(0, np.pi / 2, size, dtype=np.float32)) ** 2


def volume(samples, gain):
    return np.clip(samples * 10 ** (gain / 20), -1, 1)


def mono_window(source, start, frames):
    """Read a window in 10 ms units, reflecting context at file boundaries."""
    sr = source.samplerate
    first = round(start * sr / 100)
    last = round((start + frames) * sr / 100)
    source.seek(max(0, first))
    audio = source.read(min(len(source), last) - max(0, first), dtype="float32", always_2d=True)
    mono = audio.mean(axis=1)
    if not len(mono) or not np.isfinite(mono).all():
        raise ValueError("The input has empty or invalid audio samples.")
    mono = np.pad(mono, (max(0, -first), max(0, last - len(source))), mode="reflect")
    result = soxr.resample(mono, sr, 16000)
    size = frames * 160
    return np.pad(result[:size], (0, max(0, size - len(result))), mode="edge")


def render(converter, source_path, destination, tuning, stop, progress):
    """Write a complete PCM WAV or leave the original destination untouched."""
    source_path, destination = Path(source_path), Path(destination)
    if destination.suffix.lower() != ".wav":
        raise ValueError("Choose a .wav output filename.")
    if destination.exists() and destination.samefile(source_path):
        raise ValueError("Choose a different output file to preserve the source.")
    rate = converter.rate
    hop = rate // 100
    block, pad, overlap = 600, 40, 4
    fade = fade_in(overlap * hop)
    with sf.SoundFile(source_path) as src, tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        if not len(src):
            raise ValueError("Choose a recording with at least one audio sample.")
        output = Path(tmp) / "result.wav"
        total = max(1, round(len(src) * rate / src.samplerate))
        previous = None
        with sf.SoundFile(output, "w", rate, channels=1, subtype="PCM_16") as out:
            for start in range(0, total, block * hop):
                if stop.is_set():
                    raise Cancelled
                count = min(block * hop, total - start)
                frames = (count + hop - 1) // hop
                samples = mono_window(src, start // hop - pad, frames + 2 * pad + overlap)
                if np.max(np.abs(samples)) < 1e-7:
                    y = np.zeros((frames + overlap) * hop, dtype=np.float32)
                else:
                    y = converter.convert(samples, tuning.pitch, tuning.blend,
                                          skip=pad, length=frames + overlap + pad)
                    y = y[:(frames + overlap) * hop].copy()
                if previous is not None:
                    y[:len(fade)] = previous * (1 - fade) + y[:len(fade)] * fade
                previous = y[frames * hop:].copy()
                out.write(volume(y[:count], tuning.gain))
                progress((start + count) / total)
        if stop.is_set():
            raise Cancelled
        output.replace(destination)


def best_offset(signal, previous, search):
    """Synchronized overlap-add (SOLA) alignment over at most 20 ms."""
    if not np.any(previous):
        return 0
    segment = signal[:len(previous) + search]
    dot = np.correlate(segment, previous, mode="valid")
    power = np.cumsum(np.r_[0.0, segment.astype(np.float64) ** 2])
    energy = power[len(previous):] - power[:-len(previous)]
    return int(np.argmax(dot / np.sqrt(energy + 1e-8)))


class LiveProcessor:
    # Express every interval in 10 ms model frames.
    context, guard, overlap, search, lookahead = 48, 2, 4, 2, 4

    def __init__(self, converter, block_ms):
        if block_ms not in (120, 200, 320, 480):
            raise ValueError("Unsupported live block size.")
        self.converter = converter
        self.block = block_ms // 10
        self.hop = converter.rate // 100
        self.window = self.guard + self.block + self.overlap + self.search + self.lookahead
        self.history = np.zeros((self.window + self.context) * 160, dtype=np.float32)
        self.fade = fade_in(self.hop * self.overlap)
        self.tail = np.zeros_like(self.fade)

    def process(self, samples, tuning):
        if len(samples) != self.block * 160:
            raise ValueError("Unexpected number of microphone samples.")
        self.history[:-len(samples)] = self.history[len(samples):]
        self.history[-len(samples):] = samples
        active = self.history[self.context * 160:]
        if np.max(np.abs(active)) < 10 ** (tuning.gate / 20):
            converted = np.zeros(self.window * self.hop, dtype=np.float32)
        else:
            converted = self.converter.convert(self.history, tuning.pitch, tuning.blend,
                                               skip=self.context, length=self.window)
        y = converted[self.guard * self.hop:]
        offset = best_offset(y, self.tail, self.search * self.hop)
        size = self.block * self.hop
        block = y[offset:offset + size].copy()
        block[:len(self.fade)] = self.tail * (1 - self.fade) + block[:len(self.fade)] * self.fade
        self.tail = y[offset + size:offset + size + len(self.fade)].copy()
        return volume(block, tuning.gain)
