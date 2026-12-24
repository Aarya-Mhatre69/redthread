"""End to end: the shop demo, whose edit passes every test but changes two behaviours."""
import importlib.util
import sys
from pathlib import Path

import pytest

from redthread.__main__ import analyse, main

HERE = Path(__file__).parent


@pytest.fixture(scope="module")
def shop(tmp_path_factory):
    spec = importlib.util.spec_from_file_location("make_demo", HERE.parent / "demo" / "make_demo.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    dest = tmp_path_factory.mktemp("demo") / "shop"
    module.make(dest)
    return dest


def test_demo(shop):
    data = analyse(shop, "HEAD", None, sys.executable, [], parallel=True)
    assert data["passed"] == data["total"] == 74
    found = {f["fn"]: f for f in data["findings"]}
    guard, items = found.pop("shop/auth.py::check_permission"), found.pop("shop/db.py::fetch_items")
    assert (guard["kind"], len(guard["tests"])) == ("gone", 17)
    assert (items["kind"], items["tests"][0]["before"], items["tests"][0]["after"]) == ("more", 1, 40)
    assert {f["kind"] for f in found.values()} == {"added"}
    assert [u["fn"] for u in data["untested"]] == ["shop/orders.py::refund_order"]
    assert data["same"] == [] and data["outside"] == []


def test_bad_commit_name_gives_a_clear_error(shop, capsys):
    assert main([str(shop), "--before", "no-such-commit", "--no-open"]) == 2
    assert "Redthread stopped" in capsys.readouterr().err
