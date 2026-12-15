"""Police Chief automation bot: ADB + OCR + DeepSeek, wrapped in hard safety guards."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
LOG_DIR = ROOT / "logs"
KNOWLEDGE_DIR = ROOT / "knowledge"
CONFIG_DIR = ROOT / "config"
STOP_FILE = ROOT / "STOP"   # create this file (or press Ctrl+C) to stop the bot at once
