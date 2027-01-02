# Plan Etappe 6.3b: kleine Vorstudie Aktions-JEPA, offline (2027-01-02, Regeln von antigravity freigegeben; Thomas' Go für Stufe A und B am 2027-01-02)

> **Ergebnis 2027-01-02: Stufe A nicht bestanden** (Regeln 3, 4 und 5 verfehlt), Stufe B entfällt, Studie beendet. Zahlen im LOGBUCH.

Grundlage: antigravitys Entwurf ProveNet `wiki/21a`. Der Roboter und die heutigen Netze bleiben unverändert. Aus dieser Studie kommt kein Netz auf den Roboter.

## Worum es geht
Lernt ein Netz brauchbares Sehen allein daraus, dass es nach einer Bewegung das nächste Bild vorhersagt, ganz ohne beschriftete Bilder?
- **Frage 1:** Trägt das Bewegungssignal auf unseren 48×48-Bildern?
- **Frage 2 (nur falls Frage 1 mit Ja endet):** Macht eine solche „Schlafphase“ den heutigen Encoder besser, ohne dass er etwas vergisst?

## Was ich am Entwurf ändere und warum
Vorher gemessen, ohne Training und ohne die Prüfläufe (`scripts/hexa_jepa63_base.py`, Sonden auf 47 Lern-Läufen, gelesen auf den Auswahl-Läufen):

| eingefrorene Merkmale | Dosenabstand, Fehler (ln × 100, je Farbe) | Dosenabstand, R² (nächste Dose) | Farbe sichtbar, AUC mit 5 Läufen | effektiver Rang (Entwurf) |
|---|---|---|---|---|
| `evC@0` / `evC@1` (überwacht) | 19,3 / 21,2 | 0,61 / 0,60 | 0,87 / 0,88 | 93 / 90 |
| **dasselbe Netz, nie trainiert** (3 Ziehungen) | 41,6 bis 45,0 | 0,42 bis 0,47 | 0,58 bis 0,60 | 71 bis 79 |
| kleine Bilder ohne Netz | 38,7 | 0,41 | 0,66 | – |

1. **Das 70-%-Ziel unterscheidet nichts.** 70 % von J0 sind beim R² 0,43. Zwei von drei nie trainierten Netzen schaffen das schon. Neu: J1 muss mindestens die Hälfte des Wegs vom untrainierten Netz zu J0 schaffen.
2. **Die Kollaps-Grenze taugt so nicht.** Rang 32 schafft jedes untrainierte Netz; an „kleinste Streuung über 0,05“ scheitert dagegen J0 selbst (tote Werte im Latent). Der Rang wird zum reinen Alarm.
3. **Der Endwert des heutigen Encoders sitzt zu rund 86 % am Anschlag** der letzten tanh. Dort kommt beim Nachlernen kaum etwas an. J1 bekommt keine tanh am Ausgang, bei J2 greift JEPA davor an.
4. **Die Drehung (P2) entscheidet nichts.** Aus zwei Latenten ist sie linear kaum lesbar, auch nicht bei J0 (R² unter 0,12); mit der Aktion dazu sind alle Netze so gut wie eine feste Tabelle je Aktion. Ob die Aktion genutzt wird, prüfe ich direkt am Vorhersager (Regel 2). Stillstände sind für eine Regel zu selten.
5. **J2 fehlt die Kontrolle.** Es übt auch mit beschrifteten Bildern weiter und könnte allein davon besser werden. Neu: J2-ohne, dasselbe Nachlernen ohne JEPA.
6. **Das Zimmer fehlt als Prüfung für J1.** Wer das nächste Bild vorhersagt, wird dafür belohnt, den Raum zu kennen. Genau das soll nie gelernt werden. Neu: Regel 5.
7. **Eine Hauptzahl statt „mindestens eine von vielen“**, sonst besteht irgendeine zufällig. Dazu drei Startwerte je Arm.
8. **Mehr Bewegungsbilder:** zu den 13 343 Paaren kommen 45 091 ältere Live-Paare (442 Läufe, umgerechnet wie bei `evC`, ohne Gyro). Sonst bliebe nach einem Fehlschlag offen, ob nur die Daten zu wenig waren.

