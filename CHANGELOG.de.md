# Änderungen

Alle wichtigen Änderungen an diesem Projekt. Format: [Keep a Changelog](https://keepachangelog.com/de/1.1.0/), Versionen: [SemVer](https://semver.org/lang/de/). [English](CHANGELOG.md)

## [1.0.16] - 2027-01-01

### Behoben

- Live-Aktivität an eine Gruppe: Wischte jemand aus der Gruppe sie weg, blieb sie auf den anderen Telefonen nach dem Ende stehen, mit altem Balken und "0:00". Jetzt verschwindet sie dort beim Programmende.

## [1.0.15] - 2027-01-01

### Geändert

- Android: Pushmeldungen und Live-Aktivitäten haben jetzt eigene Benachrichtigungskanäle, "V-ZUG Panel" und "V-ZUG Panel Live", statt "Allgemein". Ton, Anzeige und "Bitte nicht stören" lassen sich so getrennt von anderen Meldungen aus Home Assistant einstellen ([#1](https://github.com/Diegofuego871/ha-vzug-panel/issues/1)). Was für "Allgemein" eingestellt war, gilt für sie nicht mehr. Auf dem iPhone ändert sich nichts.

## [1.0.14] - 2027-01-01

### Geändert

- Live-Aktivität nach dem Ende: "Fertig" stand zweimal da und sah oben rechts wie eine Taste aus. Jetzt steht unter dem Namen "Bereit zum Ausräumen" und oben rechts nichts mehr.

### Behoben

- "Ausgeräumt" und "Später erinnern" in einer Pushmeldung bewirkten nichts, wenn die Meldung an eine Gruppe ging: Die Erinnerungen kamen weiter. Jetzt wirken die Knöpfe auch dort.

## [1.0.13] - 2026-12-31

### Neu

- Live-Aktivität: zwei weitere Anzeigen unter dem Namen, "Programm und Restzeit" und "Programm". Das iPhone zeigt dort entweder den Countdown oder einen Text, darum ist diese Restzeit ein Text: Sie wird etwa alle vier Minuten erneuert und läuft dazwischen nicht weiter.

## [1.0.12] - 2026-12-29

### Geändert

- V-ZUG Panel steht im Standard-Marketplace (HACS). README und Handbuch beschreiben die Installation von dort. An der Integration selbst ändert sich nichts.

## [1.0.11] - 2026-12-29

### Entfernt

- Knopf "Programm starten": ab Werk ausgeschaltet und nie an einem Gerät bestätigt. Er startete ein Gerät, ohne dass jemand davorsteht. "An Gerät senden" und "Programm stoppen" bleiben. Einen bereits aktivierten Knopf entfernt das Update, Automationen damit bitte anpassen.

### Geändert

- Eine weggewischte Live-Aktivität erkennt das Panel auf dem iPhone nicht mehr: Mit der nächsten Aktualisierung erscheint sie wieder. Home Assistant meldet das Wegwischen dort nicht, und die Integration liest dafür nicht mehr in den internen Daten der Mobile App. Auf Android bleibt sie weiterhin bis zum nächsten Programm weg.

## [1.0.10] - 2026-12-28

### Behoben

- In Hinweisen und Meldungen eines Geräts stand manchmal ein leeres Viereck, zum Beispiel "EcoManagement ▯ 0,8 kWh". Das sind Symbole, die nur die Anzeige des Geräts kennt. Sie fallen jetzt weg, auch in Programmnamen.

## [1.0.9] - 2026-12-27

### Neu

- Live-Aktivität: Der Hintergrund lässt sich für "Läuft" und "Fertig" getrennt wählen, zum Beispiel farbig erst, wenn die Maschine fertig ist. Oben in der Vorschau umschalten, dann wählen.
- "Ausräumen erkennen" im Reiter "Meldungen": Zusätzlich zur automatischen Erkennung lassen sich beliebige Türkontakte und Bewegungsmelder wählen, bis zu 20. Löst nach dem Ende einer davon aus, gilt das wie der Tipp auf "Ausgeräumt": Meldung, Erinnerungen, Wiederholungen und Live-Aktivität enden. Wer keine Erkennung möchte, schaltet sie dort aus.
- Sensoren wählst du in einem eigenen Fenster mit Suche und Filtern nach Art und Bereich, auch bei Erinnerungen und in Routinen. In den Einstellungen steht nur noch, was gewählt ist.

## [1.0.8] - 2026-12-27

### Neu

- Live-Aktivität selbst gestalten: Die Vorschau zeigt sie wie auf iPhone oder Android. Tippe auf eine Stelle und wähle, was dort steht: Endzeit, Prozent oder beides, Countdown oder Programm und Endzeit, dazu Balken und Hintergrund.
- Ganze Bereiche lassen sich ordnen, mit dem Finger, der Maus oder den Pfeiltasten. Die Reihenfolge in Home Assistant bleibt, wie sie ist.
- "Ausgeräumt nach" wird erkannt, auch wenn niemand "Ausgeräumt" tippt: Der Knitterschutz endet vorzeitig, das Gerät wird ausgeschaltet oder geweckt, ein gewählter Melder löst aus, der Tumbler im selben Bereich oder das nächste Programm startet. Solche Angaben tragen "ca." oder "max.". Ältere Läufe werden ergänzt, soweit es geht.

### Geändert

- Protokoll am Telefon: "Ausgeräumt nach" steht jetzt auch im Hochformat, mit dem Grund.
- Aus der Anzeige "Nur Restzeit" der Live-Aktivität wird "Kein Balken". Auf dem iPhone gehört zum Countdown trotzdem ein Balken, wie bisher.

### Behoben

- Nach dem Drehen des iPhones und zurück waren die Zahlenfelder im Protokoll viel zu hoch.

## [1.0.7] - 2026-12-27

### Geändert

- Protokoll je Gerät: höchstens 5000 Einträge, danach fallen die ältesten weg. Das reicht für 13 Läufe am Tag, ein Jahr lang.
- Ein Gerät, das am Wandschalter ausgeschaltet wird, steht im Log von Home Assistant nur noch als Information, nicht mehr als Fehler.

### Behoben

- Stand nach einem Neustart von Home Assistant noch "Fertig" auf dem Telefon, erschien für den nächsten Lauf keine Live-Aktivität.
- Wer die Erinnerungen ausschaltete, bekam trotzdem noch eine. Eine mit "Später" bestellte kommt weiterhin.
- "Niemand da" vergass bei einem Neustart, wer kurz davor da war.
- Meldete ein Gerät nur einen seiner Zähler als 0, zählte das Energie-Dashboard danach den ganzen Stand als neuen Verbrauch.
- In der Schweiz zeigt das Panel auf Deutsch Zahlen mit Punkt, wie schon die Meldungen: 0.4 kWh.
- Wurde ein Gerät neu geladen, während es Daten las, stand "Unexpected error" im Log von Home Assistant.
- Der Text zum Anzeigenamen nennt auch die Dashboard-Karte. Das Handbuch sagt richtig, dass nur Administratoren die Software aktualisieren dürfen.

### Sicherheit

- Eine neue Adresse aus dem Heimnetz gilt nur noch, wenn das Gerät unter der alten nicht mehr antwortet. Ein fremder Rechner kann es so nicht mehr ersetzen, solange es eingeschaltet ist.

## 1.0.6 - 2026-12-27

### Behoben

- Meldete ein Gerät kurz nach dem Programmende noch etwas, zum Beispiel "Glanzmittel nachfüllen!", kam die Fertig-Meldung später und ohne Verbrauch, und der Lauf stand doppelt im Protokoll und in der Statistik. Schon doppelte Einträge bleiben stehen.
- Bei einem vorgewählten Start genügte eine misslungene Antwort des Geräts, und "Gestartet" kam Stunden zu früh.
- Scheiterte die Abfrage des Programms dreimal nacheinander, blieben Programmzustand und gewähltes Programm bis zum Neuladen leer. Sie kommen jetzt von selbst zurück.
- Fenster "Gerät": Ein Regler sprang beim Ziehen zurück, sobald sich etwas im Haus änderte, und der Wert wurde nicht gesendet.
- Protokoll: Am Computer sprang das Suchfeld beim Tippen weg.
- Statistik: Bei bestimmten Fenstergrössen flackerte die Grafik am Computer ohne Ende.

### Sicherheit

- Präparierte Antworten aus dem Heimnetz konnten Home Assistant für viele Sekunden anhalten. Zeichensatz, Länge und Anzahl der Meldungen sind jetzt begrenzt.

## [1.0.5] - 2026-12-26

### Geändert

- Live-Aktivität auf dem iPhone: Oben rechts steht das voraussichtliche Ende, zum Beispiel "ca. 16:12", statt der Prozentangabe. Den Fortschritt zeigt weiterhin der Balken. Braucht die Companion App ab 2026.8, ältere Versionen zeigen weiter Prozent.

## [1.0.4] - 2026-12-25

### Geändert

- Protokoll: Die Suche bleibt beim Scrollen oben stehen, am Computer zusammen mit den Filtern. Wer weiter unten sucht, sieht die Treffer gleich darunter.

### Behoben

- Auswahlfelder waren auf dem iPhone sehr flach und schwer zu treffen. Sie sind jetzt im Protokoll 48 Pixel hoch und sonst 44, mit einem Pfeil, den man auch im dunklen Modus gut sieht.

## [1.0.3] - 2026-12-25

### Behoben

- Symbol, Name, Knopf und X stehen oben in jedem Fenster eines Geräts genau am selben Ort. In den Einstellungen lagen sie 9 Pixel tiefer, auf Telefonen auch 2 Pixel weiter rechts.
- Beim Öffnen eines Fensters ist oben kein Knopf mehr hervorgehoben, auch nicht in Browsern, die das bisher nicht beachteten.

## [1.0.2] - 2026-12-25

### Geändert

- Das Panel zeigt oben links das Icon der Integration, rechts daneben den Namen.

## [1.0.1] - 2026-12-24

### Geändert

- Alle runden Knöpfe sind überall gleich gross und haben denselben Abstand: oben im Panel, auf den Kacheln, oben in den Fenstern und in den Routinen. Ist eine Kachel zu schmal für Name und Knöpfe, rücken die Knöpfe unter den Namen neben die Trommel.

### Behoben

- Öffnete sich auf dem Telefon ein Fenster, hatte das X einen farbigen Rahmen und wirkte grösser als der Knopf daneben.

## [1.0.0] - 2026-12-24

### Hinzugefügt

- Ein Tipp irgendwo auf eine Dashboard-Karte oder eine Kachel öffnet das Protokoll mit der Statistik. Auf einem Dashboard öffnet es sich gleich dort, für jeden Benutzer.
- Das Fenster des Protokolls hat oben ein Zahnrad, das zu den Einstellungen des Geräts im Panel führt, für Administratoren.

### Geändert

- Eine laufende Routine hält sofort an, wenn sie ausgeschaltet oder gelöscht oder das Gerät pausiert wird. Bisher lief sie bis zum Ende weiter, samt den restlichen Schritten.
- Der Test einer Routine beendet den echten Lauf derselben Routine nicht mehr: beide laufen nebeneinander.
- Endet ein Programm, während Home Assistant startet, warten Routinen und die allgemeine Meldung bis eine Minute nach dem Start. Erst dann sind Personen, Melder und Telefone bereit, und erst dann werden die Bedingungen geprüft.
- Hat jemand anderswo die Einstellungen eines Geräts geändert, während sein Fenster offen war, weist das Speichern darauf hin. Nochmals speichern überschreibt die andere Änderung.
- Ist für ein Gerät oder Programm kein Startaufschub möglich, sagt das "An Gerät senden"; ebenso "Programm starten", wenn das Gerät den Startbefehl nicht annimmt. Bisher ging das wortlos verloren.
- "Ablauf testen" sagt, dass auch "Erinnern" ausgelassen wird.
- Weniger Last: Abwesende Geräte werden nicht nach ihren Einstellungen gefragt, offene Panels bekommen nur noch Neues, und Seiten ohne Dashboard-Karte laden zwei statt sieben Dateien.

### Behoben

- Antwortet unter der gespeicherten Adresse ein anderes V-ZUG-Gerät, etwa nach einem neuen Router, werden dessen Werte nicht mehr übernommen, und es wird nichts dorthin geschickt. Das Gerät gilt als nicht erreichbar, bis seine eigene Adresse bekannt ist. Nach dem Tausch seines Netzwerkmoduls muss es neu hinzugefügt werden.
- Geht die Uhr des Geräts über eine Stunde falsch, kommt "Fertig" trotzdem an, und Protokoll und Dauer richten sich nach der Zeit von Home Assistant.
- "Später erinnern" in der Meldung einer Routine blieb ohne Wirkung, wenn die allgemeine Meldung nicht an dieses Telefon geht. Jetzt erinnert es das Telefon, auf dem es gedrückt wurde.
- Ein im Knitterschutz ausgeschaltetes Gerät blieb tagelang auf "Knitterschutz". Jetzt gilt es wie jedes andere nach 12 Stunden als ausgeräumt.
- Die Meldung "Fertig" einer Routine blieb auf dem Telefon stehen, wenn das nächste Programm begann.
- Mehrere Routinen kurz nacheinander ein- oder auszuschalten scheiterte mit "anderswo geändert".
- Eine Einstellung, die während des Lesens der Einstellungen geändert wurde, sprang vorübergehend zurück.
- Wechselte die Adresse eines Geräts, gingen "https" und ein eigener Anschluss verloren.
- "An Gerät senden" konnte mit "kein Programm gewählt" scheitern, obwohl eines gewählt war.
- Nach einem Ausfall zeigte die Geräteliste weiter die alte Software-Version.
- Der Beginn eines vorgewählten Programms springt nicht mehr zwischen zwei Minuten.
- Ein Medienplayer, der nur zum Lesen der Lautstärke eingeschaltet wurde, bleibt nicht mehr an, wenn der Ton abgebrochen wird.
- Wurden die letzten zwei Geräte gleichzeitig deaktiviert, blieb das leere Panel in der Seitenleiste.
- Statistik: Die erste Uhrzeit unter "1 Tag" war am Telefon zu gewissen Stunden abgeschnitten.

### Sicherheit

- Unbrauchbare, riesige oder endlose Antworten eines defekten oder fremden Geräts stören weder die Einrichtung noch das Speichern noch die anderen Geräte. Eine ungültige Adresse meldet der Dialog.
- IPv6-Adressen in Fehlertexten sind im Log geschwärzt.

## [0.13.0] - 2026-12-24

### Neu

- Routinen gehen nach einem Neustart von Home Assistant dort weiter, wo sie standen: Warten, Erinnern, Wiederholen und "nach X Minuten". Was schon erledigt war, geschieht nicht nochmals. Ein Schritt, der über eine Stunde überfällig ist, entfällt.
- Neue Entität "Verbindung" je Gerät: sagt, ob es erreichbar ist, und sonst, wann es zuletzt geantwortet hat.
- Ist ein Gerät nicht erreichbar, zeigen Kachel, Dashboard-Karte und Fenster "Gerät", wann es zuletzt gesehen wurde.

### Geändert

- Verbrauch und letzte Meldung behalten ihren Wert, wenn das Gerät ausgeschaltet ist, auch über einen Neustart. Bisher waren sie "nicht verfügbar".

### Behoben

- Ein Gerät, das beim Start von Home Assistant ausgeschaltet war, erschien nach dem Einschalten erst nach bis zu 10 Minuten. Jetzt dauert es höchstens rund eine Minute. Beim ersten Start mit dieser Version muss das Gerät dafür einmal erreichbar gewesen sein.

## [0.12.4] - 2026-12-24

### Behoben

- Start von Home Assistant: Ein ausgeschaltetes Gerät hielt ihn bis zu 20 Sekunden auf, jetzt höchstens 3. Gleich nach dem Start wird es erneut versucht, danach in wachsenden Abständen bis 10 Minuten.

## [0.12.3] - 2026-12-24

### Geändert

- README: neu und kürzer, mit neuen Bildern. Die Einzelheiten stehen jetzt im [Handbuch](docs/MANUAL.de.md).

### Behoben

- Inhalt einer Meldung: Wurde das Ziehen eines Bausteins mit Escape abgebrochen und die Maus erst danach losgelassen, gingen die Optionen des Bausteins auf.

## [0.12.2] - 2026-12-24

### Geändert

- Ton: Die Töne sind jetzt kleine MP3-Dateien statt WAV.
- Ton: Die Töne stehen auch in der Mediathek von Home Assistant, unter "V-ZUG Panel".

### Behoben

- Ton: Über AirPlay begann fast jeder Ton erst nach 10 Sekunden oder gar nicht und wurde dann abgebrochen. Die Dateien waren zu gross für die AirPlay-Bibliothek.
- Ton: Lehnt ein Medienplayer die Adresse eines Tons ab, bekommt er ihn jetzt auf dem gleichen Weg wie aus der Mediathek.
- Ton: Ein Medienplayer, der erst am Ende des Tons antwortet, wird nicht mehr nach 10 Sekunden gestoppt.

## [0.12.1] - 2026-12-24

### Geändert

- Eine kleine Überraschung im Panel bewegt sich jetzt auch, wenn im Betriebssystem "Bewegung reduzieren" eingeschaltet ist.

## [0.12.0] - 2026-12-24

### Hinzugefügt

- Routinen: Eine Routine lässt sich duplizieren, für dasselbe oder ein anderes Gerät. Die Kopie ist zuerst ausgeschaltet.
- Inhalt der Meldung: Bausteine lassen sich im Text mit Maus oder Finger verschieben. Komma und Abstand gehen mit.

### Geändert

- Inhalt der Meldung: Ist ein Baustein markiert, kommt ein neuer davor. Nochmals antippen hebt die Markierung auf.
- Inhalt der Meldung: Der Knopf "Automatik" heisst jetzt "Auf Standard zurücksetzen". Das Fenster sagt, ob die Meldung dem Reiter "Meldungen" folgt oder einen eigenen Inhalt hat.
- Einstellungen: Der Knopf "Maschine pausieren" heisst jetzt "Meldungen und Routinen pausieren". Das Programm hielt er nie an.
- Testen: Kommt ein Test nicht an, sagt das Panel jetzt warum, zum Beispiel dass es eine Aktion nicht mehr gibt oder sie nicht rechtzeitig geantwortet hat.
- Routinen: Der Knopf "Fertig" eines offenen Schritts steht rechts.

### Behoben

- Ton: Lehnte einer von mehreren Medienplayern den Ton ab, brach er auch auf den anderen ab. Jetzt spielen sie ihn zu Ende. Das Protokoll nennt den Medienplayer und den Grund, ohne Adressen.

## [0.11.0] - 2026-12-23

### Hinzugefügt

- Routinen: Der Inhalt jeder Pushmeldung und Erinnerung lässt sich jetzt aus Bausteinen zusammensetzen, gemischt mit eigenem Text und mit Vorschau: Fertig-Satz, Name, Programm, Dauer, Uhrzeit des Endes, Fertig seit, Restlaufzeit, Strom, Wasser und die Restlaufzeit anderer Geräte (alle oder gewählte). Die Werte gelten im Augenblick des Sendens, auch bei Wiederholungen. Was ein Gerät nicht liefert, fällt weg.

### Geändert

- Routinen: Ein fester Text aus früheren Versionen wird von selbst zu einem solchen Inhalt. War beim Gerät die Restlaufzeit anderer Geräte eingeschaltet, bleibt sie in der Meldung.
- Routinen: "Testen" einer einzelnen Meldung zeigt Beispielwerte und, falls eingeschaltet, die Restlaufzeit anderer Geräte.

## [0.10.1] - 2026-12-23

### Geändert

- Routinen: Ersetzt eine Routine die Standardmeldung des Geräts, steht das ausgegraut in der Liste. Auch das Auge der Routine zeigt die entfallende Meldung und Erinnerung ausgegraut.
- Reiter "Meldungen": Ein Hinweis nennt jede aktive Routine des Geräts und sagt, ob und für welche Telefone sie die Standardmeldung ersetzt oder ob sie nichts daran ändert. Routinen ohne Pushmeldung ersetzen sie nie.
- Gesamter Ablauf: Eine entfallende Standardmeldung nennt jetzt die Routinen, die sie ersetzen.

## [0.10.0] - 2026-12-23

### Hinzugefügt

- Gesamter Ablauf: ein zweites Auge neben dem X in den Einstellungen eines Geräts, auf jedem Reiter. Es zeigt alle Routinen und Meldungen des Geräts auf einem Zeitstrahl. Bei jedem Eintrag steht, woher er kommt. Erinnerungen, Ruhezeit, entfallende Meldungen und was sie jeweils vorzeitig beendet sind dabei, auch Änderungen, die noch nicht gespeichert sind.

### Geändert

- Routinen, Auge: Die angenommene Uhrzeit beginnt auf der vollen Stunde, zum Beispiel 14:00.
- Kacheln auf Tablets: Ist eine Kachel schmal, rücken ihre drei Knöpfe unter den Namen. "Waschmaschine" bricht so nicht mehr mitten im Wort um.

### Behoben

- Einstellungen, Reiter "Routinen": Zwei überzählige Striche über und unter der Liste sind weg.

## [0.9.0] - 2026-12-23

### Hinzugefügt

- Dashboard-Karten: Jedes Gerät steht als eigene Karte in der Kartenauswahl von Home Assistant. Sie zeigt dasselbe wie seine Kachel im Panel, mit Name, Farbe, Symbol und Anzeige von dort. Jeder Benutzer kann sie sehen.
- Das Panel sieht jetzt jeder Benutzer. Ohne Administratorrechte ist es rein lesend: die Kacheln und das Protokoll, keine Einstellungen, keine Routinen, kein "Ausgeräumt".
- Statistik: Im Protokoll Läufe, Strom, Wasser oder Dauer im Schnitt antippen. Ein Fenster zeigt Balken für 1 Tag, 7 Tage, 30 Tage, 3 Monate, 6 Monate oder 1 Jahr, den Vergleich mit dem Zeitraum davor und die Werte jedes Balkens. Es folgt den Filtern des Protokolls und steht jedem Benutzer offen.
- Routinen: Das Auge neben jeder Routine zeigt, wie sie abläuft, als Zeitstrahl mit Uhrzeiten: was wann geprüft wird, jede Wiederholung, was wegen der Tageszeit entfällt und was sie vorzeitig beendet. Die angenommene Uhrzeit lässt sich ändern.
- Neue Entitäten je Gerät: der Sensor "Dashboard-Karte" und der Knopf "Ausgeräumt".
- Eine kleine Überraschung im Panel. Wer dreimal schnell an die richtige Stelle tippt, findet sie.

### Geändert

- Die drei Knöpfe auf jeder Kachel sind grösser und haben mehr Abstand. Auf schmalen Telefonen bleiben sie etwas kleiner, damit der Name auf seiner Zeile Platz hat. Auch die Knöpfe oben im Panel haben mehr Abstand.
- Die Liste aller Routinen zeigt zu jeder Routine das Gerät mit Name, Farbe und Symbol.
- Protokoll: "30 Tage" und "3 Monate" zählen jetzt ganze Tage, wie in der Statistik.

## [0.8.0] - 2026-12-23

### Hinzugefügt

- Auswahl von Entitäten: Filter unter dem Suchfeld, zum Beispiel "Bewegungsmelder", "Türen und Fenster" oder "Licht". Es erscheinen nur Gruppen, die es gibt. Bei Aktionen filtern sie nach der Art des Ziels.
- Routinen: Bei der Bedingung "Zustand" lässt sich "Seit dem Programmende" wählen. Der Wert muss seither ohne Unterbruch gelten.
- Routinen: Ein Hinweis, wenn eine Bedingung "seit dem Programmende" ohne "Nach X Minuten" gleich beim Ende geprüft würde.

## [0.7.0] - 2026-12-23

### Hinzugefügt

- Routinen: die Bedingung "Nach X Minuten". Die Routine wartet so lange nach dem Programmende und prüft erst dann alle Bedingungen, zum Beispiel ob seither niemand da war. Ist bis dahin ausgeräumt, läuft sie nicht. Bei "startet" und "ist bald fertig" zählen die Minuten ab dem Start.

### Geändert

- Die Fenster eines Geräts haben denselben Farbverlauf wie seine Kachel. Im Kopf stehen sein Symbol und welches Fenster offen ist.
- Die Fenster sind auf dem Computer grösser, 1080 × 840 statt 920 × 700 Pixel.
- Routinen: Bei mehreren Bedingungen steht jetzt "Nur wenn alles zutrifft" darüber.

## [0.6.0] - 2026-12-23

### Hinzugefügt

- Pushmeldung: Wählbar ist, was in der Fertig-Meldung steht und in welcher Reihenfolge: Programm, Dauer, Uhrzeit des Endes, Strom und Wasser. Das gilt auch für Routinen ohne eigenen Text. Ab Werk bleibt es bei Programm, Strom und Wasser. "Test senden" zeigt die Meldung mit diesen Angaben.
- Routinen: die Gruppe "Wiederholen". Die Schritte darin laufen einmal und danach nach jedem Abstand nochmals, höchstens so oft wie gewählt und nur, solange ihre Bedingungen gelten. "Ausgeräumt" beendet sie. Schritte lassen sich in die Gruppe hinein- und wieder hinausziehen.
- Routinen: die Bedingung "Niemand da". Bewegungsmelder und Türen blieben ruhig, entweder seit dem Programmende oder seit einer wählbaren Dauer.
- Routinen: Bei der Bedingung "Zustand" lässt sich wählen, wie lange der Wert schon gelten muss.

### Geändert

- Jede Dauer ist frei wählbar, von 1 Minute bis 12 Stunden: Erinnern, Warten, Wiederholen, "Bald fertig" und wie lange eine Live-Aktivität nach dem Ende bleibt. Bisher begannen einige erst bei 5 Minuten, und "Fertig" blieb fest 10 Minuten.
- Erinnerungen und Wiederholungen sind bis zu 100-mal möglich statt 10-mal.
- Erinnerungen und "Bald fertig" kommen auf 10 Sekunden genau, bisher bis zu einer Minute später.
- Routinen: Beim Ziehen eines Schritts leuchtet jetzt die Stelle, an die er kommt. Bisher wichen die anderen Schritte aus.

### Behoben

- Live-Aktivität: Auf einem iPhone weggewischt, kam sie mit der nächsten Aktualisierung zurück. Jetzt bleibt sie wie auf Android bis zum nächsten Programm weg. Die Meldung "Fertig" kommt trotzdem.
- Ein CombiSteam MSLQ galt als Waschmaschine.

## [0.5.0] - 2026-12-23

### Hinzugefügt

- Live-Aktivität: Als Empfänger lassen sich Notify-Gruppen wählen. Wischt jemand aus einer Gruppe die Aktivität weg, bekommt die ganze Gruppe für diesen Lauf keine Aktualisierungen mehr, denn Home Assistant sagt nicht, wer zu einer Gruppe gehört.
- Erinnern: Die Anzahl der Wiederholungen ist wählbar, 1 bis 10. Ab Werk sind es wie bisher drei.
- Routinen: Der gewählte Ton lässt sich auf dem Computer oder Telefon anhören, das man gerade benutzt. Er spielt dort in der Lautstärke dieses Geräts.
- Routinen: Neben dem Regler lässt sich die Lautstärke als Zahl eingeben.

### Geändert

- Routinen: Eine Erinnerung mit eigenen Zeiten verfällt ausserhalb davon nicht mehr. Sie wartet bis zu deren Beginn.

### Behoben

- Protokoll: Läufe, die zu Ende gingen, während das Gerät nicht erreichbar war, standen doppelt da, einmal als abgebrochen und um Stunden zu lang.
- Protokoll: Ein Lauf stand doppelt da, wenn die Meldung des Geräts spät oder erst nach "Ausgeräumt" kam. Im zweiten Fall kam auch die Fertig-Meldung noch einmal.
- Protokoll: Die Dauer war falsch, wenn der Beginn nicht beobachtet wurde. Sie bleibt jetzt leer.
- Protokoll: Kurze Läufe gleich nach einem anderen fehlten, wenn Home Assistant zu dieser Zeit nicht lief.
- Eine einzige Meldung des Geräts mit unmöglichem Datum machte das Gerät nicht verfügbar.
- Die Fertig-Meldung nannte "läuft noch" für Geräte, die nicht erreichbar und über ihr Ende hinaus waren.
- Wer den Test der Live-Aktivität zweimal startete, konnte sie damit sofort entfernen.

## [0.4.0] - 2026-12-23

### Hinzugefügt

- Protokoll je Gerät: neuer Knopf auf jeder Kachel. Es listet jedes Programm mit Ende, Dauer, Strom, Wasser und der Zeit bis zum Ausräumen auf, mit Summen, Suche, Filtern und Sortierung. Einträge werden nach einem Jahr automatisch gelöscht.
- Die Fertig-Meldung kann zeigen, wie lange andere Geräte noch laufen. Wählbar sind alle Geräte oder jedes einzeln. Das gilt auch für Meldungen aus Routinen.
- 20 Symbole zur Wahl, neben der Farbe. Das Symbol steht auf der Kachel, in der Pushmeldung und in der Live-Aktivität.
- Anzeigename je Gerät: Stift neben dem Namen in den Einstellungen. Er gilt im Panel, in Meldungen und im Protokoll. Der Name in Home Assistant bleibt, wie er ist.
- Test für die Live-Aktivität: Sie läuft 30 Sekunden lang durch ein erfundenes Programm und endet mit "Fertig".
- Jeder Schritt einer Routine kann eigene Zeiten haben. Ausserhalb wird nur dieser Schritt übersprungen, etwa kein Ton in der Nacht, während die Pushmeldung trotzdem kommt.

### Geändert

- Das Symbol in der Pushmeldung und in der Live-Aktivität hat die Farbe des Geräts.
- Kacheln haben einen dezenten Verlauf in der Farbe des Geräts.
- Einstellungen eines Geräts: Die Reiter bleiben beim Rollen oben stehen, ihre Markierung gleitet und lässt sich mit dem Finger ziehen. Die Vorschau steht nur noch im Reiter "Anzeige", zuunterst, alle Reiter haben dadurch die volle Breite.
- In langen Auswahllisten steigt Gewähltes nach oben und bleibt beim Suchen und Rollen sichtbar.
- Auf sehr breiten Bildschirmen ist das Panel höchstens 1680 Pixel breit und mittig.

### Behoben

- Die Bedingung "Zeitfenster" einer Routine zeigte einen Text anstelle der beiden Zeitfelder, die Zeiten liessen sich deshalb nicht ändern.

## [0.3.0] - 2026-12-23

### Hinzugefügt

- V-ZUG Panel spricht jetzt selbst mit den Geräten. Eine andere V-ZUG-Integration ist nicht mehr nötig.
- Geräte in Home Assistant hinzufügen: Suche im Heimnetz, Adresse von Hand, Anmeldung mit Benutzername und Passwort, später neu anmelden oder die Adresse ändern.
- Alles als Entitäten von Home Assistant: alle Einstellungen des Geräts, Programm, Verbrauch, Fehler, Verbindung und Aktualisierungen seiner Software. Andere Automationen und Integrationen können sie nutzen.
- Fenster "Gerät" auf jeder Kachel, das alle diese Entitäten zeigt und bedient. Zähler löschen, Programm senden oder stoppen und Software installieren fragen zuerst nach.
- Kacheln sind nach den Bereichen von Home Assistant gerahmt, in deren Reihenfolge. Innerhalb eines Bereichs lassen sie sich durch Ziehen oder mit den Pfeiltasten ordnen.
- Erinnerungen können enden, sobald jemand da war: Türkontakte oder Bewegungsmelder wählen, unter "Meldungen" und im Schritt "Erinnern" einer Routine.
- Knopf oben im Panel, um ein Gerät hinzuzufügen.

### Geändert

- Die Routinen eines Geräts stehen jetzt direkt in seinen Einstellungen, anstelle des früheren Reiters "Fertig", der nur Erklärungen enthielt.
- Schickt eine Routine die Fertig-Meldung oder die Erinnerung an ein Telefon, entscheidet für dieses Telefon allein die Routine. Die Meldung kommt dann nur, wenn ihre Bedingungen erfüllt sind.
- Einstellungen, Routinen, Name und Raum werden aus 0.2 übernommen, solange die andere V-ZUG-Integration beim Hinzufügen des Geräts noch eingerichtet ist.
- Neues Icon und Logo: das V-ZUG-Schild im türkisen Verlauf des Panels, auf transparentem Grund für hell und dunkel. Das README zeigt es zuoberst.

### Behoben

- Rückfragen wie "Änderungen verwerfen?" gingen über die ganze Bildschirmhöhe. Sie sind jetzt nur so hoch wie ihr Inhalt.
- Nach einem Ton kommt die vorherige Lautstärke jetzt zuverlässig zurück, auch wenn der Medienplayer vorher ausgeschaltet war, zwei Töne aufeinander folgen oder sich eine Gruppe nicht zurückstellen liess.
- Ein stummgeschalteter Medienplayer spielt den Ton jetzt und wird danach wieder stumm.

## [0.2.0] - 2026-12-23

### Hinzugefügt

- Kacheln mit Restzeit, Fortschritt als Ring und drehender Trommel; Knopf "Ausgeräumt", wenn die Maschine fertig ist.
- Einstellungen je Maschine mit Vorschau: Anzeige, Meldungen, Live-Aktivität, Pause.
- Pushmeldung mit Erinnerung, Ruhezeit und Knöpfen; unabhängig davon eine optionale Live-Aktivität.
- Routinen als Ablauf: Wenn, Nur wenn, Dann. Schritte: Pushmeldung, Ton auf Medienplayern, Aktion, Warten, Erinnern.
- Link zum Verbinden eines Geräts, solange noch keines eingerichtet ist.

## [0.1.0] - 2026-12-23

### Hinzugefügt

- Grundgerüst: Einrichtungsdialog, eigenes Seitenpanel auf Deutsch und Englisch, Liste der Geräte der Integration V-ZUG.

[1.0.12]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v1.0.12
[1.0.11]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v1.0.11
[1.0.10]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v1.0.10
[1.0.9]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v1.0.9
[1.0.8]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v1.0.8
[1.0.7]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v1.0.7
[1.0.5]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v1.0.5
[1.0.4]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v1.0.4
[1.0.3]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v1.0.3
[1.0.2]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v1.0.2
[1.0.1]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v1.0.1
[1.0.0]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v1.0.0
[0.13.0]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.13.0
[0.12.3]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.12.3
[0.12.2]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.12.2
[0.12.1]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.12.1
[0.12.0]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.12.0
[0.11.0]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.11.0
[0.10.1]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.10.1
[0.10.0]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.10.0
[0.9.0]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.9.0
[0.8.0]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.8.0
[0.7.0]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.7.0
[0.6.0]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.6.0
[0.4.0]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.4.0
[0.3.0]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.3.0
[0.2.0]: https://github.com/Diegofuego871/ha-vzug-panel/releases/tag/v0.2.0
