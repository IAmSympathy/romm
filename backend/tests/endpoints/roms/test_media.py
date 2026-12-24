from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import HTTPException, status
from fastapi.testclient import TestClient
from tests.auth_helpers import bearer

from config.config_manager import MetadataMediaType
from handler.database import db_rom_handler
from handler.filesystem import fs_resource_handler
from handler.rom_media import ON_DEMAND_MEDIA_KEY, keep_on_demand_media
from models.rom import Rom

SS_URL = "https://www.screenscraper.fr/media?id=1"


@pytest.fixture
def ss_rom(rom: Rom) -> Rom:
    db_rom_handler.update_rom(rom.id, {"ss_id": 42, "ss_metadata": {"ss_score": "17"}})
    return _reload(rom)


def _reload(rom: Rom) -> Rom:
    refreshed = db_rom_handler.get_rom(rom.id)
    assert refreshed is not None
    return refreshed


@pytest.fixture
def downloads(tmp_path: Path) -> Iterator[SimpleNamespace]:
    """Stub ScreenScraper and every download."""
    stubs = {
        "store_media_file": AsyncMock(return_value=True),
        "get_manual": AsyncMock(return_value="roms/1/1/manual/1.pdf"),
        "get_rom_screenshots": AsyncMock(return_value=["roms/1/1/screenshots/0.jpg"]),
    }
    with (
        patch(
            "handler.rom_media.meta_ss_handler.get_media_by_id",
            AsyncMock(return_value=None),
        ) as get_media,
        patch.multiple(fs_resource_handler, base_path=tmp_path.resolve(), **stubs),
    ):
        yield SimpleNamespace(get_media=get_media, **stubs)


def _fetch(client: TestClient, token: str, rom: Rom, media_type: str) -> Any:
    return client.post(f"/api/roms/{rom.id}/media/{media_type}", headers=bearer(token))


def _fanart(rom: Rom) -> dict[str, str]:
    return {
        "fanart_url": SS_URL,
        "fanart_path": f"{rom.fs_resources_path}/fanart/fanart.png",
    }


def test_fetches_a_type_scans_do_not_download(
    client: TestClient, access_token: str, ss_rom: Rom, downloads: SimpleNamespace
):
    downloads.get_media.return_value = {**_fanart(ss_rom), "logo_url": SS_URL}

    response = _fetch(client, access_token, ss_rom, "fanart")

    assert response.status_code == status.HTTP_204_NO_CONTENT
    assert _reload(ss_rom).ss_metadata == {
        "ss_score": "17",
        **_fanart(ss_rom),
        ON_DEMAND_MEDIA_KEY: ["fanart"],
    }


def test_a_failed_download_changes_nothing(
    client: TestClient, access_token: str, ss_rom: Rom, downloads: SimpleNamespace
):
    downloads.get_media.return_value = _fanart(ss_rom)
    downloads.store_media_file.return_value = False

    response = _fetch(client, access_token, ss_rom, "fanart")

    assert response.status_code == status.HTTP_404_NOT_FOUND
    assert _reload(ss_rom).ss_metadata == {"ss_score": "17"}


def test_falls_back_to_launchbox(
    client: TestClient, access_token: str, rom: Rom, downloads: SimpleNamespace
):
    db_rom_handler.update_rom(
        rom.id, {"launchbox_metadata": {"box3d_url": "https://lb.example/3d.png"}}
    )

    response = _fetch(client, access_token, rom, "box3d")

    assert response.status_code == status.HTTP_204_NO_CONTENT
    downloads.get_media.assert_not_awaited()
    metadata = _reload(rom).launchbox_metadata
    assert metadata is not None
    assert metadata["box3d_path"] == f"{rom.fs_resources_path}/box3d/box3d.png"


def test_fetches_a_manual_whose_url_was_never_stored(
    client: TestClient, access_token: str, ss_rom: Rom, downloads: SimpleNamespace
):
    downloads.get_media.return_value = {"manual_url": SS_URL}

    response = _fetch(client, access_token, ss_rom, "manual")

    assert response.status_code == status.HTTP_204_NO_CONTENT
    refreshed = _reload(ss_rom)
    assert refreshed.path_manual == "roms/1/1/manual/1.pdf"
    assert refreshed.url_manual == SS_URL


def test_keeps_a_manual_that_is_already_there(
    client: TestClient, access_token: str, ss_rom: Rom, downloads: SimpleNamespace
):
    db_rom_handler.update_rom(ss_rom.id, {"path_manual": "roms/1/1/manual/1.md"})
    downloads.get_media.return_value = {"manual_url": SS_URL}

    with patch.object(fs_resource_handler, "manual_exists", return_value=True):
        response = _fetch(client, access_token, ss_rom, "manual")

    assert response.status_code == status.HTTP_204_NO_CONTENT
    downloads.get_manual.assert_not_awaited()


