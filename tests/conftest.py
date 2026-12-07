import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
# tests never call a paid/online AI and never hit openFDA
os.environ["LLM_PROVIDER"] = "offline"
os.environ["ENABLE_OPENFDA"] = "0"
