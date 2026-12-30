"""check.py: the repo's one-command check (the pre-commit hook runs it). One pytest per test file, all at once."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
files = sorted((ROOT / "tests").glob("test_*.py"))
# Source-only clones can run the unit suite. The explicit phase gates require their inputs.
if not (ROOT / "rom" / "Agarest Senki Mariage.iso").exists():
    files = [f for f in files if f.name not in ("test_identity.py", "test_extract.py")]
jobs = [(f, subprocess.Popen([sys.executable, "-X", "utf8", "-m", "pytest", "-q", "-p", "no:cacheprovider", str(f)],
                             cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, encoding="utf8")) for f in files]
failed = 0
for f, job in jobs:
    out = job.communicate()[0]
    failed |= job.returncode
    print(f"{f.name}: {out if job.returncode else out.strip().splitlines()[-1]}")
sys.exit(1 if failed else 0)
