[English](README.md)

<div align="center">

<img src="https://raw.githubusercontent.com/Diegofuego871/ha-vzug-panel/main/custom_components/vzug_panel/brand/icon@2x.png" alt="V-ZUG Panel" width="112" height="112">

</div>

# V-ZUG Panel

Ein Seitenpanel für V-ZUG-Geräte in Home Assistant. Es baut auf der Integration [siku2/hass-vzug](https://github.com/siku2/hass-vzug) auf, die mit den Geräten spricht.

> **Frühe Entwicklung.** Diese Version ist nur im Simulator und mit nachgestellten Geräten geprüft, noch nicht an echten Maschinen.

![Kacheln von Waschmaschine, Tumbler und Geschirrspüler](https://raw.githubusercontent.com/Diegofuego871/ha-vzug-panel/main/docs/images/panel.png)

## Funktionen

- **Kacheln:** Programm, Restzeit, Fortschritt als Ring und eine Trommel, die sich dreht, solange die Maschine läuft
- **Einstellungen:** je Maschine über das Zahnrad, mit Vorschau
- **Pushmeldung:** wenn die Maschine fertig ist, mit Erinnerung, Ruhezeit und den Knöpfen "Ausgeräumt" und "Später erinnern"
- **Live-Aktivität:** Restzeit auf dem Sperrbildschirm von iPhone und Android, unabhängig von der Pushmeldung, ab Werk aus
- **Routinen:** Wenn eine Maschine fertig ist, bald fertig ist, startet oder der Knitterschutz endet: Pushmeldung, Ton auf Medienplayern, Aktion, Warten, Erinnern

![Routine als Ablauf von oben nach unten](https://raw.githubusercontent.com/Diegofuego871/ha-vzug-panel/main/docs/images/routine.png)

## Voraussetzungen

- Home Assistant 2026.12.1 oder neuer
- Die Integration [siku2/hass-vzug](https://github.com/siku2/hass-vzug), eingerichtet mit mindestens einem Gerät

## Installation

1. In HACS `https://github.com/Diegofuego871/ha-vzug-panel` als benutzerdefiniertes Repository vom Typ "Integration" hinzufügen.
2. "V-ZUG Panel" installieren und Home Assistant neu starten.
3. Unter Einstellungen > Geräte & Dienste "V-ZUG Panel" hinzufügen.

## Geräte verbinden

V-ZUG Panel verbindet selbst keine Geräte. Das macht die Integration "V-ZUG" (siku2/hass-vzug); was dort eingerichtet ist, erscheint im Panel von selbst.

1. Das Gerät ins Heimnetz bringen: V-ZUG-Home in seinen Benutzereinstellungen einschalten.
2. siku2/hass-vzug über HACS installieren und Home Assistant neu starten.
3. Unter Einstellungen > Geräte & Dienste das gefundene Gerät bestätigen. Erscheint keines: "V-ZUG" hinzufügen und "Automatische Suche" oder "Manuell" (IP-Adresse) wählen.
4. Ist das Gerät mit einem Passwort geschützt, fragt die Integration "V-ZUG" danach.

Ein neues Gerät ohne WLAN lässt sich auch über Bluetooth aufnehmen. Das braucht einen Bluetooth-Adapter am Rechner von Home Assistant und ein WLAN mit 2,4 GHz.

## Grenzen

- **Verzögerung:** Die Geräte werden abgefragt. "Fertig" kommt rund 30 bis 60 Sekunden später an, ein von Hand gestarteter Lauf wird bis zu 5 Minuten später bemerkt.
- **Sprache des Geräts:** Die Fertig-Meldung der Maschine wird nur auf Deutsch erkannt. In anderen Sprachen gilt der Lauf als fertig, wenn die Maschine zwei Minuten im Standby ist.
- **Neustart:** Eine laufende Routine wird nach einem Neustart von Home Assistant nicht fortgesetzt.
- **Weggewischte Live-Aktivität:** Auf dem iPhone meldet Home Assistant das Wegwischen noch nicht. Sie kann deshalb bei der nächsten Aktualisierung wieder erscheinen.

## Sicherheit

- Das Panel und alle seine Befehle sind nur für Administratoren.
- Benutzername und Passwort eines Geräts bleiben in der V-ZUG-Integration. V-ZUG Panel liest sie nicht.
- Ohne Anmeldung erreichbar ist nur der Quelltext des Panels, weil Browser Module ohne Token laden. Er enthält keine Daten des Nutzers.
- Töne holt der Medienplayer über eine signierte Adresse, die kurz nach dem Ende des Tons abläuft.
- Ein Knopf in einer Pushmeldung wirkt nur, wenn er vom Telefon eines Empfängers kommt.
- Die V-ZUG-Integration spricht gefundene Geräte unverschlüsselt über HTTP an. Sie gehören nicht ins Internet. Bietet das Gerät ein Passwort an, sollte es gesetzt sein.

## Keine Verbindung zum Hersteller

Dies ist ein privates Projekt, weder mit der V-ZUG AG verbunden noch von ihr unterstützt. Der Name beschreibt nur, für welche Geräte es ist. V-ZUG und das V-ZUG-Logo sind Marken der V-ZUG AG.

## Lizenz

[MIT](LICENSE). Symbole: [Material Design Icons](https://pictogrammers.com/library/mdi/) (Apache 2.0). Die Töne sind selbst erzeugt.
