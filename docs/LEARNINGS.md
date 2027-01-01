# Von Anfang an besser machen

Quellen: Code und Dokumente von Alarmageddon, Device Panel und UniFi Dynamic. Dazu alle GitHub-Issues dieser Projekte (Alarmageddon 1, Device Panel 9, UniFi Dynamic 0) und Berichte von Nutzern zu V-ZUG-Geräten, gelesen am 2026-12-23.

## Server

- Jeder Dienstaufruf hat ein Zeitlimit, jeder Schritt einen eigenen `try`: ein toter Lautsprecher hält sonst alles an.
- Auslösen nur beim Übergang zwischen zwei bekannten Zuständen. Rückkehr aus `unavailable` und Neustart lösen nie aus.
- `last_changed` überlebt keinen Neustart: Startzeit selbst speichern.
- Timer mit `@callback`, nie mit `lambda`: die läuft in einem Thread.
- `async_delay_save` verschiebt seine Frist bei jedem Aufruf: Merker verwenden, sonst wird bei häufigen Änderungen nie gespeichert.
- Routinen in einem `Store`, nicht in den Optionen: sonst lädt jede Änderung die Integration neu und bricht laufende Abläufe ab.
- Gleichzeitiges Speichern mit Revisionsnummer erkennen, sonst gewinnt still der letzte.
- Anhören im Browser: mit `hass.fetchWithAuth` holen und vorausladen, dann direkt im Klick `play()`. Das iPhone sperrt Töne, die erst nach einem Laden starten. Dessen Lautstärke lässt sich im Browser nicht stellen, darum gilt dort die des Geräts.
- Lautstärke im `finally` zurückstellen. Enden zwei Maschinen zugleich, braucht jeder Lautsprecher eine Warteschlange. Der Zustand in Home Assistant hinkt nach: ein zweiter Ton direkt danach merkt sich sonst die Lautstärke des ersten. Ausgeschaltete nennen ihre Lautstärke oft nicht.

## Prüfung bei HACS

Was die Prüfer bei der Aufnahme unserer Integrationen beanstandet haben. Jeder Punkt hat hier einen Test in `tests/test_security.py`.

| Projekt | Beanstandung | Hier |
|---|---|---|
| Alarmageddon 2.16.0 | Hochgeladene Töne liessen sich ohne Anmeldung herunterladen | Jeder Ton, auch die mitgelieferten, nur mit Anmeldung oder signierter, kurz gültiger Adresse; nur über die Mediathek signiert Home Assistant selbst, in der Regel für einen Tag |
| Alarmageddon 2.16.0 | Suche nach Dateien und Programmen im Event-Loop | Dateien nur über `async_add_executor_job` |
| Device Panel 2.112.1 | Zugriff auf Interna von HACS (`hass.data["hacs"]`), im Browser auf dessen Befehle | Andere Integrationen nur über Zustände, Dienste und Verzeichnisse. Ohne Ausnahme |
| V-ZUG Panel 1.0.10 (2026-12-29) | `live_tokens.py` las die Push-Kennungen aller Telefone aus `hass.data["mobile_app"]` | Entfernt. Auf dem iPhone bleibt das Wegwischen unbemerkt, bis Home Assistant dafür ein Ereignis sendet |
| V-ZUG Panel 1.0.10 (2026-12-29) | "Programm starten" sandte einen Befehl, den die App von V-ZUG nicht kennt und den nie ein Gerät bestätigt hat | Entfernt. Was ein Gerät in Bewegung setzt, nur nach einem Versuch am echten Gerät |
| UniFi Dynamic, Device Panel 2.100.0 | Entitäten einer anderen Integration aktiviert, deaktiviert und geschaltet | Von sich aus nie. Schalten nur in Routinen, was der Nutzer dort selbst auswählt |

Bilder waren kein Punkt der Prüfung: die Grundrisse in Alarmageddon verlangten von Anfang an eine Anmeldung. Hier gibt es keine eigenen Bilder. Kommen welche dazu, etwa in Pushmeldungen, gilt dieselbe Regel wie für Töne.

## Meldungen

