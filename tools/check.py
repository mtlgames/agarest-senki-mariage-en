"""check.py: the repo's one-command check (the pre-commit hook runs it). One pytest per test file, all at once."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
files = sorted((ROOT / "tests").glob("test_*.py"))
# Source-only clones can run the unit suite. The explicit phase gates require their inputs.
commands = {}
if (ROOT / "rom" / "Agarest Senki Mariage.iso").exists():
    # the tests use a script of their own: these read the real one
    commands = {"batches.py lint": ["tools/batches.py", "lint"], "gfx.py check": ["tools/gfx.py", "check"],
                "verify_build.py": ["tools/verify_build.py", "--static"]}
else:
    files = [f for f in files if f.name not in ("test_identity.py", "test_extract.py")]
commands |= {f.name: ["-m", "pytest", "-q", "-p", "no:cacheprovider", str(f)] for f in files}
jobs = {name: subprocess.Popen([sys.executable, "-X", "utf8", *command], cwd=ROOT, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, encoding="utf8") for name, command in commands.items()}
failed = 0
for name, job in jobs.items():
    out = job.communicate()[0]
    failed |= job.returncode
    print(f"{name}: {out if job.returncode else out.strip().splitlines()[-1]}")
sys.exit(1 if failed else 0)
