import os
from pathlib import Path

BASE = Path(__file__).resolve().parent
ROOT = Path(
    os.environ.get(
        "DESK_TEST_DIR",
        Path(os.getenv("LOCALAPPDATA", Path.home() / "AppData/Local")) / "DaleDesk",
    )
)
ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
IB = ROOT / "IB"
