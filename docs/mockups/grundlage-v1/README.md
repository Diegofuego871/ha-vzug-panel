# Mockups: Grundlage (v1)

Stand 2026-12-23, alle Daten erfunden. `index.html` ist eine einzige Datei ohne Netzzugriff: im Browser öffnen, Thema und Variante oben wählen. Bilder je Variante liegen daneben.

| Thema | Varianten | Empfehlung |
|---|---|---|
| Kacheln | A Maschine, B Ring, C Bühne | A |
| Einstellungen | A Fenster mit Vorschau, B Maschine antippen | A |
| Routinen | A Ablauf von oben nach unten, B Bausteine ziehen | A |
| Meldungen | A Balken und Restzeit, B nur Restzeit | A |

**Entscheid des Nutzers (2026-12-23):** Kacheln B, Einstellungen A, Routinen A, Meldungen A. Umgesetzt in 0.2.0.

Nur gezeichnet: Ziehen, Testen, Bearbeiten und Speichern haben keine Wirkung. Das Aussehen der Live-Aktivität bestimmt die Companion App.
Der Fortschrittsbalken braucht die Startzeit; startet jemand von Hand, wird sie bis zu 5 Minuten zu spät bemerkt.

Neu bauen: `node src/build.mjs <Pfad zu @mdi/js/commonjs/mdi.js> bilder`. Symbole: Material Design Icons (Apache 2.0).
