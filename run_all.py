#!/usr/bin/env python3
"""Run every Python file in the repository and report the results.

Used by the "Run all files" GitHub Actions workflow, but works locally too:

    python run_all.py                      # run everything
    python run_all.py task4_quicksort.py   # run only the given scripts

Each script is executed in its own process; a failure in one script does not
stop the others. The exit code is 0 only if every script finished successfully.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent

# Per-script timeout in seconds (override with the RUN_ALL_TIMEOUT env variable).
TIMEOUT = int(os.environ.get("RUN_ALL_TIMEOUT", "600"))

# Files that need something extra to run:
#   args  - command line arguments passed to the script
#   cwd   - working directory the script expects (default: repository root)
#   stdin - text fed to the script's standard input
SPECIAL = {
    # cache_reader.py requires a directory to read; the repo ships a sample one.
    "task7_cache_reader.py": {"args": ["test_cache"]},
    # Reads configs/config.toml relative to its own directory and waits on input();
    # "q" is the command that makes it exit.
    "task8_indexing/__init__.py": {"cwd": "task8_indexing", "stdin": "q\n"},
    # Opens configs/config.toml relative to its own directory.
    "task8_indexing/filereadtest.py": {"cwd": "task8_indexing"},
}


@dataclass
class Script:
    path: Path
    args: list[str] = field(default_factory=list)
    cwd: Path = ROOT
    stdin: str | None = None

    @property
    def rel(self) -> str:
        return self.path.relative_to(ROOT).as_posix()


def discover(requested: list[str]) -> list[Script]:
    """Return the scripts to run: all of them, or just the requested ones."""
    candidates = sorted(ROOT.glob("*.py")) + sorted(
        (ROOT / "task8_indexing").glob("*.py")
    )
    scripts: list[Script] = []
    for path in candidates:
        rel = path.relative_to(ROOT).as_posix()
        if path == Path(__file__).resolve():  # never run the runner itself
            continue
        opts = SPECIAL.get(rel, {})
        scripts.append(
            Script(
                path=path,
                args=list(opts.get("args", [])),
                cwd=ROOT / opts["cwd"] if "cwd" in opts else ROOT,
                stdin=opts.get("stdin"),
            )
        )

    if not requested:
        return scripts

    by_name = {s.rel: s for s in scripts}
    unknown = [name for name in requested if name not in by_name]
    if unknown:
        sys.exit(f"Unknown script(s): {', '.join(unknown)}")
    return [by_name[name] for name in requested]


def run(script: Script) -> tuple[bool, str, float]:
    """Run one script; return (success, combined output, seconds elapsed)."""
    cmd = [sys.executable, str(script.path), *script.args]
    print(f"\n{'=' * 70}\n>>> {script.rel}\n{'=' * 70}", flush=True)
    started = time.perf_counter()
    try:
        result = subprocess.run(
            cmd,
            cwd=script.cwd,
            input=script.stdin,
            capture_output=True,
            text=True,
            timeout=TIMEOUT,
        )
        output = result.stdout + result.stderr
        success = result.returncode == 0
        if not success:
            output += f"\n[exit code {result.returncode}]"
    except subprocess.TimeoutExpired as exc:
        output = (exc.stdout or "") + (exc.stderr or "")
        if isinstance(output, bytes):  # pragma: no cover - text=True keeps it str
            output = output.decode(errors="replace")
        output += f"\n[timed out after {TIMEOUT}s]"
        success = False
    elapsed = time.perf_counter() - started

    print(output.rstrip() or "(no output)")
    print(f"--- {'OK' if success else 'FAILED'} in {elapsed:.1f}s", flush=True)
    return success, output, elapsed


def write_summary(results: list[tuple[Script, bool, float]]) -> None:
    """Publish a results table on the GitHub Actions run page, if available."""
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not summary_path:
        return
    failed = sum(1 for _, ok, _ in results if not ok)
    lines = [
        "## Run all files",
        "",
        f"**{len(results) - failed}/{len(results)} passed**",
        "",
        "| File | Result | Time |",
        "| --- | --- | --- |",
    ]
    for script, ok, elapsed in results:
        mark = "✅ passed" if ok else "❌ failed"
        lines.append(f"| `{script.rel}` | {mark} | {elapsed:.1f}s |")
    with open(summary_path, "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def main(argv: list[str]) -> int:
    scripts = discover(argv)
    if not scripts:
        print("No Python files found.")
        return 0

    results: list[tuple[Script, bool, float]] = []
    for script in scripts:
        success, _, elapsed = run(script)
        results.append((script, success, elapsed))

    failed = [s for s, ok, _ in results if not ok]
    print(f"\n{'=' * 70}")
    print(f"Summary: {len(results) - len(failed)}/{len(results)} scripts succeeded")
    for script in failed:
        print(f"  FAILED: {script.rel}")
    print("=" * 70)

    write_summary(results)
    return 1 if failed else 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        sys.exit(130)
