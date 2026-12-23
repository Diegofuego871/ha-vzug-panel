# Änderungen

Alle wichtigen Änderungen an diesem Projekt. Format: [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionen: [SemVer](https://semver.org/lang/de/). [English](CHANGELOG.md)

## [0.3.0] - 2026-12-23

### Hinzugefügt

- V-ZUG Panel spricht jetzt selbst mit den Geräten. Die Integration siku2/hass-vzug ist nicht mehr nötig.
- Geräte in Home Assistant hinzufügen: Suche im Heimnetz, Adresse von Hand, Anmeldung mit Benutzername und Passwort, später neu anmelden oder die Adresse ändern.
- Alles als Entitäten von Home Assistant: alle Einstellungen des Geräts, Programm, Verbrauch, Fehler, Verbindung und Aktualisierungen seiner Software. Andere Automationen und Integrationen können sie nutzen.
- Fenster "Gerät" auf jeder Kachel, das alle diese Entitäten zeigt und bedient. Zähler löschen, Programm senden oder stoppen und Software installieren fragen zuerst nach.
- Kacheln sind nach den Bereichen von Home Assistant gerahmt, in deren Reihenfolge. Innerhalb eines Bereichs lassen sie sich durch Ziehen oder mit den Pfeiltasten ordnen.
- Erinnerungen können enden, sobald jemand da war: Türkontakte oder Bewegungsmelder wählen, unter "Meldungen" und im Schritt "Erinnern" einer Routine.
- Knopf oben im Panel, um ein Gerät hinzuzufügen.

### Geändert

- Die Routinen eines Geräts stehen jetzt direkt in seinen Einstellungen, anstelle des früheren Reiters "Fertig", der nur Erklärungen enthielt.
- Schickt eine Routine die Fertig-Meldung oder die Erinnerung an ein Telefon, entscheidet für dieses Telefon allein die Routine. Die Meldung kommt dann nur, wenn ihre Bedingungen erfüllt sind.
- Einstellungen, Routinen, Name und Raum werden aus 0.2 übernommen, solange siku2/hass-vzug beim Hinzufügen des Geräts noch eingerichtet ist.
- Neues Icon und Logo: das V-ZUG-Schild im türkisen Verlauf des Panels, auf transparentem Grund für hell und dunkel. Das README zeigt es zuoberst.

### Behoben

- Rückfragen wie "Änderungen verwerfen?" gingen über die ganze Bildschirmhöhe. Sie sind jetzt nur so hoch wie ihr Inhalt.
- Nach einem Ton kommt die vorherige Lautstärke jetzt zuverlässig zurück, auch wenn der Medienplayer vorher ausgeschaltet war, zwei Töne aufeinander folgen oder sich eine Gruppe nicht zurückstellen liess.
- Ein stummgeschalteter Medienplayer spielt den Ton jetzt und wird danach wieder stumm.

## [0.2.0] - 2026-12-23

### Hinzugefügt

- Kacheln mit Restzeit, Fortschritt als Ring und drehender Trommel; Knopf "Ausgeräumt", wenn die Maschine fertig ist.
- Einstellungen je Maschine mit Vorschau: Anzeige, Meldungen, Live-Aktivität, Pause.
- Pushmeldung mit Erinnerung, Ruhezeit und Knöpfen; unabhängig davon eine optionale Live-Aktivität.
- Routinen als Ablauf: Wenn, Nur wenn, Dann. Schritte: Pushmeldung, Ton auf Medienplayern, Aktion, Warten, Erinnern.
- Link zum Verbinden eines Geräts, solange noch keines eingerichtet ist.

## [0.1.0] - 2026-12-23

### Hinzugefügt

- Grundgerüst: Einrichtungsdialog, eigenes Seitenpanel auf Deutsch und Englisch, Liste der Geräte der Integration V-ZUG (siku2/hass-vzug).

[0.3.0]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.3.0
[0.2.0]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.2.0
[0.1.0]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.1.0
