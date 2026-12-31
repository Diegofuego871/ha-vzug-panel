# Live-Aktivität: Countdown und Programm (live-v3)

**Entscheid des Nutzers 2026-12-31: Variante C.** Gebaut als "Programm und Restzeit", erneuert alle vier Minuten statt in Schritten von 5 %.

Wunsch des Nutzers 2026-12-31: unter dem Namen auch "Countdown und Programm" und "nur Programm".
Zeichnen: `node docs/mockups/live-v3/src/build.mjs`. Alle Werte sind erfunden.

Die App auf dem iPhone zeigt dort entweder den Countdown oder einen Text (`HALockScreenView.swift`). "Nur Programm" ist ein Text und geht ohne Umweg.

| Variante | Vorteil | Nachteil |
| --- | --- | --- |
| **A "Programm statt Name"** (Empfehlung) | Countdown sekundengenau, Programm meist ganz lesbar | das Gerät erkennt man nur an Symbol und Farbe |
| B "Name und Programm in einer Zeile" | Name bleibt stehen | Programm wird abgeschnitten |
| C "Programm und Restzeit als Text" | Name und Programm ganz lesbar | kein echter Countdown, die Zeit geht zwischen zwei Aktualisierungen nach |
