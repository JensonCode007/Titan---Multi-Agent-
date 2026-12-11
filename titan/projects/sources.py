"""Read explicitly chosen local text files into bounded, immutable snapshots."""
import hashlib
from pathlib import Path

MAX_SOURCE_BYTES = 256 * 1024


def read_source(path_text):
    path_text = path_text.strip()
    if len(path_text) >= 2 and path_text[0] == path_text[-1] and path_text[0] in ('"', "'"):
        path_text = path_text[1:-1]
    if not path_text:
        raise ValueError("Provide a local source file path.")
    path = Path(path_text).expanduser().resolve(strict=True)
    if path.suffix.lower() not in (".md", ".txt") or not path.is_file():
        raise ValueError("Choose a local .md or .txt file.")
    with path.open("rb") as source:
        data = source.read(MAX_SOURCE_BYTES + 1)
    if len(data) > MAX_SOURCE_BYTES:
        raise ValueError("Source file exceeds the 256 KiB limit.")
    if b"\x00" in data:
        raise ValueError("Source must be text, not a binary file.")
    try:
        content = data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("Source must be UTF-8 text.") from exc
    return path.name, str(path), content, hashlib.sha256(data).hexdigest()
