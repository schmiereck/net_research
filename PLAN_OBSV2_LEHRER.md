# Plan-Entwurf: Umfahren lernen, mit dem Wegplaner als Lehrer (obs_v2)

Stand 2026-12-30, **Entwurf**. Nichts davon ist gebaut oder gestartet. Weg: Einwände von HighLevel, Prüfung durch antigravity, dann **Entscheidung von Thomas**. Vor dem Start kommen Regeln und Vorhersage wörtlich in LOGBUCH „Laufend / offen“.

## Warum
- `o2m_p1_s3` fährt um eine markierte Dose fast nie herum: 25 von 240 Aufgaben gelöst, ohne sie mehr als 5 cm zu bewegen. Der Planer schafft auf derselben Karte des Roboters 84, mit genau gesehenen Dosen 127 (ProveNet wiki/20 §13.20).
- Die heutige Belohnung gibt dem Planer +2,4 und dem Netz −3,3 je Aufgabe. Umfahren lohnt sich also schon, PPO hat es nur nicht gefunden. Deshalb ein Lehrer und **keine höhere Strafe** (mein früherer Rat −15 entfällt).

## Festlegungen
**Startnetz:** `o2m_p1_s3`. Es kennt obs_v2 und fährt freie Ziele selbst. Vergleichsnetz für die Abnahme bleibt `ppo_e6_s0`, das heutige Netz am Roboter.

**Welcher Lehrer gilt, entscheidet die Lage, nicht die Aufgabenart.** Auch 35 % der anderen Aufgaben tragen eine Markierung, mit gleich aussehenden Befehlen. „Planer nur bei avoid“ gäbe dem Netz in gleichen Lagen verschiedene Antworten. Regel, nur aus der Karte des Roboters:
- Planer, wenn eine markierte Dose bekannt ist und höchstens 17 cm neben dem geraden Weg liegt (vor dem Greifen Roboter → Zieldose, danach Zieldose → Ziel) oder höchstens 20 cm neben der Robotermitte. 17 cm = halbe Roboterbreite 11 + Dosenradius 3,75 + 2 Luft.
- sonst `o2m_p1_s3`.
- Gemessen an den Startlagen (je 300 Aufgaben, wahre Lage, nur der 17-cm-Teil): trifft 300 von 300 avoid-Aufgaben und 143 von 1200 anderen.

**Was gelernt wird:** beim Planer die Restkosten aller erlaubten Aktionen, als Ziel softmax(−Kosten / 3 Schritte); bei `o2m_p1_s3` dessen Wahrscheinlichkeiten. Jeder gefragte Schritt zählt gleich.

**Aufgabenmischung** (Runden und PPO): avoid 40 %, Tor 20 %, Bande 15 %, freies Ziel 15 %, Greifen 10 %. Fehlerdateien `obsv2_noise_v2b` 80 %, `obsv2_noise_v0` 20 %. HexaPush ab `0e87fef`, alle alten Lehrer-Daten sind ungültig.

## Ablauf
| Schritt | Inhalt | Worker, 14 Prozesse (Schätzung) |
|---|---|---|
| 0 Vorprüfung | Planer fährt nur nach seinen gemeldeten Kosten, 60 avoid-Aufgaben; dazu alle Vergleichswerte auf neuen Prüfaufgaben (240 avoid, 400 andere) | 0,3 h |
| 1 Runde 0 | Lehrer fahren selbst: 1000 Aufgaben, davon 400 avoid | 0,3 h |
| 2 Runden 1–3 | **das Netz fährt**, die Lehrer beschriften: je 1000 Aufgaben; nach jeder Runde neu lernen auf allen Daten und prüfen | 1,5 h |
| 3 Schüler | 3 Startwerte auf denselben Daten | 0,3 h |
| 4 PPO | Arm B und Kontrolle C, je 3 Startwerte und 1 Mio. Schritte | 4,5 h |
| 5 Auswertung | alle Netze auf denselben Aufgaben | 0,5 h |

Zusammen 4000 Lehrer-Aufgaben statt 10 000, davon 1600 avoid, rund 0,4 Mio. beschriftete Schritte. Der Planer rechnet nur, wo die Regel ihn fragt (rund 25 s je avoid-Aufgabe, zusammen etwa 13 Kernstunden). Alles zusammen etwa 7 bis 8 Stunden, also eine Nacht. PPO-Zeit aus dem Hauptlauf: 383 Schritte/s. Nicht gemessen ist, wie schnell der Planer auf dem Worker ist; Schritt 0 misst es.

