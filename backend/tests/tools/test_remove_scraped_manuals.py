import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from handler.database import db_rom_handler
from handler.filesystem import fs_resource_handler
from models.rom import Rom
from tools import remove_scraped_manuals

URL = "https://www.screenscraper.fr/manual?id=1"


@pytest.fixture
def manual(rom: Rom, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(fs_resource_handler, "base_path", tmp_path.resolve())
    path = f"roms/1/{rom.id}/manual/{rom.id}.pdf"
    db_rom_handler.update_rom(rom.id, {"path_manual": path, "url_manual": URL})
    file = tmp_path / path
    file.parent.mkdir(parents=True)
    file.write_bytes(b"%PDF")
    _scan_media(monkeypatch, [])
    return file


def _scan_media(monkeypatch: pytest.MonkeyPatch, media: list[str]) -> None:
    config = SimpleNamespace(SCAN_MEDIA=media)
    monkeypatch.setattr(remove_scraped_manuals.cm, "get_config", lambda: config)


def _run(monkeypatch: pytest.MonkeyPatch, *args: str) -> int:
    monkeypatch.setattr(sys, "argv", ["remove_scraped_manuals.py", *args])
    return remove_scraped_manuals.main()


def test_reports_without_deleting(manual: Path, monkeypatch: pytest.MonkeyPatch):
    assert _run(monkeypatch) == 0
    assert manual.exists()


def test_deletes_the_file_and_keeps_the_url(
    rom: Rom, manual: Path, monkeypatch: pytest.MonkeyPatch
):
    assert _run(monkeypatch, "--apply") == 0

    assert not manual.exists()
    refreshed = db_rom_handler.get_rom(rom.id)
    assert refreshed is not None
    assert not refreshed.path_manual
    assert refreshed.url_manual == URL


@pytest.mark.parametrize(
    "data", [{"locked_fields": ["url_manual"]}, {"url_manual": ""}]
)
def test_leaves_uploaded_manuals_alone(
    rom: Rom, manual: Path, monkeypatch: pytest.MonkeyPatch, data: dict
):
    db_rom_handler.update_rom(rom.id, data)

    assert _run(monkeypatch, "--apply") == 0
    assert manual.exists()


def test_refuses_while_scans_download_manuals(
    manual: Path, monkeypatch: pytest.MonkeyPatch
):
    _scan_media(monkeypatch, ["manual"])

    assert _run(monkeypatch, "--apply") == 1
    assert manual.exists()
