"""Copy two versions of a project into temporary folders and run its tests in each."""
import io
import json
import os
import shutil
import subprocess
import tarfile
from pathlib import Path

PLUGIN = Path(__file__).parent / "plugin"
WORKING = "your current files"


class RedthreadError(Exception):
    pass


def git(repo, *args, binary=False):
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    if done.returncode:
        raise RedthreadError(done.stderr.decode(errors="replace").strip() or f"git {args[0]} failed")
    return done.stdout if binary else done.stdout.decode("utf-8", "replace")


def top_level(repo):
    return Path(git(repo, "rev-parse", "--show-toplevel").strip())


def has_edits(repo):
    return bool(git(repo, "status", "--porcelain", "--untracked-files=all").strip())


def has_parent(repo, rev):
    try:
        git(repo, "rev-parse", "--verify", "--quiet", "--end-of-options", f"{rev}~1")
    except RedthreadError:
        return False
    return True


def describe(repo, rev):
    return WORKING if rev is None else git(repo, "log", "-1", "--format=%h %s", "--end-of-options", rev, "--").strip()


def export(repo, rev, dest):
    """rev=None copies the working files (tracked, plus new files that git does not ignore)."""
    dest.mkdir(parents=True)
    if rev is None:
        for name in git(repo, "ls-files", "-z", "-co", "--exclude-standard").split("\0"):
            source = repo / name
            if name and source.is_file():
                target = dest / name
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, target)
        return
    # --end-of-options keeps a revision that starts with "-" from being read as a flag
    commit = git(repo, "rev-parse", "--verify", "--end-of-options", f"{rev}^{{commit}}").strip()
    data = git(repo, "archive", "--format=tar", commit, binary=True)
    with tarfile.open(fileobj=io.BytesIO(data)) as tar:
        tar.extractall(dest, filter="data")


def run_tests(root, out, python, pytest_args, folder=".", timeout=900):
    env = dict(os.environ)
    here = (root / folder).resolve()
    if not here.is_dir():
        raise RedthreadError(f"The folder {folder} does not exist in one of the two versions.")
    paths = list(dict.fromkeys(map(str, (PLUGIN, here, here / "src", root, root / "src"))))
    if env.get("PYTHONPATH"):
        paths.append(env["PYTHONPATH"])
    env.update(
        PYTHONPATH=os.pathsep.join(paths),
        PYTHONDONTWRITEBYTECODE="1",
        PYTHONHASHSEED="0",
        REDTHREAD_ROOT=str(root),
        REDTHREAD_OUT=str(out),
    )
    cmd = [python, "-m", "pytest", "-q", "-p", "redthread_recorder", "-p", "no:cacheprovider",
           "-p", "no:randomly", "--continue-on-collection-errors", f"--rootdir={here}", *pytest_args]
    try:
        done = subprocess.run(cmd, cwd=here, env=env, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise RedthreadError(f"The tests took longer than {timeout} seconds.") from None
    # 0 = all passed, 1 = some failed. Anything else means pytest could not run them properly.
    result = json.loads(out.read_text(encoding="utf-8")) if out.exists() else {"tests": {}}
    if done.returncode not in (0, 1) or not result["tests"]:
        tail = (done.stdout + done.stderr).decode("utf-8", "replace").strip().splitlines()[-25:]
        raise RedthreadError("pytest could not run the tests:\n  " + "\n  ".join(tail))
    return result
