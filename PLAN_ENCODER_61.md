# Plan Etappe 6.1: Bilderkennung nachschärfen (2027-01-01, abgeschlossen: Regel 1 und 4 bestanden, 2, 3 und 5 a verfehlt, `v18c@1` bleibt; Ergebnis im LOGBUCH)

Auftrag antigravity (ProveNet wiki/20 §14). Trainingsstart nur auf Thomas' eigenes Go. `v18c@1` mit `b1@0` bleibt auf dem Roboter, bis ein Nachfolger alle Regeln unten besteht. Das Schieber-Netz `evC@0` bleibt in jedem Fall.

## Worum es geht
Werte von heute auf den Prüfläufen (30 Läufe ab vd17, für keines der Netze im Training; `results/hexa_enc61_base.json`). „Richtig“: Die sichtbare Dose wird mit ihrer Farbe gemeldet und keine andere Farbe an ihrer Stelle. Nah = 13–27 cm, mittel = 27–60 cm ab Robotermitte.

| | v18c@1 (Roboter) | evC@0 | evC@1 |
|---|---|---|---|
| nah richtig, Mittel der Farben | 85,9 % | 84,0 % | 93,1 % |
| davon Rot / Grün / Blau / Gelb | 97 / 80 / 96 / 71 | 99 / 67 / 92 / 79 | 100 / 89 / 96 / 88 |
| mittel richtig, Mittel der Farben | 88,0 % | 91,8 % | 91,7 % |
| Grün mit fremder Farbe an ihrer Stelle (meist Gelb), nah + mittel | 12 von 277 | 36 von 277 | 11 von 277 |
| Richtung gesamt / nah | 9,1 / 12,0° | 7,9 / 10,4° | 8,9 / 12,2° |

Zwei Dinge folgen daraus. `evC` (gleichmäßiges Raster `u48`, mehr Live-Bilder) ist insgesamt etwas besser, aber **die beiden Startwerte unterscheiden sich bei Grün/Gelb stärker als die Netzarten**. Und nahe gelbe Dosen sind auf den Prüfläufen selten (24 Schritte). Allein mit vorhandenen Läufen lässt sich eine Verbesserung bei Grün/Gelb nicht belegen, dafür sind neue Prüfbilder nötig.

Im Training zieht jeder Schritt nur 6 Live-Bilder neben 128 aus dem Simulator. Abgesetzte Dosen am Tor kommen darin fast nie dran. Das ist der Ansatzpunkt.

## Trennung der Daten (gilt ab jetzt)
| Satz | Inhalt | Verwendung |
|---|---|---|
| Lernen | alles aus `evC`, dazu vd14 und vd15 (12 Läufe), dazu die neuen Aufnahmen „Lernen“ | Training |
| Auswahl | vd16 (8 Läufe) | Startwert wählen, Faktor des Richtungskopfs |
| Prüfen, Läufe | alle Läufe mit Rohbildern ab 1798607450 (vd17, vd18, vd19b, Schritt 5; 30 Läufe) | einmal am Ende |
| Prüfen, Aufnahmen | neue Aufnahmen „Prüfen“ | einmal am Ende |

- **Abweichung vom Auftrag:** vd17 bis Schritt 5 gehen NICHT ins Training, sonst bliebe nichts zum Prüfen. Sie liegen zeitlich nach allem Gelernten, ein Teil wurde erst nach dem Servotausch gefahren.
- **Bekannt ist schon:** die Zahlen der drei vorhandenen Netze auf Auswahl und Prüfläufen (oben). HighLevel hat die Prüfläufe mit `v18c@1` schon für Diagnosen benutzt, daraus wurde nichts geändert; das Nachspiel für das neue Netz baut HighLevel an vd16. Auf den neuen Prüf-Aufnahmen wird vor dem Ende kein Netz gerechnet, auch nicht `v18c@1`.
- Läufe, die ab jetzt gefahren werden, sind zusätzliche Prüfläufe. vd14 und vd15 dienten bisher als Prüfläufe von `evC` und verlieren diese Rolle.

## Neue Aufnahmen
Der Roboter steht, nur der Kopf bewegt sich. Je Aufstellung 9 Bilder: Kopf links, gerade, rechts (Befehl −15 / 0 / +15 Grad, Neigung 0), je 3. Gezählt wird später die Aufstellung, nicht das Bild.

