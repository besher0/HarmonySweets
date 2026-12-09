import io
import warnings
import zipfile
import threading
import secrets
import time
from PIL import Image, ImageOps

Image.MAX_IMAGE_PIXELS = 20_000_000


def normalize_image(raw: bytes) -> bytes:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw)) as im:
                im = ImageOps.exif_transpose(im).convert("RGB")
                im.thumbnail((1200, 1200))
                buf = io.BytesIO()
                im.save(buf, "WEBP", quality=88)
                return buf.getvalue()
    except Exception as exc:
        raise ValueError("Invalid image") from exc


def archive_entries(archive):
    expected = {"assets/logo.webp"} | {
        f"assets/{prefix}-{i:02}.webp" for prefix in ("sweet", "food") for i in range(1, 25)
    }
    entries = [x for x in archive.infolist() if not x.is_dir()]
    if len(entries) != 49 or {x.filename for x in entries} != expected:
        raise ValueError("Unexpected archive contents")
    if sum(x.file_size for x in entries) > 20 * 1024 * 1024 or any(
        x.file_size > 2 * 1024 * 1024 for x in entries
    ):
        raise ValueError("Archive too large")
    return sorted(entries, key=lambda x: x.filename)


def validate_menu_archive(raw):
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            archive_entries(archive)
    except Exception as exc:
        raise ValueError("Invalid menu archive") from exc


def decode_menu_archive(raw: bytes, offset: int) -> dict[str, bytes]:
    decoded = {}
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            for entry in archive_entries(archive)[offset : offset + 4]:
                decoded["/" + entry.filename] = normalize_image(archive.read(entry))
    except Exception as exc:
        raise ValueError("Invalid menu archive") from exc
    return decoded


class ImportStages:
    """Bounded temporary upload staging; data never leaves this worker except via authenticated import."""

    def __init__(self):
        self.items = {}
        self.lock = threading.Lock()

    def prune(self):
        with self.lock:
            self._prune()

    def _prune(self):
        now = time.monotonic()
        for token, entry in list(self.items.items()):
            if entry[2] <= now:
                self.items.pop(token, None)

    def put(self, owner, raw):
        with self.lock:
            self._prune()
            if len(self.items) >= 2:
                raise OverflowError("Too many staged imports")
            token = secrets.token_urlsafe(24)
            self.items[token] = (owner, raw, time.monotonic() + 1200)
            return token

    def get(self, owner, token):
        with self.lock:
            self._prune()
            entry = self.items.get(token)
            return entry[1] if entry and entry[0] == owner else None

    def discard(self, owner, token):
        with self.lock:
            entry = self.items.get(token)
            if entry and entry[0] == owner:
                self.items.pop(token, None)

    def clear(self):
        with self.lock:
            self.items.clear()
