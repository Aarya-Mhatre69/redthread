"""Turn two recordings into a short list of behaviour changes."""
from . import source

UP, DOWN = "up", "down"
KIND_ORDER = {"gone": 0, "more": 1, "fewer": 2, "new": 3, "added": 4}


def translate(tests, renamed):
    def edge(e):
        a, b = e.split("\t")
        return f"{renamed.get(a, a)}\t{renamed.get(b, b)}"

    out = {}
    for tid, t in tests.items():
        calls, edges = {}, {}
        for k, n in t["calls"].items():
            calls[renamed.get(k, k)] = calls.get(renamed.get(k, k), 0) + n
        for e, n in t["edges"].items():
            edges[edge(e)] = edges.get(edge(e), 0) + n
        out[tid] = {"outcome": t["outcome"], "calls": calls, "edges": edges}
    return out


def deltas(before, after):
    """{test: {function: (before, after)}} for tests present on both sides."""
    out = {}
    for tid in before.keys() & after.keys():
        b, a = before[tid]["calls"], after[tid]["calls"]
        diff = {f: (b.get(f, 0), a.get(f, 0)) for f in b.keys() | a.keys() if b.get(f, 0) != a.get(f, 0)}
        if diff:
            out[tid] = diff
    return out


def keep_repeatable(first, *recordings):
    """Drop (test, function) differences whose counts moved between runs of the same version."""
    out = {}
    for tid, diff in first.items():
        steady = {
            f: pair for f, pair in diff.items()
            if all(tid not in rerun or rerun[tid]["calls"].get(f, 0) == pair[side] for side, rerun in recordings)
        }
        if steady:
            out[tid] = steady
    return out


def _direction(pair):
    return UP if pair[1] > pair[0] else DOWN


def _parent(fn, pair, diff, before_edges, after_edges):
    """If every extra or missing call to fn comes from callers that moved the same way, return one."""
    way = _direction(pair)
    callers = set()
    for e in before_edges.keys() | after_edges.keys():
        caller, callee = e.split("\t")
        change = after_edges.get(e, 0) - before_edges.get(e, 0)
        if callee == fn and caller != fn and (change > 0) == (way == UP) and change != 0:
            callers.add(caller)
    if callers and all(c in diff and _direction(diff[c]) == way for c in callers):
        return min(callers)
    return None


def _cause(fn, tests, before, after, edited):
    """Nearest edited functions above fn in the call chain, the one behind most tests first."""
    up, weight = {}, {}
    for tid in tests:
        for side in (before, after):
            for e in side[tid]["edges"]:
                caller, callee = e.split("\t")
                up.setdefault(callee, set()).add(caller)
                weight[caller] = weight.get(caller, 0) + 1
    level, seen = {fn}, {fn}
    while level:
        above = {c for f in level for c in up.get(f, ()) if c and c not in seen}
        hits = above & edited
        if hits:
            return sorted(hits, key=lambda c: (-weight[c], c))
        seen |= above
        level = above
    return [fn] if fn in edited else []


def _explain(keys, old, new):
    return [{"fn": k, "line": new[k]["line"], "diff": source.diff(old.get(k), new[k])} for k in keys if k in new][:4]


def test_key(tid, folder):
    """'a/test_x.py::TestA::test_b[1]' in a subfolder -> 'sub/a/test_x.py::TestA.test_b'"""
    file, _, name = tid.split("[")[0].partition("::")
    return f"{'' if folder == '.' else folder + '/'}{file}::{name.replace('::', '.')}"


def findings(diffs, before, after, src_before, src_after, edited, tests_before=None, tests_after=None, folder="."):
    """All sources are keyed by their 'after' names."""
    tests_before, tests_after = tests_before or {}, tests_after or {}
    edited_tests = {k for k in tests_before.keys() & tests_after.keys()
                    if tests_before[k]["print"] != tests_after[k]["print"]}
    groups = {}
    for tid, diff in diffs.items():
        for fn, (b, a) in diff.items():
            if fn not in src_before:
                kind = "added"
            else:
                kind = "gone" if a == 0 else "new" if b == 0 else "more" if a > b else "fewer"
            parent = _parent(fn, (b, a), diff, before[tid]["edges"], after[tid]["edges"])
            # A brand-new helper is a change of structure, so it cannot explain away real changes.
            if parent and parent not in src_before:
                parent = None
            groups.setdefault((kind, fn), []).append((tid, b, a, parent))

    result, follow = [], {}
    for (kind, fn), rows in groups.items():
        if all(r[3] for r in rows):
            for r in rows:
                follow.setdefault(r[3], set()).add(fn)
            continue
        tests = sorted(({"id": t, "before": b, "after": a} for t, b, a, _ in rows),
                       key=lambda t: (-abs(t["after"] - t["before"]), t["id"]))
        causes = _cause(fn, [t["id"] for t in tests], before, after, edited)
        result.append({
            "fn": fn, "kind": kind, "tests": tests, "deleted": fn not in src_after,
            "line": (src_after.get(fn) or src_before.get(fn) or {}).get("line"),
            "causes": _explain(causes, src_before, src_after)
            or _explain(sorted({test_key(t["id"], folder) for t in tests} & edited_tests), tests_before, tests_after),
            "fixtures": sum(after[t["id"]]["outcome"] == "fixture" for t in tests),
        })
    for f in result:
        reach, queue = set(), [f["fn"]]
        while queue:
            for child in follow.get(queue.pop(), ()):
                if child not in reach and child != f["fn"]:
                    reach.add(child)
                    queue.append(child)
        f["follows"] = sorted(reach)
    result.sort(key=lambda f: (KIND_ORDER[f["kind"]], -len(f["tests"]), f["fn"]))
    return result
