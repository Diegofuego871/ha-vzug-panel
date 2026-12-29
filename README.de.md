<p align="center"><img src="https://raw.githubusercontent.com/Diegofuego871/ha-vzug-panel/main/custom_components/vzug_panel/brand/logo@2x.png" alt="V-ZUG Panel" width="150"></p>

<h1 align="center">Deine Waschmaschine hat dir etwas zu sagen.</h1>

<p align="center">Seit einer Stunde, um genau zu sein. Sie piepst im Keller, niemand hört es, und morgen riecht die Wäsche nach nassem Hund. <b>V-ZUG Panel holt deine V-ZUG-Geräte nach Home Assistant</b>: live im Panel, auf dem Sperrbildschirm und, wenn du auch das ignorierst, laut in der Küche. Ohne Cloud, ohne YAML.</p>

<p align="center"><a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=Diegofuego871&repository=ha-vzug-panel&category=integration"><img src="https://my.home-assistant.io/badges/hacs_repository.svg" alt="Home Assistant öffnen und das Repository im Marketplace zeigen"></a></p>

<p align="center"><a href="https://github.com/Diegofuego871/ha-vzug-panel/blob/main/docs/MANUAL.de.md"><img src="https://img.shields.io/badge/%F0%9F%93%96%20Handbuch-2E8B57?style=for-the-badge" alt="Handbuch" height="36"></a></p>

<p align="center">
<a href="https://hacs.xyz/"><img src="https://img.shields.io/badge/Marketplace-Default-41BDF5.svg" alt="Marketplace Default"></a>
<a href="https://github.com/Diegofuego871/ha-vzug-panel/releases"><img src="https://img.shields.io/github/v/release/Diegofuego871/ha-vzug-panel?label=Release" alt="Neuste Version"></a>
<img src="https://img.shields.io/badge/Home%20Assistant-2026.12.1%2B-41BDF5.svg" alt="Home Assistant 2026.12.1+">
<a href="https://analytics.home-assistant.io/custom_integrations.json"><img src="https://img.shields.io/endpoint?url=https%3A%2F%2Fraw.githubusercontent.com%2FDiegofuego871%2Fha-vzug-panel%2Fmain%2Fbadges%2Finstalls.json&amp;label=aktive%20Installationen" alt="Aktive Installationen (Home-Assistant-Statistik)"></a>
<a href="https://github.com/Diegofuego871/ha-vzug-panel/blob/main/LICENSE"><img src="https://img.shields.io/github/license/Diegofuego871/ha-vzug-panel?label=Lizenz" alt="Lizenz: MIT"></a>
<a href="https://github.com/Diegofuego871/ha-vzug-panel/actions/workflows/tests.yml"><img src="https://img.shields.io/github/actions/workflow/status/Diegofuego871/ha-vzug-panel/tests.yml?branch=main&label=Tests" alt="Tests"></a>
<a href="https://github.com/Diegofuego871/ha-vzug-panel/actions/workflows/validate.yml"><img src="https://img.shields.io/github/actions/workflow/status/Diegofuego871/ha-vzug-panel/validate.yml?branch=main&label=Marketplace%20%2F%20hassfest" alt="Marketplace / hassfest"></a>
</p>

<p align="center"><a href="https://www.buymeacoffee.com/Diego871" target="_blank"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-yellow.png" alt="Buy Me a Coffee" width="217" height="60"></a></p>

<p align="center"><a href="https://github.com/Diegofuego871/ha-vzug-panel/blob/main/README.md">English</a> · <b>Deutsch</b></p>

<p align="center"><img src="https://raw.githubusercontent.com/Diegofuego871/ha-vzug-panel/main/docs/images/hero-de.gif" alt="Die Waschmaschine wird im Panel fertig, die Meldung gleitet auf den Sperrbildschirm, ein Tipp auf Ausgeräumt räumt die Kachel auf" width="100%"></p>
<p align="center"><sub>Die Trommel dreht, die Restzeit läuft, das Telefon meldet sich. Ein Tipp auf "Ausgeräumt", und es ist Ruhe. Alle Daten erfunden, das Telefon ist gezeichnet.</sub></p>

## Was du bekommst

- **👀 Sehen, was sich dreht.** Programm, Restzeit und eine Trommel, die wirklich läuft. In der Seitenleiste und als Karte auf jedem Dashboard.
- **🔔 Meldung statt Piepsen.** Mit "Ausgeräumt" und "Später erinnern" direkt in der Mitteilung. Ruhezeit inbegriffen.
- **📱 Restzeit auf dem Sperrbildschirm.** Als Live-Aktivität auf iPhone und Android.
- **🕵️ Nervt, bis jemand geht.** Türkontakt oder Bewegungsmelder in der Waschküche gelten als Beweis. Ausreden nicht.
- **⏰ Routinen ohne YAML.** Zusammentippen, zurechtziehen, mit einem Knopf testen.
- **📊 Ein Jahr Wäsche in Zahlen.** Jedes Programm mit Dauer, Strom und Wasser. Vielleicht willst du es gar nicht wissen.
- **🎛️ Alles, was das Gerät anbietet.** Kindersicherung, Helligkeit, Trockengrad, Updates: alles als Entitäten.
- **🏠 Bleibt zuhause.** Spricht direkt mit den Geräten in deinem Netz. Keine Cloud, kein Konto, keine zweite Integration.

## Der Wäsche-Wecker