## Daten
| Satz | Läufe | Verwendung |
|---|---|---|
| Lernen, Bewegung | 47 mit Rohbild, dazu 442 ältere | J1, J1-blind, JEPA-Teil von J2; keine Beschriftung |
| Lernen, Sonden | die 47 | Sonden anpassen |
| Auswahl | 14 (`vd16` und Stillstands-Läufe) | Kollaps-Alarm, sonst nichts |
| Prüfen | 30 aus dem Entwurf, dazu die 8 Live-Läufe vom 2027-01-02 | einmal am Ende |

- **Die 30 Prüfläufe sind nicht mehr unberührt:** In 6.1 sind sie schon mit neun Netzen gerechnet worden. An diesem Plan ist nach ihren Ergebnissen nichts eingestellt. Auf den 8 neuen Läufen hat noch keines meiner Netze gerechnet; sie werden auch einzeln berichtet.
- Auf den Worker gehen nur 48×48- und 16×16-Ausschnitte, Aktion, Kopfwinkel und Gyro-Drehung. Rohbilder bleiben lokal.

## Stufe A: Frage 1
| Arm | |
|---|---|
| **J1** | Encoder wie `evC` (ohne letzte tanh) von Null, sagt aus Bild, Aktion, Kopfbewegung und Gyro-Drehung das Latent des nächsten Bildes vorher |
| **J1-blind** | dasselbe, der Vorhersager bekommt für Aktion, Kopf und Gyro nur Nullen |
| zum Vergleich, ohne Training | J0 = `evC@0` und `evC@1`; untrainiertes Netz (3 Ziehungen); kleine Bilder |

Je drei Startwerte, 8 000 Schritte mit 256 Paaren, zur Hälfte neue, zur Hälfte ältere. Lehrer als gleitendes Mittel (0,996 bis 0,9995), Vorhersager mit 2 Schichten, Verlust: Abstand im Latent + Varianz (Ziel 1, Gewicht 1) + Kovarianz (0,04). Licht und Farbe werden in beiden Bildern unabhängig verändert. Es zählt der Lehrer im letzten Stand. Kollabiert ein Netz auf der Auswahl (effektiver Rang der Varianzen unter 10), werden alle sechs Läufe einmal mit Varianz-Gewicht 4 wiederholt; das wäre noch einmal dieselbe Rechenzeit und braucht ein neues Go.

**Hauptzahl:** Fehler des Dosenabstands, |ln(geschätzt/wahr)| × 100, mit einer linearen Sonde je Farbe auf eingefrorenen Merkmalen. Mittel je Lauf (ab 20 Dosen), dann über die Läufe, dann über die drei Startwerte.

**Regeln, alle nötig:**
1. **Kein Kollaps:** effektiver Rang der Varianzen auf den Prüfläufen mindestens 10 in allen drei Netzen (untrainiert 17 bis 25, J0 32 bis 34).
2. **Die Aktion wird genutzt:** Mit der echten Bewegung ist der Vorhersagefehler in jedem der drei Netze mindestens 10 % kleiner als mit der Bewegung eines anderen Schritts und kleiner als mit „nächstes Bild = dieses Bild“.
3. **Die Aktion hilft dem Sehen:** Hauptzahl von J1 mindestens 2 Punkte kleiner als bei J1-blind, Vorzeichentausch-Test über die Läufe einseitig p < 0,05.
4. **Genug gelernt:** J1 schafft mindestens die Hälfte des Abstands vom untrainierten Netz zu J0 und ist besser als die kleinen Bilder. Auf der Auswahl hieße das rund 32 (untrainiert 43,5, J0 20,3).
5. **Zimmer:** Wird alles hinter dem Tisch durch ein anderes Bild ersetzt, steigt die Hauptzahl bei J1 um höchstens 3 Punkte mehr als bei J0.

