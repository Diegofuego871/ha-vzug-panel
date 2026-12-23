[English](README.md)

<div align="center">

<img src="https://raw.githubusercontent.com/Diegofuego871/ha-vzug-panel/main/custom_components/vzug_panel/brand/icon@2x.png" alt="V-ZUG Panel" width="112" height="112">

</div>

# V-ZUG Panel

Ein Seitenpanel für V-ZUG-Geräte in Home Assistant. Es spricht direkt mit den Geräten im Heimnetz, ohne Cloud und ohne weitere Integration.

> **Frühe Entwicklung.** Das Auslesen einer echten Waschmaschine und eines echten Tumblers funktioniert. Meldungen, Live-Aktivität, Töne und das Ändern von Einstellungen sind bisher nur mit nachgestellten Geräten geprüft.

![Kacheln von Waschmaschine, Tumbler und Geschirrspüler](https://raw.githubusercontent.com/Diegofuego871/ha-vzug-panel/main/docs/images/panel.png)

## Funktionen

- **Kacheln:** nach den Bereichen von Home Assistant gruppiert, darin durch Ziehen geordnet; Programm, Restzeit, Fortschritt als Ring und eine Trommel, die sich dreht, solange die Maschine läuft
- **Einstellungen:** Meldungen, Anzeige und Routinen je Maschine über das Zahnrad, mit Vorschau. Name, Farbe und Symbol sind wählbar, der Name in Home Assistant bleibt unverändert
- **Gerät:** alles, was das Gerät anbietet, über das Regler-Symbol: etwa Kindersicherung, Helligkeit, Verbrauch und Aktualisierungen seiner Software
- **Protokoll:** jedes Programm des letzten Jahres mit Dauer, Strom und Wasser über das Uhr-Symbol, zum Suchen, Filtern und Sortieren
- **Pushmeldung:** wenn die Maschine fertig ist, mit Erinnerung, Ruhezeit und den Knöpfen "Ausgeräumt" und "Später erinnern", in der Farbe und mit dem Symbol des Geräts. Auf Wunsch mit der Restlaufzeit anderer Geräte
- **Live-Aktivität:** Restzeit auf dem Sperrbildschirm von iPhone und Android, unabhängig von der Pushmeldung, ab Werk aus, mit einem Test von 30 Sekunden
- **Routinen:** Wenn eine Maschine fertig ist, bald fertig ist, startet oder der Knitterschutz endet: Pushmeldung, Ton auf Medienplayern, Aktion, Warten, Erinnern. Mehrere Schritte lassen sich als Gruppe wiederholen, zum Beispiel alle 30 Minuten, solange niemand in der Waschküche war. Auf Wunsch nur, wenn Bedingungen erfüllt sind, und jeder Schritt nur zu bestimmten Zeiten
- **Töne:** Glocke, Klangspiel, Marimba und Pieps sind dabei und lassen sich im Browser oder in der App anhören. Ein Ton spielt in der Lautstärke, die in der Routine steht; danach stellt sich der Medienplayer von selbst auf die vorherige zurück
- **Erinnern nur, wenn niemand da war:** Türkontakte und Bewegungsmelder beenden die Erinnerung
- **Alles als Entitäten:** Jede Einstellung, jeder Wert und jede Aktion ist eine Entität von Home Assistant. Automationen, Dashboards und andere Integrationen können sie nutzen

![Routine als Ablauf von oben nach unten](https://raw.githubusercontent.com/Diegofuego871/ha-vzug-panel/main/docs/images/routine.png)

## Voraussetzungen

- Home Assistant 2026.12.1 oder neuer
- Ein V-ZUG-Gerät mit V-ZUG-Home im gleichen Heimnetz

## Installation

1. In HACS `https://github.com/Diegofuego871/ha-vzug-panel` als benutzerdefiniertes Repository vom Typ "Integration" hinzufügen.
2. "V-ZUG Panel" installieren und Home Assistant neu starten.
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

## Entitäten eines Geräts

Welche es gibt, bestimmt das Gerät. Sie erscheinen von selbst, ihre Namen kommen vom Gerät in dessen Sprache.

- **Einstellungen:** Schalter, Zahlen und Auswahlen, etwa Kindersicherung, Tastenton oder Trockengrad
- **Programm:** wählen, Startaufschub, an das Gerät senden, stoppen. Nur bei Geräten, die das anbieten
- **Verbrauch:** Energie und Wasser gesamt, im letzten Programm und im Durchschnitt, Zähler löschen
- **Gerät:** Status, Programmende, Meldung, Fehler, V-ZUG-Home, Cloud-Verbindung, Software mit Aktualisierung

Der Knopf "Programm starten" ist ab Werk deaktiviert, weil er das Gerät startet, ohne dass jemand davorsteht. In den Einstellungen der Entität lässt er sich aktivieren.

## Grenzen

- **Einstellungen ändern:** V-ZUG-Home muss am Gerät auf "Bedienen und anzeigen" stehen. Sonst lehnt es Änderungen ab.
- **Backöfen, Kochfelder und Kühlschränke:** Temperaturen und Funktionen einzelner Zonen gibt es nicht.
- **WLAN einrichten:** Das Gerät muss schon im Heimnetz sein. Die Aufnahme über Bluetooth gibt es hier nicht.
- **Verzögerung:** Die Geräte werden abgefragt. "Fertig" kommt rund 30 bis 60 Sekunden später an, ein von Hand gestarteter Lauf wird bis zu 5 Minuten später bemerkt.
- **Sprache des Geräts:** Die Fertig-Meldung der Maschine wird nur auf Deutsch erkannt. In anderen Sprachen gilt der Lauf als fertig, wenn die Maschine zwei Minuten im Standby ist.
- **Neustart:** Eine laufende Routine wird nach einem Neustart von Home Assistant nicht fortgesetzt, auch keine Gruppe "Wiederholen".
- **Wiederholen:** Der erste Durchgang läuft immer, die Bedingungen der Gruppe gelten erst vor jeder Wiederholung. 12 Stunden nach dem Ende gilt eine Maschine als ausgeräumt, danach wiederholt sich nichts mehr. Ein Melder ohne Verbindung zählt als ruhig.
- **Restlaufzeit in Meldungen:** Sie gilt für den Moment der Meldung und zählt dort nicht weiter. Darum steht die Uhrzeit dabei.
- **Protokoll:** Es beginnt mit Version 0.4.0. Von früheren Läufen kommen nur jene dazu, die das Gerät noch meldet. Die Dauer fehlt, wenn der Beginn nicht beobachtet wurde.
- **Gruppen:** Notify-Gruppen aus der Konfigurationsdatei lassen sich wählen. Gruppen, die in der Oberfläche von Home Assistant angelegt sind, nehmen nur Text an und stehen deshalb nicht zur Wahl. Die Knöpfe in einer Pushmeldung wirken nur auf Telefonen, die einzeln als Empfänger gewählt sind.
- **Weggewischte Live-Aktivität:** Auf Android kommt sie für diesen Lauf nicht zurück; bei einer Gruppe ruht dann die ganze Gruppe. Auf dem iPhone meldet Home Assistant das Wegwischen noch nicht. Sie kann deshalb bei der nächsten Aktualisierung wieder erscheinen.

## Sicherheit

- Das Panel und alle seine Befehle sind nur für Administratoren.
- Benutzername und Passwort eines Geräts gibst du im Dialog von Home Assistant ein. Sie stehen nur in dessen Konfiguration, nie im Panel oder im Log.
- Ohne Anmeldung erreichbar ist nur der Quelltext des Panels, weil Browser Module ohne Token laden. Er enthält keine Daten des Nutzers.
- Töne holt der Medienplayer über eine signierte Adresse, die kurz nach dem Ende des Tons abläuft.
- Ein Knopf in einer Pushmeldung wirkt nur, wenn er vom Telefon eines Empfängers kommt.
- V-ZUG Panel spricht gefundene Geräte unverschlüsselt über HTTP an. Sie gehören nicht ins Internet. Bietet das Gerät ein Passwort an, sollte es gesetzt sein.

## Keine Verbindung zum Hersteller

Dies ist ein privates Projekt, weder mit der V-ZUG AG verbunden noch von ihr unterstützt. Der Name beschreibt nur, für welche Geräte es ist. V-ZUG und das V-ZUG-Logo sind Marken der V-ZUG AG.

## Lizenz

[MIT](LICENSE). Symbole: [Material Design Icons](https://pictogrammers.com/library/mdi/) (Apache 2.0). Die Töne sind selbst erzeugt.
