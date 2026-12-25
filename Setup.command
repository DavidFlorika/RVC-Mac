#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/Library/Frameworks/Python.framework/Versions/3.13/bin:$PATH"
if [[ "$(uname -s)" != Darwin || "$(uname -m)" != arm64 || "$(sw_vers -productVersion | cut -d. -f1)" -lt 14 ]]; then
    echo "Use native arm64 Terminal on an Apple Silicon Mac running macOS 14 or newer."
    exit 1
fi
if ! command -v python3.13 >/dev/null || ! python3.13 -c 'import platform; assert platform.machine() == "arm64"'; then
    echo "Install native Python 3.13 from python.org or run brew install python@3.13."
    exit 1
fi
if ! xcode-select -p >/dev/null 2>&1; then
    echo "Install Apple's Command Line Tools with xcode-select --install and rerun setup."
    exit 1
fi
python3.13 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: -r requirements.txt
.venv/bin/python -m pip check
.venv/bin/python -m rvcmac.assets
.venv/bin/python macos/build.py
