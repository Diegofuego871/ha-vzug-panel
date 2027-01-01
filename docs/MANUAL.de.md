# V-ZUG Panel: Handbuch

[English](MANUAL.md) · **Deutsch** · [Zurück zum README](../README.de.md)

Alles, was das README kurz hält. Stand Version 1.0.5.

## Unterstützte Geräte

| Gerät | Modelle | Geprüft |
|---|---|---|
| Waschmaschine | AdoraWash V2000, V4000, V6000 und ältere Adora SLQ | V2000 am echten Gerät, V6000 und SLQ mit Aufzeichnung |
| Tumbler | AdoraDry V2000, V4000, V6000 und ältere Adora TSLQ | V4000 am echten Gerät, TSLQ mit Aufzeichnung |
| Geschirrspüler | AdoraDish V2000, V4000, V6000 | V6000 mit Aufzeichnung |
| Backofen und Steamer | Combair V4000, V6000; CombairSteamer V6000; CombiSteamer V6000; CombiSteam HSL, MSLQ, XSL | CombairSteamer V6000 mit Aufzeichnung |
| Kochfeld | CookTop V6000 | noch nicht |
| Kühlschrank | CombiCooler V4000, Cooler V2000 | noch nicht |
| Weinkühler | WineCooler V4000 | noch nicht |

