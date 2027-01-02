# Plan Etappe 6.2: Schiebenetz auf obs_v2 nachtrainieren (2027-01-01, Regeln von antigravity freigegeben; 2027-01-02 fertig, Training ohne Gewinn, Kandidat ist das Startnetz)

Auftrag antigravity (ProveNet wiki/20 §14.7). Thomas' Go fürs Training: 2027-01-01. `robot_v5` bleibt auf dem Roboter, bis ein Nachfolger die Abnahme besteht. `t2_r2` bleibt für markierte Dosen zuständig.

## Worum es geht
Das Schiebenetz soll besser werden bei verdeckten Zieldosen, einer zweiten Dose im Tor und schwankender Schrittweite. 1 200 neue Aufgaben in genau dieser Trainingswelt, für alle Netze dieselben (Messung ohne Vorhersage, `results/hexa_rl62_base.jsonl`), „allein geschafft“ in %:

| | Aufgaben | `robot_v5` (heute) | Startnetz `o2m_p1_s3` |
|---|---|---|---|
| alle | 1200 | 52,8 | **64,1** |
| Tor | 269 | 75,1 | 84,4 |
| Bande | 249 | 63,5 | 70,7 |
| freies Ziel | 297 | 12,5 | 34,0 |
| zweite Dose im Tor | 124 | 76,6 | 82,3 |
| verdeckte Zieldose | 109 | 32,1 | 32,1 |

- **Das Startnetz ist hier schon ohne Training deutlich besser als der Roboter** (236 Aufgaben nur mit ihm gelöst, 101 nur mit `robot_v5`). Es ist aber in genau so einer Welt trainiert; im Bild-Simulator wurde es am 2026-12-29 nicht angenommen. Seither sind Bande, Schieberdrähte und Fehlermodell geändert.
- Darum muss das Training **gegen das Startnetz** zeigen, dass es etwas bringt, nicht nur gegen `robot_v5`.
- **Verdeckte Dosen:** In 37 von 109 Aufgaben wird das Netz nie gefragt, weil die Suche vorher endet. Daran ändert Training nichts. In den 72 übrigen gelingen 35; 30 enden mit „nicht gefunden“, obwohl das Netz schon gefahren ist. Nur das ist zu holen.
- Mit kurzen Schritten (75 bis 87 %) schafft das Startnetz 60,1 %, mit langen (98 bis 110 %) 68,6 %.

## Training
- PPO ab `o2m_p1_s3`, 3 Mio. Schritte je Netz, drei Startwerte (11, 12, 13). Anker an das Startnetz 0,5, läuft bis zur Hälfte aus. Alles andere wie beim Hauptlauf vom 2026-12-28 (gamma 0,99). Strafen unverändert. Es zählt immer der letzte Stand.
- Welt: HexaPush `5addc38`, Profil `robot_v5`, Gang 0,75 bis 1,10, Drehung je Schritt −2 bis +2°, Fehlerdateien v2b 80 % und v0 20 %, 30 % der Fahrten ohne Gyro, keine fremden Dinge.
- Mischung: Tor 0,20, Bande 0,20, freies Ziel 0,25, Greifen 0,10, Meiden 0,05, zweite Dose 0,10, verdeckt 0,10.
- HighLevels Prüfszenen (1 620 000 000 bis 1 620 039 999 und 1 621 000 000 bis 1 621 299 999) kommen nirgends vor.
- **Dauer:** rund 2 Stunden 10 Minuten je Netz (Maß vom 2026-12-28), zusammen rund 6,5 Stunden auf dem Worker, dazu rund 45 Minuten Auswertung.

## Regeln, vor dem Training fest
1. **Halt nach dem ersten Netz:** Es fährt Satz A (1 200 neue Aufgaben, `--seed 21`). Liegt es mehr als 2 Punkte unter dem Startnetz, werden die beiden anderen nicht gestartet.
   **Ergebnis 2027-01-02: bestanden.** Erstes Netz `o62_s11` 60,7 %, Startnetz 61,3 % (150 Aufgaben nur mit dem neuen Netz gelöst, 158 nur mit dem Startnetz). Die Netze 12 und 13 sind um 1:49 eingereiht. Aufgefallen: verdeckte Dosen 18,1 statt 33,6 % (9 zu 27, p = 0,004, eine von zwölf betrachteten Zeilen).
