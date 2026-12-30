"""check.py: the repo's one-command check (the pre-commit hook runs it). Tests; phase 6 adds the text lint."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
args = [sys.executable, "-X", "utf8", "-m", "pytest", "-q", "tests"]
# Source-only clones can run the unit suite. The explicit phase gates require their inputs.
if not (ROOT / "rom" / "Agarest Senki Mariage.iso").exists():
    args.append("--ignore=tests/test_identity.py")
    args.append("--ignore=tests/test_extract.py")
sys.exit(subprocess.call(args, cwd=ROOT))
