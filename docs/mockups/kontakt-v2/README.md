# Ausräumen erkennen, zweistufig (kontakt-v2)

**Entscheid des Nutzers 2026-12-27: Variante A "Stufen".** Dasselbe Fenster gilt auch bei der Erinnerung und in Routinen.

Rückmeldung des Nutzers 2026-12-27 zu `kontakt-v1`: Platz im Reiter "Meldungen" passt. Der Name "Von selbst ausgeräumt" nicht, es heisst nun "Ausräumen erkennen". Zwei Stufen: die eingebaute Erkennung, zusätzlich Sensoren. Sensoren kommen über ein Plus aus einem eigenen Fenster mit Filterpillen (Art, Bereich); hier steht nur, was gewählt ist, ein Tipp auf das X entfernt es.
Zeichnen: `node docs/mockups/kontakt-v2/src/build.mjs`. Alle Werte sind erfunden.

| Variante | Aufbau | Vorteil | Nachteil |
| --- | --- | --- | --- |
| **A "Stufen"** (Empfehlung) | ein Schalter, darunter Stufe 1 "Automatisch" und Stufe 2 "Zusätzlich mit Sensoren" | zeigt am klarsten, was worauf aufbaut | die Automatik lässt sich nicht einzeln abschalten |
| B "Schalter" | zwei Zeilen mit eigenem Schalter | jede Stufe einzeln schaltbar | der Zusammenhang geht verloren, viel Text |
| C "Liste" | eine Liste: Automatik, Sensoren mit Bereich, Plus | Bereich steht bei jedem Sensor | sieht nicht nach zwei Stufen aus |

`fenster-*.png` gehört zu allen drei. Der Bereich der Maschine steht dort zuoberst.

Stufe 1 füllt wie in 1.0.8 nur das Protokoll, weil sie sich irren kann. Stufe 2 wirkt wie der Tipp auf "Ausgeräumt".
