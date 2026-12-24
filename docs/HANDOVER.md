# Stand

2026-12-24, Version 0.13.1 (Durchsicht von 0.13.0: kleine Fehler, Grenzen für Antworten der Geräte, weniger Last), bereit für den Tag. Zuletzt getaggt: v0.13.0 (8c01d7a). Der Ton spielt seit den kleinen MP3 (0.12.2) auch auf dem HomeView des Nutzers, von ihm bestätigt. Neu in 0.11.0: Inhalt der Meldungen in Routinen aus Bausteinen (`content.py`, `panel/content.js`); auf dem iPhone noch zu prüfen, vor allem Cursor, Tastatur und Ziehen. Keinen eigenen Tag haben 0.1.0, 0.2.1, 0.5.0, 0.11.1 und 0.12.4; 0.2.1 und 0.11.1 stehen auch nicht im CHANGELOG.

**Fertig:** eigene Verbindung zu den Geräten (Suche, Adresse, Anmeldung, Sensoren, Übernahme aus 0.2), Routinen direkt in den Einstellungen des Geräts, Routine entscheidet über die Meldung, Erinnerung endet nach Tür oder Bewegung, neues Icon, alle Einstellungen des Geräts als Entitäten mit eigenem Fenster, Kacheln nach Bereichen gerahmt und darin zu ordnen. Neu in 0.4.0: Protokoll, Restlaufzeit anderer Geräte, Anzeigename, Farbe und Symbol bis in die Meldung, Test der Live-Aktivität, Zeit je Schritt, Breite höchstens 1680 px. Neu in 0.5.0: Gruppen für die Live-Aktivität, Anzahl der Erinnerungen, Töne anhören, Lautstärke als Zahl, zehn Fehler aus einer Durchsicht behoben (vor allem doppelte Läufe und falsche Dauer im Protokoll). Neu in 0.6.0: Gruppe "Wiederholen", Bedingung "Niemand da", Dauer bei "Zustand", alle Dauern frei ab 1 Minute, Wegwischen auf dem iPhone erkannt, Inhalt der Fertig-Meldung wählbar. Neu in 0.7.0: Fenster grösser und im Farbverlauf des Geräts, Bedingung "Nach X Minuten". Neu in 0.8.0: Filter in der Auswahl von Entitäten, "Zustand" seit dem Programmende. README mit Geräteliste: die Antworten von AdoraDish V6000, AdoraWash V6000, Adora SLQ, Adora TSLQ und CombairSteamer V6000 liefen am 2026-12-23 fehlerfrei durch die Integration (Aufzeichnungen, nicht im Repository). Neu in 0.9.0: Panel für alle Benutzer (ohne Administratorrechte rein lesend), Dashboard-Karte je Gerät, Gerät in der Liste aller Routinen, Ablauf einer Routine als Zeitstrahl (`panel/flow.js`), Statistik über dem Protokoll (`panel/stats.js`). Neu in 0.10.0: gesamter Ablauf aller Routinen und Meldungen (`panel/flow-all.js`), Knöpfe schmaler Kacheln unter dem Namen.

**Im echten Home Assistant gesehen (Bilder des Nutzers, 2026-12-23, Version 0.2.0 und 0.3.0):** Panel und Einstellungen öffnen sich; bei einer AdoraWash V4000 werden Programm, Ende und Verbrauch aus der Meldung gelesen. Mit 0.3.0 und der eigenen Verbindung zeigen eine AdoraWash V2000 und eine AdoraDry V4000 letztes Programm, Ende und Verbrauch.

**Nicht geprüft:** Dashboard-Karte im echten Home Assistant (Kartenauswahl am Quelltext von 2026.12.1 nachgelesen), Einstellungen schreiben, Programm senden, Software installieren, Suche im echten Heimnetz, ein laufendes Programm, Pushmeldung und Live-Aktivität auf Telefonen, Ton auf anderen Medienplayern als dem HomeView.

**README:** kurz und frech, Kopf wie bei Alarmageddon, Einzelheiten in `docs/MANUAL.md` und `docs/MANUAL.de.md`. Bilder erzeugt `docs/brand/make_images.mjs`. Den Zähler "active installs" (`badges/installs.json`) führt `badge-installs.yml` direkt auf "main" nach: vor dem Pushen `git fetch` und "main" in den Zweig holen. `docs/images/panel.png`, `routine.png` und `gruppe.png` braucht nur noch das README von v0.12.2 und älter (HACS zeigt das der Version). **Offen:** jetzt löschen, oder behalten, bis kaum mehr jemand diese Versionen benutzt? Ohne sie fehlen dort die Bilder. Steht die Integration im Marketplace, wird das Abzeichen "Integration Custom" zu "Marketplace Default" und Schritt 1 kürzer.

**HACS-Marketplace:** Den Antrag auf Aufnahme hat der Nutzer gestellt (gemeldet am 2026-12-24), er ist noch nicht angenommen. Bis dahin auf "main" nur fertige, grüne Stände. Beanstandungen in `docs/LEARNINGS.md` ("Prüfung bei HACS") nachtragen; am ehesten fällt `live_tokens.py` auf. Nach der Annahme: Abzeichen und Schritt 1 im README anpassen, beide Sprachen.

**Nächste Schritte**

1. Test der Live-Aktivität und "Test senden" auf einem Telefon: Farbe und Symbol
2. Einen ganzen Waschgang und einen Trockengang beobachten
3. Eine harmlose Einstellung ändern (etwa Helligkeit) und am Gerät nachsehen
4. Entscheide aus [CONCEPT.md](CONCEPT.md) ("Offen") einholen

**Aus der Durchsicht offen, der Nutzer entscheidet (Verhalten ändert sich):**

- Unter der gespeicherten Adresse antwortet ein anderes V-ZUG-Gerät: heute werden dessen Werte übernommen
- Pausieren, Ausschalten oder Löschen einer Routine hält einen laufenden Ablauf nicht an; ein Testlauf bricht den echten Lauf derselben Routine ab
- Ende eines Programms, während Home Assistant startet: Bedingungen werden geprüft, bevor Melder und Personen da sind
- Falsche Uhr am Gerät: keine Fertig-Meldung, falsche Dauer
- Zwei Fenster ändern dieselben Geräteeinstellungen: das letzte Speichern gilt, ohne Hinweis
- Meldungstexte der Geräte in anderen Sprachen als Deutsch: es fehlen Aufzeichnungen
- Netzsuche nur im eigenen Subnetz; Wegwischen einer Live-Aktivität in Gruppen durch Nicht-Empfänger; Bedienung der Entitäten durch Benutzer ohne Administratorrechte
