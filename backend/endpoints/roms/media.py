from fastapi import HTTPException, Request, status
from fastapi.responses import Response

from config.config_manager import MetadataMediaType
from decorators.auth import protected_route
from handler.auth.constants import Scope
from handler.auth.dependencies import visible_rom_or_404
from handler.database import db_rom_handler
from handler.rom_media import fetch_rom_media
from logger.formatter import BLUE
from logger.formatter import highlight as hl
from logger.logger import log
from utils.router import APIRouter, RomIdPath

router = APIRouter()


@protected_route(
    router.post,
    "/{id}/media/{media_type}",
    [Scope.ROMS_USER_WRITE],
    status_code=status.HTTP_204_NO_CONTENT,
    responses={
        status.HTTP_403_FORBIDDEN: {
            "description": "The caller can't edit roms and asked for something other than a manual, or ScreenScraper refused the configured credentials."
        },
        status.HTTP_404_NOT_FOUND: {
            "description": "No rom the caller can see has this ID, or no provider has this media for it."
        },
        status.HTTP_429_TOO_MANY_REQUESTS: {
            "description": "The ScreenScraper quota is used up."
        },
    },
)
async def fetch_media(
    request: Request, id: RomIdPath, media_type: MetadataMediaType
) -> Response:
    """Download one type of media for a rom, even one that scans don't download.

    Any signed-in user can fetch a missing manual. Every other type takes the permission to edit roms.
    """

    rom = visible_rom_or_404(request, db_rom_handler.get_rom(id), id)

    if (
        media_type != MetadataMediaType.MANUAL
        and Scope.ROMS_WRITE not in request.auth.scopes
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only manuals can be downloaded without permission to edit games",
        )

    if not await fetch_rom_media(rom, media_type):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No {media_type.value} found for this game",
        )

    log.info(
        f"Fetched {media_type.value} for {hl(rom.name or 'ROM', color=BLUE)} "
        f"[{hl(rom.fs_name)}]"
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
