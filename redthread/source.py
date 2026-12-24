"""Read functions out of a project's source, so changes can be tied to code."""
import ast
import difflib
import os
import re

SKIP_DIRS = {"site-packages", ".venv", "venv", "node_modules", ".git"}


def is_test_file(parts):
    base = parts[-1]
    named = base.startswith("test_") or base.endswith("_test.py") or base == "conftest.py"
    return named or bool({"tests", "test"}.intersection(parts[:-1]))


class _Outside(ast.NodeTransformer):
    """What a file does outside its functions: constants, class attributes, module code."""
    def drop(self, node):
        return None

    visit_FunctionDef = visit_AsyncFunctionDef = visit_Import = visit_ImportFrom = drop


def read(root):
    """Return (app functions, test functions, code outside functions by file).

    Functions map 'file::qualname' to a line, source text and a fingerprint that ignores the name.
    """
    app, tests, outside = {}, {}, {}
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            path = os.path.join(folder, name)
            rel = os.path.relpath(path, root).replace("\\", "/")
            if not name.endswith(".py"):
                continue
            try:
                with open(path, encoding="utf-8-sig") as f:
                    text = f.read()
                tree = ast.parse(text)
            except (SyntaxError, UnicodeDecodeError):
                continue
            if is_test_file(rel.split("/")):
                _walk(tree, "", rel, text.splitlines(), tests)
            else:
                _walk(tree, "", rel, text.splitlines(), app)
                outside[rel] = ast.dump(_Outside().visit(tree))
    return app, tests, outside


def _walk(node, prefix, rel, lines, found):
    for child in ast.iter_child_nodes(node):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
            qual = prefix + child.name
            start = min([child.lineno, *(d.lineno for d in child.decorator_list)])
            real_name, child.name = child.name, "_"
            print_ = ast.dump(child)
            child.name = real_name
            found[f"{rel}::{qual}"] = {
                "line": start,
                "src": "\n".join(lines[start - 1:child.end_lineno]),
                "print": print_,
            }
            _walk(child, qual + ".<locals>.", rel, lines, found)
        elif isinstance(child, ast.ClassDef):
            _walk(child, prefix + child.name + ".", rel, lines, found)
        else:
            _walk(child, prefix, rel, lines, found)


def renames(before, after):
    """Map old names to new ones for functions that moved or changed name, even if lightly edited."""
    gone, new, pairs = before.keys() - after.keys(), after.keys() - before.keys(), {}

    def pair(old, now):
        pairs[old] = now
        gone.discard(old)
        new.discard(now)

    def by_file(keys):
        files = {}
        for key in keys:
            file, qual = key.split("::")
            files.setdefault(file, set()).add(qual)
        return files

    # 1. A whole file moved: most of its functions turn up together in one new file.
    kept, arrivals = by_file(after), by_file(new)
    for file, quals in sorted(by_file(gone).items()):
        if file in kept:
            continue
        best = max(sorted(arrivals), key=lambda f: len(arrivals[f] & quals), default=None)
        if best and len(arrivals[best] & quals) * 2 >= len(quals):
            for qual in arrivals.pop(best) & quals:
                pair(f"{file}::{qual}", f"{best}::{qual}")
    # 2. The same body, or the same name in another file, with one clear match.
    for trait in (lambda key, src: src[key]["print"], lambda key, src: key.split("::")[1]):
        left, right = {}, {}
        for key in gone:
            left.setdefault(trait(key, before), []).append(key)
        for key in new:
            right.setdefault(trait(key, after), []).append(key)
        for mark, keys in left.items():
            if len(keys) == 1 and len(right.get(mark, ())) == 1:
                pair(keys[0], right[mark][0])
    # 3. Renamed and lightly edited in the same file.
    scores = sorted(((_alike(before[g]["src"], after[n]["src"]), g, n) for g in gone for n in new
                     if g.split("::")[0] == n.split("::")[0]), reverse=True)
    for score, g, n in scores:
        if score >= .75 and g in gone and n in new:
            pair(g, n)
    return pairs


def _alike(a, b):
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def changed(before, after, renamed):
    """Keys (after names) whose code is new or different."""
    old = {renamed.get(k, k): v for k, v in before.items()}
    names = {a.split("::")[1].split(".")[-1]: b.split("::")[1].split(".")[-1] for a, b in renamed.items()}

    def same(a, b):
        # Calling a renamed function by its new name is not an edit.
        return a == b or re.sub(r"'(\w+)'", lambda m: f"'{names.get(m[1], m[1])}'", a) == b

    return {k for k, v in after.items() if k not in old or not same(old[k]["print"], v["print"])}


def diff(old, new):
    a = old["src"].splitlines() if old else []
    b = new["src"].splitlines() if new else []
    rows = []
    for line in difflib.unified_diff(a, b, lineterm="", n=4):
        if line.startswith("@@"):
            if rows:
                rows.append(" ...")
        elif rows or not line.startswith(("---", "+++")):
            rows.append(line)
    return rows
