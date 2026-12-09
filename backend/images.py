import io
import warnings
import zipfile
from PIL import Image, ImageOps

Image.MAX_IMAGE_PIXELS = 20_000_000

def normalize_image(raw: bytes) -> bytes:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error",Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw)) as im:
                im=ImageOps.exif_transpose(im).convert("RGB")
                im.thumbnail((1200,1200))
                buf=io.BytesIO()
                im.save(buf,"WEBP",quality=88)
                return buf.getvalue()
    except Exception as exc:
        raise ValueError("Invalid image") from exc

def decode_menu_archive(raw: bytes, offset: int) -> dict[str,bytes]:
    expected={"assets/logo.webp"} | {f"assets/{prefix}-{i:02}.webp" for prefix in ("sweet","food") for i in range(1,25)}
    decoded={}
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            entries=[x for x in archive.infolist() if not x.is_dir()]
            if len(entries)!=49 or {x.filename for x in entries}!=expected:
                raise ValueError("Unexpected archive contents")
            if sum(x.file_size for x in entries)>20*1024*1024:
                raise ValueError("Archive too large")
            for entry in sorted(entries,key=lambda x:x.filename)[offset:offset+4]:
                if entry.file_size>2*1024*1024: raise ValueError("Image too large")
                decoded["/"+entry.filename]=normalize_image(archive.read(entry))
    except Exception as exc:
        raise ValueError("Invalid menu archive") from exc
    return decoded
