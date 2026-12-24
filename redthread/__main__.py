"""Command line: python -m redthread [project] [--before REV] [--after REV]"""
import argparse
import sys
import tempfile
import time
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import compare, report, snapshot, source

SAY = {
    "gone": "no longer runs in {n}",
    "more": "runs more often in {n} (was {b}, now {a})",
    "fewer": "runs less often in {n} (was {b}, now {a})",
    "new": "now also runs in {n}",
    "added": "is a new function, used by {n}",
}


def plural(n, word):
    return f"{n} {word}{'' if n == 1 else 's'}"


def places(finding):
    shared = finding["fixtures"]
    tests = len(finding["tests"]) - shared
    return " and ".join(plural(n, w) for n, w in ((tests, "test"), (shared, "shared fixture")) if n)


def analyse(repo, before_rev, after_rev, python, pytest_args, say=lambda text: None, parallel=False, repeat=True):
    project = Path(repo).resolve()
    repo = snapshot.top_level(repo).resolve()
    folder = project.relative_to(repo).as_posix()
    with tempfile.TemporaryDirectory(prefix="redthread-", ignore_cleanup_errors=True) as tmp:
        tmp = Path(tmp).resolve()
        roots = {"before": tmp / "before", "after": tmp / "after"}
        revs = {"before": before_rev, "after": after_rev}
        labels = {side: snapshot.describe(repo, rev) for side, rev in revs.items()}

        def record(name):
            def one(side):
                return snapshot.run_tests(roots[side], tmp / f"{side}-{name}.json", python, pytest_args, folder)
            with ThreadPoolExecutor(2 if parallel else 1) as pool:
                return dict(zip(roots, pool.map(one, roots)))

        for side, rev in revs.items():
            say(f"{side.capitalize():>6}: {labels[side]}")
            snapshot.export(repo, rev, roots[side])
        say("Running the tests on both versions")
        first = record("first")
        recorded = {side: run["tests"] for side, run in first.items()}
        broken = {side: run["broken"] for side, run in first.items()}
        for side, tests in recorded.items():
            if all(t["outcome"] in ("failed", "fixture") for t in tests.values()):
                raise snapshot.RedthreadError(
                    f"Every test failed in the {side} version, so there is nothing to compare. The first error was:\n"
                    f"  {first[side]['error']}\n"
                    "That version may need other versions of its dependencies.")
        if not any(t["calls"] for t in recorded["after"].values()):
            raise snapshot.RedthreadError(
                "The tests ran, but none of them called this project's code. "
                "If the project is installed in this Python, the tests may be using the installed copy.")

        (src_b, tests_b, out_b), (src_a, tests_a, out_a) = source.read(roots["before"]), source.read(roots["after"])
        renamed = source.renames(src_b, src_a)
        edited = source.changed(src_b, src_a, renamed)
        src_b = {renamed.get(k, k): v for k, v in src_b.items()}
        before, after = compare.translate(recorded["before"], renamed), recorded["after"]

        diffs = compare.deltas(before, after)
        dropped = 0
        if diffs and repeat:
            # The whole suite in the same order: caches fill in the same test as the first time.
            say("Running them again to make sure the changes repeat")
            again = {side: run["tests"] for side, run in record("again").items()}
            steady = compare.keep_repeatable(
                diffs, (0, compare.translate(again["before"], renamed)), (1, again["after"]))
            dropped = sum(map(len, diffs.values())) - sum(map(len, steady.values()))
            diffs = steady

        found = compare.findings(diffs, before, after, src_b, src_a, edited, tests_b, tests_a, folder)
        called = {f for t in after.values() for f in t["calls"]}
        old_name = {new: old for old, new in renamed.items()}

        def explain(keys):
            return [{"fn": k, "line": src_a[k]["line"], "diff": source.diff(src_b.get(k), src_a[k]),
                     "was": old_name.get(k)} for k in sorted(keys)]

        inside = {k for k in edited if folder == "." or k.startswith(folder + "/")}
        blamed = {c["fn"] for f in found for c in f["causes"]}
        added = {f["fn"] for f in found if f["kind"] == "added"}
        tests_edited = sum(tests_b[k]["print"] != tests_a[k]["print"] for k in tests_b.keys() & tests_a.keys())
        return report.build(
            before, after, found, explain(inside - called), labels, dropped,
            same=explain((edited & called) - blamed - added),
            outside=sorted(f for f in out_a if f in out_b and out_a[f] != out_b[f]),
            tests_edited=tests_edited, broken=broken)


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="redthread", description="See what a code change really did, by comparing how your tests run.")
    parser.add_argument("project", nargs="?", default=".", help="folder of a git project (default: here)")
    parser.add_argument("--before", help="commit to compare from (default: HEAD, or HEAD~1 if nothing is edited)")
    parser.add_argument("--after", help="commit to compare to (default: your current files)")
    parser.add_argument("--python", default=sys.executable, help="Python that can run the project's tests (3.12+)")
    parser.add_argument("--out", help="where to write the report (default: a temporary file)")
    parser.add_argument("--parallel", action="store_true",
                        help="test both versions at once; faster, but not if your tests share a database or port")
    parser.add_argument("--no-repeat", action="store_true",
                        help="skip the second run that filters out random differences")
    parser.add_argument("--no-open", action="store_true", help="do not open the report in the browser")
    parser.add_argument("pytest_args", nargs="*", help="after --, extra arguments for pytest")
    args = parser.parse_args(argv)
    started = time.time()
    try:
        repo = snapshot.top_level(args.project)
        before, after = args.before, args.after
        if before is None:
            before = f"{after}~1" if after else "HEAD" if snapshot.has_edits(repo) else "HEAD~1"
            if not after and before == "HEAD~1":
                after = "HEAD"
                if not snapshot.has_parent(repo, "HEAD"):
                    raise snapshot.RedthreadError(
                        "There is nothing to compare yet: no edited files, and only one commit.")
        data = analyse(args.project, before, after, args.python, args.pytest_args, say=lambda t: print(t, flush=True), parallel=args.parallel,
                       repeat=not args.no_repeat)
        out = Path(args.out or Path(tempfile.gettempdir()) / f"redthread-{repo.name}.html").resolve()
        report.write(data, out)
    except (snapshot.RedthreadError, OSError) as error:
        print(f"Redthread stopped: {error}", file=sys.stderr)
        return 2

    major = [f for f in data["findings"] if f["kind"] != "added"]
    result = f"{plural(len(major), 'behaviour')} changed." if major else "The same functions ran, the same number of times."
    print(f"\n{data['passed']} of {plural(data['total'], 'test')} pass. {result}")
    if data["testsRemoved"]:
        print(f"  {plural(len(data['testsRemoved']), 'test')} from the old version no longer exist"
              + ("s" if len(data["testsRemoved"]) == 1 else ""))
    for side in ("before", "after"):
        for name in data["broken"][side]:
            print(f"  {name}  skipped: it could not be loaded in the {side} version")
    for f in data["findings"]:
        top = f["tests"][0]
        print(f"  {f['fn']}  " + SAY[f["kind"]].format(n=places(f), b=top["before"], a=top["after"]))
    for u in data["untested"]:
        print(f"  {u['fn']}  edited, but no test runs it")
    for u in data["same"]:
        print(f"  {u['fn']}  edited, runs as often as before; check what it returns")
    for name in data["outside"]:
        print(f"  {name}  edited outside its functions (constants, settings or class fields)")
    print(f"\nReport: {out}  ({time.time() - started:.1f}s)")
    if not args.no_open:
        webbrowser.open(out.as_uri())
    return 0


if __name__ == "__main__":
    sys.exit(main())
