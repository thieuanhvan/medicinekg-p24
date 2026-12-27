import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import os
FIXDIR = Path(os.environ.get("MKG_FIX", str(HERE.parents[2] / "fixes")))