Berichtet, ohne zu entscheiden: Richtung zur Dose, nächste Dose ohne Farbe, Sichtbarkeit mit nur 5 Läufen, Drehung, wie gut das Latent den Standort im Zimmer kennt, die 8 neuen Läufe einzeln.

**Trennschärfe:** Zwischen zwei Netzen streut der Unterschied je Lauf um 3 bis 7 Punkte (8 Auswahl-Läufe). Bei rund 25 brauchbaren Prüfläufen besteht Regel 3, wenn J1 in Wahrheit 2 Punkte besser ist, in 40 bis 50 % der Fälle, bei 3 Punkten in 65 bis 95 %, bei 4 Punkten in mindestens 85 %. Ohne echten Unterschied besteht sie in höchstens 5 %.

## Stufe B: Frage 2, nur wenn Stufe A alle Regeln besteht
| Arm | |
|---|---|
| **J2** | Start bei `evC@0` und `evC@1`, kleine Lernrate, beschriftete Bilder wie bisher, dazu der JEPA-Verlust auf den Merkmalen vor der tanh |
| **J2-ohne** | genau dasselbe ohne JEPA-Verlust |

Je zwei Startwerte, 5 000 Schritte. Hauptzahl ist das, was dem Roboter fehlt: Dosen richtig gemeldet (nah und mittel, Mittel der Farben, Maß aus 6.1).
1. J2 besser als J2-ohne: mindestens 2 Punkte, Vorzeichentausch-Test über die Läufe p < 0,05.
2. Nichts verloren gegen den jeweiligen Start: Regel 3 und 5 a aus `PLAN_ENCODER_61.md`. Die 1,0 Punkte des Entwurfs sind zu eng, schon `evC@0` und `evC@1` liegen nah 9 Punkte auseinander.

## Was welches Ergebnis heißt
- **A und B bestanden:** Dann lohnt eine zweite Studie mit unbekannten Gegenständen. Mehr nicht: In diesen Bildern stehen nur unsere vier Dosen, über fremde Gegenstände sagt die Studie nichts.
- **A bestanden, B nicht:** Das Signal trägt, nützt dem heutigen Encoder aber nicht.
- **A an Regel 3 gescheitert, 4 bestanden:** Lernen ohne Beschriftung hilft, die Bewegung nicht. Dann ist es kein Argument für Aktions-JEPA.
- **Sonst rot:** Aktions-JEPA auf 48×48-Einzelbildern wird beendet. Weiter mit fremden Gegenständen im Simulator (6.3a) oder einem vortrainierten Netz auf dem PC. Kein zweiter Versuch mit anderen Einstellungen auf denselben Prüfläufen.

## Dauer
- **Stufe A:** sechs Trainings, je rund 30 bis 36 Minuten, zusammen 3 bis 3,5 Stunden auf dem Worker, dazu rund eine Viertelstunde Auswertung.
- **Stufe B:** rund 2,5 Stunden.
- Gerechnet aus der Dauer von 6.1 und einem Zeitvergleich je Schritt auf Thomas' PC, nicht auf dem Worker gemessen. Die 1 bis 2 Stunden des Entwurfs reichen nicht, wegen der drei Startwerte je Arm.
- Programme: `scripts/hexa_jepa63_export.py`, `netresearch/hexa_jepa.py`, `scripts/hexa_jepa63_judge.py` (geschrieben, bevor ein trainiertes Netz gelesen wurde).

## Was es vorher braucht
1. Prüfung durch antigravity: erledigt am 2027-01-02, alle Regeln und die Zweiteilung ohne Änderung freigegeben.
2. Thomas' eigenes Go: am 2027-01-02 für Stufe A und gleich für Stufe B. B läuft trotzdem nur, wenn A alle Regeln besteht.
3. Der Worker ist nur bis einschließlich 2027-01-03 freigegeben, danach frage ich neu.

## Vorhersage
Steht im LOGBUCH unter „Laufend / offen“.