- Live-Aktivität und Fertig-Meldung getrennt: eigener Schalter, eigene Kennung (`tag`).
- Live-Updates nur bei Änderung und gedrosselt, der Countdown läuft auf dem Telefon.
- Auf dem iPhone (Quelltext der App 2026.12.0) verdeckt der Countdown den Text der Live-Aktivität. Frei bleibt der Platz oben rechts (`critical_text`): Seit App 2026.8 hat er Vorrang vor den Prozenten. Die Dokumentation der App sagt noch das Gegenteil.
- iPhone (Quelltext der App, 2026-12-27): Zum Countdown gehört immer ein Balken, ohne `progress` ein eigener, der sich leert. `progress_bar_direction: decreasing` kehrt nur den Balken um, nicht die Prozentzahl. Ohne `background_color` ist die Karte durchsichtig, die Textfarbe folgt sonst von selbst der Helligkeit. Android kennt diese drei Felder nicht.
- `clear_notification` wirkt auf iOS nicht zuverlässig: zuerst still ersetzen.
- Farbe und Symbol: Die Apps zeichnen und färben nur Symbole aus Material Design Icons (`notification_icon`, `notification_icon_color`, `color`). Ein eigenes Bild ginge nur über eine Adresse ohne Anmeldung.
- Wegwischen: Android sendet `mobile_app_notification_cleared` mit `tag`, gemerkt wird es je Telefon und Lauf. Vom iPhone erfährt Home Assistant 2026.12.1 es zwar (Webhook `live_activity_dismissed`), löscht aber nur still den Token und sendet kein Ereignis; jede weitere Aktualisierung startet die Aktivität neu. Bis 1.0.10 lasen wir das aus den internen Daten von `mobile_app`, HACS hat es beanstandet. Auf `mobile_app_live_activity_dismissed` hören wir schon: der offene PR [home-assistant/core#183255](https://github.com/home-assistant/core/pull/183255) sendet es mit `tag`, `device_id` und dem Benutzer im Kontext, das passt ohne Änderung hier (Quelltext verglichen am 2026-12-29).
- Android-Kanäle (Issue #1, 2027-01-01, am Quelltext der App geprüft): `channel` legt den Kanal an, ohne ihn gilt "Allgemein". Getrennt für Meldung und Live-Aktivität, sonst macht ein stummer Kanal beide stumm. `importance`, Farbe und Vibration gelten nur beim ersten Anlegen. Kein `group` für die Live-Aktivität: die App zeigte dazu eine zweite, zusammenfassende Meldung an. Das iPhone kennt `channel` nicht.
- Notify-Gruppen: die Mitglieder sind nicht auslesbar. Wischt jemand daraus, ruht die ganze Gruppe; bis 1.0.15 blieb die Anzeige dann bei den anderen bis zu vier Stunden mit altem Balken und "0:00" stehen (Bildschirmfoto 2027-01-01, so nachgestellt, Ursache beim Nutzer nicht bestätigt); Knöpfe in Pushmeldungen wirkten bis 1.0.13 nur für einzeln gewählte Telefone. Der Nutzer meldete, dass "Ausgeräumt" nichts bewirkt (2026-12-31), mit einer Gruppe nachgestellt: eine Grenze, die nur im Handbuch steht, wirkt wie ein Fehler.
- Auf dem iPhone des Nutzers läuft die Live-Aktivität mit Countdown und Balken (Bildschirmfoto 2026-12-26). Nie auf echten Telefonen geprüft: Android und Gruppen.

## Panel

- Trommel-Animation: jedes Ersetzen von `innerHTML` startet sie neu. SVG stehen lassen, nur Texte und Klassen ändern.
- `hass` kommt ständig: Setter billig halten, nur bei geänderter Signatur zeichnen.
- Home Assistant setzt Eigenschaften oft vor dem Ende des `await` im Einstieg: `connectedCallback` muss sie nachholen (hier am 2026-12-23 nachgestellt, das Panel blieb leer).
- `append` macht aus einer verschachtelten Liste still Text ("[object HTMLInputElement]"). So war das Zeitfenster in 0.3.0 nicht verstellbar, und kein Test hatte es geöffnet. `h()` löst jetzt jede Tiefe auf, die Bildprüfungen suchen nach "[object".
- Reiterleiste: Werte und Gesten von `seg.js` aus Alarmageddon (0.46 s, `cubic-bezier(.3, 1.35, .5, 1)`, Ziehen nur mit Finger oder Stift). Ein Fehler dort oder hier betrifft beide.
- Lange Auswahl (ab neun): Gewähltes steht fest über der rollenden Liste, sonst verschwindet es.
- Tests messen Platz in `em`, nicht den Umbruch: jeder Rechner hat eine andere Schrift (die CI war deshalb rot).
- Sehr breite Bildschirme: Inhalt höchstens 1680 px und mittig (`--vz-px`), wie Alarmageddon.
- Entwürfe nie still verwerfen. Während einer Geste oder Eingabe nichts neu aufbauen.
- Runde Knöpfe 44 px mit 28 px Abstand (`--vz-gap`), überall gleich, auch auf schmalen Kacheln (Wunsch des Nutzers 2026-12-24). Der Fokus beginnt in Fenstern beim Titel, nicht auf einem Knopf: iPhones zeichnen sonst einen Rahmen darum.
- Kopf jedes Fensters deckungsgleich: Der Test in `log-e2e.mjs` vergleicht die Orte auf allen Breiten, auch auf dem Telefon. Nur Abstände zu messen, reichte nicht.
- Auswahlfelder (`<select>`) immer mit `appearance: none` und eigenem Pfeil: Das iPhone zeichnet sie sonst selbst und beachtet `min-height` nicht (28 statt 44 px). Chromium zeigt diesen Fehler nicht.
- Schalter links vom Text, ein Bestätigungsdialog für jedes Löschen.

## Home Assistant 2026.12

- Ein Sensor der Klasse `enum` belegt das Attribut `options` selbst und zeigt es auch, wenn er nicht verfügbar ist. Eigene Attribute anders nennen.
- Kartenauswahl: Sie baut die Karte aus `{type: "custom:<Eintrag>", ...getStubConfig()}`. Ein Eintrag je Maschine geht über einen eigenen Typ, dessen Vorgabe `type` überschreibt; gespeichert wird so immer derselbe Typ. Die Liste `window.customCards` nie ersetzen, nur ändern.
- Ein Gerät gehört genau einem Konfigurationseintrag. Zwei Integrationen teilen sich kein Gerät mehr, auch nicht bei gleicher MAC: beim Umstieg selbst übernehmen.
- `httpx2` schreibt jede Adresse auf Stufe INFO ins Log. Home Assistant stellt es beim Start auf WARNING.

## Tests

- `habluetooth` muss zur Version in `package_constraints.txt` passen, sonst bricht jeder Test ab.
- `pytest-homeassistant` statt `pytest-homeassistant-custom-component`; die Versionsnummer ist die von Home Assistant.
- `..` in einer Adresse beantwortet Home Assistant selbst mit 400, bevor die View sie sieht.
- WebKit, also jedes iPhone, behält in einem Raster mit selbst entstandenen Zeilen aus `<button>` die Höhe aus einem schmalen Zwischenschritt, etwa beim Drehen. Chromium zeigt es nicht. Abhilfe: `grid-auto-rows: max-content`. Nachstellen lässt es sich mit WebKitGTK (`webkit2gtk-driver`, `xvfb`) und zufälligen Fensterbreiten.
- Zeilen erst lesen, wenn das Fenster da ist (`waitFor`): `evaluateAll` wartet nicht und scheitert sonst zufällig.
- Zwei Seiten nie mit eigenen Uhrzeiten vergleichen: Wechselt zwischen dem Öffnen die Minute, scheitert der Test zufällig. Beiden dieselben Daten geben.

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

## Aus Berichten zu V-ZUG-Geräten

| Befund | Folge |
|---|---|
| `program` wechselte im Standby alle 30 s zwischen "standby" und "active". Das Flattern gilt als behoben, aber fehlende Daten ergeben im Code weiterhin "active" | "active" allein ist kein Beweis für einen Lauf |
| `program_end` kam einige Minuten vor dem wirklichen Ende | Restzeit 0 heisst "gleich fertig", nicht "fertig" |
| 19 Sekunden nach "Programm … beendet" folgte "Glanzmittel nachfüllen!" (Aufzeichnung einer AdoraDish V6000) | Alle neuen Meldungen beurteilen, nicht nur die neuste |
| Knitterschutz erschien im Status als "Auflockern" (AdoraWash V4000) | Eigene Phase, nicht mehr "läuft" |
| Entitäten fielen zeitweise auf `unknown`, Energiewerte auf 0 | `unknown` und `unavailable` sind "keine Daten" |
| Schweizer Waschküche: Maschine am Wandschalter aus, stundenlang nicht im Netz. Start von Home Assistant 26 bis 55 s verzögert | "Ausgeschaltet" ist normal, kein Fehler. Entitäten können erst nach dem Start erscheinen. Beim Start nur ein kurzer Versuch (`START_CONNECT`), den nächsten macht Home Assistant gleich danach, weitere in wachsenden Abständen bis 10 Minuten. Ein Gerät, das die Verbindung annimmt, aber nie antwortet, hält den Start weiterhin bis 20 s auf |
| Sensor "Errors" meldet interne Fehler, obwohl das Gerät keine anzeigt. Offen | Keine Fehler-Pushmeldung ab Werk, bis das behoben ist |
| Status eines Tumblers (AdoraDry V4000) enthielt U+E301: ein Symbol, das vermutlich nur die Schrift des Geräts kennt, sonst ein Viereck | Jeder angezeigte Text eines Geräts läuft durch `clean` oder `clean_lines` (`api.py`) |
| Programmwahl und Start werden vom Gerät abgelehnt. Offen | Kein Knopf "Programm starten" (seit 1.0.11) |

## Aus der eigenen Arbeit

- Zeigt ein Bild mehrere Varianten, steht der Name der Variante im Bild selbst: der Nutzer sieht auf dem Telefon nur das Bild.
- `backdrop-filter` über das ganze Fenster lässt in Chromium bei doppelter Auflösung den rechten und unteren Rand scharf. Stattdessen den Inhalt mit `filter: blur()` mattieren (`panel/egg.js`).
- Textfeld mit Bausteinen (`contenteditable` im Shadow DOM, `panel/content.js`): `execCommand("insertHTML")` meldet dort `false`, obwohl es einfügt. Den Cursor liefert `getComposedRanges()`, gesetzt wird er mit `setBaseAndExtent()`. Chromium macht aus Enter neue `<div>` und löscht mit der Rücktaste an einer Zeilengrenze den Baustein daneben mit. Darum beides selbst behandeln.
- Ziehen in diesem Textfeld: Der gezogene Baustein bleibt bis zum Loslassen im Dokument an seinem Platz, sonst endet das Ziehen mit dem Finger. Ein Abbild in der obersten Ebene folgt dem Zeiger, leicht darüber, damit der Strich an der Einfügestelle sichtbar bleibt. Tests messen Positionen erst nach der Öffnungsanimation des Fensters.
- pyatv 0.18.0 (AirPlay) verklemmt sich bei Tönen über eine Adresse, sobald die Datei seinen Puffer von 64 KB fast füllt (ab etwa 56 KB): 10 s Stille, oder "failed to init decoder". Nachgemessen mit WAV und MP3; als lokale Datei geht jede Grösse. Darum MP3 unter 50 KB (`docs/brand/make_sounds.py`). Auf dem HomeView des Nutzers bestätigt (2026-12-24). `play_media` antwortet dort erst nach dem Ton
- Ein Dienstaufruf für mehrere Entitäten wirft den Fehler der ersten, die ablehnt, auch wenn die übrigen mitmachen. Darum bekommt jeder Medienplayer den Ton einzeln. Und ein Protokolleintrag nur mit der Art des Fehlers hilft niemandem: Grund und Entität gehören dazu, Adressen heraus (`calls.py`).
- `ConfigEntryNotReady` wartet zwischen den Versuchen bis 10 Minuten. Für Geräte, die oft aus sind, darum einrichten statt ablehnen und selbst nachsehen (`Appliance.recall()`).
- Beim Beenden entlädt Home Assistant keine Einträge. Was noch in eine Datei soll, bei `EVENT_HOMEASSISTANT_STOP` mit `async_delay_save` vormerken. Beim Entladen dagegen sofort speichern, sonst entsteht die Datei nach dem Entfernen neu.
- Ein Regler (`<input type="range">`) meldet "change" erst nach dem Loslassen und nur, wenn sich der Wert seit dem Anfassen geändert hat. Setzt der Code ihn dazwischen zurück, kommt nichts. Darum liest ihn niemand nach, solange ihn ein Zeiger hält (`panel/device-dialog.js`).
- Tests, die ein Textfeld in einem Zug füllen (`fill`), sehen Fehler nicht, die erst beim zweiten Zeichen kommen: Zeichen für Zeichen tippen.
