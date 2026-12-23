# Mockups: Inhalt der Pushmeldung (v1)

Stand 2026-12-23, alle Daten erfunden, gezeichnet mit den echten Bausteinen des Panels. Desktop hell, Telefon dunkel (390 × 844).

Wunsch des Nutzers: wählen können, welche Details in der Pushmeldung stehen, etwa der Wasserverbrauch. **Entscheid des Nutzers 2026-12-23: B.** Gebaut in 0.6.0.

| Variante | Empfehlung |
|---|---|
| A: Details antippen, die Reihenfolge ist fest (`auswahl-a`) | A |
| B: Details ein- und ausschalten und durch Ziehen ordnen (`reihenfolge-b`) | |
| C: eigener Text mit Platzhaltern (`text-c`) | |

- **Für alle Varianten:** Programm, Dauer, Uhrzeit des Endes, Strom und Wasser, mit Vorschau. Je Gerät eingestellt, gilt auch für Routinen ohne eigenen Text. Ab Werk wie bisher: Programm, Strom, Wasser.
- **A und B:** Was fehlt, fällt weg: Wasser beim Tumbler, die Dauer, wenn der Beginn nicht beobachtet wurde.
- **C:** Fehlt ein Wert, bleibt eine Lücke im Satz, zum Beispiel "und brauchte Wasser".

Neu zeichnen: `node src/build.mjs`. Symbole: Material Design Icons (Apache 2.0).
