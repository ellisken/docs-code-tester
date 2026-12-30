#!/usr/bin/env python3
"""Measure recall: how many broken samples does the checker catch?

Takes each working sample in recall_samples.md, breaks it one change at a time, and runs the
Python checker on the result. Runs every broken sample too, and drops any that still work, so
the score only counts real breaks.

Standard library only. Needs Python 3.10+.

Usage: recall.py [--show-misses] [--json]
"""

import argparse
import ast
import io
import json
import os
import subprocess
import sys
import tempfile
import tokenize
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import test_code_blocks as checker  # noqa: E402

# Kinds of mistake, in report order. Samples contain far more punctuation than API names, so one
# overall score would mostly measure syntax. The report gives each group its own subtotal instead.
SYNTAX = ["Missing colon", "Missing comma", "Missing closing bracket"]
API = [
    "Misspelled name in an import",
    "Import from a module that moved",
    "Misspelled package name",
    "Forgotten import",
    "Misspelled attribute on an imported name",
    "Unknown argument to an imported name",
    "Misspelled attribute or method on an object",
    "Unknown argument to an object's method",
    "Missing required argument",
]
KINDS = SYNTAX + API


def misspell(name):
    """Swap the last two letters, or double the last one if they match: dumps -> dumsp."""
    if len(name) > 1 and name[-1] != name[-2]:
        return name[:-2] + name[-1] + name[-2]
    return name + name[-1]


def breakages(code):
    """Yield (kind, broken code), with one change in each."""
    starts = [0]
    for line in code.splitlines(keepends=True):
        starts.append(starts[-1] + len(line))

    def pos(line, col):
        return starts[line - 1] + col

    def replace(start, end, new):
        return code[:start] + new + code[end:]

    def span(node):
        return pos(node.lineno, node.col_offset), pos(node.end_lineno, node.end_col_offset)

    # Syntax: delete one punctuation mark at a time.
    punctuation = {",": "Missing comma", ":": "Missing colon",
                   ")": "Missing closing bracket", "]": "Missing closing bracket", "}": "Missing closing bracket"}
    for tok in tokenize.generate_tokens(io.StringIO(code).readline):
        if tok.type == tokenize.OP and tok.string in punctuation:
            yield punctuation[tok.string], replace(pos(*tok.start), pos(*tok.end), "")

    tree = ast.parse(code)
    imported = set()
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Import, ast.ImportFrom)):
            continue
        start, end = span(node)
        yield "Forgotten import", replace(start, end, "")
        for alias in node.names:
            imported.add((alias.asname or alias.name).split(".")[0])
            a, b = span(alias)
            if isinstance(node, ast.ImportFrom):
                yield "Misspelled name in an import", replace(a, b, misspell(alias.name) + " as " + alias.name)
            else:
                yield "Misspelled package name", replace(a, b, misspell(alias.name) + " as " + alias.name)
        if isinstance(node, ast.ImportFrom):
            at = code.index(node.module, start)
            yield "Import from a module that moved", replace(at, at + len(node.module), node.module + ".old_location")

    def is_imported(node):
        chain = checker.dotted_chain(node)
        return bool(chain) and chain[0] in imported

    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            end = span(node)[1]
            kind = "Misspelled attribute on an imported name" if is_imported(node) \
                else "Misspelled attribute or method on an object"
            yield kind, replace(end - len(node.attr), end, misspell(node.attr))
        if isinstance(node, ast.Call):
            for kw in node.keywords:
                if not kw.arg:
                    continue
                if is_imported(node.func):
                    kind = "Unknown argument to an imported name"
                elif isinstance(node.func, ast.Attribute):
                    kind = "Unknown argument to an object's method"
                else:
                    continue
                start = span(kw)[0]
                yield kind, replace(start, start + len(kw.arg), misspell(kw.arg))
            if len(node.args) == 1 and not node.keywords:
                yield "Missing required argument", replace(*span(node.args[0]), "")


