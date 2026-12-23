# Mockups: Farbe, Symbol, Restlaufzeit, Protokoll, Zeit je Schritt (v1)

Stand 2026-12-23, alle Daten erfunden, gezeichnet mit den echten Bausteinen des Panels. Desktop hell, Telefon dunkel (390 × 844). Die Meldungen von iPhone und Android sind nachgezeichnet.

**Entscheid des Nutzers (2026-12-23):** überall A, beim Symbol B. Umgesetzt in 0.4.0.

| Thema | Variante | Empfehlung |
|---|---|---|
| Kachel | A: Verlauf von links nach rechts wie bei den Aktionen in Alarmageddon (22 %, ausgelaufen bei 70 % der Breite) | A |
| Kachel | B: Verlauf aus der Ecke wie bei den Überwachungsroutinen (38 %) | |
| Symbol | A: alle 20 sichtbar unter der Farbe | A |
| Symbol | B: nur das gewählte, Auswahl hinter "Ändern" | |
| Restlaufzeit | A: Schalter "Alle Geräte", sonst ein Schalter je Gerät (`einstellung-a`, `einstellung-a0` mit "Alle") | A |
| Restlaufzeit | B: Auswahl mit Knöpfen | |
| Text der Meldung | A: eine Zeile je Gerät, mit Uhrzeit | A |
| Text der Meldung | B: alles in einer Zeile, ohne Uhrzeit | |
| Protokoll | A: Summen des Filters, darunter Tabelle; Sortieren mit Tipp auf die Spalte, am Telefon über eine Auswahl | A |
| Protokoll | B: nach Monat gruppiert mit Balken | |
| Zeit je Schritt | A: Schalter im Schritt selbst (`zeit-a`) | A |

- **Symbol:** Es kommt aus Material Design Icons. Nur diese zeichnen die Apps selbst und färben sie. Eigene Zeichnungen gingen nur als fertiges Bild über eine Adresse ohne Anmeldung.
- **Kachel:** Mit drei Knöpfen brachen Namen wie "Waschmaschine" mitten im Wort. Deshalb sind die Kreise 36 px gross und dicht beieinander, die Tippfläche bleibt 44 px.
- **Protokoll:** B lässt sich nicht sinnvoll nach Verbrauch sortieren, weil die Gruppen nach Monat gehen.
- **Restlaufzeit:** Die Angabe gilt für den Moment der Meldung und zählt dort nicht weiter. Darum steht die Uhrzeit dabei.

Neu zeichnen: `node src/build.mjs <Pfad zu @mdi/js/commonjs/mdi.js>`. Symbole: Material Design Icons (Apache 2.0).
