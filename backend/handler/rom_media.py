"""Media fetched for one game on request, whatever `scan.media` lists."""

from collections.abc import Callable, Mapping
from typing import Any, Final

from config.config_manager import MetadataMediaType
from handler.database import db_rom_handler
from handler.filesystem import fs_resource_handler
from handler.metadata import meta_ss_handler
from handler.metadata.launchbox_handler.media import populate_rom_specific_paths
from handler.metadata.ss_handler import add_ss_auth_to_url
from models.rom import Rom

# Lists the types fetched on request in a provider's metadata, so a rescan keeps
# them instead of clearing them as no longer preferred.
ON_DEMAND_MEDIA_KEY: Final = "on_demand_media"


def keep_on_demand_media(
    metadata: dict[str, Any], previous: Mapping[str, Any] | None
) -> tuple[list[MetadataMediaType], bool]:
    """Carry media fetched on request over to freshly scraped metadata.

    Args:
        metadata: The provider's new metadata, updated in place.
        previous: The same provider's metadata before.

    Returns:
        The types kept, and whether `metadata` changed.
    """
    kept: list[MetadataMediaType] = []
    changed = False
    for value in (previous or {}).get(ON_DEMAND_MEDIA_KEY) or []:
        path = (previous or {}).get(f"{value}_path")
        if not path or not metadata.get(f"{value}_url"):
            continue

        kept.append(MetadataMediaType(value))
        if not metadata.get(f"{value}_path"):
            metadata[f"{value}_path"] = path
            changed = True

        disc_paths = {
            disc.get("disc"): disc.get("path")
            for disc in (previous or {}).get(f"{value}_extra_discs") or []
        }
        for disc in metadata.get(f"{value}_extra_discs") or []:
            if not disc.get("path") and disc_paths.get(disc.get("disc")):
                disc["path"] = disc_paths[disc["disc"]]
                changed = True

    values = [media_type.value for media_type in kept]
    if values != (metadata.get(ON_DEMAND_MEDIA_KEY) or []):
        metadata[ON_DEMAND_MEDIA_KEY] = values
        changed = True
    return kept, changed


async def _fetch_manual(rom: Rom, url: str | None) -> bool:
    if rom.path_manual and fs_resource_handler.manual_exists(rom):
        return True
    if not url:
        return False

    path_manual = await fs_resource_handler.get_manual(
        rom=rom, overwrite=True, url_manual=add_ss_auth_to_url(url)
    )
    if not path_manual:
        return False

    db_rom_handler.update_rom(
        rom.id,
        {
            "url_manual": url,
            "path_manual": path_manual,
            "locked_fields": rom.locked_fields_without("url_manual"),
        },
    )
    return True


async def _fetch_screenshot(rom: Rom, url: str | None) -> bool:
    if rom.path_screenshots:
        return True
    if not url:
        return False

    paths = await fs_resource_handler.get_rom_screenshots(
        rom=rom, overwrite=True, url_screenshots=[add_ss_auth_to_url(url)]
    )
    if not paths:
        return False

    db_rom_handler.update_rom(
        rom.id, {"url_screenshots": [url], "path_screenshots": paths}
    )
    return True


async def _fetch_provider_media(
    rom: Rom,
    media_type: MetadataMediaType,
    column: str,
    source: Mapping[str, Any],
    url_transform: Callable[[str], str] | None,
) -> bool:
    keys = [
        f"{media_type.value}_{suffix}"
        for suffix in ("url", "path", "disc", "extra_discs")
    ]
    fetched = {key: source[key] for key in keys if key in source}
    path_key = f"{media_type.value}_path"
    if not fetched.get(path_key):
        return False

    await fs_resource_handler.store_metadata_media(fetched, [media_type], url_transform)
    if not fetched[path_key]:
        return False

    # Read again after the download, so two types fetched at once both stay.
    current = db_rom_handler.get_rom(rom.id)
    if current is None:
        return False
    metadata = {**(getattr(current, column) or {}), **fetched}
    metadata[ON_DEMAND_MEDIA_KEY] = sorted(
        {*(metadata.get(ON_DEMAND_MEDIA_KEY) or []), media_type.value}
    )
    db_rom_handler.update_rom(rom.id, {column: metadata})
    return True


async def fetch_rom_media(rom: Rom, media_type: MetadataMediaType) -> bool:
    """Look up and store one type of media for a single game.

    Returns:
        Whether the game has that media now.
    """
    ss_media: Mapping[str, Any] = {}
    if rom.ss_id:
        ss_media = (
            await meta_ss_handler.get_media_by_id(rom, rom.ss_id, media_type) or {}
        )

    if media_type == MetadataMediaType.MANUAL:
        return await _fetch_manual(rom, ss_media.get("manual_url") or rom.url_manual)
    if media_type == MetadataMediaType.SCREENSHOT:
        return await _fetch_screenshot(rom, ss_media.get("screenshot_url"))

    if await _fetch_provider_media(
        rom, media_type, "ss_metadata", ss_media, add_ss_auth_to_url
    ):
        return True

    lb_media = populate_rom_specific_paths(
        {**(rom.launchbox_metadata or {})},  # type: ignore[typeddict-item]
        rom,
        [media_type],
    )
    return await _fetch_provider_media(
        rom, media_type, "launchbox_metadata", lb_media, None
    )
