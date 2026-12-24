#!/usr/bin/env python3
"""Delete the manuals downloaded by scans, keeping what's needed to fetch them again.

Each game keeps its manual url, so its page can download the manual again on
request. Uploaded manuals, and manuals without a web address, are left alone.

Take `manual` out of `scan.media` first, or the next scan downloads them all again.

Run from the backend directory:

    uv run tools/remove_scraped_manuals.py            # report only
    uv run tools/remove_scraped_manuals.py --apply    # delete the files
"""

from __future__ import annotations

import argparse
import os
import sys

# Allow running as `python3 tools/remove_scraped_manuals.py` from backend/.
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sqlalchemy import select  # noqa: E402

from config.config_manager import MetadataMediaType  # noqa: E402
from config.config_manager import config_manager as cm  # noqa: E402
from handler.database import db_rom_handler  # noqa: E402
from handler.database.base_handler import sync_session  # noqa: E402
from handler.filesystem import fs_resource_handler  # noqa: E402
from models.rom import Rom  # noqa: E402


def scraped_manuals() -> list[tuple[int, str]]:
    """The id and manual path of every game whose manual can be fetched again."""
    with sync_session.begin() as session:
        rows = session.execute(
            select(Rom.id, Rom.path_manual, Rom.url_manual, Rom.locked_fields)
        ).all()
    return [
        (rom_id, path)
        for rom_id, path, url, locked in rows
        # The lock marks an uploaded manual.
        if path
        and (url or "").startswith(("http://", "https://"))
        and "url_manual" not in (locked or [])
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="delete the files")
    args = parser.parse_args()

    if args.apply and MetadataMediaType.MANUAL in cm.get_config().SCAN_MEDIA:
        print("`manual` is still in scan.media, so scans would download them again.")
        return 1

    count = size = 0
    for rom_id, path in scraped_manuals():
        file = fs_resource_handler.validate_path(path)
        if file.is_file():
            count += 1
            size += file.stat().st_size
        if args.apply:
            db_rom_handler.update_rom(rom_id, {"path_manual": ""})
            file.unlink(missing_ok=True)

    verb = "Deleted" if args.apply else "Would delete"
    print(f"{verb} {count} manuals, {size / 1024**3:.1f} GiB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
