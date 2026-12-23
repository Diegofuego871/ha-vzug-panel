# Konzept

Stand 2026-12-23. "Offen" heisst: der Nutzer hat noch nicht entschieden.

## Aufbau

`siku2/hass-vzug` spricht mit den Geräten. V-ZUG Panel liest dessen Geräte und Entitäten und ergänzt Oberfläche, Laufverfolgung, Meldungen und Routinen.
Nur `devices.py` kennt die Quell-Integration.

| Datei | Aufgabe |
|---|---|
| `devices.py` | Geräte und Entitäten der Quelle finden |
| `tracker.py` | Lauf je Maschine beurteilen, speichern, Ereignisse melden |
| `settings.py` | Optionen und Routinen: Schema, eigener Speicher (kein Neuladen beim Speichern) |
| `notifier.py`, `texts.py` | Pushmeldung, Erinnerung, Ruhezeit, Live-Aktivität |
| `routines.py`, `sounds.py`, `calls.py` | Schritte ausführen, Töne, Aufrufe mit Zeitlimit |
| `manager.py`, `websocket_api.py` | Stand für offene Panels, Befehle |

- **Vorteil:** keine zweite Abfrage der Geräte (sie vertragen keine gleichzeitigen Anfragen), keine Zugangsdaten bei uns.
- **Nachteil:** abhängig von den Entitäten der Quelle; das Ende eines Programms wird erst mit deren nächster Abfrage bekannt.
- **Entscheid des Nutzers (2026-12-23):** dieser Aufbau, kein eigener API-Client. Gegen einen eigenen Client sprechen die vielen dort schon gelösten Verbindungsprobleme (Issues 110, 117, 146, 165, 169).

## Anmeldung und Sicherheit

| Weg | Schutz |
|---|---|
| Seitenpanel | nur Administratoren (`require_admin`) |
| WebSocket-Befehle | nur Administratoren, je Befehl getestet |
| Dateien des Panels | ohne Anmeldung, weil der Browser Module ohne Token lädt. Feste Namensliste, nur `*.js`, keine Daten |
| Töne | nur mit Anmeldung oder signierter Adresse, gültig bis 2 Minuten nach dem Ton; feste Namensliste |
| Knöpfe in Pushmeldungen | nur vom Telefon eines Empfängers (`event.context.user_id`) |
| Aktionen in Routinen | feste Liste `ACTIONS` in `settings.py`, ohne Schlösser, Alarm und freie Dienste |
| Zugangsdaten der Geräte | bleiben im Konfigurationseintrag von hass-vzug, werden nie gelesen |
| Gerät ↔ Home Assistant | unverschlüsseltes HTTP mit Digest-Anmeldung, falls gesetzt. Liegt ausserhalb dieses Projekts; Schutz bietet nur das Heimnetz |

Regeln:

- **Eigene Töne:** Vorhören mit Anmeldung. Ein Lautsprecher kann sich nicht anmelden und bekommt eine signierte Adresse (`async_sign_path`), die kurz nach dem Ende des Tons abläuft. Alarmageddon musste das nach der HACS-Prüfung nachrüsten (2.16.0).
- **Knöpfe in Pushmeldungen:** der Inhalt des Ereignisses ist fälschbar. Nur `event.context.user_id` zählt, und dieser Benutzer muss Empfänger sein.
- **Routinen:** sie führen beliebige Aktionen aus. Darum speichern und testen nur Administratoren.
- **Sperrbildschirm:** Push und Live-Aktivität zeigen dort Gerät und Programm. Live-Aktivität ist ab Werk aus.
- **Diagnose:** falls es sie gibt, mit Positivliste statt Schwärzen.
- **Offen:** sollen Nicht-Administratoren die Kacheln sehen? Dann nur lesend, über einen eigenen Befehl.

## Laufverfolgung

- Ein Lauf (Start, Programm, "schon gemeldet") wird gespeichert und überlebt einen Neustart.
- "Nicht erreichbar" ist nie "fertig". Läuft → nicht erreichbar → fertig wird einmal gemeldet, mit Höchstalter.
- Nach einem Neustart wird nichts nachgemeldet, was schon gemeldet ist.
- **"Fertig" erkennen, in dieser Reihenfolge:**
  1. Neue Meldung in `last_notification` mit "beendet". Neu heisst: anderer `timestamp`. Der Text allein reicht nicht, er kann zweimal nacheinander gleich sein (Testdaten: "Programm Daunen dick beendet"). Sie wird auch im Standby jede Minute abgefragt, ohne die Maschine zu wecken.
  2. Status "Auflockern" (Knitterschutz).
  3. Rückfall: ein bestätigter Lauf geht in "standby" über und bleibt dort.
- `program_end` treibt nur den Countdown, nie die Fertig-Meldung.
- "Knitterschutz endet in 5 Minuten" ist kein Ende, aber ein guter eigener Auslöser.
- Einschränkung: die Texte kommen vom Gerät in dessen Sprache. Bekannt sind nur deutsche; für andere bleibt der Rückfall.
- Verzögerung: rund 30 bis 60 s über die Meldung. Ein von Hand gestarteter Lauf wird bis zu 5 Minuten später bemerkt.
- Abbruch: geht die Maschine mit mehr als 15 Minuten Restzeit in den Standby, wird nichts gemeldet.
- Neuere Geräte melden den Zustand des Programms (`program_state`); hass-vzug fragt ihn nur alle 5 Minuten ab, darum belegt er keinen Lauf. "timed" (vorgewählter Start) verhindert einen, solange es dasteht.
- **Offen:** echte Werte einer laufenden Maschine. In den Testdaten von hass-vzug sind alle Geräte im Ruhezustand.

## Panel

`panel_custom` mit `embed_iframe=True` und `handle_safe_area=True`, wie Alarmageddon ab 2.0.0. Es ist nicht das eingebaute iframe-Panel, Home Assistant bettet das Element aber technisch in ein iframe ein. Ganz ohne iframe ginge `embed_iframe=False`; laut Alarmageddon scheiterten solche Varianten an Kopfzeile, Scrollen und Safe Area. **Offen.**
