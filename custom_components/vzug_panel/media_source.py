"""
Die mitgelieferten Töne als Medienquelle.

Manche Medienplayer lehnen eine blosse Adresse ab, spielen aber, was aus der Mediathek kommt: dort bekommen sie auch den Pfad der Datei. Alles
andere läuft über dieselbe Adresse wie sonst (SoundView), die Home Assistant dafür signiert.
"""

from __future__ import annotations

from homeassistant.components.media_player import MediaClass, MediaType
from homeassistant.components.media_source import BrowseMediaSource, MediaSource, MediaSourceItem, PlayMedia, Unresolvable
from homeassistant.core import HomeAssistant

from .const import DOMAIN
from .sounds import MIME, SOUNDS, URL, sound_file
from .texts import text


async def async_get_media_source(hass: HomeAssistant) -> MediaSource:
    return ToneSource(hass)


class ToneSource(MediaSource):
    name = "V-ZUG Panel"

    def __init__(self, hass: HomeAssistant) -> None:
        super().__init__(DOMAIN)
        self.hass = hass

    async def async_resolve_media(self, item: MediaSourceItem) -> PlayMedia:
        repeat, _, name = (item.identifier or "").partition("/")
        if (path := sound_file(name, repeat)) is None:
            raise Unresolvable("Unknown tone")
        return PlayMedia(f"{URL}/{repeat}/{name}.mp3", MIME, path=path)

    async def async_browse_media(self, item: MediaSourceItem) -> BrowseMediaSource:
        def entry(identifier: str | None, title: str, tone: bool) -> BrowseMediaSource:
            kind, content = (MediaClass.MUSIC, MIME) if tone else (MediaClass.DIRECTORY, MediaType.MUSIC)
            return BrowseMediaSource(domain=DOMAIN, identifier=identifier, media_class=kind, media_content_type=content, title=title, can_play=tone, can_expand=not tone)

        root = entry(None, "V-ZUG Panel", False)
        root.children = [entry(f"1/{name}", text(self.hass, f"sound_{name}"), True) for name in SOUNDS]
        return root
