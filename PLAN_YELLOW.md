# Plan: gelbe Dosen sehen, vor allem neben anderen Dosen (2027-01-02, Regeln von antigravity am 2027-01-02 freigegeben, mit einer Korrektur in Regel 1 und 2; Thomas' Go liegt vor)

Auftrag Thomas 2027-01-02: Plan machen und, wenn möglich, gleich starten. Das Netz auf dem Roboter (`v18c@1`) bleibt, bis ein Nachfolger alle Regeln besteht.

## Was dahintersteckt
Anlass: In der Live-Prüfung von `robot_v6` scheiterten 2 von 8 Fahrten, weil Gelb nie erkannt wurde. Messung ohne Vorhersage auf 64 Live-Läufen seit vd14 (`scripts/hexa_yellow_gap.py`, 20 bis 80 cm, höchstens 20° neben der Blickrichtung, 523 gelbe Dosen):

| Gelb erkannt | 20–35 cm | 35–50 cm | 50–80 cm |
|---|---|---|---|
| `v18c@1` (Roboter) | 63 % | 48 % | 51 % |
| `e61G@0` / `@1` / `@2` (aus 6.1) | 96 / 93 / 95 | 89 / 69 / 74 | 63 / 54 / 61 |
| zum Vergleich Rot, `v18c@1` | 96 % | 100 % | 98 % |

| Gelb **verpasst** | Bilder (Läufe) | `v18c@1` | Mittel `e61G` |
|---|---|---|---|
| **andere Dose näher als 15 cm** | 191 (12) | **77 %** | **49 %** |
| allein (über 30 cm) | 270 (36) | 24 % | 9 % |

- **Gelb wird nicht verwechselt, sondern gar nicht gemeldet.** Die verpassten Dosen sind im Bild sogar kräftiger gefärbt als die erkannten. Ein niedrigerer Schwellwert hilft kaum: mehr Treffer, aber ebenso mehr falsche Meldungen.
- **Im Simulator fehlen solche Bilder.** In einer Stichprobe von 200 Fahrten stehen Dosenpaare nur 10-mal am Tor (von 5 318 sichtbaren Dosen). Live-Trainingsbilder gibt es: 1 042 mit Gelb neben einer anderen Dose, davon 378 am Tor, sie kommen aber selten dran.
- **Vorsicht:** Die 191 Bilder stammen aus 12 Läufen, allein zwei davon liefern 81. Wie groß der Effekt ist, ist unsicher, dass es ihn gibt, nicht: bei `v18c@1` liegt er in 6 von 7 größeren Läufen bei 70 % oder mehr.

## Training
Rezept wie `evC`/6.1 (`u48`, 40 000 Schritte), je Startwerte 0, 1, 2:

| Arm | Live-Bilder | Simulator |
|---|---|---|
| **P (Kandidat)** | 12 je Schritt, ein Drittel gezielt | bisherige Fahrten **und 10 000 neue mit Dosenpaaren**, gut die Hälfte am Tor |
| L (Kontrolle) | dasselbe | nur die bisherigen |

- **Gezielt** heißt acht Gruppen, jede gleich oft: je Farbe „andere Dose näher als 15 cm“ (13 bis 80 cm entfernt), Gelb allein, Grün allein, Tor A und Tor B mit Dose im Schieber. Milder als in 6.1 (ein Drittel statt der Hälfte), und Grün neben Gelb bekommt gleich viel Gewicht wie Gelb neben Grün. In 6.1 war Grün-als-Gelb der Grund für die Ablehnung.
- **Live-Bilder:** dieselben wie in 6.1 (bis vd15 und die Aufnahmen „Lernen“). Die 30 Prüfläufe und die 8 Läufe vom 2027-01-02 bleiben draußen.
- Danach ein neuer Richtungskopf nach dem Rezept von `b1`/`b61`.
- Alle sechs Netze rechnen gleichzeitig und lesen dieselben Simulator-Bilder (`netresearch/hexa_enc_yellow.py`). Beide Arme halten dieselben 1 600 Testfahrten zurück wie 6.1. Wie lange das dauert, zeigt erst der Anfang des Laufs; nacheinander wären es gut 6 Stunden.
- Gruppen im gezielten Drittel (Bilder / Läufe): Paare mit Rot 1 193 / 42, Grün 801 / 60, Blau 586 / 37, Gelb 1 228 / 61; Gelb allein 10 409 / 382, Grün allein 8 874 / 416; Tor A 1 559 / 121, Tor B 1 301 / 111.

