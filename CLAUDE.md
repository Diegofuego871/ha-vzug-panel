# V-ZUG Panel: Regeln für die Arbeit an diesem Repository

Home-Assistant-Integration `vzug_panel`: eigenes Panel, Meldungen und Routinen für V-ZUG-Geräte, mit eigener Verbindung zu den Geräten.
Zuerst lesen: [docs/CONCEPT.md](docs/CONCEPT.md) (Aufbau, Sicherheit, offene Entscheide), [docs/LEARNINGS.md](docs/LEARNINGS.md), [docs/HANDOVER.md](docs/HANDOVER.md) (Stand).

## Sprache

- Deutsch in Schweizer Schreibweise (ss), Anführungszeichen "". Panel, README und CHANGELOG immer auf Deutsch und Englisch.
- Keine Herstellernamen von Lautsprechern in Texten für Nutzer: "Medienplayer".

## Sicherheit (gilt immer)

- Jeder WebSocket-Befehl trägt `require_admin` und steht in `COMMANDS` in `tests/test_security.py`. Ausnahme nach Entscheid des Nutzers (2026-12-23): `subscribe` und `log` darf jeder Benutzer lesen, `subscribe` für ihn gekürzt auf das, was die Kachel zeigt (`Manager.view()`). Weitere Ausnahmen nur nach Entscheid.
- Keine neue Adresse ohne Anmeldung ohne Entscheid des Nutzers. Hochgeladene Töne nur mit Anmeldung oder signierter, kurz gültiger Adresse.
- Benutzername, Passwort und Adresse der Geräte stehen nur im Konfigurationseintrag und dienen nur der Verbindung. Die MAC dient nur als Kennung in der Registry. Nichts davon, auch keine Seriennummer, ans Panel, in Zustände, Fehlertexte oder ins Log.
- Namen aus Home Assistant nie als HTML einsetzen. Fehler ans Panel als Schlüssel, nicht als Ausnahmetext.
- Was HACS bei unseren anderen Integrationen beanstandet hat, steht in `docs/LEARNINGS.md` ("Prüfung bei HACS") und darf hier nie vorkommen.
- Beispielwerte in Tests und Mockups sind erfunden.

## Arbeitsweise

- `custom_components/vzug_panel/THIRD-PARTY-LICENSES.txt` nie löschen: Pflicht, solange übernommener Code enthalten ist. Auf Wunsch des Nutzers steht die Herkunft nur dort.
- Oberfläche zuerst als Mockup unter `docs/mockups/<thema>-vN/` (Desktop und Telefon 390 × 844, 2 bis 4 Varianten mit Empfehlung). Der Nutzer entscheidet.
- Fehler zuerst mit einem roten Test nachstellen, dann beheben.
- Änderung am Panel: `PANEL_VERSION` erhöhen. Neue Datei unter `panel/`: in `MODULES` in `frame.js` eintragen, Import nur dynamisch mit `?v=`.
- Version im Manifest und beide CHANGELOG gemeinsam. Tags und Releases legt der Nutzer an.
- Auf "main" pushen ohne Rückfrage (Entscheid des Nutzers 2026-12-23), sobald ein Stand fertig und vom Nutzer in der Testversion ausprobiert ist und die Prüfungen auf dem Entwicklungszweig grün sind. Nie mit Force.
- Sobald ein Stand bereit für den Tag ist (auf "main", CI grün), dem Nutzer unaufgefordert die Release Notes geben: Tag und Titel `vX.Y.Z`, Text auf Englisch wie in Alarmageddon (`## X.Y.Z (Datum)`, Added/Changed/Fixed), dazu die Empfehlung Pre-release ja oder nein.

## Testversion (Entscheid des Nutzers 2026-12-29)

- `Diegofuego871/ha-vzug-panel-dev` ist die Testversion, die der Nutzer selbst installiert, nicht bei HACS eingereicht. Neues geht vom Entwicklungszweig zuerst dorthin (`git merge` in dessen "main"). Erst wenn der Nutzer es dort ausprobiert hat, kommt es hier auf "main".
- **GRUNDREGEL des Nutzers (2026-12-29): Die Erkennung der weggewischten Live-Aktivität auf dem iPhone (`live_tokens.py`) ist immer in der Testversion und nie hier, in der Version für HACS.** Darum nie etwas von dort hierher übernehmen. `tests/test_security.py` wacht in beiden Repositories darüber: hier schlägt er fehl, wenn sie da ist, dort, wenn sie fehlt.
- **Bestätigung bei jedem Push auf "main" und bei jedem Release, in beiden Repositories (Wunsch des Nutzers 2027-01-01):** dem Nutzer jedes einzelne Mal ausdrücklich beides schreiben: in der Testversion ist die Erkennung drin (weggewischt kommt nicht wieder), in der offiziellen ist sie nicht drin. Vorher nach `git fetch` prüfen: `bash tests/check_release.sh origin/main ohne` hier, `bash tests/check_release.sh origin/main mit` in der Testversion, nach dem Tag dasselbe mit dem Tag. Scheitert eine Kontrolle, nicht freigeben.

## Prüfen

```bash
python -m pyflakes custom_components/vzug_panel/*.py tests/*.py
python -m pytest -q -n auto
cd tests/panel && npm ci && node run.mjs
```
