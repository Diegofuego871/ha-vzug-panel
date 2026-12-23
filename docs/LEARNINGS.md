# Von Anfang an besser machen

Quellen: Code und Dokumente von Alarmageddon, Device Panel und UniFi Dynamic. Dazu alle GitHub-Issues dieser Projekte (Alarmageddon 1, Device Panel 9, UniFi Dynamic 0) und die für uns wichtigen von `siku2/hass-vzug`, gelesen am 2026-12-23.

## Server

- Jeder Dienstaufruf hat ein Zeitlimit, jeder Schritt einen eigenen `try`: ein toter Lautsprecher hält sonst alles an.
- Auslösen nur beim Übergang zwischen zwei bekannten Zuständen. Rückkehr aus `unavailable` und Neustart lösen nie aus.
- `last_changed` überlebt keinen Neustart: Startzeit selbst speichern.
- Timer mit `@callback`, nie mit `lambda`: die läuft in einem Thread.
- `async_delay_save` verschiebt seine Frist bei jedem Aufruf: Merker verwenden, sonst wird bei häufigen Änderungen nie gespeichert.
- Routinen in einem `Store`, nicht in den Optionen: sonst lädt jede Änderung die Integration neu und bricht laufende Abläufe ab.
- Gleichzeitiges Speichern mit Revisionsnummer erkennen, sonst gewinnt still der letzte.
- Lautstärke im `finally` zurückstellen. Enden zwei Maschinen zugleich, braucht jeder Lautsprecher eine Warteschlange. Der Zustand in Home Assistant hinkt nach: ein zweiter Ton direkt danach merkt sich sonst die Lautstärke des ersten. Ausgeschaltete nennen ihre Lautstärke oft nicht.

## Meldungen

- Live-Aktivität und Fertig-Meldung getrennt: eigener Schalter, eigene Kennung (`tag`).
- Live-Updates nur bei Änderung und gedrosselt, der Countdown läuft auf dem Telefon.
- `clear_notification` wirkt auf iOS nicht zuverlässig: zuerst still ersetzen.
- Nie auf echten Telefonen geprüft (auch in Device Panel offen): Live-Aktivität auf iPhone, Android und mit Gruppen.

## Panel

- Trommel-Animation: jedes Ersetzen von `innerHTML` startet sie neu. SVG stehen lassen, nur Texte und Klassen ändern.
- `hass` kommt ständig: Setter billig halten, nur bei geänderter Signatur zeichnen.
- Home Assistant setzt Eigenschaften oft vor dem Ende des `await` im Einstieg: `connectedCallback` muss sie nachholen (hier am 2026-12-23 nachgestellt, das Panel blieb leer).
- Entwürfe nie still verwerfen. Während einer Geste oder Eingabe nichts neu aufbauen.
- Runde Knöpfe 44 px, Schalter links vom Text, ein Bestätigungsdialog für jedes Löschen.

## Home Assistant 2026.12

- Ein Gerät gehört genau einem Konfigurationseintrag. Zwei Integrationen teilen sich kein Gerät mehr, auch nicht bei gleicher MAC: beim Umstieg selbst übernehmen.
- `httpx2` schreibt jede Adresse auf Stufe INFO ins Log. Home Assistant stellt es beim Start auf WARNING.

## Tests

- `habluetooth` muss zur Version in `package_constraints.txt` passen, sonst bricht jeder Test ab.
- `pytest-homeassistant` statt `pytest-homeassistant-custom-component`; die Versionsnummer ist die von Home Assistant.
- `..` in einer Adresse beantwortet Home Assistant selbst mit 400, bevor die View sie sieht.

## Aus den Issues von Device Panel

| Issue | Was schiefging | Regel für V-ZUG Panel |
|---|---|---|
| 6, 7 | Ein fehlender Messwert (`None`) bei einem Gerät machte alle Sensoren unverfügbar | Jedes Gerät einzeln berechnen. Ein Fehler betrifft nur seine Kachel und steht einmal im Log. Jeder Wert darf fehlen |
| 5 | Entferntes oder deaktiviertes Gerät wurde nach jedem Neustart weiter gemeldet | Gespeicherte Läufe beim Start und regelmässig mit den vorhandenen Geräten abgleichen, still aufräumen |
| 9 | Gerät lieferte ewig den letzten Wert und galt als online | Alter der Daten anzeigen. Ein Lauf ohne neue Daten gilt nicht endlos als laufend |
| 2, 3 | Falsche Entität entschied über "online" | In den Einstellungen zeigen, welche Entität entscheidet. Automatik mit der Möglichkeit zu übersteuern |
| 1 | Gleiche Einstellung sah je nach Ebene anders aus | Gleiche Zeilen und Wörter für "alle Geräte" und "dieses Gerät", von Anfang an |
| 4 | Pausieren fehlte und kam nachträglich | Meldungen je Maschine pausieren können, auch aus der Meldung heraus |
| 2 | Verhalten war nur im Issue erklärt | Im README erklären, wie "fertig" erkannt wird |

Alarmageddon 1 fragt nach weiteren Sprachen: Texte von Anfang an in einer Datei je Schlüssel, ausgeliefert werden nur Deutsch und Englisch.

## Aus den Issues von hass-vzug

"Code" heisst: am Stand 21c94ff nachgeprüft. Der Rest stammt aus Berichten von Nutzern.

| Quelle | Befund | Folge |
|---|---|---|
| 110, Code | `program` wechselte im Standby alle 30 s zwischen "standby" und "active". Das Flattern gilt als behoben, aber fehlende Daten ergeben im Code weiterhin "active" | "active" allein ist kein Beweis für einen Lauf |
| Diskussion 142 | `program_end` kam einige Minuten vor dem wirklichen Ende | Restzeit 0 heisst "gleich fertig", nicht "fertig" |
| Diskussion 142 | Knitterschutz erschien im Status als "Auflockern" (AdoraWash V4000) | Eigene Phase, nicht mehr "läuft" |
| 146, 40 | Entitäten fielen zeitweise auf `unknown`, Energiewerte auf 0 | `unknown` und `unavailable` sind "keine Daten" |
| 156, 175, 202 | Schweizer Waschküche: Maschine am Wandschalter aus, stundenlang nicht im Netz. Start von Home Assistant 26 bis 55 s verzögert | "Ausgeschaltet" ist normal, kein Fehler. Entitäten können erst nach dem Start erscheinen |
| 203, Code | Sensor "Errors" meldet interne Fehler, obwohl das Gerät keine anzeigt. Offen | Keine Fehler-Pushmeldung ab Werk, bis das behoben ist |
| 188 | Programmwahl und Start werden vom Gerät abgelehnt. Offen | Kein Startknopf |
| 136 | Der Maintainer unterstützt nur die neuste Version von Home Assistant | Unsere Mindestversion muss mitziehen |
| 194 | Der Maintainer will die Karte in einem eigenen Repository und sie im README verlinken | Dieses Repository ist der richtige Ort |
