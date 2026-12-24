"""Lay the results out as a cloth and write one self-contained HTML file."""
import html
import json
from pathlib import Path

VIEW = Path(__file__).parent / "view"
MAX_ROWS, MAX_COLS = 110, 90


def _order_columns(before, after, wanted, changed=()):
    ranks = {}
    for side in (before, after):
        for t in side.values():
            for i, fn in enumerate(t["calls"]):
                if fn in wanted:
                    ranks.setdefault(fn, []).append(i)
    rank = {fn: sum(r) / len(r) for fn, r in ranks.items()}
    by_file = {}
    for fn in rank:
        by_file.setdefault(fn.split("::")[0], []).append(fn)
    files = sorted(by_file, key=lambda f: (sum(rank[x] for x in by_file[f]) / len(by_file[f]), f))

    def lay(order):
        return [fn for f in order for fn in sorted(by_file[f], key=lambda x: (rank[x], x))]

    cols = lay(files)
    spots = [i / len(cols) for i, fn in enumerate(cols) if fn in changed]
    if spots and not .3 <= sum(spots) / len(spots) <= .75:
        # Changes at the very edge are hard to see, so bring their files to the middle.
        hot = {fn.split("::")[0] for fn in cols if fn in changed}
        calm = [f for f in files if f not in hot]
        left, seen = [], 0
        while calm and seen < sum(len(by_file[f]) for f in files if f not in hot) / 2:
            left.append(calm.pop(0))
            seen += len(by_file[left[-1]])
        cols = lay(left + [f for f in files if f in hot] + calm)
    return cols


def _pick_columns(before, after, found):
    uses = {}
    for side in (before, after):
        for t in side.values():
            for fn in t["calls"]:
                uses[fn] = uses.get(fn, 0) + 1
    if len(uses) <= MAX_COLS:
        return set(uses)
    keep = []
    for f in found:
        keep += [f["fn"], *(c["fn"] for c in f["causes"]), *f["follows"][:5]]
    affected = {t["id"] for f in found for t in f["tests"]}
    near = {fn for tid in affected for fn in after[tid]["calls"]}
    keep += sorted(near, key=lambda fn: (-uses[fn], fn))
    keep += sorted(uses, key=lambda fn: (-uses[fn], fn))
    return set(list(dict.fromkeys(k for k in keep if k in uses))[:MAX_COLS])


def _order_rows(tests, found):
    """Affected tests sit together near the middle, so a missing call reads as one tear."""
    signature = {}
    for i, f in enumerate(found):
        for t in f["tests"]:
            signature.setdefault(t["id"], []).append(i)
    groups = {}
    for tid in tests:
        if tid in signature:
            groups.setdefault(tuple(signature[tid]), []).append(tid)
    calm = [t for t in tests if t not in signature]
    room = max(0, MAX_ROWS - min(len(signature), MAX_ROWS))
    if len(calm) > room:
        calm = [calm[i * len(calm) // room] for i in range(room)] if room else []
    # The top finding sits nearest the viewer, with untouched tests between groups so each stays readable.
    ordered = [groups[sig] for sig in sorted(groups, reverse=True)]
    clusters = []
    for sig, group in zip(sorted(groups, reverse=True), ordered):
        if clusters and clusters[-1][0] == sig[0]:
            clusters[-1][1].extend(group)
        else:
            clusters.append((sig[0], list(group)))
    rows, used = [], 0
    for i, (_, group) in enumerate(clusters):
        upto = len(calm) * (i + 1) * 3 // (5 * len(clusters)) if clusters else 0
        rows += calm[used:upto] + group
        used = upto
    return (rows + calm[used:])[:MAX_ROWS]


def build(before, after, found, untested, labels, dropped, same=(), outside=(), tests_edited=0, broken=None):
    shared = [t for t in after if t in before and after[t]["calls"].keys() | before[t]["calls"].keys()]
    major = [f for f in found if f["kind"] != "added"]
    cols = _order_columns(before, after, _pick_columns(before, after, found), {f["fn"] for f in major})
    rows = _order_rows(shared, major)
    at = {fn: i for i, fn in enumerate(cols)}
    cells = []
    for tid in rows:
        b, a = before[tid]["calls"], after[tid]["calls"]
        cells.append([[at[f], b.get(f, 0), a.get(f, 0)] for f in cols if f in b or f in a])
    ran = [t for t in after.values() if t["outcome"] not in ("skipped", "fixture")]
    broken = broken or {"before": [], "after": []}
    unloaded = {name for names in broken.values() for name in names}
    # A test file that would not load is skipped, not deleted.
    real = [{t for t, r in side.items() if r["outcome"] != "fixture" and t.split("::")[0] not in unloaded}
            for side in (before, after)]
    return {
        "labels": labels, "cols": cols, "rows": rows, "cells": cells, "findings": found, "untested": untested,
        "passed": sum(t["outcome"] == "passed" for t in ran), "total": len(ran),
        "newlyFailing": sorted(t for t in after if after[t]["outcome"] == "failed"
                               and before.get(t, {}).get("outcome") != "failed"),
        "testsAdded": len(real[1] - real[0]), "testsRemoved": sorted(real[0] - real[1]), "testsEdited": tests_edited,
        "broken": broken, "same": list(same), "outside": list(outside),
        "allRows": len(shared), "allCols": len({f for s in (before, after) for t in s.values() for f in t["calls"]}),
        "unrepeatable": dropped,
    }


def write(data, path):
    page = (VIEW / "template.html").read_text(encoding="utf-8")
    script = (VIEW / "viewer.js").read_text(encoding="utf-8").replace("</script", "<\\/script")
    blob = json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
    title = html.escape(f"Redthread: {data['labels']['after']}")
    for mark, value in (("%%TITLE%%", title), ("%%DATA%%", blob), ("%%SCRIPT%%", script)):
        page = page.replace(mark, value, 1)
    Path(path).write_text(page, encoding="utf-8")
