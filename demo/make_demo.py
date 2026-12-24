"""Create demo/shop: a small git project with one commit, plus an uncommitted refactor."""
import shutil
import subprocess
from pathlib import Path

HERE = Path(__file__).parent


def make(dest):
    def git(*args):
        subprocess.run(["git", "-C", str(dest), "-c", "user.name=Demo", "-c", "user.email=demo@example.com",
                        "-c", "core.autocrlf=false", "-c", "commit.gpgsign=false", *args],
                       check=True, capture_output=True)

    skip = shutil.ignore_patterns("__pycache__")
    shutil.copytree(HERE / "before", dest, ignore=skip)
    git("init", "-q")
    git("add", ".")
    git("commit", "-q", "-m", "Shop API")
    shutil.copytree(HERE / "after", dest, dirs_exist_ok=True, ignore=skip)


if __name__ == "__main__":
    target = HERE / "shop"
    if target.exists():
        raise SystemExit(f"{target} already exists. Delete it first to start again.")
    make(target)
    print(f"Created {target}")
