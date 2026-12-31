# Konzept

Stand 2026-12-24. "Offen" heisst: der Nutzer hat noch nicht entschieden.

## Aufbau

V-ZUG Panel spricht selbst mit den Geräten, ohne andere Integration. Ein Konfigurationseintrag je Gerät; Panel, Laufverfolgung und Einstellungen teilen sich alle Einträge.

| Datei | Aufgabe |
|---|---|
| `api.py`, `discovery.py` | Client für die lokale Schnittstelle, Suche im Heimnetz |
| `config_flow.py` | Hinzufügen, Anmeldung, Neuanmeldung, neue Adresse |
| `coordinator.py` | Abfragerhythmus je Gerät, kurze Ausfälle überbrücken |
| `memory.py` | Letzter bekannter Stand je Gerät, damit es auch ausgeschaltet eingerichtet wird |
| `entity.py`, `sensor.py`, `binary_sensor.py`, `switch.py`, `number.py`, `select.py`, `button.py`, `update.py` | Alles, was das Gerät anbietet, als Entitäten |
| `devices.py` | Geräte und ihre Bereiche für den Rest der Integration |
| `tracker.py`, `visits.py` | Lauf je Maschine beurteilen, speichern, Ereignisse melden; Tür und Bewegung seit dem Ende |
| `settings.py` | Optionen und Routinen: Schema, eigener Speicher (kein Neuladen beim Speichern) |
| `log.py` | Protokoll je Maschine, ein Jahr lang |
| `unloading.py` | Erkennt für das Protokoll, wann ausgeräumt wurde |
| `notifier.py`, `texts.py` | Pushmeldung, Erinnerung, Ruhezeit, Live-Aktivität |
| `content.py` | Inhalt einer Pushmeldung in Routinen aus Text und Bausteinen |
| `routines.py`, `sounds.py`, `calls.py` | Schritte ausführen, Töne, Aufrufe mit Zeitlimit |
| `media_source.py` | Dieselben Töne als Medienquelle, für Medienplayer, die eine blosse Adresse ablehnen |
| `manager.py`, `websocket_api.py` | Stand für offene Panels, Befehle |
| `panel.py` | Seitenpanel und Karte anmelden, ihre Dateien ausliefern |

- **Entscheid des Nutzers (2026-12-23):** eigene Verbindung, unabhängig von anderen Integrationen. Lizenzhinweise zu übernommenem Code stehen nur in `THIRD-PARTY-LICENSES.txt`.
- **Nachteil:** Verbindungsprobleme müssen wir selbst lösen und Neuerungen der Geräte selbst nachführen.
- **Nicht beide zugleich auf Dauer:** die Geräte vertragen keine gleichzeitigen Anfragen.
- **Umstieg von 0.2:** beim Hinzufügen werden Einstellungen, Routinen, Name und Raum über die MAC vom Gerät der alten Integration übernommen. Der Eintrag aus 0.2 ohne Adresse hält das Panel offen und verschwindet mit dem ersten Gerät.
- **Nicht übernommen:** WLAN-Einrichtung über Bluetooth, Zonen von Backöfen, Kochfeldern und Kühlschränken, der Reparaturhinweis zu V-ZUG-Home.

## Abfrage

- Läuft das Gerät: alle 30 s. Im Standby: jede Minute nur die Meldungen (weckt das Gerät nicht), alle 5 Minuten der Status.
- Immer nur eine Anfrage je Gerät. Zwei Ausfälle in Folge werden überbrückt, beim dritten gilt es als nicht erreichbar.
- **Ausgeschaltet (Wunsch des Nutzers 2026-12-24):** Am Wandschalter aus ist der Normalfall. Antwortet das Gerät beim Einrichten nicht, richtet `Appliance.recall()` es aus dem Gedächtnis ein (`memory.py`, nach Eintrag, ohne Adresse, Anmeldung, MAC und Seriennummer). Solange es weg ist, fragt alle 30 s ein kurzer Versuch (3 s); antwortet es, werden Angaben, Einstellungen und Software neu gelesen (`_identify`, `async_load_rest`). Zähler und Meldung bleiben stehen (`lasting` in `sensor.py`), alles Bedienbare nicht. Ohne Gedächtnis gilt der Rhythmus von Home Assistant (bis 10 Minuten).
- Ein Programmende, das um weniger als 2 Minuten schwankt, bleibt stehen. Verbrauchswerte, die alle null sind, gelten als keine Daten.

