<div align="center">

# Redthread

### Your tests passed. What does your app do differently now?

[![Redthread: 74 tests pass, then the cloth tears where a permission check stopped running](docs/redthread.webp)](https://cdn.jsdelivr.net/gh/Aarya-Mhatre69/redthread@main/docs/redthread.mp4)

**[Watch the 22-second film with sound](https://cdn.jsdelivr.net/gh/Aarya-Mhatre69/redthread@main/docs/redthread.mp4)** · [Try the demo](#try-it-in-a-minute) · [Use it on your project](#use-it-on-your-project)

![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-221f1a?style=flat-square) ![Works with pytest](https://img.shields.io/badge/works_with-pytest-221f1a?style=flat-square) ![Runs locally](https://img.shields.io/badge/runs-100%25_locally-221f1a?style=flat-square) [![MIT licence](https://img.shields.io/badge/licence-MIT-bf1722?style=flat-square)](LICENSE)

</div>

A diff shows which lines changed. Redthread shows what those lines changed about how your app runs.

It runs your tests on the old code and the new code, records every function they call, and weaves the result into a cloth. Each thread is a test. If a test now calls different functions, or calls them a different number of times, you see red.

## How to read the cloth

| You see | It means | In the demo |
|---|---|---|
| **A tear** | A function stopped running | `check_permission()` is gone from 17 tests |
| **A coil** | A function runs more often, one loop per call (up to 60) | One database call became 40 |
| **A raised red stitch** | A function runs slightly more often, less often, or for the first time in a test | |
| **A loose thread** beside the cloth | You edited code that no test runs | `refund_order()` |

All 74 of the demo's tests pass. Any signed-in customer can now open someone else's order.

Click a tear or a coil to see the edit that likely caused it:

![The check_permission tear, with the edit that removed the check and the 17 affected tests](docs/tear.png)

## Try it in a minute

You need Python 3.12 or newer, and Git.

```
git clone https://github.com/Aarya-Mhatre69/redthread
cd redthread
python -m venv .venv
.venv\Scripts\activate
pip install -e .
python demo/make_demo.py
redthread demo/shop
```

On macOS and Linux, the activate line is `source .venv/bin/activate`. Redthread has only been run on Windows so far, so [reports from other systems](https://github.com/Aarya-Mhatre69/redthread/issues) are welcome.

The demo is a small shop API with a tidy-looking refactor waiting to be committed. Drag the slider to rip the cloth yourself.

## Use it on your project

Run this in your project folder. It compares your current files with your last commit:

```
redthread
```

| To do this | Run |
|---|---|
| Compare two commits | `redthread --before main --after my-branch` |
| Use your project's own Python | `redthread --python .venv/bin/python` (Windows: `.venv\Scripts\python.exe`) |
| Pass options to pytest | `redthread . -- tests/api -k orders` |
| Check one package in a larger repo | `redthread packages/api` |
| Test both versions at once (faster) | `redthread --parallel` |

Your project's Python must be 3.12 or newer, with pytest and your dependencies installed. The report is a single HTML file that works offline. It contains snippets of your code, so share it with the same care as the code itself.

## How it works

```mermaid
flowchart LR
    A[Old code] --> C[Run your tests<br>and count calls]
    B[New code] --> C
    C --> D[Run again and drop<br>what does not repeat]
    D --> E[Trace each change<br>to the edit behind it]
    E --> F[Weave the report]
```

- **It works on copies.** Both versions are copied to a temporary folder, so your working files stay as they are.
- **No code changes needed.** Counting uses `sys.monitoring`, which is built into Python 3.12.
- **One cause, one alarm.** Knock-on effects are folded into the change that started them, and a function that was only renamed or moved is usually recognised, not reported as missing.

## Tried on Flask

![Flask's test suite as a cloth, with tears where three session methods stopped running](docs/flask.png)

This is [Flask](https://github.com/pallets/flask), showing 110 of its 488 tests, across commit [`c17f379`](https://github.com/pallets/flask/commit/c17f379). That commit moved session tracking out of the session class. Redthread flagged `get()`, `__getitem__()` and `setdefault()` on `SecureCookieSession`, which are the three methods the commit deletes. On a commit that only edits type hints, it reported no change in calls. (One Flask test fails in both versions on the machine used here.)

## What it cannot see

- Code your tests do not run.
- What a function returns. If you edit one and it runs just as often as before, Redthread lists the edit for you to read, but cannot say whether it is right.
- Calls made in a separate process, inside libraries, or while a test cleans up after itself.
- Files that Git ignores, such as `.env`. They are not copied, so tests that need them will fail.

**Your tests run up to four times**, twice on each version. They can still reach any database or service they normally use, so point them at test ones. Only use Redthread on code you trust.

## Contribute

The [open issues](https://github.com/Aarya-Mhatre69/redthread/issues) are the roadmap. To work on the code:

```
pip install -e .
python -m pytest
```

The 3D view lives in `view/`. After editing it, run `npm install` and `npm run build` there.

## Licence

[MIT](LICENSE)
