# Mockups: Statistik (v1)

Stand 2026-12-23, alle Läufe erfunden. `mockup.html` ist eine einzelne Datei zum Ausprobieren, auch am Telefon; unten lässt sich die Variante wechseln. Dazu je Variante ein Bild (Desktop hell, Telefon dunkel) und ein GIF (nicht im Repository).

Wunsch des Nutzers: Im Protokoll jede der vier Summen antippen. Darüber öffnet sich ein Fenster in gleicher Grösse, oben die Wahl Läufe, Strom, Wasser, Dauer, darunter kleiner 1 Tag, 7 Tage, 30 Tage, 3 Monate, 6 Monate, 1 Jahr, dann eine Grafik.

| Variante | Empfehlung |
|---|---|
| A: Balken je Stunde, Tag, Woche oder Monat (`balken-a`) | A |
| B: aufgelaufene Linie gegen den gleich langen Zeitraum davor (`verlauf-b`) | |
| C: Balken nach Programm gestapelt, darunter jedes Programm mit seinem Anteil (`programme-c`) | |

- **Für A:** beantwortet "wann und wie viel" für alle vier Werte gleich gut und trägt die Farbe des Geräts. Die Veränderung zum Zeitraum davor steht als Zahl darüber.
- **B** zeigt am besten, ob es mehr oder weniger wird. Bei der Dauer ist eine aufgelaufene Linie wenig aussagekräftig, bei einem Jahr fehlt der Vergleich, weil das Protokoll nur ein Jahr zurückreicht.
- **C** zeigt, welches Programm am meisten braucht. Bei der Dauer lässt sich nichts stapeln, dort steht der Durchschnitt.
- **Für alle:** Mit dem Finger über die Grafik fahren zeigt den Wert der Stelle oben an. Ist eine Dauer nicht bekannt, steht das darunter.
- **Grenze:** Das Protokoll beginnt erst mit Version 0.4.0. Lange Zeiträume füllen sich also mit der Zeit.

**Entscheid des Nutzers (2026-12-23): A (Balken).** Gebaut in `panel/stats.js`, Version 0.9.0.

Neu zeichnen: `FRAMES=/tmp/bilder node docs/mockups/statistik-v1/src/build.mjs`. Nur am Stand ff68117: mit dem späteren Panel überschreibt das Skript `mockup.html` mit einer Seite, die nicht startet.