- Einstellungen: stündlich, dazu beim Aufwachen und Einschlafen des Geräts. Software: alle 6 Stunden, während einer Aktualisierung alle 10 s.

## Alles über Entitäten

- **Entscheid des Nutzers (2026-12-23):** jede Einstellung, jeder Wert und jede Aktion des Geräts ist eine Entität. Das Fenster "Gerät" liest `hass.states` und ruft die Dienste der Entitäten auf; es hat keine eigenen Befehle. Was dort geht, geht auch in Automationen.
- Welche Einstellungen es gibt, sagt das Gerät. Unbekannte erscheinen von selbst mit dem Namen vom Gerät. Meldet es vorübergehend nichts, bleiben sie bestehen.
- **Kein Start aus der Ferne (Prüfung bei HACS 2026-12-29):** "Programm starten" ist seit 1.0.11 weg. Zurück darf es erst, wenn es an einem echten Gerät bestätigt ist, mit Modell, Firmware und Ergebnis in `docs/LEARNINGS.md`.
- **Bereiche:** Rahmen im Panel sind die Bereiche von Home Assistant, zuerst in der eigenen Reihenfolge (`areas` in `settings.py`, Wunsch des Nutzers 2026-12-27, gebaut wie im OpenPlantbook Panel), was darin fehlt, in jener von Home Assistant. Home Assistant selbst bleibt, wie es ist. Eigene Rahmen gibt es nicht. Ebenfalls gespeichert wird die Reihenfolge der Kacheln innerhalb eines Bereichs (`order`). Geordnet wird im Modus "Ordnen" mit dem Griff oder den Pfeiltasten; beim Ziehen eines Bereichs zeigt jeder nur seinen Namen, weil ganze Bereiche am Telefon höher als der Bildschirm sind. Ohne einen einzigen Bereich bleibt das Raster ohne Rahmen.

## Anmeldung und Sicherheit

| Weg | Schutz |
|---|---|
| Seitenpanel | jeder Benutzer; ohne Administratorrechte nur Kacheln und Protokoll, rein lesend |
| WebSocket-Befehle | nur Administratoren, je Befehl getestet. Ausnahmen: `subscribe` (für andere gekürzt durch `Manager.view()`) und `log` |
| Dateien des Panels | ohne Anmeldung, weil der Browser Module ohne Token lädt. Feste Namensliste, nur `*.js`, keine Daten |
| Töne | nur mit Anmeldung oder signierter Adresse, gültig bis 2 Minuten nach dem Ton; über die Mediathek signiert Home Assistant sie selbst, in der Regel für einen Tag. Feste Namensliste |
| Knöpfe in Pushmeldungen | nur vom Telefon eines Empfängers (`event.context.user_id`), bei einer Gruppe von jedem Benutzer mit angemeldetem Telefon |
| Aktionen in Routinen | feste Liste `ACTIONS` in `settings.py`, ohne Schlösser, Alarm und freie Dienste |
| Zugangsdaten der Geräte | nur im Konfigurationseintrag von Home Assistant (dort im Klartext, wie bei jeder Integration), nur für die Verbindung zum Gerät. Nie im Panel, in Zuständen, Fehlern oder im Log |
| Gerät ↔ Home Assistant | HTTP mit Digest-Anmeldung, falls gesetzt; unverschlüsselt, Schutz bietet nur das Heimnetz; bei https ohne Prüfung des Zertifikats. Weiterleitungen werden nicht befolgt, eine Antwort hat höchstens 1 MB und dauert höchstens 30 s |

