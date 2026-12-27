"""Texte: Englisch und Deutsch vollständig, Schweizer Schreibweise (kein Eszett), README und CHANGELOG zweisprachig."""

from __future__ import annotations

import json
from pathlib import Path
import re
import shutil
import subprocess

import pytest

INTEGRATION = Path(__file__).resolve().parents[1] / "custom_components" / "vzug_panel"
ROOT = INTEGRATION.parents[1]


def _keys(data: dict, prefix: str = "") -> set[str]:
    out: set[str] = set()
    for key, value in data.items():
        if isinstance(value, dict):
            out |= _keys(value, f"{prefix}{key}.")
        else:
            out.add(f"{prefix}{key}")
    return out


def _load(name: str) -> dict:
    return json.loads((INTEGRATION / name).read_text(encoding="utf-8"))


def test_strings_json_equals_english() -> None:
    assert _load("strings.json") == _load("translations/en.json")


def test_german_and_english_have_same_keys() -> None:
    en = _keys(_load("translations/en.json"))
    de = _keys(_load("translations/de.json"))
    assert en - de == set(), f"fehlt auf Deutsch: {sorted(en - de)}"
    assert de - en == set(), f"fehlt auf Englisch: {sorted(de - en)}"


def test_no_text_home_assistant_never_reads() -> None:
    """Diese Abbrüche meldet Home Assistant mit seinen eigenen Texten (translation_domain "homeassistant"), unsere sähe niemand."""
    assert not {"already_in_progress", "reauth_successful", "reconfigure_successful"} & _load("strings.json")["config"]["abort"].keys()


def test_placeholders_match() -> None:
    en, de = _load("translations/en.json"), _load("translations/de.json")

    def flat(data: dict, prefix: str = "") -> dict[str, str]:
        out: dict[str, str] = {}
        for key, value in data.items():
            if isinstance(value, dict):
                out |= flat(value, f"{prefix}{key}.")
            else:
                out[f"{prefix}{key}"] = value
        return out

    fe, fd = flat(en), flat(de)
    for key, text in fe.items():
        assert set(re.findall(r"\{(\w+)\}", text)) == set(re.findall(r"\{(\w+)\}", fd[key])), key


def test_no_sharp_s() -> None:
    files = [*INTEGRATION.glob("*.py"), *INTEGRATION.glob("translations/*.json"), INTEGRATION / "strings.json", *INTEGRATION.glob("panel/*")]
    files += [ROOT / name for name in ("README.md", "README.de.md", "CHANGELOG.md", "CHANGELOG.de.md", "docs/MANUAL.md", "docs/MANUAL.de.md")]
    offenders = [str(f.relative_to(ROOT)) for f in files if "ß" in f.read_text(encoding="utf-8")]
    assert not offenders, f"Eszett statt ss in: {offenders}"


def _structure(path: Path) -> list[str]:
    """
    Aufbau einer Markdown-Datei ohne den Wortlaut: Überschriften-Ebenen,
    Listenpunkte, Zitate, Codeblöcke. Versionsüberschriften und
    Link-Fussnoten im CHANGELOG müssen wörtlich gleich sein.
    """
    out: list[str] = []
    in_code = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("```"):
            in_code = not in_code
            out.append("code")
        elif in_code:
            continue
        elif line.startswith("## ["):
            out.append(line)
        elif match := re.match(r"(#+) ", line):
            out.append(match.group(1))
        elif re.match(r"(-|\d+\.) ", line):
            out.append("item")
        elif line.startswith(">"):
            out.append("quote")
        elif re.match(r"\[[^\]]+\]: ", line):
            out.append(line)
    return out