## Prüfung
Auf den 30 Prüfläufen ist die Lücke gefunden worden. Ein Gewinn dort wäre also kein ehrlicher Beweis. **Es braucht neue Prüfbilder**, aufgenommen wie in 6.1: Roboter steht, nur der Kopf dreht sich, je Aufstellung 9 Bilder.

**36 Aufstellungen, rund 30 bis 45 Minuten:**
- 18 Paare mit Gelb: neben Rot, Grün, Blau × Tor A, Tor B, freie Fläche × 30 und 60 cm entfernt; Mitten 8 bis 12 cm auseinander, Gelb abwechselnd links und rechts;
- 9 mit Gelb allein: dieselben drei Orte × 30, 45, 65 cm;
- 9 Paare ohne Gelb: Rot/Grün, Grün/Blau, Rot/Blau × dieselben Orte, 45 cm.

Der Roboter steht an anderen Stellen als in 6.1, möglichst auch anderes Licht. Kein Netz rechnet auf den Bildern vor dem Ende.

## Regeln, vor dem Training
Auswahl des Startwerts von P auf vd16: höchster Anteil richtig gemeldeter Dosen (nah und mittel, Mittel der Farben), bei weniger als 1 Punkt Abstand das mit weniger Grün-als-Gelb. Verglichen wird mit `v18c@1`. **Alle** müssen halten:
1. **Neue Prüfbilder, Gelb** (27 Aufstellungen): mindestens 15 Punkte mehr richtige Bilder, Vorzeichentausch-Test über die Aufstellungen einseitig p < 0,05. Richtig heißt: Farbe gemeldet und keine nicht aufgestellte Farbe näher als 80 cm. (In 6.1 waren es 35 cm, dort standen die Dosen höchstens 25 cm entfernt; Korrektur von antigravity.)
2. **Neue Prüfbilder, andere Farben:** nicht mehr als 3 Punkte weniger richtige Bilder; Grün als Gelb in höchstens 3 Bildern mehr (ebenfalls bis 80 cm).
3. **Nichts verloren auf den 30 Prüfläufen:** Regel 3 aus 6.1; Grün mit fremder Farbe höchstens 12 von 277, wie in 6.1.
4. **Zimmer:** Regel 5 a und 5 b aus 6.1.
5. Richtungskopf: Regel 4 aus 6.1.
6. Danach HighLevels Nachspiel der Karte und Bild-Simulator wie in 6.1, dann live nur auf Thomas' Go.

L entscheidet nichts. Es zeigt, ob die Simulator-Paare den Unterschied machen.

Die Grenze 12 von 277 in Regel 3 bleibt streng: `v18c@1` liegt selbst bei 12, die sechs Netze aus 6.1 bei 10 bis 23. Ein gleich gutes Netz fällt also oft durch. Gelockert wird nicht, weil diese Zahlen schon bekannt sind (antigravity einverstanden).

Nur berichtet: die 8 Live-Läufe vom 2027-01-02.

## Ablauf
1. Bilder „Paare“ erzeugen (kein Training), nach Stufe A der JEPA-Vorstudie.
2. Vorhersage ins LOGBUCH, dann Training.
3. Thomas und ProveNet nehmen die Prüfbilder auf, wann es passt. Das Training braucht sie nicht.
