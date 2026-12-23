# Von Anfang an besser machen

Quellen: Code und Dokumente von Alarmageddon, Device Panel und UniFi Dynamic. Die GitHub-Issues der Projekte sind noch **nicht** ausgewertet.

## Server

- Jeder Dienstaufruf hat ein Zeitlimit, jeder Schritt einen eigenen `try`: ein toter Lautsprecher hält sonst alles an.
- Auslösen nur beim Übergang zwischen zwei bekannten Zuständen. Rückkehr aus `unavailable` und Neustart lösen nie aus.
- `last_changed` überlebt keinen Neustart: Startzeit selbst speichern.
- Timer mit `@callback`, nie mit `lambda`: die läuft in einem Thread.
- `async_delay_save` verschiebt seine Frist bei jedem Aufruf: Merker verwenden, sonst wird bei häufigen Änderungen nie gespeichert.
- Routinen in einem `Store`, nicht in den Optionen: sonst lädt jede Änderung die Integration neu und bricht laufende Abläufe ab.
- Gleichzeitiges Speichern mit Revisionsnummer erkennen, sonst gewinnt still der letzte.
- Lautstärke im `finally` zurückstellen. Enden zwei Maschinen zugleich, braucht jeder Lautsprecher eine Warteschlange.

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

## Tests

- `habluetooth` muss zur Version in `package_constraints.txt` passen, sonst bricht jeder Test ab.
- `pytest-homeassistant` statt `pytest-homeassistant-custom-component`; die Versionsnummer ist die von Home Assistant.
- `..` in einer Adresse beantwortet Home Assistant selbst mit 400, bevor die View sie sieht.