Regeln:

- **Eigene Töne:** Vorhören mit Anmeldung. Ein Lautsprecher kann sich nicht anmelden und bekommt eine signierte Adresse (`async_sign_path`), die kurz nach dem Ende des Tons abläuft. Alarmageddon musste das nach der HACS-Prüfung nachrüsten (2.16.0). Lehnt er sie ab, spielt er denselben Ton aus der Mediathek (`media_source.py`): Diese Adresse signiert Home Assistant selbst, in der Regel für einen Tag. Für die mitgelieferten Töne genügt das, hochgeladene dürften diesen Weg nicht nehmen, sie verlangen eine kurz gültige Adresse.
- **Knöpfe in Pushmeldungen:** der Inhalt des Ereignisses ist fälschbar. Nur `event.context.user_id` zählt, und dieser Benutzer muss Empfänger sein. Ist eine Gruppe Empfänger, genügt ein Benutzer mit `mobile_app` (seit 1.0.14): ihre Mitglieder sind nicht auslesbar, und die Entität "Ausgeräumt" darf ohnehin jeder drücken.
- **Routinen:** sie führen beliebige Aktionen aus. Darum speichern und testen nur Administratoren.
- **Sperrbildschirm:** Push und Live-Aktivität zeigen dort Gerät und Programm. Live-Aktivität ist ab Werk aus.
- **Diagnose:** falls es sie gibt, mit Positivliste statt Schwärzen.
- **Dashboard-Karte (Entscheid 2026-12-23):** Jede Maschine gibt es auch als Karte im Dashboard. Die Karte (`panel/card.js`, für alle geladen über `add_extra_js_url`) ruft selbst keinen Befehl des Panels: sie liest den Sensor `card` und drückt den Knopf `unloaded`. `Manager.card()` gibt wie `Manager.view()` eine feste Auswahl dessen weiter, was die Kachel zeigt; Empfänger, Modell, Raum und Adresse gehören nicht dazu.
- **Tipp auf die Karte (Wunsch des Nutzers 2026-12-24):** Er öffnet das Protokoll, auf der Kachel im Panel wie auf der Dashboard-Karte. Dort lädt erst der Tipp `panel/window.js`; es ruft `subscribe` und `log`, die jeder Benutzer lesen darf. Das Zahnrad zu den Einstellungen erscheint nur Administratoren, jeden Befehl dahinter prüft der Server. Einen Knopf zum Fenster "Gerät" gibt es im Protokoll bewusst nicht.

## Laufverfolgung

- Ein Lauf (Start, Programm, "schon gemeldet") wird gespeichert und überlebt einen Neustart.
- "Nicht erreichbar" ist nie "fertig". Läuft → nicht erreichbar → fertig wird einmal gemeldet, mit Höchstalter.
- Nach einem Neustart wird nichts nachgemeldet, was schon gemeldet ist.
- **"Fertig" erkennen, in dieser Reihenfolge:**
  1. Neue Meldung des Geräts mit "beendet". Neu heisst: anderer `timestamp`. Der Text allein reicht nicht, er kann zweimal nacheinander gleich sein (Testdaten: "Programm Daunen dick beendet"). Sie wird auch im Standby jede Minute abgefragt, ohne die Maschine zu wecken. Erscheinen zwischen zwei Abfragen mehrere, zählen alle ab dem letzten Programmende, der Reihe nach (`_new_notes`); frühere Programme trägt das Protokoll nach.
  2. Status "Auflockern" (Knitterschutz).
  3. Rückfall: ein bestätigter Lauf geht in "standby" über und bleibt dort.
