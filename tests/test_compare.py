import textwrap

from redthread import compare, report, source


def rec(edges, outcome="passed"):
    """Build a recording from {(caller, callee): count}."""
    calls = {}
    for (_, callee), n in edges.items():
        calls[callee] = calls.get(callee, 0) + n
    return {"outcome": outcome, "calls": calls, "edges": {f"{a}\t{b}": n for (a, b), n in edges.items()}}


SRC = {k: {"line": 1, "src": "", "print": k} for k in ("a::view", "a::guard", "a::rule", "a::fetch", "a::query")}


def find(before, after, src_b=SRC, src_a=SRC, edited=frozenset({"a::view"})):
    b, a = {"t": rec(before)}, {"t": rec(after)}
    return compare.findings(compare.deltas(b, a), b, a, src_b, src_a, set(edited))


def test_missing_call_is_reported_once_with_its_followers():
    before = {("", "a::view"): 1, ("a::view", "a::guard"): 1, ("a::guard", "a::rule"): 1}
    [f] = find(before, {("", "a::view"): 1})
    assert (f["fn"], f["kind"], f["follows"]) == ("a::guard", "gone", ["a::rule"])
    assert [c["fn"] for c in f["causes"]] == ["a::view"]


def test_repeated_call_is_traced_to_its_source_not_the_helper_below():
    base = {("", "a::view"): 1, ("a::view", "a::query"): 1}
    [f] = find({**base, ("a::view", "a::fetch"): 1, ("a::fetch", "a::query"): 1},
               {**base, ("a::view", "a::fetch"): 40, ("a::fetch", "a::query"): 40})
    assert (f["fn"], f["kind"], f["tests"][0]["after"]) == ("a::fetch", "more", 40)
    assert f["follows"] == ["a::query"]


def test_no_change_gives_no_findings():
    same = {("", "a::view"): 1}
    assert find(same, same) == []


def test_new_helper_does_not_hide_a_real_change_below_it():
    src_a = {**SRC, "a::helper": {"line": 1, "src": "", "print": "h"}}
    after = {("", "a::view"): 1, ("a::view", "a::helper"): 1, ("a::helper", "a::fetch"): 9}
    kinds = {f["fn"]: f["kind"] for f in find({("", "a::view"): 1, ("a::view", "a::fetch"): 1}, after, src_a=src_a)}
    assert kinds == {"a::fetch": "more", "a::helper": "added"}


def test_differences_that_do_not_repeat_are_dropped():
    first = {"t": {"a::fetch": (1, 3), "a::guard": (1, 0)}}
    again = {"t": rec({("", "a::fetch"): 2})}
    assert compare.keep_repeatable(first, (1, again)) == {"t": {"a::guard": (1, 0)}}


def index(tmp_path, name, code):
    root = tmp_path / name
    root.mkdir()
    (root / "m.py").write_text(textwrap.dedent(code), encoding="utf-8")
    return source.read(root)[0]


def test_rename_and_comments_are_not_changes(tmp_path):
    b = index(tmp_path, "b", "def fmt(x):\n    return x + 1\n\nclass A:\n    def go(self):\n        return 1\n")
    a = index(tmp_path, "a", "def format_it(x):\n    # adds one\n    return x + 1\n\nclass A:\n    def go(self):\n        return 2\n")
    renamed = source.renames(b, a)
    assert renamed == {"m.py::fmt": "m.py::format_it"}
    assert source.changed(b, a, renamed) == {"m.py::A.go"}


def test_moved_file_and_edited_rename_are_not_missing_functions(tmp_path):
    two = "class A:\n    def __init__(self):\n        self.x = 1\n\nclass B:\n    def __init__(self):\n        self.x = 1\n"
    b = {k.replace("m.py", "models.py"): v for k, v in index(tmp_path, "b", two).items()}
    a = {k.replace("m.py", "core/models.py"): v for k, v in index(tmp_path, "a", two).items()}
    assert source.renames(b, a) == {f"models.py::{c}.__init__": f"core/models.py::{c}.__init__" for c in "AB"}
    b = index(tmp_path, "c", "def guard(user, order):\n    if user != order:\n        raise ValueError('no access')\n")
    a = index(tmp_path, "d", "def allow(user, order):\n    if user != order:\n        raise ValueError('no entry')\n")
    renamed = source.renames(b, a)
    assert renamed == {"m.py::guard": "m.py::allow"}
    assert source.changed(b, a, renamed) == {"m.py::allow"}


def test_big_projects_are_trimmed_but_keep_every_affected_row():
    calls = {f"a::f{i}": 1 for i in range(300)}
    side = {f"t{i}": {"outcome": "passed", "calls": calls, "edges": {}} for i in range(400)}
    found = [{"fn": "a::f299", "kind": "more", "causes": [], "follows": [],
              "tests": [{"id": "t399", "before": 1, "after": 2}]}]
    data = report.build(side, side, found, [], {"before": "x", "after": "y"}, 0)
    assert len(data["rows"]) == report.MAX_ROWS and len(data["cols"]) == report.MAX_COLS
    assert "t399" in data["rows"] and "a::f299" in data["cols"]


def test_report_cannot_be_broken_by_text_in_the_code(tmp_path):
    data = report.build({}, {}, [], [], {"before": "x", "after": "</script><script>alert(1)</script>"}, 0)
    out = tmp_path / "r.html"
    report.write(data, out)
    assert "<script>alert(1)" not in out.read_text(encoding="utf-8")
