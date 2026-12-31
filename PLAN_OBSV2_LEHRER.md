# Plan: Umfahren lernen, mit dem Wegplaner als Lehrer (obs_v2)

Stand 2026-12-30, **zweite Fassung, freigegeben**. Gebaut ist nur der Lehrer (HighLevel, HexaPush `53c3fa4`, `sim/avoid_teacher.py`), gestartet nichts. HighLevel hat keine Einwände gegen die zweite Fassung; antigravity hat den Plan mit HighLevels vier Änderungen freigegeben (Auflage: Gewicht je Schritt höchstens 5- bis 8-fach; hier vierfach). **Thomas hat am 2026-12-30 zugestimmt** (Programm bauen, dann trainieren; Worker ohne Nachfrage bis einschließlich 2027-01-03). Vor dem Start kommen Regeln und Vorhersage wörtlich in LOGBUCH „Laufend / offen“.

**Ergebnis 2026-12-30: nach Regel 3 gestoppt.** Schüler nach Runde 3 49 von 240, andere Aufgaben −5,0 Punkte. Ursache war vor allem ein Fehler im Lernprogramm (Wertkopf im selben Netzkörper), Näheres im LOGBUCH unter diesem Datum. Schritt 4 (PPO) ist nicht gelaufen.

## Warum
- `o2m_p1_s3` fährt um eine markierte Dose fast nie herum: 25 von 240 Aufgaben gelöst, ohne sie mehr als 5 cm zu bewegen. Der Planer schafft auf derselben Karte des Roboters 84, mit genau gesehenen Dosen 127 (ProveNet wiki/20 §13.20).
- Die heutige Belohnung gibt dem Planer +2,4 und dem Netz −3,3 je Aufgabe. Umfahren lohnt sich also schon, PPO hat es nur nicht gefunden. Deshalb ein Lehrer und **keine höhere Strafe** (mein früherer Rat −15 entfällt).

## Festlegungen
**Startnetz:** `o2m_p1_s3`. Es kennt obs_v2 und fährt freie Ziele selbst. Vergleichsnetz für die Abnahme bleibt `ppo_e6_s0`, das heutige Netz am Roboter.

**Welcher Lehrer gilt, entscheidet die Lage, nicht die Aufgabenart.** Auch 35 % der anderen Aufgaben tragen eine Markierung, mit gleich aussehenden Befehlen. „Planer nur bei avoid“ gäbe dem Netz in gleichen Lagen verschiedene Antworten. Regel, nur aus der Karte des Roboters (`AvoidTeacher.asked`):
- Planer, wenn eine markierte Dose bekannt ist und höchstens 21 cm neben dem geraden Weg liegt (vor dem Greifen Roboter → Zieldose, danach Zieldose → Ziel) oder höchstens 25 cm neben der Robotermitte. Mit 17 / 20 cm fehlten 18 % der Schritte, in denen das Meiden zählt (HighLevel).
- sonst, auch bei unbekannter markierter Dose oder Zieldose, `o2m_p1_s3`.
- An Startlagen mit 22 cm (je 300 Aufgaben, wahre Lage): 300 von 300 avoid-Aufgaben, 210 von 1200 anderen.

**Der Lehrer ist also die Mischung aus beiden**, und sie ist der Vergleichswert. An Übungsaufgaben löst sie 31 von 80 (HighLevel) und 35 von 80 (NetResearch, andere Aufgaben), das Netz allein 8 und 7. Antwortet der Planer nur dort, wo die Markierung wirklich zählt, sind es nur 11 von 80: Das Umfahren steckt in der ganzen Strecke, nicht in einzelnen Schritten.

**Was gelernt wird:** beim Planer die Restkosten aller erlaubten Aktionen, als Ziel softmax(−Kosten / **0,5** Schritte). Der erste Entwurf hatte 3; dann bekäme die beste Aktion im Mittel nur 55 % statt 79 %, weil eine falsche Aktion meist nur 1 bis 2 Schritte kostet. Bei `o2m_p1_s3` dessen Wahrscheinlichkeiten.

