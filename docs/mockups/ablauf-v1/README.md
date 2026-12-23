# Mockups: Ablauf einer Routine (v1)

Stand 2026-12-23, alle Daten erfunden, gezeichnet mit den echten Bausteinen des Panels. Desktop (hell) und Telefon (dunkel, 390 breit, in voller Höhe).

Wunsch des Nutzers: je Routine eine Ansicht nur zum Lesen (Auge), die genau zeigt, was wann passiert. Gezeichnet ist "fertig, 15 Minuten warten, niemand in der Waschküche, Ton und Meldung, höchstens 2× wiederholen".

| Variante | Empfehlung |
|---|---|
| Liste mit dem Auge neben Stift und Papierkorb (`liste`), für alle Varianten gleich | |
| A: Zeitstrahl mit Uhrzeiten; das angenommene Programmende lässt sich ändern (`zeitstrahl-a`) | A |
| B: Flussdiagramm mit Fragen und Schleife (`diagramm-b`) | |
| C: Klartext in ganzen Sätzen (`klartext-c`) | |

- **Für A:** Nur dort steht, was zu welcher Uhrzeit geschieht, auch was entfällt (Ton nach 20:00). Die Wiederholungen sind einzeln zu sehen, damit ist "höchstens 2×" eindeutig: drei Meldungen.
- **Nachteil von A:** Bei 20 Wiederholungen wird es lang. Ab der dritten stünde dort "weitere 17×, zuletzt um …".
- Ob eine Bedingung zutrifft, weiss die Ansicht nicht im Voraus. Sie zeigt den Ablauf, wenn alles zutrifft, und nennt an jeder Stelle, was geprüft wird.

**Entscheid des Nutzers (2026-12-23): A.** Gebaut in `panel/flow.js`, Version 0.9.0.

Neu zeichnen: `node docs/mockups/ablauf-v1/src/build.mjs`