"Mit Aufzeichnung" heisst: mit gespeicherten Antworten eines echten Geräts. Andere Modelle mit V-ZUG-Home sprechen dieselbe Sprache und lassen sich hinzufügen. Wie gut deines funktioniert, gehört in ein [Issue](https://github.com/Diegofuego871/ha-vzug-panel/issues).

Was ein Gerät kann, hängt von seiner Art ab:

- **Waschmaschine, Tumbler, Geschirrspüler:** alle Funktionen dieser Seite
- **Backofen und Steamer:** Kachel, Meldungen, Routinen und Protokoll, sobald das Gerät eine Restzeit meldet, dazu Verbrauch und Software. Temperaturen, Garraum und Licht gibt es nicht
- **Kochfeld, Kühlschrank, Weinkühler:** Status, Meldungen des Geräts, Einstellungen und Software. Kochzonen, Temperaturen und Türen gibt es nicht. Ohne Programm gibt es auch kein "Fertig"

## Funktionen

### Panel

- **Dashboard-Karten:** je Gerät eine Karte wie die Kachel im Panel, für jeden Benutzer
- **Kacheln:** Programm, Restzeit, Fortschritt als Ring und eine Trommel, die sich dreht, solange die Maschine läuft. Gruppiert nach den Bereichen von Home Assistant. Die Kacheln darin und ganze Bereiche ordnest du durch Ziehen
- **Aussehen:** Name, Farbe und Symbol je Gerät. Der Name in Home Assistant bleibt unverändert
- **Gerät:** alles, was das Gerät anbietet, etwa Kindersicherung, Helligkeit, Verbrauch und Aktualisierungen seiner Software
- **Protokoll:** jedes Programm des letzten Jahres mit Dauer, Strom und Wasser, zum Suchen, Filtern und Sortieren
- **Statistik:** Läufe, Strom, Wasser und Dauer als Balken, von 1 Tag bis 1 Jahr, mit dem Vergleich zum Zeitraum davor

### Meldungen

- **Pushmeldung:** wenn die Maschine fertig ist, mit den Knöpfen "Ausgeräumt" und "Später erinnern", in der Farbe und mit dem Symbol des Geräts. Programm, Dauer, Uhrzeit des Endes, Strom und Wasser sind einzeln wählbar, auch ihre Reihenfolge. Auf Wunsch mit Ruhezeit und der Restlaufzeit anderer Geräte
- **Erinnerung:** so oft und in dem Abstand, den du eingibst. Türkontakte und Bewegungsmelder beenden sie, sobald jemand da war
- **Live-Aktivität:** Restzeit und voraussichtliches Ende auf dem Sperrbildschirm von iPhone (für das Ende Companion App ab 2026.8) und Android. Was wo steht, wählst du in der Vorschau: Stelle antippen, dann Endzeit, Prozent, Programm, Balken oder Hintergrund bestimmen. Auf Android bleibt sie nach dem Wegwischen bis zum nächsten Programm weg. Ab Werk aus, mit einem Test von 30 Sekunden

### Routinen

Eine Routine beginnt, wenn eine Maschine fertig ist, bald fertig ist, startet oder der Knitterschutz endet. Danach laufen ihre Schritte von oben nach unten. Das Auge neben einer Routine zeigt, zu welcher Uhrzeit jeder Schritt geschieht, was davor geprüft wird und was entfällt. Das doppelte Auge oben in den Einstellungen zeigt dasselbe für alle Routinen und Meldungen des Geräts zusammen.

Der Inhalt einer Pushmeldung oder Erinnerung entsteht aus eigenem Text und Bausteinen wie Programm, Dauer, Strom oder Restlaufzeit anderer Geräte, mit Vorschau. Ohne eigenen Inhalt steht darin, was im Reiter "Meldungen" eingestellt ist.

![Editor für den Inhalt einer Meldung](https://raw.githubusercontent.com/Diegofuego871/ha-vzug-panel/main/docs/images/message-de.png)

- **Schritte:** Pushmeldung, Ton auf Medienplayern, Aktion, Warten, Erinnern. Jeder auf Wunsch nur zu bestimmten Zeiten
- **Bedingungen:** Uhrzeit, jemand zuhause, X Minuten nach dem Programmende, niemand da oder der Zustand einer Entität, auch seit einer bestimmten Dauer
- **Wiederholen:** mehrere Schritte als Gruppe, zum Beispiel ein Ton alle 30 Minuten, solange niemand in der Waschküche war
- **Töne:** Glocke, Klangspiel, Marimba und Pieps, im Browser oder in der App anzuhören. Nach dem Ton stellt sich die Lautstärke des Medienplayers von selbst zurück. Sie stehen auch in der Mediathek unter "V-ZUG Panel"
- **Duplizieren:** für dasselbe oder ein anderes Gerät. Die Kopie ist zuerst ausgeschaltet
- **Zeiten:** jede Dauer frei wählbar, von 1 Minute bis 12 Stunden

![Routine mit einer Gruppe: Ton und Meldung, solange niemand da war](https://raw.githubusercontent.com/Diegofuego871/ha-vzug-panel/main/docs/images/routine-de.png)

## Voraussetzungen

- Home Assistant 2026.12.1 oder neuer
- Ein V-ZUG-Gerät mit V-ZUG-Home im gleichen Heimnetz

## Installation

1. In HACS nach "V-ZUG Panel" suchen und herunterladen.
2. Home Assistant neu starten.
3. Unter Einstellungen > Geräte & Dienste "V-ZUG Panel" hinzufügen, siehe unten.

## Geräte verbinden

1. Das Gerät ins Heimnetz bringen und V-ZUG-Home in seinen Benutzereinstellungen einschalten.
2. Unter Einstellungen > Geräte & Dienste "V-ZUG Panel" hinzufügen oder im Panel auf "+" tippen. Gefundene Geräte erscheinen in einer Liste.
3. Erscheint keines, die IP-Adresse von Hand eingeben. Liegt das Gerät in einem anderen Netz (VLAN), findet die Suche es nicht.
4. Ist das Gerät mit einem Passwort geschützt, fragt Home Assistant danach.

Für jedes Gerät wiederholen. Eine neue Adresse lässt sich im Menü des Eintrags unter "Neu konfigurieren" setzen.

### Umstieg von Version 0.2

1. Zuerst jedes Gerät in V-ZUG Panel hinzufügen, solange die andere V-ZUG-Integration, die Version 0.2 brauchte, noch eingerichtet ist. So werden Einstellungen, Routinen, Name und Raum übernommen.
2. Danach die andere Integration entfernen. Beide zugleich stören sich, weil die Geräte keine gleichzeitigen Anfragen vertragen.

Deren Entitäten verschwinden damit. Automationen und Karten, die sie verwenden, müssen auf die neuen Entitäten umgestellt werden.

## Dashboard-Karten

Jedes Gerät hat eine Karte für die Dashboards von Home Assistant. Sie zeigt dasselbe wie seine Kachel im Panel: Restzeit, Programm, Verbrauch, Hinweise und nach dem Ende den Knopf "Ausgeräumt". Ein Tipp irgendwo darauf öffnet das Protokoll mit der Statistik; das Zahnrad darin führt Administratoren zu den Einstellungen des Geräts.

1. Dashboard bearbeiten, "Karte hinzufügen" wählen und nach dem Namen des Geräts oder nach "V-ZUG" suchen.
2. Die Karte des Geräts wählen. Einzustellen gibt es dort nur das Gerät.

Name, Farbe, Symbol, Animation und was angezeigt wird, kommen aus den Einstellungen im Panel. Eine Änderung dort gilt sofort auf allen Karten. Als YAML:

```yaml
type: custom:vzug-panel-card
device_id: 0123456789abcdef0123456789abcdef
```

Die Karte sieht jeder Benutzer, der das Dashboard öffnen darf. "Ausgeräumt" ist dort ein Knopf von Home Assistant und wirkt für jeden, der die Entität bedienen darf. Ein Tipp auf die Karte öffnet das Protokoll mit der Statistik, Administratoren kommen dort über das Zahnrad zu den Einstellungen. Fehlt die Karte nach einem Update oder sieht sie aus wie vorher, die Seite neu laden, in der App unter "Companion App" > "Fehlerbehebung" den Frontend-Cache leeren.

## Entitäten eines Geräts

Welche es gibt, bestimmt das Gerät. Sie erscheinen von selbst, ihre Namen kommen vom Gerät in dessen Sprache. Automationen, Dashboards und andere Integrationen können sie nutzen.

- **Einstellungen:** Schalter, Zahlen und Auswahlen, etwa Kindersicherung, Tastenton oder Trockengrad
- **Programm:** wählen, Startaufschub, an das Gerät senden, stoppen. Nur bei Geräten, die das anbieten
- **Verbrauch:** Energie und Wasser gesamt, im letzten Programm und im Durchschnitt, Zähler löschen
- **Anzeige:** Dashboard-Karte (trägt die Daten der Karte), Ausgeräumt
- **Gerät:** Verbindung, Status, Programmende, Meldung, Fehler, V-ZUG-Home, Cloud-Verbindung, Software mit Aktualisierung

Ist das Gerät ausgeschaltet, behalten Verbrauch und Meldung ihren letzten Wert. "Verbindung" zeigt dann "Getrennt" und nennt die letzte Antwort. Alles andere ist nicht verfügbar, bis das Gerät wieder da ist; das dauert nach dem Einschalten höchstens rund eine Minute.

## Grenzen

- **Einstellungen ändern:** V-ZUG-Home muss am Gerät auf "Bedienen und anzeigen" stehen. Sonst lehnt es Änderungen ab.
- **WLAN einrichten:** Das Gerät muss schon im Heimnetz sein. Die Aufnahme über Bluetooth gibt es hier nicht.
- **Verzögerung:** Die Geräte werden abgefragt. "Fertig" kommt rund 30 bis 60 Sekunden später an, ein von Hand gestarteter Lauf wird bis zu 5 Minuten später bemerkt.
- **Sprache des Geräts:** Die Fertig-Meldung der Maschine wird nur auf Deutsch erkannt. In anderen Sprachen gilt der Lauf als fertig, wenn die Maschine zwei Minuten im Standby ist.
- **Neustart:** Eine laufende Routine geht rund eine Minute nach dem Start von Home Assistant weiter. Ein Schritt, der gerade ausgeführt wurde, wird nicht wiederholt, auch wenn er nicht mehr zu Ende kam. Was über eine Stunde überfällig ist, entfällt; Erinnerungen und Wiederholungen gelten weiter, solange die Wäsche wartet. Wer während des Neustarts an einem Melder vorbeiging, wird nicht bemerkt. Wurden die Schritte der Routine inzwischen geändert, endet sie.
- **Während des Starts:** Endet ein Programm, während Home Assistant startet, kommen Meldung und Routinen erst eine Minute nach dem Start.
- **Anhalten:** Ausschalten oder Löschen einer Routine und "Meldungen und Routinen pausieren" beenden einen laufenden Ablauf sofort. Restliche Schritte, etwa das Licht wieder ausschalten, entfallen.
- **Uhr des Geräts:** Geht sie über eine Stunde falsch, zählt die Zeit von Home Assistant, sofern der Lauf beobachtet wurde. Die Dauer stimmt dann auf etwa eine Minute genau.
- **Anderes Gerät unter der Adresse:** Es wird nicht übernommen, das Gerät gilt als nicht erreichbar. Findet Home Assistant die neue Adresse nicht selbst, lässt sie sich unter "Neu konfigurieren" setzen. Nach dem Tausch des Netzwerkmoduls das Gerät entfernen und neu hinzufügen.
- **Nie erreicht:** War ein Gerät seit dem Hinzufügen oder dem Update auf 0.13.0 noch nie erreichbar, erscheint es nach dem Einschalten erst nach bis zu 10 Minuten.
- **Wiederholen:** Der erste Durchgang läuft immer, die Bedingungen der Gruppe gelten erst vor jeder Wiederholung. 12 Stunden nach dem Ende gilt eine Maschine als ausgeräumt, danach wiederholt sich nichts mehr. Ein Melder ohne Verbindung zählt als ruhig.
- **Restlaufzeit in Meldungen:** Sie gilt für den Moment der Meldung und zählt dort nicht weiter. Darum steht die Uhrzeit dabei.
- **Protokoll und Statistik:** Sie beginnen mit Version 0.4.0, lange Zeiträume füllen sich also mit der Zeit. Von früheren Läufen kommen nur jene dazu, die das Gerät noch meldet. Die Dauer fehlt, wenn der Beginn nicht beobachtet wurde.
- **Gruppen:** Notify-Gruppen aus der Konfigurationsdatei lassen sich wählen. Gruppen, die in der Oberfläche von Home Assistant angelegt sind, nehmen nur Text an und stehen deshalb nicht zur Wahl. Wer zu einer Gruppe gehört, sagt Home Assistant nicht. Darum zählt ein Knopf aus einer Gruppe von jedem Benutzer, der die Companion App angemeldet hat, und "Später erinnern" gilt für die ganze Gruppe.
- **Ausräumen erkennen:** Einstellungen des Geräts, Reiter "Meldungen". Dort gewählte Türkontakte und Bewegungsmelder zählen nach dem Ende wie der Tipp auf "Ausgeräumt", einer genügt. Am genausten ist ein Kontakt an der Gerätetür. Ein Bewegungsmelder löst auch aus, wenn jemand nur vorbeigeht: dann kommt keine Erinnerung mehr. An einem Geschirrspüler, der seine Tür am Ende selbst öffnet, passt ein Kontakt nicht.
- **Ausgeräumt nach:** Genau ist nur der Tipp auf "Ausgeräumt". Sonst schliesst das Panel aus Hinweisen: Knitterschutz vorzeitig beendet, Gerät ausgeschaltet oder geweckt, ein bei den Erinnerungen oder in Routinen gewählter Melder, Tumbler im selben Bereich gestartet, nächstes Programm gestartet. "ca." heisst ungefähr, "max." heisst: spätestens dann war das Gerät leer. Nach 12 Stunden bleibt die Angabe leer. Erinnerungen und Routinen richten sich nicht nach diesen Hinweisen, nur nach den dafür gewählten Sensoren.
- **Live-Aktivität gestalten:** Auf dem iPhone gehört zum Countdown immer ein Balken, und Prozent und Balken rücken in Schritten von rund 5 % vor. Bei "Programm und Restzeit" ist die Zeit ein Text: Sie wird etwa alle vier Minuten erneuert und läuft dazwischen nicht weiter. Hintergrund und "Leert sich" gibt es nur auf dem iPhone. Der Hintergrund lässt sich für "Läuft" und "Fertig" getrennt wählen: oben umschalten, dann wählen.
- **Android:** Ton und Anzeige stellst du auf dem Telefon ein, in den Benachrichtigungen der Companion App. Pushmeldungen stehen dort unter "V-ZUG Panel", Live-Aktivitäten unter "V-ZUG Panel Live". Beide erscheinen erst, nachdem die erste Meldung angekommen ist.
- **Weggewischte Live-Aktivität:** Auf dem iPhone kommt sie mit der nächsten Aktualisierung zurück, weil Home Assistant das Wegwischen dort nicht meldet. Seltener geschieht das ohne Balken, mit dem Ende statt den Prozenten oben rechts und ohne "Programm und Restzeit": dann aktualisiert das Panel nur, wenn sich das Ende ändert, und beim Programmende. Ganz weg bleibt sie nur, wenn du die Live-Aktivität in den Einstellungen des Geräts ausschaltest. Auf Android bleibt sie bis zum nächsten Programm weg, bei einer Gruppe von Telefonen ruht dann die ganze Gruppe. Die Meldung "Fertig" kommt trotzdem.

## Sicherheit

- Das Panel sieht jeder Benutzer. Ohne Administratorrechte zeigt es nur die Kacheln, das Protokoll und die Statistik, rein lesend. Ändern, testen und auslösen dürfen nur Administratoren; das prüft der Server, und Empfänger und Routinen schickt er anderen gar nicht.
- Die Dashboard-Karte selbst liest nur den Sensor "Dashboard-Karte". Wie jeden Zustand kann ihn jeder angemeldete Benutzer lesen. Er enthält, was die Kachel zeigt, keine Empfänger und keine Adresse. Erst das Fenster, das ein Tipp öffnet, ruft Befehle des Panels, mit denselben Rechten wie dort.
- Für die Entitäten eines Geräts gelten die Rechte von Home Assistant. In der Regel darf sie jeder Benutzer bedienen, auch Kindersicherung und Programmstopp. Software aktualisieren dürfen nur Administratoren.
- Benutzername und Passwort eines Geräts gibst du im Dialog von Home Assistant ein. Sie stehen nur in dessen Konfiguration, nie im Panel oder im Log.
- Ohne Anmeldung erreichbar ist nur der Quelltext des Panels, weil Browser Module ohne Token laden. Er enthält keine Daten des Nutzers.
- Töne holt der Medienplayer über eine signierte Adresse, die kurz nach dem Ende des Tons abläuft. Lehnt er sie ab oder startest du einen Ton aus der Mediathek, signiert Home Assistant die Adresse selbst, in der Regel für einen Tag.
- Ein Knopf in einer Pushmeldung wirkt nur, wenn er vom Telefon eines Empfängers kommt. Ist eine Gruppe Empfänger, genügt ein Benutzer mit angemeldeter Companion App.
- V-ZUG Panel spricht gefundene Geräte unverschlüsselt über HTTP an. Sie gehören nicht ins Internet. Bietet das Gerät ein Passwort an, sollte es gesetzt sein.
- Mit "https://" in der Adresse ist die Verbindung verschlüsselt, das Zertifikat wird aber nicht geprüft, weil die Geräte es selbst ausstellen. Gegen jemanden im Heimnetz, der sich als das Gerät ausgibt, schützt das nicht.
