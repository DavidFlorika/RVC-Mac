"""Core Audio I/O. PortAudio callbacks only move samples, never run the model."""
from collections import deque
import ctypes
from dataclasses import dataclass
from queue import Empty, Full, Queue
from time import monotonic

import numpy as np
import sounddevice as sd
import soxr

from .audio import LiveProcessor


@dataclass(frozen=True)
class Route:
    input_id: int
    output_id: int
    block_ms: int


def microphone_access():
    # The Finder launcher exposes this AVFoundation call to its embedded Python.
    request = getattr(ctypes.CDLL(None), "RVCRequestMicrophone", None)
    if request is not None and not request():
        raise PermissionError("Allow RVC Mac in System Settings → Privacy & Security → "
                              "Microphone, then reopen the app.")


class AudioBridge:
    def __init__(self, output_rate):
        self.incoming = Queue(maxsize=64)
        self.outgoing = deque(maxlen=2)
        self.pending = np.empty(0, dtype=np.float32)
        self.overruns = self.underruns = 0
        self.playing = False
        self.preroll = np.zeros(round(0.04 * output_rate), dtype=np.float32)

    def capture(self, data, frames, timing, status):
        if status.input_overflow:
            self.overruns += 1
        try:
            self.incoming.put_nowait((monotonic(), data[:, 0].copy()))
        except Full:
            self.overruns += 1

    def enqueue(self, audio):
        if len(self.outgoing) == self.outgoing.maxlen:
            self.overruns += 1
        self.outgoing.append(audio)

    def playback(self, output, frames, timing, status):
        output.fill(0)
        if status.output_underflow and self.playing:
            self.underruns += 1
        pos = 0
        while pos < frames:
            if not len(self.pending):
                if not self.outgoing:
                    if self.playing:
                        self.underruns += 1
                        self.playing = False
                    return
                if not self.playing:
                    # Leave a little room for inference jitter at startup/recovery.
                    self.pending = self.preroll
                    self.playing = True
                else:
                    self.pending = self.outgoing.popleft()
            count = min(frames - pos, len(self.pending))
            output[pos:pos + count] = self.pending[:count, None]
            self.pending = self.pending[count:]
            pos += count


def stream(converter, route, current_tuning, stop, notify, meter):
    input_info = sd.query_devices(route.input_id, "input")
    output_info = sd.query_devices(route.output_id, "output")
    sr_in = int(round(input_info["default_samplerate"]))
    sr_out = int(round(output_info["default_samplerate"]))
    channels = min(2, output_info["max_output_channels"])
    bridge = AudioBridge(sr_out)
    processor = LiveProcessor(converter, route.block_ms)
    block = processor.block * 160
    down = soxr.ResampleStream(sr_in, 16000, 1, quality="LQ")
    up = soxr.ResampleStream(converter.rate, sr_out, 1, quality="LQ")
    notify("Warming up the voice…")
    converter.convert(processor.history, skip=processor.context, length=processor.window)
    if stop.is_set():
        return
    notify("Requesting microphone access…")
    microphone_access()
    if stop.is_set():
        return
    buffered = np.empty(0, dtype=np.float32)
    with sd.OutputStream(device=route.output_id, channels=channels, samplerate=sr_out,
                         blocksize=0, latency="low", dtype="float32", callback=bridge.playback) as output, \
         sd.InputStream(device=route.input_id, channels=1, samplerate=sr_in,
                        blocksize=0, latency="low", dtype="float32", callback=bridge.capture) as mic:
        notify("Live")
        last_input = monotonic()
        while not stop.is_set():
            if not mic.active or not output.active:
                raise RuntimeError("An audio device disconnected. Reopen RVC Mac and check routing.")
            try:
                captured, audio = bridge.incoming.get(timeout=0.1)
            except Empty:
                if monotonic() - last_input > 3:
                    raise RuntimeError("Audio stopped. Check your input device and microphone access.")
                continue
            last_input = monotonic()
            if last_input - captured > route.block_ms * 0.002:
                bridge.overruns += 1
                continue
            buffered = np.concatenate((buffered, down.resample_chunk(audio)))
            while len(buffered) >= block and not stop.is_set():
                samples, buffered = buffered[:block], buffered[block:]
                start = monotonic()
                rendered = processor.process(samples, current_tuning())
                bridge.enqueue(up.resample_chunk(rendered))
                meter(float(np.max(np.abs(samples))), float(np.max(np.abs(rendered))),
                      round((monotonic() - start) * 1000), bridge.overruns + bridge.underruns)