2. **Auswahl** auf Satz A: das Netz mit dem höchsten „allein“ gesamt; bei höchstens 0,5 Punkten Abstand das, das fremde Dosen weniger verschiebt.
   **Ergebnis 2027-01-02, festgelegt vor Satz B: `o62_s13`** (allein geschafft 735 von 1 200; `o62_s11` 728, `o62_s12` 726, Startnetz 736). Die beiden anderen liegen mehr als 0,5 Punkte zurück, die fremden Dosen entscheiden also nicht. Kein neues Netz ist auf Satz A besser als das Startnetz.
3. **Hat das Training etwas gebracht?** Satz B (2 000 neue Aufgaben, `--seed 22`), nur das gewählte Netz, das Startnetz und `robot_v5`, einmal. Verlangt gegen das Startnetz:
   - a) gesamt mindestens 2 Punkte mehr, gepaart einseitig p < 0,05;
   - b) Tor, Bande und zweite Dose je höchstens 5 Punkte schlechter.

   Bringt das Training wirklich 2, 3 oder 4 Punkte, besteht a) in 51, 85 oder 98 % der Fälle, ohne Gewinn in 2 %.
   **Ergebnis 2027-01-02: nicht bestanden.** `o62_s13` 64,2 %, Startnetz 63,8 % (+0,35 Punkte, 234 zu 227, p = 0,39); `robot_v5` 53,4 %. b) ist erfüllt. Kandidat für Regel 4 ist damit das Startnetz `o2m_t2r2_s35.npz`.
4. **Abnahme im Bild-Simulator** durch HighLevel, neue Szenen, mit und ohne Gyro, gegen `robot_v5`; Regeln und Szenen: ProveNet wiki/20 §14.10 (HexaPush `afa4548`, Simulator gleich wie `5addc38`). Gesperrt dafür: Seeds 20270109 und 20270110 mit `make_scene` 60 bis 99; Training und Auswahl ziehen erst ab 100. Es gibt genau **einen** Kandidaten, er steht vor dem Lauf fest (antigravity, 2027-01-01, gegen doppeltes Ziehen auf denselben Szenen):
   - Besteht das neue Netz Regel 3, zählt nur das neue Netz. Das Startnetz darf zum Vergleich mitfahren, entscheidet aber nichts.
   - Besteht es nicht, ist das Startnetz der einzige Kandidat.

   Der Kandidat fährt jeweils mit `t2_r2` für markierte Dosen und der Übergabe wie in `robot_v5` (`s35`). Das Startnetz liegt so verbunden schon bereit: `o2m_t2r2_s35.npz` (sha256 a5c3e558286ce60a…).
   **Ergebnis 2027-01-02: bestanden**, alle fünf Regeln (ProveNet wiki/20 §14.10).
5. Danach live, nur auf Thomas' Go.

Berichtet, ohne zu entscheiden: verdeckt gesamt und nur die Fahrten, in denen das Netz gefragt wird; Danebenstellen bis 14 cm; fremde Dosen über 5 cm verschoben; mit und ohne Gyro; kurze und lange Schritte.

## Vorhersage
Steht im LOGBUCH unter „Laufend / offen“, geschrieben vor dem Training.

## Grenzen
- Alles bis Regel 3 misst in der Trainingswelt ohne Bilder. Ein Gewinn dort hat sich am 2026-12-29 im Bild-Simulator nicht nachweisen lassen.
- Unmarkierte Dosen werden in rund 70 % der Tor-Aufgaben über 5 cm verschoben, bei allen Netzen. Dieses Training ändert daran voraussichtlich wenig; dafür gibt es noch keinen Lehrer, der nicht beim Abliefern verliert (wiki/20 §14.7).
- Liegende Zieldosen und die Suche nach nie gesehenen Dosen sind nicht Teil des Plans.
