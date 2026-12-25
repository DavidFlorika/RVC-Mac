<div align="center">

<h1>RVC Mac</h1>
Real-time voice changing and audio file conversion for Macs with Apple silicon<br><br>

[![Apple Silicon · macOS 14+](./docs/images/macos.svg)](#setup)
[![MIT license](./docs/images/license.svg)](./LICENSE)
[![Hugging Face models](./docs/images/models.svg)](https://huggingface.co/lj1995/VoiceConversionWebUI/tree/main)

[**Setup**](#setup) | [**Models and folders**](#models-and-folders) | [**Getting started**](#getting-started) | [**FAQ**](#faq) | [**Original RVC**](https://github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI)

**English** | [**简体中文**](./README.zh-CN.md)

</div>

> If **RVC Mac.app** is already in the project folder, double-click it to launch. If you’re installing from source for the first time, start with [Setup](#setup).

> **Language** in the upper-right corner switches the interface between **English** and **简体中文**. In Chinese, choose **语言 → English** to switch back. Changes take effect immediately, even during conversion. The app remembers your choice next time.

> You’ll need your own exported RVC voice model (`.pth`). Setup downloads HuBERT and RMVPE. Your `.pth` file supplies the target voice.

<table>
  <tr>
    <th width="50%" align="center">Audio file conversion</th>
    <th width="50%" align="center">Live microphone</th>
  </tr>
  <tr>
    <td align="center"><a href="./docs/images/audio-file.png"><img src="./docs/images/audio-file.png" alt="Audio file conversion with a waveform preview and export format on the right"></a></td>
    <td align="center"><a href="./docs/images/microphone.png"><img src="./docs/images/microphone.png" alt="Live microphone controls with input and output devices, a noise gate and level meters on the right"></a></td>
  </tr>
  <tr>
    <td align="center"><a href="#audio-file-conversion"><b>Audio file</b></a></td>
    <td align="center"><a href="#live-microphone"><b>Microphone</b></a></td>
  </tr>
  <tr>
    <td align="center">Drop in a recording, adjust the pitch and export a WAV.</td>
    <td align="center">Select your microphone and headphones, then click <b>Start live</b>.</td>
  </tr>
</table>

The screenshots show example filenames and audio devices. Click either image to enlarge it.

## Introduction

RVC Mac brings live voice changing and file conversion together in one macOS desktop window. It’s based on the [open-source RVC-Project WebUI](https://github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI/tree/81eed5e8f68b6bed1789f682fe78cdd324495afc).

+ Use single-speaker or multi-speaker RVC v1 and v2 models, with or without pitch guidance (F0).
+ Extract speech features from 16 kHz audio with HuBERT and estimate pitch with [RMVPE](#credits) for F0 models.
+ Load a matching FAISS index and adjust how much the retrieved features influence the voice.
+ Run inference on the Apple GPU through PyTorch’s MPS backend or use the CPU.
+ Connect microphones, headphones, audio interfaces and existing virtual audio devices through Core Audio.

After setup, the app works offline. Recordings and models stay on your Mac. Live mode processes audio in memory. Only file conversion writes a WAV. This build focuses on inference and leaves training, model merging and vocal separation to other tools.

## Setup

RVC Mac targets **Apple M-series Macs (M1 through M6)** running **macOS 14 or later** with native **arm64 Python 3.13**. Hardware testing so far covers the M4. See [Test results](#test-results) for details.

### Prerequisites

Unpack the source into a writable folder. Allow about 3 GB of free space for dependencies, downloads and caches, plus space for your voice models and indexes.

Open Terminal with Rosetta turned off. The following command should print `arm64`.

```bash
uname -m
```

If you haven’t installed Apple’s Command Line Tools, run this command and follow the prompts.

```bash
xcode-select --install
```

Install a Python 3.13 build compatible with your macOS version from [python.org](https://www.python.org/downloads/macos/). If you already use Homebrew, you can install it with this command.

```bash
brew install python@3.13
```

### Run the installer

Double-click **Setup.command** in Finder, or open Terminal in the project folder and run the following command.

```bash
bash Setup.command
```

The first installation requires an internet connection. Setup creates a `.venv` virtual environment, installs pinned dependencies and downloads about 370 MB of shared model files from [Hugging Face](https://huggingface.co/lj1995/VoiceConversionWebUI/tree/main). It verifies the SHA-256 checksums, then builds and signs **RVC Mac.app** locally. It does not install a system audio driver.

## Models and folders

Keep the following files and folders together after installation. Finder hides the `.venv` folder by default.

```text
RVC-Mac/
├── RVC Mac.app
├── Setup.command
├── .venv/
├── assets/
│   ├── hubert_base/
│   │   ├── config.json
│   │   ├── preprocessor_config.json
│   │   └── pytorch_model.bin
│   └── rmvpe/
│       └── rmvpe.pt
├── infer/
├── macos/
└── rvcmac/
```

You can keep your own voice models and indexes in any readable folder. Drag them into the app window to select them.

| File | Purpose | What to choose |
| --- | --- | --- |
| `.pth` (required) | Supplies the target voice | An exported inference model with `config` and `weight` at 32, 40 or 48 kHz. Use the training tool to export an inference model from training checkpoints such as `G_*.pth` and `D_*.pth`. |
| `.index` (optional) | Finds features similar to the input speech | A matching FAISS L2 index populated with voice features, often named `added_…index`. RVC v1 uses 256 dimensions and v2 uses 768. |

Only load trusted files and use voices and recordings you have permission to use. The app loads weights with PyTorch’s `weights_only` mode. FAISS runs in a separate local process to prevent OpenMP conflicts with PyTorch. That process runs without a security sandbox.

## Getting started

Double-click **RVC Mac.app**. On the left, choose your `.pth` under **RVC model**, then optionally choose its `.index` under **Retrieval index**. Switching voices clears the previous index. Leave **Speaker ID** at `0` for a single-speaker model. For a multi-speaker model, use the speaker number listed in its documentation.

Use **Compute** in the upper-right corner to choose where inference runs. Start with **Automatic**.

| Option | How it works |
| --- | --- |
| Automatic | Tries Metal in float32 precision and falls back to the CPU if Metal is unavailable or a Metal operation fails. The status line shows the active backend. |
| Metal | Runs the neural networks on the Apple GPU. Requires MPS support. |
| CPU | Runs the neural networks on the CPU. Useful for troubleshooting compatibility issues. |

The pitch spectrogram and FAISS search always run on the CPU.

### Live microphone

1. Connect headphones and any audio interface before opening the app. Start at low volume to avoid feedback.
2. Select **Microphone**. Set **Input device** to your microphone and **Output device** to your headphones or another Core Audio output.
3. Click **Start live**. The app loads and warms up the model before requesting microphone access. Allow access when macOS prompts you.
4. Speak into the microphone and watch the **Input** and **Output** meters. You can adjust the controls below while live. Click **Stop** to close both streams.

| Control | How to adjust it |
| --- | --- |
| Pitch | Raise or lower pitch in semitones. Positive values raise it and negative values lower it. Only F0 models support pitch changes. |
| Index mix | Increase the value to give retrieved features more influence. Select an index to enable this control. |
| Output gain | Raise the gain for quiet output or lower it if you hear distortion. |
| Noise gate | If quiet speech cuts out, try lowering the threshold from −55 dB to −60 dB. |

**How can I reduce latency?** Start with **Processing block** at 200 ms. If playback is smooth, try 120 ms. If you hear dropouts or see a `gaps` warning, stop live mode, select 320 ms or 480 ms and start again.

**How can I send the converted voice to another app?** If you have a virtual audio device such as BlackHole 2ch, select it as RVC Mac’s output and as the receiving app’s microphone. Keep the receiving app’s speaker output on your headphones. RVC Mac does not register its own virtual microphone.

### Audio file conversion

1. Select **Audio file**. Click **Choose audio…** or drop in a WAV, AIFF, FLAC, OGG or MP3 file. The waveform previews up to the first 30 seconds. Conversion processes the entire recording.
2. Adjust pitch, index mix and output gain. Click **Convert to WAV…** and choose where to save the result.
3. Click **Open output folder** when conversion finishes. The app mixes multichannel input down to mono and exports a 16-bit PCM WAV at the voice model’s sample rate.

The source recording stays intact. If you cancel or conversion fails, any existing destination file also stays intact.

## FAQ

**Why is my microphone silent or a new device missing?**

Open System Settings → Privacy & Security → Microphone and allow access for RVC Mac. Quit and reopen the app after changing permissions or connecting devices. On a multichannel audio interface, check that channel 1 has a signal.

**How do I fix audio dropouts, distortion or unresponsive pitch controls?**

Try a larger processing block, lower output gain or wired headphones. You can also click **Clear** to remove the index and compare **Automatic** with **CPU**. If the status line shows `No pitch control`, the current model ignores pitch adjustments.

**Why won’t my model or index load?**

Try the exported `.pth` on its own first. If conversion works, add the matching `.index`. A trained index needs stored features before it can retrieve anything. If HuBERT or RMVPE files are missing or damaged, rerun **Setup.command** to verify and restore them.

**Can I copy the app to Applications or another Mac?**

The launcher depends on the local Python framework and project folder. It’s ad-hoc signed on your Mac and hasn’t been notarized by Apple. Keep the app in the project folder and create an alias in Applications or drag the app to the Dock. Rerun **Setup.command** after moving the folder or replacing Python. To install on another Mac, copy the source without `.venv` or the generated `.app`, then run setup on that Mac.

## Test results

Run these commands from the project folder to check dependencies, the launcher and the conversion workflow. The launch check briefly opens the window, checks the FAISS worker and reports Metal availability and the Core Audio device count. The automated tests use synthetic signals and simulated audio streams. They leave your microphone off.

```bash
.venv/bin/python -m pip check
"RVC Mac.app/Contents/MacOS/RVCMac" --smoke-test
.venv/bin/python -m unittest discover -s tests -v
```

The test machine ran **macOS 26.7.3 and Python 3.13 on an Apple M4**. The desktop app converted a test tone to WAV on Metal using a temporary inference model from the upstream VCTK v2 generator and a synthetic FAISS index.

| M4 live conversion simulation | Result |
| --- | --- |
| Input / output sample rates | 44.1 kHz / 48 kHz |
| Test length | 22 consecutive blocks of 200 ms each |
| Processing time per block after warm-up | 82–110 ms, median 96 ms |
| Simulated buffer gaps | 0 |

> The 96 ms figure measures median processing time for one block. End-to-end latency also includes audio capture, lookahead, overlap, buffering and device latency. The physical microphone and speakers stayed off during testing. Other M-series chips have yet to be tested on hardware.

## Credits

+ [RVC-Project / Retrieval-based-Voice-Conversion-WebUI](https://github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI)
+ [ContentVec](https://github.com/auspicious3000/contentvec)
+ [VITS](https://github.com/jaywalnut310/vits)
+ [HiFi-GAN](https://github.com/jik876/hifi-gan)
+ [RMVPE](https://github.com/Dream-High/RMVPE). [yxlllc](https://github.com/yxlllc/RMVPE) and [RVC-Boss](https://github.com/RVC-Boss) trained and tested the pitch model.

Thank you to [everyone who contributed to RVC](https://github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI/graphs/contributors)!

[MIT license](./LICENSE) | [Source and third-party notices](./THIRD_PARTY.md)
