"""Cross-platform task runner for the GIULIANO PMV.

Windows-friendly alternative to Make. Use ``python tasks.py <command>``.

Available commands (run ``python tasks.py help`` for the listing):

    dev                     Start ``flask run`` with debug + reload.
    test                    Run pytest.
    test-cov                Run pytest with coverage report (term + html).
    migrate <message>       ``flask db migrate -m "<message>"``.
    upgrade                 ``flask db upgrade``.
    seed                    ``flask seed``.
    seed-reset              ``flask seed --reset``.
    seed-demo               ``flask seed --demo``.
    lint                    Run ruff or pyflakes if available, else skip.
    format                  Run black if available.
    routes                  ``flask routes``.
    shell                   ``flask shell``.
    purge-emails            ``flask cli purge-email-log --days 180``.
    expire-quotes           ``flask cli expire-quotes``.
    release-reservations    ``flask cli release-stale-reservations``.
    rotate-audit            ``flask cli rotate-audit-log``.
    clean                   Remove __pycache__, .pytest_cache, instance/uploads/*, instance/giuliano.db (asks first).

Conventions:
    * Each command shells out to the real underlying tool; this file is a thin
      argparse dispatcher (no DSL magic).
    * Commands accept extra arguments after the subcommand and forward them.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PYTHON = sys.executable  # always use the active venv interpreter


def _run(cmd: list[str], *, check: bool = True) -> int:
    print("$ " + " ".join(cmd), flush=True)
    return subprocess.run(cmd, cwd=str(ROOT), check=check).returncode


def _flask(*args: str) -> int:
    return _run([PYTHON, "-m", "flask", *args], check=False)


def _has_tool(name: str) -> bool:
    return shutil.which(name) is not None


# ---------------------------------------------------------------------------
# Command handlers
# ---------------------------------------------------------------------------

def cmd_dev(_):
    return _flask("run", "--debug", "--host=127.0.0.1", "--port=5000")


def cmd_test(rest):
    return _run([PYTHON, "-m", "pytest", *rest], check=False)


def cmd_test_cov(rest):
    return _run(
        [
            PYTHON,
            "-m",
            "pytest",
            "--cov=app",
            "--cov-report=term",
            "--cov-report=html",
            *rest,
        ],
        check=False,
    )


def cmd_migrate(rest):
    msg = " ".join(rest) or "auto"
    return _flask("db", "migrate", "-m", msg)


def cmd_upgrade(_):
    return _flask("db", "upgrade")


def cmd_seed(_):
    return _flask("seed")


def cmd_seed_reset(_):
    return _flask("seed", "--reset")


def cmd_seed_demo(_):
    return _flask("seed", "--demo")


def cmd_lint(_):
    if _has_tool("ruff"):
        return _run([PYTHON, "-m", "ruff", "check", "app", "tests"], check=False)
    if _has_tool("pyflakes"):
        return _run([PYTHON, "-m", "pyflakes", "app", "tests"], check=False)
    print("[lint] ruff/pyflakes not available — skipping. Install one with `pip install ruff`.")
    return 0


def cmd_format(_):
    if _has_tool("black"):
        return _run([PYTHON, "-m", "black", "app", "tests"], check=False)
    print("[format] black not available — skipping. Install with `pip install black`.")
    return 0


def cmd_routes(_):
    return _flask("routes")


def cmd_shell(_):
    return _flask("shell")


def cmd_purge_emails(_):
    return _flask("cli", "purge-email-log", "--days", "180")


def cmd_expire_quotes(_):
    return _flask("cli", "expire-quotes")


def cmd_release_reservations(_):
    return _flask("cli", "release-stale-reservations")


def cmd_rotate_audit(_):
    return _flask("cli", "rotate-audit-log")


def _confirm(prompt: str) -> bool:
    if os.environ.get("CI"):
        return False
    ans = input(f"{prompt} [y/N]: ").strip().lower()
    return ans in {"y", "yes", "s", "si"}


def cmd_clean(_):
    targets: list[Path] = []
    for d in ROOT.rglob("__pycache__"):
        targets.append(d)
    for d in (ROOT / ".pytest_cache",):
        if d.exists():
            targets.append(d)
    uploads = ROOT / "instance" / "uploads"
    if uploads.exists():
        targets.append(uploads)
    db_file = ROOT / "instance" / "giuliano.db"
    if db_file.exists():
        targets.append(db_file)

    if not targets:
        print("Nada que limpiar.")
        return 0
    print("Se eliminarán:")
    for t in targets:
        print(f"  - {t.relative_to(ROOT)}")
    if not _confirm("¿Confirmar limpieza?"):
        print("Cancelado.")
        return 1
    for t in targets:
        try:
            if t.is_dir():
                shutil.rmtree(t, ignore_errors=True)
            else:
                t.unlink()
        except OSError as e:
            print(f"  ! no pude eliminar {t}: {e}")
    print("Listo.")
    return 0


COMMANDS = {
    "dev": cmd_dev,
    "test": cmd_test,
    "test-cov": cmd_test_cov,
    "migrate": cmd_migrate,
    "upgrade": cmd_upgrade,
    "seed": cmd_seed,
    "seed-reset": cmd_seed_reset,
    "seed-demo": cmd_seed_demo,
    "lint": cmd_lint,
    "format": cmd_format,
    "routes": cmd_routes,
    "shell": cmd_shell,
    "purge-emails": cmd_purge_emails,
    "expire-quotes": cmd_expire_quotes,
    "release-reservations": cmd_release_reservations,
    "rotate-audit": cmd_rotate_audit,
    "clean": cmd_clean,
}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="tasks.py",
        description="Cross-platform task runner for the GIULIANO PMV.",
    )
    parser.add_argument("command", choices=list(COMMANDS.keys()) + ["help"])
    parser.add_argument("rest", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)

    if args.command == "help":
        print(__doc__)
        return 0
    handler = COMMANDS[args.command]
    return handler(args.rest) or 0


if __name__ == "__main__":
    sys.exit(main())
