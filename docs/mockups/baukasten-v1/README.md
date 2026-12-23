# Mockups: Inhalt der Meldung in Routinen (v1)

Stand 2026-12-23, alle Daten erfunden, gezeichnet mit den echten Bausteinen des Panels. `mockup.html` ist eine einzelne Datei zum Ausprobieren, auch am Telefon; im Popup lässt sich die Variante wechseln. Dazu Bilder: Desktop hell, Telefon dunkel (390 × 844).

Wunsch des Nutzers: In allen Schritten einer Routine, die eine Pushmeldung senden, die Restlaufzeit anderer Geräte einbauen können. Die Meldung aus antippbaren Bausteinen, gemischt mit eigenem Text und mit Vorschau, wenn nötig in einem Popup.

| Variante | Empfehlung |
|---|---|
| Schritt in der Routine mit Vorschau und "Inhalt bearbeiten" (`schritt`), für alle Varianten gleich | |
| A: ein Textfeld, Bausteine stehen mitten im Text (`textfeld-a`) | A |
| B: Liste, jeder Text und jeder Baustein ist eine Zeile zum Ziehen (`liste-b`) | |
| C: wie im Reiter "Meldungen", dazu ein eigener Satz am Anfang (`schalter-c`) | |

- **Für A:** Nur dort liest sich der Text beim Schreiben wie die Meldung. Freier Text und Bausteine lassen sich beliebig mischen, auch über mehrere Zeilen.
- **Nachteil von A:** Ein Textfeld mit Bausteinen ist am iPhone heikler als einfache Felder (Cursor im Shadow DOM). Muss auf dem Gerät ausprobiert werden.
- **B:** robust, aber lang; ein Satz zerfällt in viele Zeilen.
- **C:** am einfachsten, aber eigener Text steht nur am Anfang.
- **Für alle:** Ohne Änderung gilt weiter die Automatik aus dem Reiter "Meldungen", sie steht beim Öffnen schon als Bausteine da. Gilt für "Pushmeldung" und "Erinnern", je Schritt. Gerechnet wird beim Senden, auch bei jeder Wiederholung.
- **Fehlt ein Wert,** fällt der Baustein samt überzähligem Komma weg. Eigener Text darum herum bleibt stehen: "und brauchte ." wird zu "und brauchte."

Heute: Die Restlaufzeit steht in Routinen nur, wenn sie im Reiter "Meldungen" eingeschaltet ist, und nur in der ersten Meldung nach "ist fertig", nicht in Wiederholungen und Erinnerungen.

**Entscheid des Nutzers (2026-12-23): A.** Gebaut in `panel/content.js`, Version 0.11.0.

Neu zeichnen: `node docs/mockups/baukasten-v1/src/build.mjs`