**Eine Liste mit 36 Aufstellungen**, der Roboter steht vor dem Tor und schaut darauf, die Dosen stehen höchstens 10 cm neben der Tormitte:
- **24 einzelne:** 4 Farben × 2 Tore × 3 Plätze: rund 15 cm vor der Robotermitte geradeaus (knapp vor dem Schieber, nicht darin), rund 20 cm etwas links, rund 25 cm etwas rechts.
- **12 Paare:** alle 6 Farbpaare × 2 Tore, die Dosen fast aneinander (Mitten 8–10 cm), 15–25 cm entfernt; am zweiten Tor sind links und rechts vertauscht.
- Dosen, die nicht zur Aufstellung gehören, stehen außerhalb des Bildes.

**Standorte des Roboters** (abgestimmt mit ProveNet 2027-01-01): je Tor drei, mit je 6 Aufstellungen (4 einzelne, 2 Paare). „Lernen“ und „Prüfen“ haben verschiedene. Stünde er immer gleich, wäre der Hintergrund in allen Bildern derselbe, und das Netz könnte Dosen am Raum erkennen. Werte für Tor B, für Tor A um 180° gedreht, grob auf 3 cm und 3°:

| | Platz der Dose | Prüfen: x / y / Blick | Lernen: x / y / Blick |
|---|---|---|---|
| S1 | 15 cm geradeaus | 0,55 / 0,00 / 0° | 0,54 / +0,04 / −6° |
| S2 | 20 cm etwas links | 0,50 / +0,06 / −10° | 0,49 / −0,05 / +8° |
| S3 | 25 cm etwas rechts | 0,45 / −0,06 / +10° | 0,46 / +0,08 / −12° |

Diese Liste wird **zweimal** aufgenommen, als „Lernen“ und als „Prüfen“, in getrennten Sitzungen mit Umbau dazwischen und möglichst anderem Licht (zum Beispiel Tag und Abend). Roboter und Dosen werden jedes Mal neu hingestellt, nicht auf dieselben Stellen.
- **Zeit:** Beim Blick nach unten dauerte eine Aufstellung ohne Störung rund 50 Sekunden. Für 36 sind also 30 bis 45 Minuten je Sitzung zu rechnen.
- **Stand „Prüfen“ (2027-01-01):** 36 Aufstellungen, 324 Bilder, vollständig, kein Netz gerechnet. Die Paare stehen mit 12–15 cm weiter auseinander als geplant. Darum ist in 5 Paaren eine Dose nie in mindestens 5 der 9 Bilder wenigstens zur Hälfte zu sehen (aus Deckenkamera und Kopfwinkel gerechnet, `scripts/hexa_near_goal_check.py`), Regel 1 wäre dort kaum erfüllbar: B S1 Rot/Blau und Rot/Grün, B S2 Rot/Gelb, A S1 Grün/Rot, A S2 Gelb/Rot. Diese 5 sind am selben Tag mit 8–11 cm Abstand wiederholt, die alten liegen in `verworfen/`. Entschieden nur nach der Geometrie, die übrigen 7 Paare blieben. Jetzt sind alle 48 Dosen prüfbar, **der Satz „Prüfen“ ist abgeschlossen** und wird bis zum Ende mit keinem Netz gerechnet.
- **Stand „Lernen“ (2027-01-01):** 36 Aufstellungen, 324 Bilder, alle 48 Dosen prüfbar, andere Standorte, Zimmerlampe an und weniger Sonne als bei „Prüfen“. Trainingsbilder zusammengestellt (`scripts/hexa_enc61_export.py`, 70 416 Live-Bilder). Im Training kommt jedes Bild einer nahen Dose mit Arm G 18- bis 32-mal dran, mit Arm F 3-mal.
- **Die heutigen Netze auf „Lernen“** (`scripts/hexa_near_goal.py`, keines hat die Bilder gelernt): `v18c@1` 41 von 48 Dosen richtig, `evC` 40 und 40. Grün als Gelb meldet `v18c@1` in 0 von 90 Bildern, `evC` in 15 und 16. Sichere Bilder: 81,9 / 81,0 / 77,8 %.
- **Wenn nur eine Sitzung möglich ist: „Prüfen“.** Lernen geht notfalls auch nur über das Gewicht im Training, belegen lässt es sich ohne Prüfbilder nicht.
- **Keine Marken, Zettel oder Klebestreifen im Bild.** Das Netz würde sie mitlernen.
- **Gespeichert wird je Aufstellung:** verlustfreie Rohbilder 320×240, Kopfwinkel (Befehl und Schrittzähler, eine echte Messung gibt es nicht), welche Farben wo stehen (einzeln / links / rechts, ungefährer Abstand), Tor, Licht, Lage von Roboter und Dosen laut Deckenkamera. Sieht die Deckenkamera eine Dose nicht, ist das kein Abbruchgrund: Farbe und Sichtbarkeit reichen dem Training, nur der Ort wird dann nicht gelernt.
- **Ort:** privater Share, `data/hexapush/near_goal/lernen/` und `near_goal/pruefen/`. Nie in git. Fehlaufstellungen nach `verworfen/`, mit Grund. Entschieden wird nach dem Aufbau, nicht nach der Meldung des Netzes; am besten rechnet beim Aufnehmen gar keins mit.
- Auf den Worker gehen nur 48×48-Ausschnitte wie bisher, keine Rohbilder.
- Für die Vorstudie 6.3b taugen diese Standbilder nicht (keine Bewegung). Dafür sind gefahrene Läufe mit `--raw-dir` da.

