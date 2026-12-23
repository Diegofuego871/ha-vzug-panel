# Mockups: Easter Egg (v1)

Stand 2026-12-23, alle Daten erfunden, gezeichnet mit dem echten Panel. Bewegt als GIF (Telefon, dunkel, 390 × 844, 20 Bilder je Sekunde), dazu das Ende als Standbild (Desktop, hell).

Wunsch des Nutzers: dreimal auf den Schriftzug "V-ZUG" tippen, alle Maschinen drehen sehr schnell, nach 3 bis 4 Sekunden erscheint vor mattiertem Hintergrund ein Fenster mit dem Namen der Integration und ihrer Version. **Entscheid des Nutzers: Variante C**, gebaut in 0.9.0 (`panel/egg.js`).

| Variante | Empfehlung |
|---|---|
| A: ruhige Glaskarte in der Mitte (`karte-a`) | |
| B: Die Trommel der ersten Maschine fliegt in die Mitte und dreht dort aus, der Name erscheint darunter (`trommel-b`) | B |
| C: Die Kacheln rütteln wie beim Schleudern, die Karte fällt von oben und federt aus (`schleudern-c`) | |
| D: grosses Bullauge, das sich mit Wasser füllt (`bullauge-d`) | |
| E: Seifenblasen steigen auf, der Name erscheint Buchstabe für Buchstabe (`blasen-e`) | |

- **Für alle Varianten:** Die Maschinen beschleunigen, auch die ausgeschalteten, und laufen hinter dem Mattglas aus. Antippen oder Escape schliesst.
- **"Bewegung reduzieren":** Ist das im Betriebssystem eingeschaltet, erscheint das Fenster ohne Drehen und Rütteln.

Die GIFs liegen nicht im Repository (18 MB). Neu zeichnen: `FRAMES=/tmp/bilder node src/build.mjs`, danach die Einzelbilder mit ffmpeg (palettegen, paletteuse) verbinden.