- Das gemeldete Programmende treibt nur den Countdown, nie die Fertig-Meldung.
- "Knitterschutz endet in 5 Minuten" ist kein Ende, aber ein guter eigener Auslöser.
- Einschränkung: die Texte kommen vom Gerät in dessen Sprache. Bekannt sind nur deutsche; für andere bleibt der Rückfall.
- Verzögerung: rund 30 bis 60 s über die Meldung. Ein von Hand gestarteter Lauf wird bis zu 5 Minuten später bemerkt.
- Abbruch: geht die Maschine mit mehr als 15 Minuten Restzeit in den Standby, wird nichts gemeldet.
- Neuere Geräte melden den Zustand des Programms; er kann nach dem Ende noch dastehen, darum belegt er keinen Lauf. "timed" (vorgewählter Start) verhindert einen, solange es dasteht. Misslingt die Abfrage des Zustands, bleibt der letzte stehen, höchstens zweimal nacheinander oder bis zum angesagten Beginn. War keiner bekannt (`UNREAD`), gilt noch nichts als gestartet. Nach drei Fehlern fragt sie alle 5 Minuten wieder, sonst gilt die Restzeit allein.
- **Falsche Uhr am Gerät (Entscheid des Nutzers 2026-12-24):** Erscheint eine Meldung während eines beobachteten Laufs und liegt ihr Zeitpunkt über eine Stunde daneben, gilt die Zeit von Home Assistant (`_corrected`). Kennung der Meldung (`note`) bleibt der Zeitpunkt des Geräts. Eine verspätete Meldung liegt nahe beim angesagten Ende und behält ihre Zeit. Nach einem Ausfall oder Neustart lässt es sich nicht unterscheiden: dann gilt weiter die Uhr des Geräts. Ebenso beim zweiten von zwei Programmen, zwischen denen keine Abfrage eine Pause sah: geht die Uhr nach, fehlt dessen Meldung.
- **Neue Adresse per DHCP:** Die MAC nennt der Rechner selbst, sie beweist nichts. Darum gilt die Adresse nur, wenn das Gerät unter der alten nicht mehr antwortet (`_still_there`). Ist es aus, lässt sich ein Fremder nicht erkennen.
- **Ein Zähler auf 0:** Fällt nur einer auf 0 oder fehlt er, bleibt sein letzter Stand (`counted`), ausser nach "Löschen".
- **Fremdes Gerät (Entscheid des Nutzers 2026-12-24):** `coordinator.py` vergleicht die MAC bei jedem Verbinden mit dem Eintrag, im Betrieb zeigt eine andere Nummer im Status (`Serial`, nur im Speicher) den Wechsel. Ein fremdes Gerät gilt sofort als "nicht erreichbar". Im Ruhezustand wird der Status nur alle 5 Minuten gelesen; so lange kann ein Tausch ohne Ausfall unbemerkt bleiben.
- **Offen:** echte Werte einer laufenden Maschine. Belegt sind bisher nur Antworten im Ruhezustand.

## Protokoll

