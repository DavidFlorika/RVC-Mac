"""Local RVC inference for Apple Silicon."""
import os

# Set before importing either of these libraries, including from the app worker.
os.environ.setdefault("PYTORCH_ENABLE_MPS_FALLBACK", "1")
os.environ["HF_HUB_OFFLINE"] = "1"
os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
