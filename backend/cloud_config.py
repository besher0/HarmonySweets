"""Validate Cloudinary settings before importing its SDK."""

from urllib.parse import urlsplit


def normalize_cloudinary_url(raw: str) -> str:
    value = raw.strip()
    for _ in range(2):
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1].strip()
        if value.startswith("CLOUDINARY_URL="):
            value = value[len("CLOUDINARY_URL=") :].strip()
    if not value.startswith("cloudinary://") or any(c.isspace() for c in value):
        return ""
    try:
        parts = urlsplit(value)
        if not (parts.hostname and parts.username and parts.password):
            return ""
        if parts.path not in ("", "/") or parts.query or parts.fragment or parts.port is not None:
            return ""
        if (
            parts.username in ("API_KEY", "<your_api_key>")
            or parts.password in ("API_SECRET", "<your_api_secret>")
            or parts.hostname.lower() == "cloud_name"
        ):
            return ""
    except ValueError:
        return ""
    return value
