# Live-Aktivität: Vorschau und Einstellungen (live-v2)

**Entscheid des Nutzers 2026-12-27: Variante B "Antippen".** Beim Bauen zeigte der Quelltext der App: "Kein Balken" geht auf dem iPhone nur ohne Countdown. "Schwarz" heisst jetzt "Standard", weil dort das Telefon bestimmt.

Wunsch des Nutzers 2026-12-27: eine Vorschau und mehr Wahl, etwa Endzeit oder Prozent.
Zeichnen: `node docs/mockups/live-v2/src/build.mjs`. Alle Werte sind erfunden.

| Variante | Bedienung | Vorteil | Nachteil |
| --- | --- | --- | --- |
| **A "Plätze"** (Empfehlung) | Vorschau oben, darunter je Stelle eine Zeile | alles auf einen Blick, jede Kombination möglich | etwas länger |
| B "Antippen" | Stelle in der Vorschau antippen, darunter erscheint die Wahl | kürzer | was möglich ist, sieht man erst nach dem Tippen |
| C "Stile" | vier fertige Karten | am schnellsten | keine eigene Kombination |

`uebersicht.png` zeigt, wie die Karten auf iPhone und Android aussehen.

Grenzen der Companion-App:

- iPhone: unter dem Namen steht entweder der Countdown oder ein Text, nie beides.
- Android: Es gibt keine Stelle "oben rechts". Prozent und Endzeit stehen dort im Text.
- Aktualisiert wird höchstens in Schritten von 5 %. Die Prozentangabe kann so viel nachgehen, Countdown und Endzeit nicht.
