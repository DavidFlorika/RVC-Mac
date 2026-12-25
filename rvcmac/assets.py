"""Install the pinned shared checkpoints. Only this module's CLI downloads files."""
import hashlib
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "assets"
REVISION = "e6d0c1a17da07c33557852f9dfa2bd44cc75737d"
BASE = f"https://huggingface.co/lj1995/VoiceConversionWebUI/resolve/{REVISION}"
FILES = {
    "hubert_base/config.json": "0346950779dfb7f9316fa74ed846e2b8a22a08eedfdc5387b73f327cb1a4a7cf",
    "hubert_base/preprocessor_config.json": "7c1976a680fb7acc757cd36fb08eef878fa36c70b4c9d2d595df9c608bbbbf0e",
    "hubert_base/pytorch_model.bin": "cc8c20f4b90a520757260197a3ff2505705a7adbd20ad9eeaa4e1a9b38442ef5",
    "rmvpe/rmvpe.pt": "6d62215f4306e3ca278246188607209f09af3dc77ed4232efdd069798c4ec193",
}


def verified(path, digest):
    if not path.is_file():
        return False
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest() == digest


def install():
    for name, digest in FILES.items():
        path = ASSETS / name
        if not verified(path, digest):
            path.parent.mkdir(parents=True, exist_ok=True)
            remote = "rmvpe.pt" if name == "rmvpe/rmvpe.pt" else name
            print(f"Downloading {name}", flush=True)
            with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
                download = Path(tmp) / path.name
                subprocess.run([
                    "/usr/bin/curl", "--fail", "--location", "--proto", "=https",
                    "--retry", "3", "--progress-bar", "--output", download, f"{BASE}/{remote}",
                ], check=True)
                if not verified(download, digest):
                    raise ValueError(f"Checksum mismatch for {name}. Please retry setup.")
                download.replace(path)
        print(f"Verified {name}")


if __name__ == "__main__":
    install()
