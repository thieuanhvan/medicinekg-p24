import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import os
P24FIX = Path(os.environ.get("P24_FIX", str(HERE.parents[2] / "p24_fix")))
