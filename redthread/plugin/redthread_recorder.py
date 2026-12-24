"""Pytest plugin that records which app functions each test calls.

Loaded inside the project's own Python, so it uses only the standard library.
"""
import json
import os
import sys

import pytest

ROOT = os.path.normcase(os.path.realpath(os.environ["REDTHREAD_ROOT"])) + os.sep
OUT = os.environ["REDTHREAD_OUT"]
SKIP_DIRS = {"tests", "test", "site-packages", ".venv", "venv", "node_modules"}

mon = sys.monitoring
_files = {}
_names = {}
_current = None
_tool = None
_tests = {}
_broken = []
_errors = []


def app_file(filename):
    """Path relative to the project, or None for tests, libraries and the standard library."""
    if filename not in _files:
        rel = None
        full = os.path.normcase(os.path.realpath(filename))
        if full.startswith(ROOT) and filename.endswith(".py"):
            parts = os.path.realpath(filename)[len(ROOT):].replace("\\", "/").split("/")
            base = parts[-1]
            is_test = base.startswith("test_") or base.endswith("_test.py") or base == "conftest.py"
            if not is_test and not SKIP_DIRS.intersection(parts[:-1]):
                rel = "/".join(parts)
        _files[filename] = rel
    return _files[filename]


def key_for(code):
    if code not in _names:
        rel = app_file(code.co_filename)
        _names[code] = f"{rel}::{code.co_qualname}" if rel and not code.co_name.startswith("<") else None
    return _names[code]


def on_start(code, _offset):
    key = key_for(code)
    if key is None:
        return mon.DISABLE
    record = _current
    if record is None:
        return None
    calls = record["calls"]
    calls[key] = calls.get(key, 0) + 1
    frame = sys._getframe(1).f_back
    caller = ""
    while frame is not None:
        caller = key_for(frame.f_code)
        if caller:
            break
        frame = frame.f_back
    edge = f"{caller or ''}\t{key}"
    record["edges"][edge] = record["edges"].get(edge, 0) + 1
    return None


@pytest.hookimpl(hookwrapper=True)
def pytest_cmdline_main(config):
    # Recording needs every test in this process, so switch pytest-xdist off if the project uses it.
    if getattr(config.option, "numprocesses", None) is not None:
        config.option.numprocesses = None
        config.option.dist = "no"
        config.option.tx = []
    yield


def pytest_configure(config):
    global _tool
    for tool in (3, 4, 2):
        if mon.get_tool(tool) is None:
            _tool = tool
            mon.use_tool_id(tool, "redthread")
            mon.register_callback(tool, mon.events.PY_START, on_start)
            mon.set_events(tool, mon.events.PY_START)
            return
    raise pytest.UsageError("Redthread: another tool is already using Python's monitoring slots")


def pytest_unconfigure(config):
    if _tool is not None:
        mon.set_events(_tool, 0)
        mon.free_tool_id(_tool)


def record_for(name, outcome="passed"):
    return _tests.setdefault(name, {"outcome": outcome, "calls": {}, "edges": {}})


def _recording(record):
    global _current
    previous, _current = _current, record
    try:
        yield
    finally:
        _current = previous


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_setup(item):
    yield from _recording(record_for(item.nodeid))


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_call(item):
    yield from _recording(record_for(item.nodeid))


@pytest.hookimpl(hookwrapper=True)
def pytest_fixture_setup(fixturedef, request):
    # A shared fixture runs inside whichever test asks first, so it gets a record of its own.
    if fixturedef.scope == "function":
        yield
    else:
        name = f"{fixturedef.baseid or '.'}::{fixturedef.argname} (shared fixture)"
        yield from _recording(record_for(name, "fixture"))


def pytest_collectreport(report):
    if report.failed:
        _broken.append(report.nodeid)


def pytest_runtest_logreport(report):
    record = record_for(report.nodeid)
    if report.failed:
        record["outcome"] = "failed"
        crash = getattr(report.longrepr, "reprcrash", None)
        if not _errors:
            _errors.append(crash.message if crash else str(report.longrepr)[-300:])
    elif report.skipped and record["outcome"] != "failed":
        record["outcome"] = "skipped"


def pytest_sessionfinish(session, exitstatus):
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({"tests": _tests, "broken": _broken, "error": "".join(_errors)}, f)
