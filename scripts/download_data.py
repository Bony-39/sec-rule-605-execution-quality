"""Fetch the public detailed reports and verify the archived study versions."""

import argparse
import csv
import hashlib
import shutil
import sys
import tempfile
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "data" / "sources.csv"


def verify(path, row):
    size = path.stat().st_size
    if size != int(row["bytes"]):
        raise ValueError(f'{row["filename"]}: expected {row["bytes"]} bytes, got {size}')
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    if digest.hexdigest() != row["sha256"]:
        raise ValueError(f'{row["filename"]}: SHA-256 mismatch; got {digest.hexdigest()}')


def open_source(row, cache_dirs):
    if cache_dirs:
        for directory in cache_dirs:
            candidate = directory / row["filename"]
            if candidate.is_file():
                return candidate.open("rb")
        raise FileNotFoundError(f'{row["filename"]} missing from supplied archive directories')
    request = Request(row["url"], headers={"User-Agent": "Rule605-research-replication/1.0"})
    return urlopen(request, timeout=120)


def obtain(row, raw_dir, cache_dirs):
    target = raw_dir / row["filename"]
    if target.exists():
        verify(target, row)
        return "verified existing"

    # A failed download must never appear under the expected report name.
    temporary = None
    try:
        with open_source(row, cache_dirs) as source:
            with tempfile.NamedTemporaryFile(dir=raw_dir, suffix=".part", delete=False) as handle:
                temporary = Path(handle.name)
                shutil.copyfileobj(source, handle, length=1 << 20)
        verify(temporary, row)
        temporary.replace(target)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return "verified cached copy" if cache_dirs else "verified download"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw-dir", type=Path, default=ROOT / "data" / "raw",
                        help="Destination for the verified report ZIP files (default: data/raw).")
    parser.add_argument("--from-dir", type=Path, action="append", default=[], metavar="DIR",
                        help="Use a directory of original report ZIPs offline. Repeat for more directories.")
    args = parser.parse_args()
    args.raw_dir.mkdir(parents=True, exist_ok=True)
    with MANIFEST.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        try:
            status = obtain(row, args.raw_dir, args.from_dir)
        except (OSError, URLError, ValueError) as error:
            sys.exit(f'Failed to verify {row["filename"]} from {row["url"]}. {error}')
        print(f'{row["filename"]}  {status}', flush=True)
    print(f"Verified {len(rows)} reports ({sum(int(row['bytes']) for row in rows):,} bytes).")


if __name__ == "__main__":
    main()