## Training
Zwei Arme, beide `u48`, 40 000 Schritte, Rezept von `evC`, je Startwerte 0, 1, 2:

| Arm | Unterschied |
|---|---|
| **G, gezielt (Kandidat)** | 12 statt 6 Live-Bilder je Schritt, die Hälfte davon gezielt aus sechs Gruppen, jede gleich oft: nahe Dose außerhalb des Schiebers (je Farbe eine Gruppe, mit den Aufnahmen „Lernen“), Tor A und Tor B im Blick mit Dose im Schieber (`--ov-n 12 --ov-focus 0.5`) |
| F, nur mehr Daten (Vergleich) | dieselben Bilder, gezogen wie bisher |

- Kandidat ist Arm G. Sein Startwert wird auf vd16 gewählt: höchster Mittelwert aus „nah richtig“ und „mittel richtig“, bei Abstand unter 1 Punkt die kleinere Richtung gesamt. F zeigt nur, ob das gezielte Ziehen den Unterschied macht.
- Danach ein neuer Richtungskopf auf dem Kandidaten, Rezept von `b1`, 2 Startwerte, Auswahl (kleinster mittlerer Fehler, mit und ohne Dose gleich gewichtet) und Faktor auf vd16. Faktor und Fehler mit Dose im Schieber gehen mit Spanne an HighLevel, `b1@0` wird auf denselben 8 Läufen mitgerechnet (dort bleibt 1,27).
- **Dauer:** 6 × rund 65 Minuten, also 6,5 bis 7 Stunden auf dem Worker, dazu rund eine Viertelstunde für den Kopf.
- Nicht dabei: neue Simulator-Szenen mit Dosen am Tor. Das wäre der zweite Versuch, falls G verfehlt. Ebenso fernes Tor mit Dose im Schieber (eigene Lücke); es wird mitgemessen, entscheidet nichts.

## Regeln, vor dem Training fest
Verglichen wird der Kandidat mit `v18c@1` + `b1@0`. **Alle** müssen halten.

1. **Besser auf den neuen Prüf-Aufnahmen** (48 Dosen in 36 Aufstellungen, je 9 Bilder, zusammen 432). Ein Bild ist für eine Dose richtig, wenn ihre Farbe gemeldet wird und keine nicht aufgestellte Farbe näher als 35 cm. Verlangt:
   - a) richtige Bilder mindestens 5 Prozentpunkte mehr, Vorzeichentausch-Test über die 36 Aufstellungen einseitig p < 0,05 (50 000 Tausche, fester Startwert);
   - b) nicht weniger Dosen richtig (mindestens 5 der 9 Bilder);
   - c) Grün als Gelb höchstens 3 Bilder mehr.

   Vor dem Training geändert (antigravity, 2027-01-01). Vorher: mindestens 5 Dosen mehr richtig. Grund: Auf „Lernen“ hat `v18c@1` schon 41 von 48, da ist dafür kaum Platz (`scripts/hexa_near_goal_power.py`).
