# Sources and notices

This project adapts the [RVC-Project voice conversion WebUI at commit 81eed5e](https://github.com/RVC-Project/Retrieval-based-Voice-Conversion-WebUI/tree/81eed5e8f68b6bed1789f682fe78cdd324495afc). Its original copyright notices and MIT terms appear in [LICENSE](LICENSE).

- `infer/module/` contains the RVC synthesizers and related neural network layers. The Mac copy omits the discriminator classes and an unused SciPy import. Attention padding uses shorter, equivalent padding specifications for Metal.
- `infer/rmvpe.py` retains the RMVPE neural network layers. The Mac implementation supplies the spectrogram, pitch decoding and device handling in `rvcmac/engine.py`.
- The Mac converter adapts the upstream HuBERT projection, pitch quantization, RVC checkpoint handling and nearest-neighbour retrieval. The application, installation, Core Audio routing and file tools live in `macos/` and `rvcmac/`.

The upstream authors credit [VITS](https://github.com/jaywalnut310/vits), [HiFi-GAN](https://github.com/jik876/hifi-gan) and [ContentVec](https://github.com/auspicious3000/contentvec). Their notices are included in [licenses](licenses). The pitch estimator is based on [RMVPE](https://github.com/Dream-High/RMVPE) with pretrained weights credited by RVC to [yxlllc](https://github.com/yxlllc/RMVPE) and [RVC-Boss](https://github.com/RVC-Boss).

Setup retrieves the shared HuBERT and RMVPE files from the [RVC model repository](https://huggingface.co/lj1995/VoiceConversionWebUI/tree/e6d0c1a17da07c33557852f9dfa2bd44cc75737d). See [rvcmac/assets.py](rvcmac/assets.py) for the pinned revision and checksums. User-selected voice models, indexes and recordings retain their own terms.

Python dependencies are installed from PyPI into a local virtual environment. Their individual licenses apply, including those for [PySide6 and Qt](https://doc.qt.io/qtforpython-6/licenses.html), [PyTorch](https://github.com/pytorch/pytorch/blob/main/LICENSE), [Transformers](https://github.com/huggingface/transformers/blob/main/LICENSE), [FAISS](https://github.com/facebookresearch/faiss/blob/main/LICENSE), [sounddevice](https://python-sounddevice.readthedocs.io/), [SoundFile](https://python-soundfile.readthedocs.io/), [soxr](https://github.com/dofuuz/python-soxr) and [NumPy](https://numpy.org/doc/stable/license.html). Package metadata and notices are under `.venv/lib/python3.13/site-packages/`.
