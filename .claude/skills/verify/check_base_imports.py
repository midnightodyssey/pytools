"""Import every pytools module with no third-party packages visible.

The test suite runs with every extra installed, so it cannot see a base module that
starts importing one. Each import here runs in a child interpreter started with
``-I -S`` (no site-packages) and only ``src`` added to the path. Offline, writes nothing.
"""

from __future__ import annotations

import subprocess
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "src"

#: Modules allowed to need an extra, with the imports that extra provides.
#: A new module is treated as base-only until it is listed here.
EXTRA_MODULES: dict[str, frozenset[str]] = {
    "pytools.crypto": frozenset({"cryptography"}),
    "pytools.http": frozenset({"anyio", "httpx"}),
    "pytools.money.click": frozenset({"click"}),
    "pytools.money.pydantic": frozenset({"pydantic"}),
}

MISSING_EXIT = 3

CHILD = f"""
import importlib, sys
sys.path.insert(0, sys.argv[1])
try:
    importlib.import_module(sys.argv[2])
except ModuleNotFoundError as exc:
    print(exc.name)
    sys.exit({MISSING_EXIT})
"""


def module_names() -> list[str]:
    """List every module under ``src/pytools``.

    Returns:
        Dotted module names, sorted.
    """
    names = []
    for path in (SRC / "pytools").rglob("*.py"):
        parts = path.relative_to(SRC).with_suffix("").parts
        names.append(".".join(parts[:-1] if parts[-1] == "__init__" else parts))
    return sorted(names)


def allowed_missing(module: str) -> frozenset[str]:
    """Return the third-party imports ``module`` may require.

    Args:
        module: Dotted module name.

    Returns:
        Top-level import names, empty for a base module.
    """
    for prefix, deps in EXTRA_MODULES.items():
        if module == prefix or module.startswith(f"{prefix}."):
            return deps
    return frozenset()


def try_import(module: str) -> subprocess.CompletedProcess[str]:
    """Import ``module`` in an isolated child interpreter.

    Args:
        module: Dotted module name.

    Returns:
        The finished child process.
    """
    return subprocess.run(
        [sys.executable, "-I", "-S", "-B", "-c", CHILD, str(SRC), module],
        capture_output=True,
        text=True,
        check=False,
    )


def main() -> int:
    """Run the check.

    Returns:
        Process exit code: 0 when every module behaves, 1 otherwise.
    """
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    if project["dependencies"]:
        print(f"pyproject declares base dependencies {project['dependencies']}; update this script")
        print("BASE IMPORTS FAIL")
        return 1

    failures = 0
    modules = module_names()
    for module in modules:
        result = try_import(module)
        missing = result.stdout.strip().split(".")[0]
        if result.returncode == 0:
            print(f"ok    {module}")
        elif result.returncode == MISSING_EXIT and missing in allowed_missing(module):
            print(f"extra {module} (needs {missing})")
        else:
            failures += 1
            detail = f"needs {missing}" if missing else result.stderr.strip()
            print(f"FAIL  {module}: {detail}")

    if failures or not modules:
        print(f"BASE IMPORTS FAIL: {failures} of {len(modules)} modules")
        return 1
    print(f"BASE IMPORTS OK: {len(modules)} modules")
    return 0


if __name__ == "__main__":
    sys.exit(main())