- Je Gerät, höchstens ein Jahr und 5000 Einträge (`LOG_MOST`), in einer eigenen Datei (`log.py`). Quelle sind die Meldungen der Maschine ("beendet"), ergänzt mit Start und Verbrauch des beobachteten Laufs. Unbekanntes bleibt leer.
- Ein Beginn zählt nur, wenn er beobachtet wurde (`start_known`): nicht nach einem Neustart oder einem Ausfall mitten im Lauf. Jede Meldung gehört zu genau einem Eintrag (`note`). Verschwindet das Gerät bis lange nach dem Ende, steht der Lauf als abgebrochen am angesagten Ende (`lost`), bis die Meldung ihn berichtigt.
- Beim ersten Lesen kommen die rund zehn letzten Meldungen dazu, ohne Start.
- **Ausgeräumt nach (Wunsch des Nutzers 2026-12-27):** `unloading.py` erkennt es an Zeichen des Geräts und des Hauses, `emptied_by` sagt an welchem. Das früheste gilt, ausser ein späteres ist sicherer (`SURER` in `log.py`). Ohne gewählte Sensoren füllt es nur das Protokoll: ein Irrtum würde Erinnerungen und Routinen sonst still abstellen.
  - "Geweckt" (`Appliance.woken`): Der Status zeigt das Gerät wach, obwohl es schlief und unsere letzte weckende Anfrage über 2 Minuten zurückliegt. Zählt nur, wenn es sonst ruhig schläft (`CALM`), denn ob einzelne Modelle von selbst aufwachen, ist nicht belegt.
  - War der Beginn des nächsten Laufs nicht zu sehen, folgt er aus dessen Ende und der üblichen Dauer desselben Programms (Median).
  - **Ausräumen erkennen (Entscheid des Nutzers 2026-12-27, `kontakt-v2`, Variante A):** `detect` schaltet alles ab ausser dem Tipp. Sensoren aus `unloaded_by` zählen wie der Tipp (`Tracker.async_sensed`), Zeichen "sensor", unabhängig von `remind_unless`. Löst einer aus, bevor wir das Ende kennen, gilt er bis zwei Minuten zurück (`LATE` in `visits.py`), aber nicht vor dem Ende, das die Maschine meldet.
  - Sensoren wählt überall `panel/sensors.js`: hier nur das Gewählte, hinter dem Plus ein Fenster mit Suche und Filtern.
  - Die Tür des Geräts selbst meldet die Schnittstelle bei Waschmaschine, Tumbler und Geschirrspüler nicht. Genau würde es nur mit einem Türkontakt am Gerät.
- Lesen nur über `vzug_panel/log`, für jeden Benutzer. Ein Lauf bleibt bis zu seinem Ablauf; mit dem letzten Gerät verschwindet die ganze Datei.
- **Statistik (Entscheid 2026-12-23, Variante A):** `panel/stats.js` rechnet im Browser aus denselben Einträgen, ohne eigenen Befehl. Protokoll und Statistik zählen über `within()` dieselben Tage, in der Zeitzone des Profils. Abgebrochene Läufe zählen mit Strom und Wasser, nicht mit ihrer Dauer. Den Vergleich gibt es nur, wenn das Protokoll den ganzen Zeitraum davor kennt.

## Bedingungen

