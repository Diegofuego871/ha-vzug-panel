# Mockups: Fenster grösser und in der Farbe des Geräts (v1)

Stand 2026-12-23, alle Daten erfunden, gezeichnet mit dem echten Panel. Desktop hell (1400 × 950), Telefon dunkel (390 × 844). `heute-desktop.png` zeigt den Stand 0.6.0.

Wunsch des Nutzers: das Fenster etwas grösser und leicht eingefärbt, damit man versteht, wo man ist. **Entscheid des Nutzers 2026-12-23:** ganzes Fenster wie in B, aber mit dem Farbverlauf der Kachel. Gebaut in 0.7.0.

| Variante | Empfehlung |
|---|---|
| A: Kopf mit dem Farbverlauf der Kachel (`kopf-a`) | A |
| B: ganzes Fenster leicht getönt, Rand in der Farbe (`ganz-b`) | |
| C: Kopf als kräftiges Farbband (`band-c`) | |

- **Für alle Varianten:** 1080 × 840 statt 920 × 700 px, auf kleineren Bildschirmen weiterhin mit 20 px Rand; am Telefon wie bisher bildschirmfüllend. Im Kopf das Symbol des Geräts und darunter, welches Fenster offen ist und in welchem Bereich das Gerät steht.
- **Gilt für** Einstellungen, Protokoll, Geräteeinstellungen und den Editor einer Routine. Fenster ohne einzelnes Gerät bleiben neutral.
- **C:** Weisse Schrift ist auf Orange schlecht lesbar (Kontrast etwa 3,2:1, nötig sind 4,5:1).

Neu zeichnen: `node src/build.mjs`. Nur am Stand 527bd8d: mit dem späteren Panel steht der Kopf doppelt, und `heute-desktop.png` zeigt nicht mehr 0.6.0. Symbole: Material Design Icons (Apache 2.0).
