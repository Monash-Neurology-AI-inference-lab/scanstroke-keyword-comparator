"""SHA-256 hashes of the files that define the comparator's behaviour."""
from __future__ import annotations

import hashlib
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

# Everything that can change a note's classification.
FROZEN_FILES = [
    "keyword_comparator/terms.yaml",
    "keyword_comparator/context_rules.yaml",
    "keyword_comparator/config.yaml",
    "keyword_comparator/matcher.py",
    "keyword_comparator/cli.py",
    "keyword_comparator/hashing.py",
    "keyword_comparator/__init__.py",
    "keyword_comparator/__main__.py",
    "requirements.txt",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def frozen_hashes() -> dict[str, str]:
    return {rel: sha256_file(ROOT / rel) for rel in FROZEN_FILES}


def combined_hash(hashes: dict[str, str]) -> str:
    h = hashlib.sha256()
    for rel in sorted(hashes):
        h.update(f"{rel}\t{hashes[rel]}\n".encode("utf-8"))
    return h.hexdigest()
