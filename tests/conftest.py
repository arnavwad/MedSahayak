import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
# tests never call a paid/online AI and never hit openFDA
os.environ["LLM_PROVIDER"] = "offline"
os.environ["ENABLE_OPENFDA"] = "0"

import pytest  # noqa: E402


@pytest.fixture(autouse=True)
def _no_busy_waits(monkeypatch):
    """The app waits 2 s and 4 s before asking busy Gemini models again; tests skip the waiting."""
    import rxsaathi.llm as llm
    monkeypatch.setattr(llm, "BUSY_RETRY_WAITS", (0.0, 0.0))