- **Entscheid des Nutzers (2026-12-23):** eine Routine soll bestimmen, ob die Meldung kommt. Hat eine eingeschaltete Routine "ist fertig" einen Schritt Pushmeldung oder Erinnern an ein Telefon, schickt die allgemeine Meldung diesem Telefon nichts mehr. Sind die Bedingungen nicht erfüllt, kommt dort nichts.
- **Inhalt der Fertig-Meldung (Entscheid des Nutzers 2026-12-23, `meldungstext-v1`, Variante B):** `push_details` je Gerät ist die Liste der gewählten Details, ihre Reihenfolge jene in der Meldung. Gilt auch für Routinen ohne eigenen Text. Ein fehlender Wert fällt weg: die Dauer ohne beobachteten Beginn, der Verbrauch ohne Meldung des Geräts zum Ende.
- **Gruppe "Wiederholen" (Entscheid des Nutzers 2026-12-23, `wiederholen-v1`, Variante A):** der erste Durchgang läuft immer, danach prüft sie nach jedem Abstand: noch dieselbe Wäsche (`_over`), Zeiträume (warten), übrige Bedingungen (enden). Keine Gruppe und kein "Erinnern" darin. Eine Pushmeldung ohne eigenen Text wird ab der ersten Wiederholung zur Erinnerung, und die allgemeine Erinnerung schweigt für diese Telefone.
- **"Nach X Minuten" (Wunsch des Nutzers 2026-12-23):** eine Bedingung, die den ganzen Lauf verschiebt: `_after` wartet bis Ende (während des Laufs: Start) plus X und prüft erst dann alle Bedingungen. Im Moment des Endes wäre "Niemand da seit dem Programmende" fast immer erfüllt. Ausgeräumt, pausiert, gelöscht oder ausgeschaltet beendet das Warten. Nicht in Gruppen: dort bestimmt der Abstand.
- **Neustart (Wunsch des Nutzers 2026-12-24):** `routines.py` speichert laufend, wo ein Ablauf steht (`STORE_RUNS`), und setzt ihn eine Minute nach dem Start fort. Ein Schritt, der etwas auslöst, gilt vor dem Ausführen als erledigt: lieber fällt einer aus, als dass er zweimal kommt. Überfälliges entfällt nach `MAX_AGE_MINUTES`; "Erinnern" und "Wiederholen" prüfen selbst, ob die Wäsche noch wartet. Geänderte Schritte (`_shape`) beenden den Ablauf. Probeläufe werden nicht gespeichert.
- **Anhalten (Entscheid des Nutzers 2026-12-24):** Pausieren, Ausschalten und Löschen beenden einen laufenden Ablauf sofort, auch die restlichen Schritte. Andere Änderungen lassen ihn mit dem alten Stand weiterlaufen. Ein Test hat einen eigenen Schlüssel und läuft neben dem echten Lauf.
- **Während des Starts (Entscheid des Nutzers 2026-12-24):** Bis eine Minute nach dem Start von Home Assistant (`Routines._ready`) werden Routinen nur vorgemerkt (`checked: False`) und ihre Bedingungen erst danach geprüft. Allgemeine Meldung und Erinnerungen warten ebenso. Die Live-Aktivität wartet nicht.
- **Ablauf (Entscheid 2026-12-23, `ablauf-v1`, Variante A):** `plan()` in `panel/flow.js` rechnet die Regeln aus `routines.py` für eine angenommene Uhrzeit nach, nur zum Lesen und ohne Befehl. `tests/test_flow.py` lässt dieselben Routinen wirklich laufen und vergleicht jede Uhrzeit: Wer eine Regel ändert, ändert beide Stellen. Ob eine Bedingung zutrifft, sagt die Ansicht nicht voraus, sie nennt nur, was geprüft wird.
- **Gesamter Ablauf (Wunsch des Nutzers 2026-12-23):** `panel/flow-all.js` legt alle Routinen eines Geräts und seine Meldungen auf einen Zeitstrahl. `messages()` rechnet dafür `notifier.py` nach (Ruhezeit, Erinnerungen, Telefone, für die eine Routine entscheidet), ebenfalls gegen den wirklichen Lauf geprüft. Die Live-Aktivität ist nicht dabei. Dass eine Routine die Standardmeldung ersetzt, auch wenn ihre Bedingungen nicht zutreffen, bleibt so (Entscheid 2026-12-23); Liste, Auge, Gesamtansicht und der Reiter "Meldungen" sagen es (`replaced()` in `flow.js`). Gerechnet wird mit dem Entwurf der Einstellungen, Start und Ende des Knitterschutzes sind änderbare Annahmen.
- **Inhalt der Meldungen in Routinen (Entscheid "Baukasten A", 2026-12-23):** Jeder Schritt "Pushmeldung" und "Erinnern" hat `content`: eine Liste aus Text und Bausteinen, leer heisst Automatik. `content.py` setzt die Werte beim Senden ein, `panel/content.js` rechnet für die Vorschau dasselbe (geprüft in `tests/test_content.py`). Das Textfeld ist ein `contenteditable` im Shadow DOM; Cursor, Zeilenumbruch und Rücktaste an Bausteinen steuern wir selbst, weil Browser sich dort unterscheiden. `message` aus Versionen bis 0.10.1 wird beim Laden übernommen. Bausteine lassen sich ziehen (`move()` nimmt Komma und Abstand mit); ein markierter bestimmt die Stelle für neue (Wünsche des Nutzers, 2026-12-24).
- **Routine duplizieren (Wunsch des Nutzers, 2026-12-24):** für dasselbe Gerät (Vorgabe) oder ein anderes, immer zuerst ausgeschaltet. Der Gerätename im Titel geht mit, und steht das neue Gerät in der Routine unter "Restlaufzeit anderer Geräte", tritt das bisherige an seine Stelle.
- **"Zustand" seit dem Programmende (Wunsch des Nutzers 2026-12-23):** `since` vergleicht `last_changed` mit dem Ende, während des Laufs mit dem Start. Anders als bei "Niemand da" beginnt das nach einem Neustart oder Ausfall der Entität neu.
- **Fenster eines Geräts (Entscheid des Nutzers 2026-12-23, `fenster-v1`):** Verlauf wie die Kachel über `look` in `openDialog`. Die Reiter stehen über dem Inhalt statt darin zu kleben, denn auf einem Verlauf gibt es keine passende Deckfarbe.
- **"Niemand da":** mit 0 Minuten zählt `seen` seit dem Ende (während des Laufs: seit dem Start), sonst die letzte selbst beobachtete Regung. Nicht `last_changed`: das beginnt nach jedem Neustart und Ausfall des Melders neu. Bewegung, die gerade anhält, zählt; eine offene Tür nicht. Ein ausgefallener Melder zählt als ruhig, damit eine leere Batterie die Erinnerung nicht stumm schaltet.
- **Zeiten frei wählbar (Entscheid des Nutzers 2026-12-23):** keine festen Auswahlen für Dauern. Überall ein Zahlenfeld mit `minuteStepper` (ui.js) und `MINUTES` (settings.py), 1 bis 720 Minuten; länger wartet nichts, weil ein Gerät nach 12 Stunden als ausgeräumt gilt. Der Takt in `tracker.py` ist darum 10 Sekunden.
- **Zeit je Schritt:** eigene Stunden (`hours`) an jedem Schritt ausser "Warten". Ausserhalb wird nur dieser übersprungen. "Erinnern" wartet stattdessen bis zum nächsten Beginn.
- Erinnerungen enden, wenn seit dem Programmende ein gewählter Türkontakt oder Bewegungsmelder auslöst. Es zählt nur der Wechsel zwischen zwei bekannten Zuständen; die Rückkehr nach einem Ausfall zählt nicht.