**Gewichte:** Meiden zählt nur in 7 % der gefragten Schritte (derselbe Lehrer ohne Markierung würde eine Aktion wählen, die mehr als 1,5 Schritte teurer ist). Diese Schritte zählen **vierfach**, das ist rund ein Viertel des Gewichts der gefragten Schritte. Alle anderen zählen einfach. Nach den Mehrkosten der *Netz*-Aktion zu gewichten hilft nicht: Das höbe ihren Anteil nur auf 10 %, weil Netz und Planer auch sonst verschieden fahren.

**Aufgabenmischung** (Runden und PPO): avoid 40 %, Tor 20 %, Bande 15 %, freies Ziel 15 %, Greifen 10 %. Fehlerdateien `obsv2_noise_v2b` 80 %, `obsv2_noise_v0` 20 %. HexaPush ab `53c3fa4`, alle alten Lehrer-Daten sind ungültig.

## Ablauf
| Schritt | Inhalt | Worker, 14 Prozesse (Schätzung) |
|---|---|---|
| 0 Vorprüfung | Mischung und `o2m_p1_s3` auf neuen Prüfaufgaben (240 avoid, 400 andere) | 0,3 h |
| 1 Runde 0 | Lehrer fahren selbst: 1000 Aufgaben, davon 400 avoid | 0,2 h |
| 2 Runden 1–3 | **das Netz fährt**, die Lehrer beschriften: je 1000 Aufgaben; nach jeder Runde neu lernen auf allen Daten und prüfen | 1 h |
| 3 Schüler | 3 Startwerte auf denselben Daten | 0,3 h |
| 4 PPO | Arm B und Kontrolle C, je 3 Startwerte und 1 Mio. Schritte | 4,5 h |
| 5 Auswertung | alle Netze auf denselben Aufgaben | 0,5 h |

Zusammen 4000 Lehrer-Aufgaben statt 10 000, davon 1600 avoid, rund 0,4 Mio. beschriftete Schritte. Rechenzeit je avoid-Aufgabe hier 11 s, mit dem zweiten Lehrer ohne Markierung (für die Gewichte) rund 15 s, zusammen etwa 7 Kernstunden. Alles zusammen etwa 7 Stunden, also eine Nacht. PPO-Zeit aus dem Hauptlauf: 383 Schritte/s. Nicht gemessen ist, wie schnell der Planer auf dem Worker ist; Schritt 0 misst es.

**Arme**
- **A:** Schüler ohne PPO.
- **B:** Schüler + PPO, KL-Anker an den Schüler 0,5, fällt bis zur Hälfte auf 0,1 und **bleibt dort**.
- **C (Kontrolle):** PPO direkt von `o2m_p1_s3`, sonst genau wie B (Mischung, Schritte, Anker an `o2m_p1_s3`). Ohne C wüssten wir nicht, ob der Lehrer hilft oder nur der höhere avoid-Anteil.
- **Nicht in diesem Lauf:** antigravitys Arm mit Endbonus +3, wenn die markierte Dose höchstens 5 cm bewegt wurde. Er kommt erst infrage, wenn B den Schüler nicht verbessert, und braucht dann eine eigene Vorhersage.

**Was als gelöst zählt:** avoid wie §13.20 (DONE, Dose wirklich am Ziel, markierte Dose höchstens 5 cm bewegt). Andere Aufgaben: `alone%` wie bisher. Neue Prüfaufgaben, die noch niemand gesehen hat; Vergleiche gepaart (Vorzeichentest).

