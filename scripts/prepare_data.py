"""Verify the original ZIP and write the runtime catalogue without evaluation labels."""

import argparse
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

from app.catalogue import data_dir
from scripts.source import MAX_BYTES, URL, read_bounded, verify_archive


def write_atomic(path: Path, data: bytes) -> None:
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(data)
            stream.close()
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def prepare(raw: bytes, folder: Path) -> None:
    source = verify_archive(raw)
    folder.mkdir(parents=True, exist_ok=True)
    catalogue = source.catalogue.model_dump_json().encode("utf-8")
    write_atomic(folder / "twiggy_genie_v1.zip", raw)
    write_atomic(folder / "catalogue.json", catalogue)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--source", type=Path, help="Path to the official ZIP")
    group.add_argument("--download", action="store_true", help="Fetch the official v1 ZIP")
    args = parser.parse_args()
    try:
        if args.download:
            with urlopen(URL, timeout=25) as response:
                raw = response.read(MAX_BYTES + 1)
        else:
            raw = read_bounded(args.source)
        prepare(raw, data_dir())
    except (OSError, ValueError) as error:
        parser.exit(1, f"Import failed. {error}\nUse --source with the original local ZIP.\n")
    print("Verified v1 ZIP, IDs and CSV parity. Wrote catalogue.json and retained the private ZIP.")


if __name__ == "__main__":
    main()
