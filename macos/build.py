"""Build a local arm64 Finder launcher backed by this project's Python framework."""
from pathlib import Path
import shutil
import subprocess
import sysconfig
import tempfile

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "RVC Mac.app"
CONTENTS = APP / "Contents"


def run(*args):
    subprocess.run(args, check=True)


def icon():
    from PySide6.QtCore import Qt, QRectF
    from PySide6.QtGui import QColor, QImage, QLinearGradient, QPainter

    image = QImage(1024, 1024, QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    background = QLinearGradient(100, 100, 924, 924)
    background.setColorAt(0, QColor("#353049"))
    background.setColorAt(1, QColor("#10111B"))
    painter.setBrush(background)
    painter.drawRoundedRect(QRectF(82, 82, 860, 860), 195, 195)
    wave = QLinearGradient(196, 0, 828, 0)
    wave.setColorAt(0, QColor("#a88bff"))
    wave.setColorAt(1, QColor("#58efd0"))
    painter.setBrush(wave)
    for i, height in enumerate([154, 315, 535, 246, 432, 267, 120]):
        painter.drawRoundedRect(QRectF(206 + 90*i, 512-height/2, 72, height), 36, 36)
    painter.end()
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp) / "RVC.iconset"
        folder.mkdir()
        for size in (16, 32, 128, 256, 512):
            for scale, suffix in ((1, ""), (2, "@2x")):
                bitmap = image.scaledToWidth(size * scale, Qt.SmoothTransformation)
                if not bitmap.save(str(folder / f"icon_{size}x{size}{suffix}.png")):
                    raise OSError("Could not render the application icon.")
        run("/usr/bin/iconutil", "-c", "icns", folder, "-o", CONTENTS / "Resources/RVC.icns")


def build():
    (CONTENTS / "MacOS").mkdir(parents=True, exist_ok=True)
    (CONTENTS / "Resources").mkdir(exist_ok=True)
    shutil.copyfile(ROOT / "macos/Info.plist", CONTENTS / "Info.plist")
    framework = sysconfig.get_config_var("PYTHONFRAMEWORKPREFIX")
    if not framework:
        raise SystemExit("Use a framework build of Python 3.13 from Homebrew or python.org.")
    lib = Path(framework) / "Python.framework/Versions/3.13/Python"
    # A Homebrew Python framework may require a newer OS than the wheel baseline.
    python_target = sysconfig.get_config_var("MACOSX_DEPLOYMENT_TARGET") or "14.0"
    target = max(14, int(str(python_target).split(".")[0]))
    run("/usr/bin/clang", "-arch", "arm64", f"-mmacosx-version-min={target}.0",
        "-fobjc-arc", "-I", sysconfig.get_path("include"), ROOT / "macos/main.m",
        "-framework", "AppKit", "-framework", "AVFoundation", lib,
        "-Wl,-export_dynamic", "-o", CONTENTS / "MacOS/RVCMac")
    icon()
    run("/usr/bin/codesign", "--force", "--sign", "-", APP)
    run("/usr/bin/codesign", "--verify", "--strict", APP)
    print(f"Ready. Double-click {APP.name} in {ROOT}.")


if __name__ == "__main__":
    build()