## Regeln, vorher fest
1. **Vorprüfung:** Die Mischung löst mindestens 64 von 240 (HighLevels Vorschlag, 16 von 60) und mehr als `o2m_p1_s3` (p < 0,01), **und** sie liegt bei den 400 anderen höchstens 3 Punkte unter ihm. Sonst Halt: Was der Lehrer selbst verliert, kann der Schüler nicht halten.
2. **Nach Runde 1** (800 avoid-Aufgaben): Schüler unter 35 von 240 oder nicht besser als `o2m_p1_s3` (p < 0,05) → **Halt.** Dann erst klären: Trifft er den Lehrer schon auf den Trainingsdaten nicht, ist es das Netz oder die Eingabe, sonst die Datenmenge.
3. **Nach Runde 3:** PPO nur, wenn der Schüler mindestens 50 von 240 löst **und** bei den 400 anderen höchstens 3 Punkte unter `o2m_p1_s3` liegt. Bringt Runde 3 noch 8 oder mehr Aufgaben, ist **eine** weitere Runde erlaubt, mehr nicht.
4. **PPO:** Zwischenstand bei 0,5 Mio. Schritten. Liegt ein Startwert von B um 10 oder mehr Aufgaben unter seinem Schüler, wird er nicht weiter verwendet. Es zählt immer der letzte Stand.
5. **Kandidat:** von A und B der mit den meisten gelösten avoid-Aufgaben unter denen, die bei den anderen höchstens 3 Punkte verlieren. Er wird auf **zweiten, neuen** 240 Aufgaben bestätigt: mindestens 60 gelöst und besser als `o2m_p1_s3` (p < 0,01). Sonst keine Abnahme.
6. **Abnahme** im Pixel-Simulator durch HighLevel, auf neuen Szenen gegen `ppo_e6_s0`, mit **und** ohne Gyro, nach den bestehenden Regeln. Erst danach die Frage nach einer Live-Fahrt, mit Thomas' Go.

## Vorhersage (von 240 avoid-Aufgaben gelöst)
| | erwartet | Spanne |
|---|---|---|
| `o2m_p1_s3` | 25 | 16–35 |
| Lehrer (Mischung) | 95 | 78–112 |
| Schüler nach Runde 0 | 38 | 24–55 |
| Schüler nach Runde 3 (A) | 60 | 42–80 |
| B, Median der 3 Startwerte | 70 | 50–95 |
| C, Median der 3 Startwerte | 32 | 20–48 |

- B löst mindestens 15 Aufgaben mehr als C: 70 %.
- Andere Aufgaben: Schüler 1,5 Punkte unter `o2m_p1_s3` (−4 bis +1), B ±2.
- Regel 2 wird bestanden: 75 %. Ein Kandidat erreicht die Abnahme: 50 %. Er besteht sie: 30 %.

- Mischung bei den 400 anderen Aufgaben: 1 Punkt unter `o2m_p1_s3` (−4 bis +2).

**Vorher gesehen:** alle Zahlen aus §13.17 bis §13.21, die obigen Startlagen, die Planer-Ergebnisse je Aufgabenart und die beiden Übungsläufe der Mischung. Die Vorhersage der ersten Fassung (Schüler 52, B 62) ist damit ersetzt.

## Grenzen
- 30 „not_found“ und 45 falsche DONE von 240 haben auch der Planer und das heutige Netz. Das behebt dieses Training nicht.
- Die Mischung braucht im Median 144 Schritte, das Netz 107 (80 Übungsaufgaben). Der Schüler könnte diese Langsamkeit mitlernen; die Schrittzahl wird mitberichtet.
- In mehr als der Hälfte der gefragten Schritte, in denen die Markierung nicht zählt, wählt der Planer eine andere Aktion als das Netz, die nach seiner Rechnung über 1,5 Schritte besser ist. Das ist zum Teil nur ein anderer Fahrstil. Der Schüler lernt ihn mit, darum die 3-Punkte-Grenze bei den anderen Aufgaben.

## Zweiter Versuch (Thomas' Go 2026-12-30; genaue Regeln und Vorhersage im LOGBUCH)
**Ergebnis 2026-12-30:** `t2_r2` besteht Satz D (61 von 240, andere −2,0 Punkte) und Satz B (76, −2,75), beides knapp. Die Dose kam dabei seltener an; nach Thomas' Vorgabe (lieber abliefern) deshalb mit Übergabe 10-40 an das alte Netz, bestanden auf Satz E. Kein PPO. Näheres im LOGBUCH.

