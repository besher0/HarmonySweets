"""Small history check: report rule, commit and path only, never matched secrets.
Not a replacement for a full secret-scanner or manual credential review.
"""

import re
import subprocess
import sys

RULES = {
    "credentialed-postgres": re.compile(rb"postgres(?:ql)?://[^\s:/]+:[^\s@]+@[^\s/]+", re.I),
    "credentialed-cloudinary": re.compile(rb"cloudinary://[^\s:/]+:[^\s@]+@[^\s/]+", re.I),
    "github-token": re.compile(rb"(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{40,})"),
    "private-key": re.compile(rb"-----BEGIN (?:RSA |EC |OPENSSH |ENCRYPTED )?PRIVATE KEY-----"),
}


def git(*args):
    return subprocess.check_output(["git", *args])


seen = set()
findings = []
for sha in git("rev-list", "--all").decode().splitlines():
    for record in git("ls-tree", "-r", "-z", sha).split(b"\0"):
        if not record:
            continue
        meta, path = record.split(b"\t", 1)
        mode, kind, blob = meta.split()
        if kind != b"blob" or blob in seen:
            continue
        seen.add(blob)
        raw = git("cat-file", "blob", blob.decode())
        if b"\0" in raw:
            continue
        for rule, pattern in RULES.items():
            for match in pattern.finditer(raw):
                value = match.group()
                if rule in ("credentialed-postgres", "credentialed-cloudinary"):
                    host = value.split(b"@", 1)[-1].lower().rstrip(b"'\"),")
                    if host.startswith(
                        (b"127.0.0.1", b"localhost", b"example-cloud", b"cloud_name")
                    ):
                        continue
                    if b"API_KEY:API_SECRET@" in value or b"<your_api_key>" in value:
                        continue
                # Ignore the scanner's literal regular-expression source, not other files.
                if path == b"scripts/check_history_secrets.py":
                    continue
                findings.append((sha[:12], path.decode(errors="replace"), rule))
for finding in sorted(set(findings)):
    print("Potential secret:", *finding)
print("History blobs checked:", len(seen), "Potential findings:", len(findings))
sys.exit(bool(findings))