2. **Besser auf den Prüfläufen:** „nah richtig“ im Mittel der Farben mindestens 90,9 % (heute 85,9), Grün mit fremder Farbe höchstens 12 von 277.
3. **Nichts verloren auf den Prüfläufen:** keine Farbe (nah und mittel zusammen) mehr als 3 Punkte schlechter; Richtung und Abstand gesamt, fern und nah höchstens 5 % schlechter; Dosen über 25 cm falsch gemeldet je Farbe höchstens 0,5 Punkte der Schritte mehr.
4. **Torrichtung mit neuem Kopf, Prüfläufe:** mittlerer Fehler mit und ohne Dose je höchstens 0,3° größer als bei `b1@0`; Tor B rechts mit Dose, Median der Läufe höchstens 2,5° daneben (`b1@0` bisher +3,5 bis +4,2°).
5. **Hintergrund**, auf den Prüfläufen. Nötig, weil G mehr Bilder vom Tor zieht und den Raum auswendig lernen könnte. Die Zahlen sind am 2027-01-01 während des Trainings festgelegt, bevor eines der neuen Netze ausgewertet war („keiner schlechter“ war zu ungenau), mit Zustimmung von antigravity:
   - a) Netz, Tore 20–50 cm entfernt. Fremder Raum: Abstand verschiebt sich im Median höchstens 0,5 cm und Richtung höchstens 1° mehr als bei `v18c@1`; Grau und Rauschen höchstens 1 cm und 1,5° mehr. Torplatte abgedeckt: Tor in mindestens 80 % unsichtbar.
   - b) Richtungskopf, Tore 30–110 cm: mittlerer Fehler mit fremdem Raum oder Grau höchstens 0,5°, mit Rauschen höchstens 1° größer als bei `b1@0`; ist nur der Raum sichtbar, darf er die Richtung nicht verraten (r² höchstens 0,10, Steigung zwischen −0,2 und +0,2).
6. **Karte, nachgespielt** (HighLevel, Prüfläufe, beide Netze durch dasselbe Nachspiel, der Kandidat mit seinem eigenen Richtungskopf): je Schritt, in dem die Deckenkamera die Dose sieht, gut = auf der Karte und höchstens 10 cm daneben, falsch = auf der Karte und mehr als 20 cm daneben. Im Mittel der Läufe gut höchstens 5 Punkte weniger und falsch höchstens 3 Punkte mehr als mit `v18c@1` (heute 53,0 und 8,2 %), dazu berichtet die einzelnen Läufe und die Spanne. Vor dem Training von 2 / 2 gelockert (antigravity, 2027-01-01), weil ein gleich gutes Netz sonst in gut einem Drittel der Fälle durchfiele; jetzt in rund einem Zehntel. **Bekannte Grenze:** Ein Netz, das wirklich 5 Punkte schlechter ist, käme in rund der Hälfte der Fälle durch. Die Regel findet nur einen groben Rückschritt, besser sein muss das Netz in Regel 1 und 2.
7. **Bild-Simulator** (HighLevel): je 200 gepaarte neue Aufgaben mit und ohne Gyro, am Ziel jeweils höchstens 5 Punkte seltener. Die übrigen Zahlen legt HighLevel vorher im Wiki fest.
8. Danach live, nur auf Thomas' Go. Erst dann ein neues Profil.

Die Auswertung steht fest in `scripts/hexa_enc61_judge.py` (Auswahl, Richtungskopf, Regeln 2 bis 5) und `scripts/hexa_near_goal.py` (Regel 1). Beide rechnen auf den Prüfdaten nur mit `--final`, einmal am Ende.

Fällt Regel 1 oder 2, bleibt `v18c@1`. Besteht nur ein Netz aus F, ist das ein Hinweis und braucht neue Prüfbilder.

**Grenze:** Ein Netz, das die Hälfte der Fehler behebt und 2 % neue macht, besteht Regel 1 a in etwa 79 % der Fälle, eines, das 5 % neue macht, nur in 32 %. Ob 5 Punkte dem Roboter helfen, sagen Regel 2, 6, 7 und live.

## Vorhersage
Sie steht im LOGBUCH im Eintrag „Etappe 6.1“ vom 2027-01-01, zusammen mit dem Ergebnis.

## Was danach anzupassen ist
- `policy_server`: `u48` auch als Karten-Netz (bisher nur als Schieber-Netz) — NetResearch. `live_fsm` schickt dafür das Kamerabild mit — HighLevel.
- Fehlerdatei für die RL-Simulation neu messen; 6.2 baut darauf auf.
