"""Small real projects that once gave wrong answers. Each runs pytest for real."""
import subprocess
import sys

import pytest

from redthread.__main__ import analyse, main
from redthread.snapshot import RedthreadError

APP = """
LIMIT = 5
def guard(user):
    return user == 1
def price():
    return 10
def view(user):
    guard(user)
    return price()
"""


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=T", "-c", "user.email=t@example.com",
                    "-c", "commit.gpgsign=false", *args], check=True, capture_output=True)


def write(repo, files):
    for name, text in files.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def compare(tmp_path, before, after, folder=".", repeat=False):
    write(tmp_path, before)
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-q", "-m", "one")
    write(tmp_path, after)
    return analyse(tmp_path / folder, "HEAD", None, sys.executable, [], parallel=True, repeat=repeat)


def test_edit_with_same_calls_is_never_called_unchanged(tmp_path):
    data = compare(tmp_path, {"app.py": APP, "test_app.py": "from app import view\ndef test_v():\n    view(1)\n"},
                   {"app.py": APP.replace("user == 1", "True").replace("LIMIT = 5", "LIMIT = 9")})
    assert data["findings"] == []
    assert [e["fn"] for e in data["same"]] == ["app.py::guard"]
    assert data["outside"] == ["app.py"]


def test_calls_in_fixtures_count(tmp_path):
    tests = """
import pytest
from app import view
@pytest.fixture
def one(): return view(1)
@pytest.fixture(scope="module")
def shared(): return view(1)
def test_a(one): assert one
def test_b(shared): assert shared
"""
    data = compare(tmp_path, {"app.py": APP, "test_app.py": tests}, {"app.py": APP.replace("    guard(user)\n", "")})
    [f] = data["findings"]
    assert (f["fn"], f["kind"], len(f["tests"]), f["fixtures"]) == ("app.py::guard", "gone", 2, 1)
    assert data["untested"] == [] and data["total"] == 2


def test_lost_cache_survives_the_repeat_check(tmp_path):
    app = "import functools\ndef connect():\n    return 1\n@functools.cache\ndef client():\n    return connect()\n"
    data = compare(tmp_path, {"app.py": app, "test_app.py": "from app import client\ndef test_a(): client()\ndef test_b(): client()\n"},
                   {"app.py": app.replace("@functools.cache\n", "")}, repeat=True)
    assert "app.py::connect" in {x for f in data["findings"] for x in [f["fn"], *f["follows"]]}


def test_only_the_chosen_folder_is_tested(tmp_path):
    before = {"a/app.py": APP, "a/tests/test_app.py": "from app import view\ndef test_v():\n    view(1)\n",
              "b/tests/test_b.py": "import not_installed_anywhere\n"}
    data = compare(tmp_path, before, {"a/app.py": APP.replace("    guard(user)\n", "")}, folder="a")
    assert [f["fn"] for f in data["findings"]] == ["a/app.py::guard"]


def test_edited_and_removed_tests_are_named(tmp_path):
    before = "from app import view\ndef test_v():\n    view(1)\ndef test_gone():\n    view(1)\n"
    after = "from app import view\ndef test_v():\n    for _ in range(5): view(1)\n"
    data = compare(tmp_path, {"app.py": APP, "test_app.py": before}, {"test_app.py": after})
    assert data["testsRemoved"] == ["test_app.py::test_gone"]
    [f] = data["findings"]
    assert f["fn"] == "app.py::view" and f["causes"][0]["fn"] == "test_app.py::test_v"


def test_one_broken_test_file_does_not_stop_the_rest(tmp_path):
    before = {"app.py": APP, "test_app.py": "from app import view\ndef test_v():\n    view(1)\n",
              "test_old.py": "import not_installed_anywhere\ndef test_o(): pass\n"}
    data = compare(tmp_path, before, {"app.py": APP.replace("    guard(user)\n", ""), "test_old.py": "def test_o(): pass\n"})
    assert [f["fn"] for f in data["findings"]] == ["app.py::guard"]
    assert data["broken"] == {"before": ["test_old.py"], "after": []} and data["testsAdded"] == 0


def test_all_tests_failing_shows_the_real_error(tmp_path):
    before = {"app.py": APP, "test_app.py": "import app\ndef test_v():\n    app.missing_name(1)\n"}
    with pytest.raises(RedthreadError, match="missing_name"):
        compare(tmp_path, before, {"app.py": APP + "\n"})


def test_parallel_test_plugin_is_switched_off(tmp_path):
    pytest.importorskip("xdist")
    data = compare(tmp_path, {"app.py": APP, "pytest.ini": "[pytest]\naddopts = -n 2\n",
                              "test_app.py": "from app import view\ndef test_v():\n    view(1)\n"},
                   {"app.py": APP.replace("    guard(user)\n", "")})
    assert [f["fn"] for f in data["findings"]] == ["app.py::guard"]


def test_single_commit_explains_itself(tmp_path, capsys):
    write(tmp_path, {"app.py": APP})
    git(tmp_path, "init", "-q")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-q", "-m", "one")
    assert main([str(tmp_path), "--no-open"]) == 2
    assert "nothing to compare yet" in capsys.readouterr().err