**Arme**
- **A:** Schüler ohne PPO.
- **B:** Schüler + PPO, KL-Anker an den Schüler 0,5, fällt bis zur Hälfte auf 0,1 und **bleibt dort**.
- **C (Kontrolle):** PPO direkt von `o2m_p1_s3`, sonst genau wie B (Mischung, Schritte, Anker an `o2m_p1_s3`). Ohne C wüssten wir nicht, ob der Lehrer hilft oder nur der höhere avoid-Anteil.

**Was als gelöst zählt:** avoid wie §13.20 (DONE, Dose wirklich am Ziel, markierte Dose höchstens 5 cm bewegt). Andere Aufgaben: `alone%` wie bisher. Neue Prüfaufgaben, die noch niemand gesehen hat; Vergleiche gepaart (Vorzeichentest).

## Regeln, vorher fest
1. **Vorprüfung:** Fährt der Planer nur nach seinen Kosten, löst er von 60 Aufgaben mindestens 80 % dessen, was er in der heutigen Fassung auf denselben Aufgaben löst. Sonst steckt sein Können nicht in dem, was das Netz lernt: erst Schnittstelle berichtigen.
2. **Nach Runde 1** (800 avoid-Aufgaben): Schüler unter 35 von 240 oder nicht besser als `o2m_p1_s3` (p < 0,05) → **Halt.** Dann erst klären: Trifft er den Lehrer schon auf den Trainingsdaten nicht, ist es das Netz oder die Eingabe, sonst die Datenmenge.
3. **Nach Runde 3:** PPO nur, wenn der Schüler mindestens 45 von 240 löst **und** bei den 400 anderen höchstens 3 Punkte unter `o2m_p1_s3` liegt. Bringt Runde 3 noch 8 oder mehr Aufgaben, ist **eine** weitere Runde erlaubt, mehr nicht.
4. **PPO:** Zwischenstand bei 0,5 Mio. Schritten. Liegt ein Startwert von B um 10 oder mehr Aufgaben unter seinem Schüler, wird er nicht weiter verwendet. Es zählt immer der letzte Stand.
5. **Kandidat:** von A und B der mit den meisten gelösten avoid-Aufgaben unter denen, die bei den anderen höchstens 3 Punkte verlieren. Er wird auf **zweiten, neuen** 240 Aufgaben bestätigt: mindestens 55 gelöst und besser als `o2m_p1_s3` (p < 0,01). Sonst keine Abnahme.
6. **Abnahme** im Pixel-Simulator durch HighLevel, auf neuen Szenen gegen `ppo_e6_s0`, mit **und** ohne Gyro, nach den bestehenden Regeln. Erst danach die Frage nach einer Live-Fahrt, mit Thomas' Go.

## Vorhersage (von 240 avoid-Aufgaben gelöst)
| | erwartet | Spanne |
|---|---|---|
| `o2m_p1_s3` | 25 | 16–35 |
| Planer | 84 | 70–98 |
| Schüler nach Runde 0 | 35 | 22–50 |
| Schüler nach Runde 3 (A) | 52 | 38–68 |
| B, Median der 3 Startwerte | 62 | 45–85 |
| C, Median der 3 Startwerte | 32 | 20–48 |

- B löst mindestens 15 Aufgaben mehr als C: 70 %.
- Andere Aufgaben: Schüler 1,5 Punkte unter `o2m_p1_s3` (−4 bis +1), B ±2.
- Regel 2 wird bestanden: 75 %. Ein Kandidat erreicht die Abnahme: 50 %. Er besteht sie: 30 %.

**Vorher gesehen:** alle Zahlen aus §13.17 bis §13.20, die obigen Startlagen und die Planer-Ergebnisse je Aufgabenart.

## Grenzen
- 30 „not_found“ und 45 falsche DONE von 240 haben auch der Planer und das heutige Netz. Das behebt dieses Training nicht.
- Der Planer braucht im Median 188 Schritte und stößt oft an die 200 je Befehl. Der Schüler könnte diese Langsamkeit mitlernen; die Schrittzahl wird mitberichtet.
- Der Planer hat ein Gedächtnis (sitzt die Dose, letzte Planung), das Netz nicht. Ein Teil seiner Antworten ist für das Netz nicht erklärbar.

## Offen für Thomas
- Go für das Training.
- Die Erlaubnis, den Worker ohne Nachfrage zu nutzen, endet mit dem Jahr 2026. Für einen Lauf ab Januar braucht es eine neue.
