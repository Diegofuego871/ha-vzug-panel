# Türkontakt oder Melder gilt als "Ausgeräumt" (kontakt-v1)

**Rückmeldung des Nutzers 2026-12-27: Ort wie in A, sonst neu gezeichnet in `kontakt-v2`.**

Wunsch des Nutzers 2026-12-27: In den Einstellungen der Maschine beliebig viele Türkontakte und Bewegungsmelder wählen. Löst nach dem Ende einer davon aus, gilt die Maschine als ausgeräumt. Freiwillig, unabhängig von der Auswahl bei der Erinnerung und zusätzlich zur Erkennung im Protokoll.
Zeichnen: `node docs/mockups/kontakt-v1/src/build.mjs`. Alle Werte sind erfunden.

| Variante | Ort | Vorteil | Nachteil |
| --- | --- | --- | --- |
| **A "Zeile"** (Empfehlung) | eigene Zeile im Reiter "Meldungen" | gilt auch ohne Pushmeldung und Erinnerung, gleiche Bedienung wie dort | steht unten im Reiter |
| B "Reiter" | eigener, fünfter Reiter | nichts anderes daneben | Leiste am Telefon ist voll, für eine einzige Einstellung |
| C "Erinnerung" | zweite Auswahl unter "Erinnern" | beide Auswahlen beieinander | nur sichtbar mit Pushmeldung und Erinnerung, leicht zu verwechseln |

Es wirkt wie der Tipp auf "Ausgeräumt": Erinnerungen, Wiederholungen in Routinen und Live-Aktivität enden, die Kachel wird frei, das Protokoll bekommt die Zeit.

Risiken: Ein Bewegungsmelder löst auch aus, wenn jemand nur vorbeigeht. Öffnet ein Geschirrspüler seine Tür am Ende selbst, löst ein Kontakt daran sofort aus.