@pytest.mark.parametrize(("en", "de"), [("README.md", "README.de.md"), ("CHANGELOG.md", "CHANGELOG.de.md"), ("docs/MANUAL.md", "docs/MANUAL.de.md")])
def test_docs_bilingual(en: str, de: str) -> None:
    """README, CHANGELOG und Handbuch gibt es in beiden Sprachen, gleich aufgebaut und gegenseitig verlinkt."""
    assert _structure(ROOT / en) == _structure(ROOT / de)
    assert re.search(rf"\]\((\S*/)?{re.escape(Path(de).name)}\)", (ROOT / en).read_text(encoding="utf-8"))
    assert re.search(rf"\]\((\S*/)?{re.escape(Path(en).name)}\)", (ROOT / de).read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", ["README.md", "README.de.md", "docs/MANUAL.md", "docs/MANUAL.de.md"])
def test_links_into_the_repository(name: str) -> None:
    """Bilder und Links auf eigene Dateien zeigen auf etwas, das es gibt; HACS zeigt das README ausserhalb von GitHub, darum volle Adressen."""
    text = (ROOT / name).read_text(encoding="utf-8")
    paths = re.findall(r"https://(?:raw\.githubusercontent\.com/Diegofuego871/ha-vzug-panel|github\.com/Diegofuego871/ha-vzug-panel/blob)/main/([^\s\"#)]+)", text)
    assert paths and not [path for path in paths if not (ROOT / path).is_file()]
    if name.startswith("README"):
        assert not re.search(r"\]\((?!https://|#)|(?:src|href)=\"(?!https://|#)", text)


def test_installs_badge() -> None:
    """Die Datei liest shields.io als Endpoint, der Lauf badge-installs.yml führt sie nach."""
    badge = json.loads((ROOT / "badges" / "installs.json").read_text(encoding="utf-8"))
    assert badge.keys() == {"schemaVersion", "label", "message", "color"} and badge["schemaVersion"] == 1 and badge["message"].isdigit()
    assert "main%2Fbadges%2Finstalls.json" in (ROOT / "README.md").read_text(encoding="utf-8")


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js fehlt")
def test_panel_strings_complete() -> None:
    """Panel-Texte: Englisch und Deutsch mit denselben Schlüsseln und denselben Platzhaltern."""
    script = (
        "import(process.argv[1]).then(({ STRINGS }) => {"
        " const ph = (s) => [...s.matchAll(/\\{(\\w+)\\}/g)].map((m) => m[1]).sort().join();"
        " const de = STRINGS.de, en = STRINGS.en;"
        " const onlyDe = Object.keys(de).filter((k) => !(k in en)), onlyEn = Object.keys(en).filter((k) => !(k in de));"
        " const ph_diff = Object.keys(en).filter((k) => k in de && ph(en[k]) !== ph(de[k]));"
        " console.log(JSON.stringify({ onlyDe, onlyEn, ph_diff }));"
        "})"
    )
    result = subprocess.run(
        ["node", "-e", script, (INTEGRATION / "panel" / "strings.js").as_uri()], capture_output=True, text=True, check=True
    )
    assert json.loads(result.stdout) == {"onlyDe": [], "onlyEn": [], "ph_diff": []}


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js fehlt")
def test_panel_uses_only_known_strings() -> None:
    """Jeder im Panel benutzte Schlüssel hat einen Text, auch die aus Werten des Servers zusammengesetzten; keiner bleibt übrig."""
    from custom_components.vzug_panel.content import PIECES
    from custom_components.vzug_panel.log import SIGNS
    from custom_components.vzug_panel.settings import ACTIONS, CONDITIONS, DETAILS, EVENTS, STEPS, SYMBOLS
    from custom_components.vzug_panel.sounds import SOUNDS

    script = "import(process.argv[1]).then(({ STRINGS }) => console.log(JSON.stringify(Object.keys(STRINGS.en))))"
    known = set(json.loads(subprocess.run(["node", "-e", script, (INTEGRATION / "panel" / "strings.js").as_uri()], capture_output=True, text=True, check=True).stdout))
    built = {f"sound_{name}" for name in SOUNDS} | {f"event_{name}" for name in EVENTS} | {f"domain_{name}" for name in ACTIONS}
    built |= {f"service_{name}" for services in ACTIONS.values() for name in services}
    built |= {f"symbol_{name}" for name in SYMBOLS} | {f"detail_{name}" for name in (*DETAILS, *PIECES, "standard")} | {f"done_{name}" for name in ("wash", "dry", "dish", "other")}
    built |= {f"{prefix}_{name}" for prefix in ("quiet", "quietSummary", "stateSummary") for name in ("end", "start", "for")} | {"step_group", "step_group_text"} | {f"filter_{name}" for name in ("motion", "door", "person", "light", "switch", "cover", "sensor", "media", "other")} | {f"{prefix}_{name}" for prefix in ("after", "afterSummary") for name in ("end", "start")}
    built |= {f"sign_{name}" for name in SIGNS}
    for prefix, names in (("step", STEPS), ("cond", CONDITIONS)):
        built |= {f"{prefix}_{name}" for name in names} | {f"{prefix}_{name}_text" for name in names if name != "after"}
    built |= {f"{prefix}_{name}" for prefix in ("flowAsk", "flowEvent") for name in EVENTS} | {f"flowSay_{name}" for name in ("remind", "soon", "start", "crease")} | {f"flowStop_{name}" for name in ("unloaded", "finished", "running", "never")} | {f"flowStops_{name}" for name in ("first", "next", "repeat")}
    built |= {f"{prefix}_{days}" for prefix in ("span", "last") for days in (1, 7, 30, 90, 180, 365)} | {f"{prefix}_{way}" for prefix in ("amount", "time") for way in ("up", "down")}
    assert built <= known, sorted(built - known)
    code = "\n".join(f.read_text(encoding="utf-8") for f in (INTEGRATION / "panel").glob("*.js") if f.stem != "strings")
    literal = set(re.findall(r'\bt\("(\w+)"', code))
    assert literal <= known, sorted(literal - known)
    quoted = set(re.findall(r'"([\w-]+)"', code))
    unused = set()
    for key in known - built - quoted:
        match = re.fullmatch(r"(\w+?)(Title|Text)", key)
        if not re.match(r"err_|tab_|kind_|live_|liveSide_|liveLine_|liveView_|keep_|sort_|days_|result_|col_", key) and not (match and match[1] in quoted):
            unused.add(key)
    assert not unused, sorted(unused)


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js fehlt")
def test_symbols_same_in_panel() -> None:
    """Zur Wahl steht im Panel genau, was der Server annimmt, und jedes Symbol hat seine Zeichnung."""
    from custom_components.vzug_panel.settings import DETAILS, SYMBOLS

    code = (INTEGRATION / "panel" / "settings-dialog.js").read_text(encoding="utf-8")
    assert tuple(re.findall(r'"([\w-]+)"', re.search(r"SYMBOLS = \[(.*?)\]", code, re.DOTALL)[1])) == SYMBOLS
    assert tuple(re.findall(r'"(\w+)"', re.search(r"DETAILS = \[(.*?)\]", code)[1])) == DETAILS
    script = "import(process.argv[1]).then(({ ICONS }) => console.log(JSON.stringify(Object.keys(ICONS))))"
    icons = json.loads(subprocess.run(["node", "-e", script, (INTEGRATION / "panel" / "icons.js").as_uri()], capture_output=True, text=True, check=True).stdout)
    assert set(SYMBOLS) <= set(icons)
