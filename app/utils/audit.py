"""Append-only structured audit log writer with size-based rotation.

The log lives at ``instance/audit.log`` as JSON-lines. Each successful login,
permission change, business approval, order mutation, etc. emits one line.

Rotation
--------
On every write we check the file size. If it exceeds ``AUDIT_MAX_BYTES`` (5 MB)
we move it aside as ``audit-<UTC-stamp>.log`` and start a fresh file. We keep
at most ``AUDIT_BACKUP_COUNT`` (5) rotated archives — older ones are deleted.

The viewer (``admin.audit_log``) only reads the current file, which keeps the
endpoint cheap. Past archives remain on disk for forensic dives.

Failure is non-fatal: a disk-full or read-only filesystem will only log a
warning to the Flask logger.
"""
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from flask import current_app, has_request_context, request


AUDIT_MAX_BYTES = 5 * 1024 * 1024  # 5 MB
AUDIT_BACKUP_COUNT = 5
AUDIT_FILENAME = "audit.log"


def _audit_path() -> Path:
    base = Path(current_app.instance_path)
    base.mkdir(parents=True, exist_ok=True)
    return base / AUDIT_FILENAME


def _rotate_if_needed(path: Path) -> None:
    """Rotate the audit log if it exceeds the size cap.

    Strategy: rename current file to ``audit-<timestamp>.log`` and let the
    next write recreate ``audit.log`` empty. Best-effort — any OSError is
    swallowed (we don't want logging to break the request flow).
    """
    try:
        if not path.exists():
            return
        if path.stat().st_size < AUDIT_MAX_BYTES:
            return

        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        rotated = path.with_name(f"audit-{stamp}.log")
        try:
            path.replace(rotated)
        except OSError:
            return

        # Cap backup count — delete the oldest "audit-*.log" beyond the limit.
        archives = sorted(path.parent.glob("audit-*.log"))
        excess = max(0, len(archives) - AUDIT_BACKUP_COUNT)
        for old in archives[:excess]:
            try:
                old.unlink()
            except OSError:
                pass
    except OSError:
        pass


def audit(event: str, *, actor_id: int | None = None, target_id: int | None = None, **extra: Any) -> None:
    payload: dict[str, Any] = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "event": event,
        "actor_id": actor_id,
        "target_id": target_id,
    }
    if has_request_context():
        payload["ip"] = request.remote_addr
        payload["ua"] = (request.headers.get("User-Agent") or "")[:200]
    if extra:
        payload.update(extra)
    try:
        path = _audit_path()
        _rotate_if_needed(path)
        with path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(payload, ensure_ascii=False, default=str) + "\n")
    except OSError:
        # Do not break the request flow if disk is read-only or full.
        current_app.logger.warning("audit log write failed", exc_info=True)


def rotate_audit_log_now() -> bool:
    """Manually rotate the audit log regardless of size. Used by CLI.

    Returns True if a rotation happened, False if the file was missing or empty.
    """
    path = _audit_path()
    if not path.exists() or path.stat().st_size == 0:
        return False
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    rotated = path.with_name(f"audit-{stamp}.log")
    try:
        path.replace(rotated)
    except OSError:
        return False

    archives = sorted(path.parent.glob("audit-*.log"))
    excess = max(0, len(archives) - AUDIT_BACKUP_COUNT)
    for old in archives[:excess]:
        try:
            old.unlink()
        except OSError:
            pass
    return True