def test_fetches_a_screenshot(
    client: TestClient, access_token: str, ss_rom: Rom, downloads: SimpleNamespace
):
    downloads.get_media.return_value = {"screenshot_url": SS_URL}

    response = _fetch(client, access_token, ss_rom, "screenshot")

    assert response.status_code == status.HTTP_204_NO_CONTENT
    refreshed = _reload(ss_rom)
    assert refreshed.path_screenshots == ["roms/1/1/screenshots/0.jpg"]
    assert refreshed.url_screenshots == [SS_URL]


@pytest.mark.parametrize("media_type", ["fanart", "manual", "screenshot"])
def test_media_no_provider_has_is_not_found(
    client: TestClient,
    access_token: str,
    ss_rom: Rom,
    downloads: SimpleNamespace,
    media_type: str,
):
    response = _fetch(client, access_token, ss_rom, media_type)

    assert response.status_code == status.HTTP_404_NOT_FOUND


def test_a_spent_quota_is_reported(
    client: TestClient, access_token: str, ss_rom: Rom, downloads: SimpleNamespace
):
    downloads.get_media.side_effect = HTTPException(429, "quota")

    response = _fetch(client, access_token, ss_rom, "fanart")

    assert response.status_code == status.HTTP_429_TOO_MANY_REQUESTS


def test_an_unknown_type_is_rejected(client: TestClient, access_token: str, rom: Rom):
    response = _fetch(client, access_token, rom, "hologram")

    assert response.status_code == status.HTTP_422_UNPROCESSABLE_CONTENT


@pytest.mark.parametrize(
    "media_type", [t.value for t in MetadataMediaType if t != MetadataMediaType.MANUAL]
)
def test_viewers_cannot_fetch_other_media(
    client: TestClient,
    viewer_access_token: str,
    ss_rom: Rom,
    downloads: SimpleNamespace,
    media_type: str,
):
    response = _fetch(client, viewer_access_token, ss_rom, media_type)

    assert response.status_code == status.HTTP_403_FORBIDDEN
    downloads.get_media.assert_not_awaited()


def test_viewers_can_fetch_a_missing_manual(
    client: TestClient,
    viewer_access_token: str,
    ss_rom: Rom,
    downloads: SimpleNamespace,
):
    downloads.get_media.return_value = {"manual_url": SS_URL}

    response = _fetch(client, viewer_access_token, ss_rom, "manual")

    assert response.status_code == status.HTTP_204_NO_CONTENT
    assert _reload(ss_rom).path_manual == "roms/1/1/manual/1.pdf"


def test_viewers_cannot_replace_a_manual(
    client: TestClient,
    viewer_access_token: str,
    ss_rom: Rom,
    downloads: SimpleNamespace,
):
    db_rom_handler.update_rom(ss_rom.id, {"path_manual": "roms/1/1/manual/1.md"})
    downloads.get_media.return_value = {"manual_url": SS_URL}

    with patch.object(fs_resource_handler, "manual_exists", return_value=True):
        _fetch(client, viewer_access_token, ss_rom, "manual")

    downloads.get_manual.assert_not_awaited()
    assert _reload(ss_rom).path_manual == "roms/1/1/manual/1.md"


def test_editing_a_game_does_not_download_its_manual(
    client: TestClient, access_token: str, rom: Rom, downloads: SimpleNamespace
):
    db_rom_handler.update_rom(rom.id, {"url_manual": SS_URL, "path_manual": ""})

    with patch("endpoints.roms.get_preferred_media_types", return_value=[]):
        response = client.put(
            f"/api/roms/{rom.id}",
            headers=bearer(access_token),
            data={"name": "Renamed", "url_manual": SS_URL},
        )

    assert response.status_code == status.HTTP_200_OK
    downloads.get_manual.assert_not_awaited()
    assert _reload(rom).url_manual == SS_URL


def test_requested_discs_keep_their_paths():
    metadata = {
        "physical_url": "a",
        "physical_extra_discs": [{"disc": 2, "url": "b", "path": None}],
    }
    previous = {
        "physical_path": "p.png",
        "physical_extra_discs": [{"disc": 2, "url": "b", "path": "p2.png"}],
        ON_DEMAND_MEDIA_KEY: ["physical"],
    }

    assert keep_on_demand_media(metadata, previous) == (
        [MetadataMediaType.PHYSICAL],
        True,
    )
    assert metadata["physical_path"] == "p.png"
    assert metadata["physical_extra_discs"] == [
        {"disc": 2, "url": "b", "path": "p2.png"}
    ]


def test_media_the_new_match_lacks_is_dropped():
    metadata: dict[str, Any] = {"logo_url": "x"}
    previous = {"fanart_path": "f.png", ON_DEMAND_MEDIA_KEY: ["fanart"]}

    assert keep_on_demand_media(metadata, previous) == ([], False)
    assert metadata == {"logo_url": "x"}
