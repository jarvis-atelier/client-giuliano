"""Image upload helpers — Pillow validation + resize.

Validates that the uploaded bytes are a real image (not just a renamed file),
strips EXIF, resizes to the configured max edge, and saves as JPEG quality 85.
"""
from __future__ import annotations

import hashlib
import io
import secrets
from pathlib import Path
from typing import BinaryIO, Optional, Tuple

from flask import current_app
from PIL import Image, UnidentifiedImageError

ALLOWED_MIMES: set[str] = {"image/jpeg", "image/png", "image/webp"}
ALLOWED_PIL_FORMATS: set[str] = {"JPEG", "PNG", "WEBP"}
MAX_LONG_EDGE_PX: int = 1280
JPEG_QUALITY: int = 85


class ImageValidationError(ValueError):
    """Raised when an upload fails MIME, size, or content validation."""


def _max_bytes() -> int:
    mb = int(current_app.config.get("UPLOAD_MAX_MB", 5))
    return mb * 1024 * 1024


def _read_all(stream: BinaryIO) -> bytes:
    pos = stream.tell() if hasattr(stream, "tell") else 0
    try:
        data = stream.read()
    finally:
        try:
            stream.seek(pos)
        except Exception:
            pass
    return data


def validate_and_open(
    stream: BinaryIO, *, claimed_mime: Optional[str] = None
) -> Tuple[Image.Image, bytes]:
    """Open the stream with Pillow; raise ImageValidationError on bad input.

    Returns (PIL Image, raw bytes).
    """
    raw = _read_all(stream)
    if not raw:
        raise ImageValidationError("Archivo vacío.")
    if len(raw) > _max_bytes():
        raise ImageValidationError(
            f"Imagen demasiado grande (máx. {current_app.config.get('UPLOAD_MAX_MB', 5)} MB)."
        )

    if claimed_mime and claimed_mime.lower() not in ALLOWED_MIMES:
        raise ImageValidationError("Tipo de imagen no permitido. Usá JPG, PNG o WEBP.")

    try:
        img = Image.open(io.BytesIO(raw))
        img.verify()  # detects truncated/forged images; consumes the file
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise ImageValidationError("El archivo no es una imagen válida.") from exc

    # verify() leaves the image in an unusable state — reopen for actual processing.
    img = Image.open(io.BytesIO(raw))
    if (img.format or "").upper() not in ALLOWED_PIL_FORMATS:
        raise ImageValidationError("Formato no soportado. Usá JPG, PNG o WEBP.")

    return img, raw


def _resize_keep_aspect(img: Image.Image, max_edge: int) -> Image.Image:
    w, h = img.size
    longest = max(w, h)
    if longest <= max_edge:
        return img
    ratio = max_edge / float(longest)
    new_size = (max(1, int(w * ratio)), max(1, int(h * ratio)))
    return img.resize(new_size, Image.LANCZOS)


def save_image(
    stream: BinaryIO,
    *,
    subdir: str,
    claimed_mime: Optional[str] = None,
    max_edge: int = MAX_LONG_EDGE_PX,
) -> str:
    """Validate, resize, strip EXIF, save JPEG to instance/uploads/<subdir>/<hash>.jpg.

    Returns the relative path (e.g. ``vehicles/12/abc123.jpg``) suitable for
    storage in the DB and serving via ``/media/<path>``.
    """
    img, raw = validate_and_open(stream, claimed_mime=claimed_mime)

    # Drop EXIF + ICC by re-encoding through a clean copy.
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    img = _resize_keep_aspect(img, max_edge)

    digest = hashlib.sha256(raw).hexdigest()[:16]
    nonce = secrets.token_hex(4)
    filename = f"{digest}-{nonce}.jpg"

    safe_subdir = subdir.strip("/").replace("..", "_")
    instance = Path(current_app.instance_path)
    target_dir = instance / "uploads" / safe_subdir
    target_dir.mkdir(parents=True, exist_ok=True)
    target_path = target_dir / filename

    img.save(target_path, format="JPEG", quality=JPEG_QUALITY, optimize=True)

    rel = Path("uploads") / safe_subdir / filename
    return rel.as_posix()


def delete_image(rel_path: Optional[str]) -> None:
    """Best-effort delete of a previously-stored upload. Silent on failure."""
    if not rel_path:
        return
    try:
        instance = Path(current_app.instance_path)
        path = instance / rel_path
        if path.is_file():
            path.unlink()
    except Exception:
        return