## Panel

- **Zwei Fenster (Entscheid des Nutzers 2026-12-24):** `save_device` bekommt mit `base` den Stand, von dem das Fenster ausging. Gilt inzwischen ein anderer, kommt "conflict"; nochmals speichern überschreibt bewusst.
- **Live-Aktivität gestalten (Entscheid des Nutzers 2026-12-27, `live-v2`, Variante B):** `live_side`, `live_line`, `live_bar`, `live_back` (solange es läuft) und `live_back_done` (nach dem Ende) je Gerät. `panel/live.js` zeichnet als Vorschau, was die Apps aus `live_payload` machen, auch wo sie sich nicht an die Wahl halten: Wer dort etwas ändert, ändert beides. "Programm und Restzeit" (`left`) und "Programm" (`program`) seit 1.0.13 (Entscheid 2026-12-31, `live-v3`, Variante C).
- **Anzeigename:** eigene Einstellung (`name`), nur für Panel, Meldungen und Protokoll. Das Panel bekommt dazu `ha_name`; Home Assistant wird nie umbenannt.
- **Einstellungen (Wunsch des Nutzers, 2026-12-23):** Vorschau nur unter "Anzeige", zuunterst. Die Leiste der Reiter steht fest über dem Inhalt, links, höchstens 540 px breit.

`panel_custom` mit `embed_iframe=True` und `handle_safe_area=True`, wie Alarmageddon ab 2.0.0. Es ist nicht das eingebaute iframe-Panel, Home Assistant bettet das Element aber technisch in ein iframe ein. Ganz ohne iframe ginge `embed_iframe=False`; laut Alarmageddon scheiterten solche Varianten an Kopfzeile, Scrollen und Safe Area. **Offen.**
