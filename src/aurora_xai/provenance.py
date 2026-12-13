"""Streaming SHA-256 and canonical JSON integrity helpers."""
import hashlib,json
from pathlib import Path
def sha256_file(path,chunk_size=1048576):
    digest=hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda:stream.read(chunk_size),b""): digest.update(chunk)
    return digest.hexdigest()
def canonical_hash(value):
    payload=json.dumps(value,sort_keys=True,separators=(",",":"),ensure_ascii=False,allow_nan=False).encode()
    return hashlib.sha256(payload).hexdigest()
