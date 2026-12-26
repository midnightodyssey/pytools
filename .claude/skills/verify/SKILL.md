---
name: verify
description: Verify your own change in pytools, offline. Use after editing code, tests or packaging here, before claiming it is done or opening a PR. Gives pass/fail per step - import check, gate, base-only imports, public API and pins, public-repo check, diff read.
---

# Verify

Run from the root of the checkout you changed (Git Bash on Windows), after your **last** edit. An edit after a step makes that step stale: rerun it.

Offline: leave `PYTOOLS_LIVE` unset, send no real webhook, open no `.env*` file. A change only a live service can prove is reported as not verified.

## 0. Interpreter

Shell state may not carry between tool calls, so start each command that uses `$PY` with this line. It takes this checkout's `.venv`, else the main checkout's:

```
MAIN="$(git worktree list --porcelain | sed -n '1s/^worktree //p')"; for PY in "$PWD/.venv/Scripts/python.exe" "$PWD/.venv/bin/python" "$MAIN/.venv/Scripts/python.exe" "$MAIN/.venv/bin/python"; do [ -x "$PY" ] && break; done; export PY PYTHONPATH="$PWD/src"
```

`PYTHONPATH` makes this tree win over the venv's editable install of another checkout. Prove it:

```
"$PY" -c "import sys, pathlib, pytools; got = pathlib.Path(pytools.__file__).resolve(); print(sys.version.split()[0], got); sys.exit(pathlib.Path('src').resolve() not in got.parents)"
```

Pass: exit 0 and a path inside this checkout. No venv at either place, or your change edits dependencies in `pyproject.toml`: create `.venv` in this checkout and `pip install -e ".[dev]"` into it, leaving a shared venv as it is.

## 1. Gate

`git add` new files first (the UTF-8 check reads tracked files only), then:

```
PYTHON="$PY" bash scripts/check.sh
```

Pass: exit 0; quote the `passed` line. Pass `PYTHON` explicitly: in a checkout without `.venv` the script falls back to bare `python`, which lacks the extras and fails mypy. Live tests show as skipped: NOT RUN.

The gate does not lint `.claude/`. If you changed a file there:

```
"$PY" -m ruff check .claude && "$PY" -m ruff format --check .claude
```

A change in behaviour needs a test that fails without it.

## 2. Base-only imports

```
"$PY" .claude/skills/verify/check_base_imports.py
```

Pass: last line `BASE IMPORTS OK`, exit 0. It catches a module that needs an extra it should not; the suite cannot, because every extra is installed there. It does not see an import inside a function, and it does not build the wheel: a change to the build settings in `pyproject.toml` is NOT RUN, so say so.

## 3. Public API and pins

Other projects pin this library by git tag. Read `git diff origin/main -- src pyproject.toml` for a **breaking** change: a public name, module or extra removed or renamed; a signature, default, exception type or return value changed; a higher Python or dependency floor; a changed file format (the kill switch JSON is read by other code). Put each one at the top of your report, naming it, even when intended.

A release adds or changes API and moves three places together: `version` in `pyproject.toml`, `__version__`, and the install tag in `README.md`.

```
grep -nE '^version = |^__version__ = |pytools\.git@v' pyproject.toml src/pytools/__init__.py README.md
```

Pass: one version on all three lines. Semver: below 1.0 this repo has bumped the minor for features and the patch for fixes. There is no changelog. Tags, releases and publishing belong to the owner.

A new or changed public name also needs its entry under "Modules" in `README.md`.

## 4. Public-repo check

This repo is public. After `git add`:

```
git diff origin/main | grep -nE '^\+.*([A-Za-z]:[\\/]+(Users|Code)|/c/(Users|Code)/|/home/[a-z]|PRIVATE KEY-{5}|hooks\.slack\.com/services/T[A-Z0-9]|AKIA[0-9A-Z]{16})'
```

Pass: no output (grep exits 1). Judge any hit; an obviously fake test fixture is fine. The pattern cannot know names, hosts, account details or private-repo internals: read the diff and `git log origin/main..HEAD --format=%B` for those yourself.

## 5. Read your diff

`git status --short` and `git diff origin/main`.

Pass: every changed line is intended; money and rates are `Decimal`; logging calls use `%`-style arguments; no bare `except`, and wrapped errors keep `from exc`.

## 6. Report

One line per step: `PASS`, `FAIL` or `NOT RUN`, the exact command, and the real last line of its output. Failures, gaps and breaking changes go first. Name the Python version from step 0: the floor is 3.12, so behaviour on 3.12 is NOT RUN unless you ran it there.