def runs(code):
    """Run a sample in an empty folder. True if it exits cleanly."""
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "sample.py")
        Path(path).write_text(code, encoding="utf-8")
        try:
            return subprocess.run([sys.executable, path], cwd=folder, capture_output=True, timeout=30).returncode == 0
        except subprocess.TimeoutExpired:
            return False


def findings(code):
    """Return the checker's findings as {(status, detail)}, without the passes."""
    results = checker.check_python({"code": code}, sys.executable, set(), False)
    return {(r["status"], r["detail"]) for r in results if r["status"] != "pass"}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--show-misses", action="store_true", help="print the changed line of each break the checker missed")
    ap.add_argument("--json", action="store_true", help="print the results as JSON")
    args = ap.parse_args()

    text = (HERE / "recall_samples.md").read_text(encoding="utf-8")
    samples = [b for b in checker.extract_blocks(text) if b["lang"] == "python"]
    with ThreadPoolExecutor(max_workers=min(8, os.cpu_count() or 1)) as pool:
        works = list(pool.map(lambda b: runs(b["code"]), samples))
        if not all(works):
            bad = [str(b["line"]) for b, ok in zip(samples, works) if not ok]
            print("The recall test can't use samples that don't run. Lines: " + ", ".join(bad), file=sys.stderr)
            return 1
        before = list(pool.map(lambda b: findings(b["code"]), samples))

        cases, seen = [], set()
        for i, block in enumerate(samples):
            for kind, broken in breakages(block["code"]):
                if (i, broken) not in seen:
                    seen.add((i, broken))
                    cases.append((i, kind, broken))

        def judge(case):
            i, kind, broken = case
            if runs(broken):
                return None  # still works, so there is nothing to catch
            new = {status for status, _ in findings(broken) - before[i]}
            if new & {"fail", "error"}:
                return "caught"
            return "hinted" if new else "missed"  # hinted: only an `env` or `note` row

        outcomes = list(pool.map(judge, cases))

    totals = {k: {"caught": 0, "hinted": 0, "missed": 0} for k in KINDS}
    misses = []
    for (i, kind, broken), outcome in zip(cases, outcomes):
        if outcome is None:
            continue
        totals[kind][outcome] += 1
        if outcome != "caught":
            pairs = zip(samples[i]["code"].splitlines(), broken.splitlines())
            changed = next((new.strip() or "(removed) " + old for old, new in pairs if old != new), "")
            misses.append({"kind": kind, "outcome": outcome, "sample_line": samples[i]["line"], "code": changed})
    false_alarms = sum(1 for f in before if any(s in ("fail", "error") for s, _ in f))
    dropped = outcomes.count(None)

    if args.json:
        print(json.dumps({"python": sys.version.split()[0], "samples": len(samples), "false_alarms": false_alarms,
                          "dropped": dropped, "kinds": totals, "misses": misses}, indent=2))
        return 0
    print("| Kind of mistake | Caught (`fail`) | Hinted (`env` or `note`) | Missed | Recall |")
    print("|---|---|---|---|---|")
    for title, kinds in (("All syntax", SYNTAX), ("All imports, names, and arguments", API)):
        for name, group in [(k, [k]) for k in kinds] + [("**%s**" % title, kinds)]:
            row = [sum(totals[k][o] for k in group) for o in ("caught", "hinted", "missed")]
            recall = "%.0f%%" % (100 * row[0] / sum(row)) if sum(row) else "-"
            print("| %s | %d | %d | %d | %s |" % (name, *row, recall))
    print("\nFalse alarms on working samples: %d of %d. Dropped %d changes that didn't break the sample. Python %s."
          % (false_alarms, len(samples), dropped, sys.version.split()[0]))
    if args.show_misses:
        print("\n| Kind of mistake | Outcome | Sample line | Broken code |\n|---|---|---|---|")
        for m in misses:
            print("| %s | %s | %d | `%s` |" % (m["kind"], m["outcome"], m["sample_line"], m["code"].replace("|", "\\|")))
    return 0


if __name__ == "__main__":
    sys.exit(main())
