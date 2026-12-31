"""Translation review by the project's review agent (docs/decisions.md D8), several at a time.

    python -X utf8 tools/review.py batches b020-b022 b023-b025 ..   one review per group: work/review/<group>.txt is the
                                       pairs file, <group>.md the report
    python -X utf8 tools/review.py story [CHAPTER ..]   chapters with no current verdict (qa_gate.py): report to
                                       work/qa/story/reports/<chapter>.md, verdict to work/qa/story/verdicts/
    python -X utf8 tools/review.py recheck [CHAPTER ..]   the same after fixes, with the report before (kept in
                                       reports/last/) and docs/polish.md's waivers
    python -X utf8 tools/review.py fixes GROUP|CHAPTER ..   the suggested lines of a report as work/review/fix_<name>.tsv, Minors too:
                                       rows for `batches.py fix`; a file that exists is kept (hand-edited)

A report that exists is not run again: delete it to repeat the review. The agent can't run programs, so the prompt holds the
brief, the glossary, the style reference, the synopsis and the text itself.
"""
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
from skill import SCRIPTS

AGENT = "claude:claude-sonnet-5-6"
JOBS = 8  # the agent works on its own servers
STORY = ROOT / "work/qa/story"
POLISH = ROOT / "docs/polish.md"
RECHECK = """This chapter was reviewed before and its English changed since. Read it all again and judge:
1. Each Critical and Important finding of the earlier report: is the problem gone? The fix may word it differently. A waived
   finding (the WAIVED list gives the reason) is settled: don't raise it again.
2. The changed lines where they stand: does each follow from its neighbours?
3. Anything else only when it is Critical, or Important beyond doubt: a player would misread the story or a joke or big moment
   fails. Wording you would merely prefer is Minor."""
DOCS = ("glossary.md", "docs/style-reference.md", "docs/synopsis.md")
ISSUE = re.compile(r"^[-*\s]*`?(?:>> )?((?:[a-z]+\d*|bestiary|credits)_[0-9a-f]{4,6})`?(.*)$")


def run(*args, **more):
    return subprocess.run([sys.executable, "-X", "utf8", *map(str, args)], cwd=ROOT, text=True, encoding="utf-8",
                          capture_output=True, **more)


def ask(brief, text, report, *more):
    """The report, reviewed once. Raises when the agent gives none or didn't read to the end."""
    if not report.exists():
        parts = [(ROOT / brief).read_text(encoding="utf-8"),
                 "Everything you need is in this message; open no files. Reports without the END count are rejected.", *more]
        parts += [f"===== {name} =====\n{(ROOT / name).read_text(encoding='utf-8')}" for name in DOCS]
        body = text.read_text(encoding="utf-8")
        parts.append(f"===== THE TEXT TO REVIEW: {text.name} =====\n{body}")
        report.parent.mkdir(parents=True, exist_ok=True)
        part = report.with_suffix(".part")
        done = run(Path(SCRIPTS) / "review_agent.py", AGENT, "--out", part, "--timeout", "3000", input="\n\n".join(parts))
        said = part.read_text(encoding="utf-8") if part.exists() else ""
        said = re.sub(r"^#+ Assessment", "### Assessment", said, flags=re.M)  # the level qa_gate.py looks for
        if done.returncode or "### Assessment" not in said:
            raise RuntimeError(f"{report.stem}: {done.stdout[-300:]} {done.stderr[-300:]}")
        report.write_text(said, encoding="utf-8", newline="\n")
        part.unlink()
    return report


def batches(group):
    first, _, last = group.partition("-")
    names = [f"b{n:03d}" for n in range(int(first[1:]), int((last or first)[1:]) + 1)]
    text = ROOT / f"work/review/{group}.txt"
    if not (ROOT / f"work/review/{group}.md").exists():
        done = run("tools/batches.py", "pairs", *names, "--out", text.relative_to(ROOT).as_posix())
        if done.returncode:
            raise RuntimeError(done.stdout + done.stderr)
    return ask("docs/reviewer-brief.md", text, text.with_suffix(".md"))


def story(chapter, *more):
    report = ask("docs/story-reviewer-brief.md", STORY / f"chapters/{chapter}.txt", STORY / f"reports/{chapter}.md", *more)
    done = run(Path(SCRIPTS) / "qa_gate.py", "verdict", report, STORY / f"verdicts/{chapter}.tsv")
    if done.returncode:
        raise RuntimeError(done.stdout + done.stderr)
    return report


def recheck(chapter):
    """The chapter read again after its fixes, with the report they came from and what was waived."""
    report, last = STORY / f"reports/{chapter}.md", STORY / f"reports/last/{chapter}.md"
    if report.exists():
        last.parent.mkdir(exist_ok=True)
        report.replace(last)
    return story(chapter, RECHECK, f"===== THE EARLIER REPORT =====\n{last.read_text(encoding='utf-8')}",
                 f"===== WAIVED =====\n{POLISH.read_text(encoding='utf-8')}")


def issues(report):
    """(severity, id, text after the id) per issue line."""
    level = ""
    for line in report.read_text(encoding="utf-8").splitlines():
        if line.startswith("#"):
            level = line.strip("# ").split(" ")[0]
        elif match := ISSUE.match(line):
            yield level, match[1], match[2]


def fixes(groups):
    for group in groups:
        out = ROOT / f"work/review/fix_{group}.tsv"
        if not out.exists():
            rows = {}
            report = ROOT / f"work/review/{group}.md"
            for _, key, rest in issues(report if report.exists() else STORY / f"reports/{group}.md"):
                rows[key] = rest.strip(" |").split(" | ")[-1].strip().strip("`").replace("…", "...").replace("’", "'")
            out.write_text("".join(f"{k}\t{v}\n" for k, v in rows.items()), encoding="utf-8", newline="\n")
        print(run("tools/batches.py", "fix", out.relative_to(ROOT).as_posix(), "--dry").stdout)


def main(args):
    jobs = {"batches": batches, "story": story, "recheck": recheck}
    if len(args) < 1 or args[0] not in (*jobs, "fixes"):
        sys.exit(__doc__)
    what, names = args[0], args[1:]
    if what == "fixes":
        return fixes(names)
    if what != "batches" and not names:
        names = [p.stem for p in sorted((STORY / "chapters").glob("*.txt"))]
    failed = 0
    with ThreadPoolExecutor(JOBS) as pool:
        for name, job in [(n, pool.submit(jobs[what], n)) for n in names]:
            try:
                found = [level for level, *_ in issues(job.result())]
                print(name, {level: found.count(level) for level in sorted(set(found))}, flush=True)
            except Exception as problem:
                failed += 1
                print(name, "FAILED", problem, flush=True)
    return failed


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