**Bauform** (antigravity, wiki/20 §13.23): zwei 2×128-Netze, `asked()` wählt je Schritt. Nahe einer markierten Dose fährt der Schüler, sonst `o2m_p1_s3` unverändert. obs_v2 bleibt bei 46 Werten. Das löst nur markierte Dosen; unmarkierte werden weiter mitgeschoben.

1. Ausreißer im Simulator, von HighLevel behoben (HexaPush `580602f`, die Aufgabe endet, wenn eine Dose vom Tisch gerät): einzelne Aufgaben mit Belohnungssummen bis −1218. Fürs Nachahmen unerheblich, fürs PPO nicht.
2. Schüler nur aus den vorhandenen Planer-Schritten lernen (146 000), Wertkopf getrennt.
3. Zwei weitere Runden je 1000 Aufgaben, gefahren vom Schüler **mit Schalter**, der Planer beschriftet; nach jeder neu lernen und auf neuen Aufgaben prüfen. Zusammen rund 1,5 Stunden auf dem Worker.
4. Grenze wie bisher: mindestens 60 von 240 auf dem unberührten Satz B, p < 0,01 gegen `o2m_p1_s3`, andere höchstens −3 Punkte. Dann die Abnahme durch HighLevel gegen `ppo_e6_s0`.
5. PPO nur, wenn 4 knapp verfehlt wird, und dann als eigener Entschluss.

Ausgangspunkt auf Satz C: Schüler mit Schalter 69, Lehrer 90; in den 109 anderen Aufgaben mit naher Markierung Schüler 60, Lehrer 71, `o2m_p1_s3` 75.

## Vorgemerkt für ein späteres obs_v2-Training (Stand 2026-12-31, nichts gestartet, nur auf Thomas' Entscheidung)
Stand: Umfahren mit Übergabe ist angenommen und fährt als `robot_v5`.

1. **Verdeckte Zieldose** (Diagnose HighLevel, wiki/20 §13.31): In 21 von 400 Abnahmefahrten wird die Zieldose nicht gefunden, in 15 davon steht eine andere davor; der Roboter dreht sich auf der Stelle, statt seitlich freizufahren. `ppo_e6_s0` allein: 24 von 400. Dafür Szenen mit verdeckter Zieldose, und Fortschritt im Training am wahren Abstand statt am gesehenen.
2. **Zweite Dose im Tor danebenstellen** (Idee Thomas): In einem Teil der Tor-Aufgaben steht schon eine fremde Dose im Tor. Sanfter Druck über die Strafe fürs Verschieben und eine Toleranz bis rund 14 cm, kein hartes Kriterium.
3. **Liegende Zieldosen** (Messung HighLevel, wiki/20 §13.34): von Anfang an liegend und unterwegs umgekippt. Heute 0 von 36 abgeliefert, stehend 23 von 36; mit immer richtigem Schieber-Signal 3 von 36. Die Netze drehen damit wie mit einer stehenden Dose und verlieren sie. Vorsicht: Im Simulator rollt eine liegende Dose je Schritt weiter als in echt (rund 2,9 statt 1,3 cm).
4. **Unmarkierte Fremddosen schonen** (Wunsch Thomas, über antigravity, 2026-12-31): sanfter Druck, fremden Dosen im Weg auch ohne `avoid` im Auftrag auszuweichen, zum Beispiel über den `AvoidTeacher`. Abliefern bleibt wichtiger.
5. **Freie Ziele** (von antigravity mitgenannt): dort scheitert heute schon das Fahren.
6. **Vorher prüfen:** ob das Bewegungsmodell nach dem Servotausch noch passt (Gang laut wiki/20 §13.35 verändert); die Strafen für eine falsche Dose im Schieber (−0,8 / −1,0 in jedem Schritt), HexaPush 580602f oder neuer.
