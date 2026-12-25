<div align="center">

<h1>RVC Mac</h1>
适用于 Apple 芯片 Mac 的实时变声器与音频转换工具<br><br>

[![Apple Silicon · macOS 14+](./docs/images/macos.svg)](#环境配置)
[![MIT 许可证](./docs/images/license.svg)](./LICENSE)
[![Hugging Face 模型仓库](./docs/images/models.svg)](https://huggingface.co/lj1995/VoiceConversionWebUI/tree/main)

[**环境配置**](#环境配置) | [**模型与运行目录**](#模型与运行目录) | [**开始使用**](#开始使用) | [**常见问题**](#常见问题) | [**原版 RVC**](https://github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI)

[**English**](./README.md) | **简体中文**

</div>

> 如果项目文件夹里已经有 **RVC Mac.app**，双击即可启动。第一次从源码安装，请先看[环境配置](#环境配置)。

> 在窗口右上角选择 **Language → 简体中文** 可切换到中文界面。选择 **语言 → English** 即可切回英文。切换立即生效，不会中断正在进行的转换。下次启动时会保留你的语言选择。

> 请自备已导出的 RVC 音色模型（`.pth`）。安装程序会下载 HuBERT 和 RMVPE，目标音色由你选择的 `.pth` 文件提供。

<table>
  <tr>
    <th width="50%" align="center">音频文件转换</th>
    <th width="50%" align="center">麦克风实时变声</th>
  </tr>
  <tr>
    <td align="center"><a href="./docs/images/audio-file-zh-CN.png"><img src="./docs/images/audio-file-zh-CN.png" alt="音频文件转换界面，右侧显示录音波形和导出格式"></a></td>
    <td align="center"><a href="./docs/images/microphone-zh-CN.png"><img src="./docs/images/microphone-zh-CN.png" alt="实时变声界面，右侧可选择输入输出设备、调节噪声门并查看电平"></a></td>
  </tr>
  <tr>
    <td align="center"><a href="#音频文件转换"><b>音频文件</b></a></td>
    <td align="center"><a href="#麦克风实时变声"><b>麦克风</b></a></td>
  </tr>
  <tr>
    <td align="center">拖入录音，调整音调，导出 WAV 文件。</td>
    <td align="center">选择麦克风和耳机，点击<b>开始变声</b>即可。</td>
  </tr>
</table>

图中的文件名和音频设备仅作示例。点击截图可查看大图。

## 简介

RVC Mac 基于 [RVC-Project 的开源项目](https://github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI/tree/81eed5e8f68b6bed1789f682fe78cdd324495afc) 开发，在同一个 macOS 桌面窗口中提供实时变声和文件转换两种模式。

+ 支持 RVC v1、v2 的单人和多人音色模型，兼容带或不带基频（F0）的模型。
+ 使用 HuBERT 从 16 kHz 音频中提取语音特征。对于带 F0 的模型，使用 [RMVPE](#参考项目) 提取音高。
+ 可加载配套的 FAISS 索引，自行调节检索特征的混合比例。
+ 支持通过 PyTorch 的 MPS 后端使用 Apple GPU 加速，也可选择 CPU 推理。
+ 通过 Core Audio 连接麦克风、耳机、外置声卡和已有的虚拟音频设备。

安装完成后可以离线使用。录音和模型均在本机处理。实时变声只在内存中处理音频，文件转换时才会写入 WAV。此版本专注于推理，未包含模型训练、模型融合或人声分离功能。

## 环境配置

本项目面向搭载 **Apple M 系列芯片（M1 至 M6）** 的 Mac，要求 **macOS 14 或更高版本** 和原生 **arm64 Python 3.13**。目前已在 M4 上实测，详见[测试记录](#测试记录)。

### 准备环境

请将源码解压到有写入权限的文件夹，预留约 3 GB 空间用于安装依赖、下载模型和存放缓存。个人音色模型及索引所需的空间另计。

打开「终端」，确认没有通过 Rosetta 运行。执行下方命令，输出应为 `arm64`。

```bash
uname -m
```

如果尚未安装 Apple 命令行工具，请执行以下命令并按提示完成安装。

```bash
xcode-select --install
```

从 [Python 官网](https://www.python.org/downloads/macos/) 安装适用于当前 macOS 版本的 Python 3.13。已经使用 Homebrew 的用户也可以执行以下命令。

```bash
brew install python@3.13
```

### 一键安装

在「访达」中双击 **Setup.command**，或在终端中进入项目根目录后执行以下命令。

```bash
bash Setup.command
```

首次安装需要联网。脚本会创建 `.venv` 虚拟环境，安装指定版本的依赖，从 [Hugging Face 模型仓库](https://huggingface.co/lj1995/VoiceConversionWebUI/tree/main) 下载约 370 MB 的共用模型文件并校验 SHA-256，最后在本机生成并签名 **RVC Mac.app**。安装脚本不会添加系统音频驱动。

## 模型与运行目录

安装完成后，请保留以下目录结构。以点开头的 `.venv` 文件夹在「访达」中默认隐藏。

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

自己的音色模型和索引可以放在任意可读文件夹，直接拖入窗口即可。

| 文件 | 用途 | 选择方法 |
| --- | --- | --- |
| `.pth`（必选） | 提供目标音色 | 选择含 `config` 和 `weight` 的推理模型，支持 32、40、48 kHz。训练时生成的 `G_*.pth` 和 `D_*.pth` 需要先用训练工具导出。 |
| `.index`（可选） | 检索与输入语音相近的特征 | 选择和音色配套、已写入特征的 FAISS L2 索引，文件名常以 `added_` 开头。v1 对应 256 维，v2 对应 768 维。 |

请仅使用来源可信的文件，并确保你有权使用相应的音色和录音。应用通过 PyTorch 的 `weights_only` 模式加载权重。FAISS 在独立的本地进程中运行，以避免与 PyTorch 的 OpenMP 运行库冲突。该进程不提供安全沙箱。

## 开始使用

双击 **RVC Mac.app**，在左侧 **RVC 音色模型** 中选择 `.pth`，然后按需在 **检索索引** 中选择 `.index`。切换音色时，程序会清除上一个索引。单人模型的 **说话人编号** 保持为 `0`，多人模型请按模型说明选择说话人编号。

右上角的 **计算设备** 用于选择推理设备。初次使用建议保留 **自动**。

| 选项 | 运行方式 |
| --- | --- |
| 自动 | 优先使用 Metal，以 float32 精度推理。Metal 不可用或运行出错时，自动尝试 CPU。窗口底部会显示实际使用的后端。 |
| Metal | 指定使用 Apple GPU 运行神经网络，需要 MPS 可用。 |
| CPU | 使用 CPU 运行神经网络，适合排查兼容性问题。 |

无论选择哪种模式，音高提取中的频谱计算和 FAISS 检索都在 CPU 上完成。

### 麦克风实时变声

1. 先连接耳机和声卡，再打开应用。建议从较低音量开始，避免扬声器回放引起啸叫。
2. 选择 **麦克风**，将 **输入设备** 设为麦克风，**输出设备** 设为耳机或其他 Core Audio 输出设备。
3. 点击 **开始变声**。程序会先加载并预热模型，再请求麦克风权限。首次使用时，请在 macOS 弹窗中允许访问麦克风。
4. 对着麦克风说话，观察 **输入** 和 **输出** 电平。变声过程中可以随时调整下表中的参数。点击 **停止** 即可关闭输入和输出。

| 参数 | 调节方法 |
| --- | --- |
| 变调（Pitch） | 以半音为单位，正值升调，负值降调。仅带 F0 的模型支持变调。 |
| 检索比例（Index mix） | 数值越大，检索到的特征占比越高。选择索引后可调。 |
| 输出增益（Output gain） | 声音过小可适当调高，出现破音时尝试调低。 |
| 噪声门（Noise gate） | 如果轻声说话时声音被截断，可将阈值从 −55 dB 调至 −60 dB。 |

**如何降低延迟？** 建议先将 **处理块时长** 设为 200 ms。运行流畅时可尝试 120 ms。若声音断续或出现 `中断` 提示，先停止变声，改用 320 ms 或 480 ms 后重新开始。

**如何把变声后的声音传给其他应用？** 如果已安装 BlackHole 2ch 等虚拟音频设备，将它同时设为 RVC Mac 的输出设备和接收应用的麦克风。接收应用的扬声器仍选耳机。RVC Mac 本身不会注册虚拟麦克风。

### 音频文件转换

1. 选择 **音频文件**，点击 **选择音频…** 或直接拖入 WAV、AIFF、FLAC、OGG 或 MP3 文件。窗口最多预览前 30 秒的波形，转换时会处理整段录音。
2. 调整变调、检索比例和输出增益，点击 **转换为 WAV…**，选择保存位置。
3. 转换完成后，点击 **打开输出文件夹** 查看结果。程序会将多声道输入混合为单声道，按模型的采样率导出 16 位 PCM WAV。

转换会保留源文件。中途取消或转换失败时，已有的目标文件也会保留。

## 常见问题

**麦克风没有声音，或找不到新接入的设备？**

打开「系统设置 → 隐私与安全性 → 麦克风」，允许 RVC Mac 访问麦克风。修改权限或接入新设备后，请退出并重新打开应用。使用多通道声卡时，请确认第 1 通道有输入信号。

**声音断续、失真，或调节音高没有效果？**

尝试增大处理块、降低输出增益或改用有线耳机。也可以点击 **清除** 清除索引，对比 **自动** 和 **CPU** 的效果。若底部显示 `不支持变调`，说明当前模型不支持变调。

**模型或索引加载失败？**

先单独加载已导出的 `.pth`。如果可以正常转换，再添加配套的 `.index`。只有训练信息、尚未写入特征的空索引无法用于检索。若 HuBERT 或 RMVPE 文件缺失或损坏，重新运行 **Setup.command** 即可校验并补齐。

**能否将应用单独复制到「应用程序」或另一台 Mac？**

启动器依赖本机 Python 和项目目录，采用本地临时签名（ad hoc），未经 Apple 公证。请将应用保留在项目根目录，可以在「应用程序」中创建替身，或将应用拖到程序坞。移动整个项目或更换 Python 后，请重新运行 **Setup.command**。换电脑时只需复制源码，跳过 `.venv` 和生成的 `.app`，再在新 Mac 上运行安装脚本。

## 测试记录

在项目根目录执行以下命令，可依次检查依赖、启动器和转换流程。启动检查会短暂打开窗口，检查 FAISS 进程，并显示 Metal 可用状态和 Core Audio 设备数量。自动化测试使用合成信号及模拟音频流，不会打开麦克风。

```bash
.venv/bin/python -m pip check
"RVC Mac.app/Contents/MacOS/RVCMac" --smoke-test
.venv/bin/python -m unittest discover -s tests -v
```

实测环境为 **Apple M4、macOS 26.7.3、Python 3.13**。文件转换测试使用由上游 VCTK v2 生成器临时导出的推理模型、合成 FAISS 索引和测试音，在 Metal 上完成了 WAV 导出。

| M4 实时变声模拟测试 | 结果 |
| --- | --- |
| 输入 / 输出采样率 | 44.1 kHz / 48 kHz |
| 测试长度 | 连续 22 个音频块，每块 200 ms |
| 预热后每块处理耗时 | 82–110 ms，中位数 96 ms |
| 模拟缓冲中断次数 | 0 |

> 表中的 96 ms 是单个音频块的处理耗时中位数。实际端到端延迟还包括音频采集、前瞻、重叠处理、缓冲和设备延迟。本次测试未启用实体麦克风和扬声器，也未在其他型号的 M 系列芯片上实测。

## 参考项目

+ [RVC-Project / Retrieval-based-Voice-Conversion-WebUI](https://github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI)
+ [ContentVec](https://github.com/auspicious3000/contentvec)
+ [VITS](https://github.com/jaywalnut310/vits)
+ [HiFi-GAN](https://github.com/jik876/hifi-gan)
+ [RMVPE](https://github.com/Dream-High/RMVPE)，预训练模型由 [yxlllc](https://github.com/yxlllc/RMVPE) 和 [RVC-Boss](https://github.com/RVC-Boss) 训练和测试。

感谢 [RVC 项目的所有贡献者](https://github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI/graphs/contributors)！

[MIT 开源协议](./LICENSE) | [源码来源及第三方许可说明](./THIRD_PARTY.md)
