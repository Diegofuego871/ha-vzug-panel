# V-ZUG Panel

[English](README.md)

Ein Seitenpanel für V-ZUG-Geräte in Home Assistant. Es baut auf der Integration [siku2/hass-vzug](https://github.com/siku2/hass-vzug) auf, die mit den Geräten spricht.

> **Frühe Entwicklung.** Version 0.1.0 zeigt nur die Liste der Geräte. Eine Veröffentlichung gibt es noch nicht.

## Geplant

- Geräte als Kacheln, mit Programm, Restzeit und Animation, solange sie laufen
- Alles im Panel einstellbar
- Routinen, wenn ein Gerät fertig ist: Ton auf einem Medienplayer, Pushmeldung, beliebige Aktion
- Optionale Live-Aktivität auf iPhone und Android

## Voraussetzungen

- Home Assistant 2026.12.1 oder neuer
- Die Integration [siku2/hass-vzug](https://github.com/siku2/hass-vzug), eingerichtet mit mindestens einem Gerät

## Installation

1. In HACS `https://github.com/Diegofuego871/ha-vzug-panel` als benutzerdefiniertes Repository vom Typ "Integration" hinzufügen.
2. "V-ZUG Panel" installieren und Home Assistant neu starten.
3. Unter Einstellungen > Geräte & Dienste "V-ZUG Panel" hinzufügen.

## Sicherheit

- Das Panel und alle seine Befehle sind nur für Administratoren.
- Benutzername und Passwort eines Geräts bleiben in der V-ZUG-Integration. V-ZUG Panel liest sie nicht.
- Ohne Anmeldung erreichbar ist nur der Quelltext des Panels, weil Browser Module ohne Token laden. Er enthält keine Daten des Nutzers.
- Die V-ZUG-Integration spricht gefundene Geräte unverschlüsselt über HTTP an. Sie gehören nicht ins Internet. Bietet das Gerät ein Passwort an, sollte es gesetzt sein.

## Keine Verbindung zum Hersteller

Dies ist ein privates Projekt, weder mit der V-ZUG AG verbunden noch von ihr unterstützt. Der Name beschreibt nur, für welche Geräte es ist.

## Lizenz

[MIT](LICENSE)
