# Mockups: Kacheln ordnen und Fenster "Gerät" (v1)

Stand 2026-12-23, alle Daten erfunden, gezeichnet mit den echten Bausteinen des Panels. Desktop hell, Telefon dunkel (390 × 844).

| Thema | Variante | Empfehlung |
|---|---|---|
| Ordnen | A: eigener Modus über den Knopf oben (`ordnen-a0` normal, `ordnen-a` im Modus). Rahmen beschriften, anlegen, löschen | A |
| Ordnen | B: Griff immer auf jeder Kachel, neuer Rahmen durch Ziehen nach unten | |
| Gerät | A: Liste, zweites Symbol auf der Kachel öffnet das Fenster | A |
| Gerät | B: Karten | |

- **Ordnen A:** kein versehentliches Verschieben beim Scrollen auf dem Telefon, dafür ein Tipp mehr. Mit der Tastatur geht es über die Griffe und Pfeiltasten.
- **Gerät A:** nimmt lange Namen und beliebig viele Einstellungen auf. Welche es gibt, bestimmt das Gerät. B zeigt auf dem Telefon weniger auf einmal.
- Löschen der Zähler und Aktualisieren der Software fragen vorher nach.

**Entscheid des Nutzers (2026-12-23):** beide A, mit einer Änderung: Rahmen sind die Bereiche von Home Assistant und erscheinen von selbst. Eigene Rahmen und Namen gibt es nicht, geordnet wird nur innerhalb eines Bereichs. Das Fenster bedient die Entitäten von Home Assistant.

Neu zeichnen: `node src/build.mjs <Pfad zu @mdi/js/commonjs/mdi.js>`. Symbole: Material Design Icons (Apache 2.0).
