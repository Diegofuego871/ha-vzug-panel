"""Manifest, hacs.json, CHANGELOG und Brand-Bilder passen zusammen."""

from __future__ import annotations

import json
from pathlib import Path
import re
import struct

import pytest

ROOT = Path(__file__).resolve().parents[1]
INTEGRATION = ROOT / "custom_components" / "vzug_panel"


def test_versions() -> None:
    version = json.loads((INTEGRATION / "manifest.json").read_text(encoding="utf-8"))["version"]
    for name in ("CHANGELOG.md", "CHANGELOG.de.md"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert re.search(r"^## \[([^\]]+)\]", text, re.M)[1] == version, name


def test_minimum_version_is_tested() -> None:
    minimum = json.loads((ROOT / "hacs.json").read_text(encoding="utf-8"))["homeassistant"]
    assert f"pytest-homeassistant=={minimum}\n" in (ROOT / "requirements_test.txt").read_text(encoding="utf-8")


@pytest.mark.parametrize(("name", "size"), [("icon.png", (256, 256)), ("icon@2x.png", (512, 512)), ("logo.png", (256, 295)), ("logo@2x.png", (512, 590))])
def test_brand_images(name: str, size: tuple[int, int]) -> None:
    data = (INTEGRATION / "brand" / name).read_bytes()[:26]
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", data[16:24]) == size
    assert data[25] == 6, "ohne Alphakanal"
