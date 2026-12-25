"""English source strings and Simplified Chinese translations for the desktop UI."""

LANGUAGES = (("English", "en"), ("简体中文", "zh_CN"))

ZH = {
    "Language": "语言",
    "Compute": "计算设备",
    "Compute device": "计算设备",
    "Automatic": "自动",
    "Automatic tries Apple Metal first and can retry on CPU.": "优先使用 Apple Metal，出错时自动尝试 CPU。",
    "Voice": "音色",
    "Speaker ID": "说话人编号",
    "Use 0 for a single-speaker voice.": "单人音色模型请选择 0。",
    "RVC model": "RVC 音色模型",
    "Choose model (.pth)…": "选择模型 (.pth)…",
    "Retrieval index  ·  Optional": "检索索引  ·  可选",
    "Choose index (.index)…": "选择索引 (.index)…",
    "Clear": "清除",
    "Pitch": "变调",
    " st": " 半音",
    "Index mix": "检索比例",
    "Output gain": "输出增益",
    "Microphone": "麦克风",
    "Audio file": "音频文件",
    "No device detected": "未检测到设备",
    "Input device": "输入设备",
    "Output device": "输出设备",
    "Processing block": "处理块时长",
    "Increase the block size if you hear gaps.": "如果声音断断续续，请增大处理块时长。",
    "Noise gate": "噪声门",
    "Input": "输入",
    "Output": "输出",
    "Use headphones to avoid feedback.": "请佩戴耳机，避免啸叫。",
    "Source recording": "源音频",
    "Choose audio…": "选择音频…",
    "Drop an audio file here": "将音频文件拖到这里",
    "WAV, FLAC, AIFF, OGG or MP3": "WAV、FLAC、AIFF、OGG 或 MP3",
    "{duration:.1f} s  ·  {rate:,} Hz": "{duration:.1f} 秒  ·  {rate:,} Hz",
    "{duration:.1f} s  ·  {rate:,} Hz  ·  First 30 s shown": "{duration:.1f} 秒  ·  {rate:,} Hz  ·  仅预览前 30 秒",
    "Export": "导出",
    "Mono WAV  ·  16-bit PCM  ·  Model sample rate": "单声道 WAV  ·  16 位 PCM  ·  模型采样率",
    "Open output folder": "打开输出文件夹",
    "Choose a file": "选择文件",
    "FAISS index": "FAISS 索引",
    "Audio": "音频",
    "Save converted audio": "保存转换后的音频",
    "OK": "确定",
    "Start live": "开始变声",
    "Stop": "停止",
    "Cancel": "取消",
    "Convert to WAV…": "转换为 WAV…",
    "Choose an RVC voice model to begin.": "请先选择 RVC 音色模型。",
    "Processing stays on this Mac.": "所有音频均在本机处理。",
    "Use only trusted model and index files.": "请只使用来源可信的模型和索引文件。",
    "Connect input and output devices, then reopen RVC Mac.": "请连接输入和输出设备，然后重新打开 RVC Mac。",
    "Choose or drop a source recording.": "请选择或拖入源音频。",
    "Ready for live conversion": "已准备好实时变声",
    "Ready to export": "已准备好导出",
    "The first run can take a few seconds.": "首次运行可能需要几秒钟。",
    "Loading voice…": "正在加载音色模型…",
    "Warming up the voice…": "正在预热音色模型…",
    "Requesting microphone access…": "正在请求麦克风权限…",
    "Converting audio…": "正在转换音频…",
    "Live": "实时变声中",
    "Live  ·  {ms} ms processing": "实时变声中  ·  处理耗时 {ms} 毫秒",
    "Live  ·  {ms} ms processing  ·  {drops} gaps, try a larger block":
        "实时变声中  ·  处理耗时 {ms} 毫秒  ·  中断 {drops} 次，请增大处理块时长",
    "CPU fallback": "已切换至 CPU",
    "No pitch control": "不支持变调",
    "Stopping…": "正在停止…",
    "Stopped": "已停止",
    "WAV saved": "WAV 文件已保存",
    "Export cancelled": "已取消导出",

    # Errors raised by the file, model and live audio paths.
    "Choose a nonempty recording.": "请选择非空的录音文件。",
    "The WAV already exists. Choose another filename.": "此 WAV 文件已存在，请更换文件名。",
    "The input has empty or invalid audio samples.": "源音频为空或包含无效的音频采样。",
    "Choose a .wav output filename.": "请使用以 .wav 结尾的输出文件名。",
    "Choose a different output file to preserve the source.": "为保留源文件，请选择其他输出文件。",
    "Choose a recording with at least one audio sample.": "请选择包含音频数据的录音文件。",
    "Unsupported live block size.": "不支持当前处理块时长。",
    "Unexpected number of microphone samples.": "麦克风输入的采样数异常。",
    "Allow RVC Mac in System Settings → Privacy & Security → Microphone, then reopen the app.":
        "请在「系统设置 → 隐私与安全性 → 麦克风」中允许 RVC Mac 访问麦克风，然后重新打开应用。",
    "An audio device disconnected. Reopen RVC Mac and check routing.": "音频设备已断开，请重新打开 RVC Mac 并检查输入输出设备。",
    "Audio stopped. Check your input device and microphone access.": "音频已停止，请检查输入设备和麦克风权限。",
    "Could not read {name} as a weights-only checkpoint. Use a trusted, exported RVC model.":
        "无法以仅加载权重的方式读取 {name}。请选择来源可信、已导出的 RVC 模型。",
    "Choose an exported RVC .pth with config and weight. Training checkpoints such as G_ or D_ files cannot be used.":
        "请选择含 config 和 weight 的 RVC 推理模型（.pth）。不能直接使用 G_ 或 D_ 开头的训练文件。",
    "The voice has an invalid RVC configuration or speaker table.": "音色模型的 RVC 配置或说话人信息无效。",
    "This voice accepts speaker IDs 0 to {maximum}.": "此模型支持的说话人编号为 0 至 {maximum}。",
    "Expected a 32, 40 or 48 kHz RVC voice with 10 ms frames.": "请选择帧长为 10 毫秒、采样率为 32、40 或 48 kHz 的 RVC 模型。",
    "Unsupported RVC version {version}. Choose a v1 or v2 model.": "不支持 RVC {version}，请选择 v1 或 v2 模型。",
    "Incomplete voice model. Missing {key}.": "音色模型不完整，缺少 {key}。",
    "Unknown compute device.": "未知的计算设备。",
    "Metal is unavailable. Choose Automatic or CPU.": "Metal 不可用，请选择「自动」或 CPU。",
    "Expected finite mono audio of at least 40 ms.": "请使用至少 40 毫秒、采样值有效的单声道音频。",
    "Invalid audio range or index blend.": "音频范围或检索比例无效。",
    "The model produced invalid audio. Check the checkpoint.": "模型输出的音频无效，请检查模型文件。",
    "Select a populated 256-dimensional L2 .index for this model.": "请为此模型选择已写入特征的 256 维 L2 索引（.index）。",
    "Select a populated 768-dimensional L2 .index for this model.": "请为此模型选择已写入特征的 768 维 L2 索引（.index）。",
    "Could not start the FAISS worker. Check the index and installation.": "无法启动 FAISS 进程，请检查索引和安装环境。",
    "Voice features and index dimensions do not match.": "音色特征与索引维度不匹配。",
    "FAISS search failed. Clear the index or use a matching RVC index.": "FAISS 检索失败，请清除索引或选择匹配的 RVC 索引。",
}


class ModelError(ValueError):
    """Keep variable values separate until the window chooses the display language."""

    def __init__(self, template, **values):
        super().__init__(template.format(**values))
        self.template = template
        self.values = values


class Translations:
    """Retain each control's current source message, including transient status text."""

    def __init__(self, code):
        self.code = code if code in dict(LANGUAGES).values() else "en"
        self._bindings = {}

    def __call__(self, source, **values):
        if callable(source):
            return source(self)
        template = ZH.get(source, source) if self.code == "zh_CN" else source
        return template.format(**values) if values else template

    def bind(self, setter, source, **values):
        # Updating a status label replaces its old message, even during a live session.
        self._bindings[setter] = (source, values)
        setter(self(source, **values))

    def switch(self, code):
        self.code = code
        for setter, (source, values) in self._bindings.items():
            setter(self(source, **values))

    def error(self, error):
        if isinstance(error, ModelError):
            return self(error.template, **error.values)
        text = str(error) or type(error).__name__
        if self.code == "zh_CN" and text not in ZH:
            return "操作失败。请检查文件、设备和设置。\n\n详细信息\n" + text
        return self(text)