Zuerst eine Meldung. Nach 15 Minuten eine Glocke in der Küche. Dann nochmals, bis zu dreimal, bis sich jemand in der Waschküche blicken lässt. Und nach 20 Uhr ohne Glocke, man ist ja kein Unmensch.

<p align="center"><img src="https://raw.githubusercontent.com/Diegofuego871/ha-vzug-panel/main/docs/images/routine-de.png" alt="Routine als Ablauf: Pushmeldung, 15 Minuten warten, dann Wiederholen mit Ton und Meldung, solange niemand in der Waschküche war" width="82%" loading="lazy"></p>

## Sag es auf deine Art

"Programm beendet" war gestern. Schreib, was du willst, und setz Bausteine dazu: Strom, Wasser, Dauer oder die Restzeit des Tumblers. Die Vorschau zeigt, was ankommt.

<p align="center"><img src="https://raw.githubusercontent.com/Diegofuego871/ha-vzug-panel/main/docs/images/message-de.png" alt="Editor für den Inhalt einer Meldung mit eigenem Text, farbigen Bausteinen und Vorschau" width="82%" loading="lazy"></p>

## Passt in die Hosentasche

Was läuft, was wann passiert und was das alles an Strom braucht. Schauen dürfen alle zuhause, im Panel ändern nur Administratoren.

<p align="center"><img src="https://raw.githubusercontent.com/Diegofuego871/ha-vzug-panel/main/docs/images/phones-de.png" alt="Drei Telefone: Kacheln der Geräte, Ablauf einer Routine mit Uhrzeiten und der Strom eines Jahres" width="100%" loading="lazy"></p>

## In drei Schritten startklar

1. **Aus dem Marketplace installieren.** V-ZUG Panel steht im Standard-Marketplace (HACS): nach "V-ZUG Panel" suchen oder den Knopf unten nutzen, herunterladen und Home Assistant neu starten. Rückfall, wenn die Suche es nicht findet: HACS → drei Punkte → "Benutzerdefinierte Repositories" → `https://github.com/Diegofuego871/ha-vzug-panel`, Typ "Integration".
2. **Gerät hinzufügen** mit dem zweiten Knopf. Es muss im Heimnetz sein, mit eingeschaltetem V-ZUG-Home. Die meisten werden von selbst gefunden.
3. **"V-ZUG" in der Seitenleiste öffnen.** Wäsche einfüllen. Das bleibt leider an dir hängen.

<p align="center"><a href="https://my.home-assistant.io/redirect/hacs_repository/?owner=Diegofuego871&repository=ha-vzug-panel&category=integration"><img src="https://my.home-assistant.io/badges/hacs_repository.svg" alt="Das Repository in HACS öffnen"></a> <a href="https://my.home-assistant.io/redirect/config_flow_start/?domain=vzug_panel"><img src="https://my.home-assistant.io/badges/config_flow_start.svg" alt="Die Integration hinzufügen"></a></p>

## Geht das mit meinem?

| Gerät | Geprüft |
|---|---|
| Waschmaschine: AdoraWash | ✅ am echten Gerät |
| Tumbler: AdoraDry | ✅ am echten Gerät |
| Ältere Adora: SLQ, TSLQ | 🧪 mit Aufzeichnung |
| Geschirrspüler: AdoraDish | 🧪 mit Aufzeichnung |
| Backofen und Steamer: Combair, CombairSteamer, CombiSteamer | 🧪 mit Aufzeichnung |
| Kochfeld, Kühlschrank, Weinkühler | 🤞 noch nicht, nur Status und Einstellungen |

"Mit Aufzeichnung" heisst: mit gespeicherten Antworten eines echten Geräts. Alle Modelle und was welche Art kann, stehen im [Handbuch](https://github.com/Diegofuego871/ha-vzug-panel/blob/main/docs/MANUAL.de.md#unterstützte-geräte). Deines geht, oder eben nicht? [Sag es mir](https://github.com/Diegofuego871/ha-vzug-panel/issues).

## Ehrliche Grenzen

- **Noch nicht alles an echten Geräten geprüft.** Das Auslesen einer echten Waschmaschine und eines echten Tumblers funktioniert. Vieles andere lief bisher nur mit nachgestellten Geräten.
- **Nicht auf die Sekunde.** Die Geräte werden abgefragt, "Fertig" kommt rund 30 bis 60 Sekunden später an.
- **Falten kann es nicht.** Wir sind genauso enttäuscht wie du.

## Mehr erfahren

- **[📖 Handbuch](https://github.com/Diegofuego871/ha-vzug-panel/blob/main/docs/MANUAL.de.md):** jede Funktion, alle Entitäten, Grenzen und Sicherheit.
- **[Änderungen](https://github.com/Diegofuego871/ha-vzug-panel/blob/main/CHANGELOG.de.md):** was sich in welcher Version geändert hat.
- **Fehler und Ideen:** [GitHub Issues](https://github.com/Diegofuego871/ha-vzug-panel/issues).
- **English:** [README in English](https://github.com/Diegofuego871/ha-vzug-panel/blob/main/README.md).
- **Lizenz:** [MIT](https://github.com/Diegofuego871/ha-vzug-panel/blob/main/LICENSE). Symbole: [Material Design Icons](https://pictogrammers.com/library/mdi/) (Apache 2.0). Die Töne sind selbst erzeugt.

<p align="center"><sub>Ein privates Projekt, weder mit der V-ZUG AG verbunden noch von ihr unterstützt. V-ZUG und das V-ZUG-Logo sind Marken der V-ZUG AG.</sub></p>
