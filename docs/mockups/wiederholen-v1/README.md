# Mockups: Wiederholen in Routinen (v1)

Stand 2026-12-23, alle Daten erfunden, gezeichnet mit den echten Bausteinen des Panels. Desktop hell, Telefon dunkel (390 × 844).

Wunsch des Nutzers: einen Ton oder eine Aktion wiederholen, solange zum Beispiel 30 Minuten lang keine Bewegung erkannt wurde; am liebsten als Gruppe mit Zeit und Bedingung.

**Entscheid des Nutzers (2026-12-23):** A. Umgesetzt in 0.6.0.

| Variante | Empfehlung |
|---|---|
| A: Gruppe "Wiederholen" im Ablauf. Beliebige Schritte kommen hinein, oben stehen Abstand, Anzahl und Bedingungen (`gruppe-a`, `gruppe-a-offen`) | A |
| B: Schalter in jedem einzelnen Schritt (`schritt-b`) | |
| C: ein Schalter für den ganzen Ablauf (`routine-c`) | |

- **Für alle Varianten:** neue Bedingung "Niemand da" mit Meldern und Türen, seit dem Programmende oder seit einer Dauer; "Zustand" bekommt "Schon eine Weile" (`bedingung-a`).
- **A:** Die Schritte laufen einmal, dann nach jedem Abstand nochmals, höchstens so oft wie gewählt. Vor jeder Wiederholung gelten die Bedingungen. Stimmt eine nicht mehr, endet die Gruppe und der Ablauf geht darunter weiter. Ausserhalb einer Uhrzeit wartet sie, wie "Erinnern". Keine Gruppe und kein "Erinnern" in einer Gruppe.
- **B:** Für Ton und Licht zusammen sind Melder, Abstand und Anzahl zweimal einzustellen.
- **C:** Auch die Pushmeldung am Anfang käme jedes Mal wieder.

Neu zeichnen: `node src/build.mjs`. Symbole: Material Design Icons (Apache 2.0).
