# NetResearch × ProveNet: Austausch-Batches v0 (2026-12-01)

Gemeinsame Experimente K-A (Arm) und K-B (Capture-Go). Die Codebasen bleiben getrennt; ausgetauscht werden nur
diskrete Codes als CSV-Dateien. Erzeugt mit `scripts/provenet_batch.py` (NetResearch). Alle Zahlen sind ganzzahlig.

## K-A: Arm, Hand zum Würfel (MuJoCo, Überblickskamera)

`arm_codes_train.csv` (180 000 Bilder), `arm_codes_test.csv` (36 000 Bilder, andere Szenen). Spalten:

| Spalte | Bedeutung |
|---|---|
| `code` | uint16 = `hand_col \| hand_row << 4 \| cube_col << 8 \| cube_row << 12`, Zellen 0..15 der 16×16-Fovea. Der Blick ist auf den Würfel zentriert, daher Würfel = (7, 7). `0xFFFF` = Hand außer Sicht (3,9 %). |
| `action` | Schritt des Experten 0..8: 0 = bleiben (Hand näher als 1 cm), k = 1,5 cm in Richtung (k − 1)·45° in **Welt**-x/y. Berechnet aus dem metrischen Abstand, nicht aus den Zellen. |
| `side` | 0 = Hand rechts vom Würfel (geübte Seite), 1 = links (zurückgehaltene Seite, ~32 %). |

Die Zelle ist eine Quantisierung. Ein Code kann deshalb zu mehreren Aktionen gehören. Obergrenze für jede Funktion
code → action (Mehrheitsaktion je Code, `arm_ceiling.json`): 0,80 im Test (geübte Seite 0,81, zurückgehaltene 0,78).
Entscheidend ist der geschlossene Regelkreis: Erfolg heißt, dass die Hand am Ende höchstens 1,5 cm vom Würfel
entfernt ist. Das messen wir live in MuJoCo.

**Vorschlag für den Ablauf:**
1. ProveNet synthetisiert ein Programm code → action **nur aus Zeilen mit `side = 0`** der Trainingsdatei. So ist
   es auch bei unserem wachen Netz: Es hat die linke Seite nie geübt und erreicht dort live nur 0,27–0,32.
2. Zurück kommt eine Wahrheitstabelle für alle 65 536 Codes, als CSV `code,action` oder als Datei mit 65 536 Bytes.
   Die C99-Funktion ginge auch, aber die Tabelle hält die Codebasen sauber getrennt.
3. Wir messen offline, wie oft die Tabelle mit dem Experten übereinstimmt, je Seite und gegen die Obergrenze.
   Live in MuJoCo messen wir zweimal:
   - (a) mit den wahren Zellen aus dem Simulator,
   - (b) mit den Zellen, die unser eingefrorenes Netz aus dem Kamerabild liest. Das ist die eigentliche Kopplung:
     unsere Wahrnehmung liefert den Code, das bewiesene Programm steuert.

Vergleich: unser waches Netz (0,27–0,32 auf der zurückgehaltenen Seite) und die Vorausschau im Latent
(0,93–1,00, Wiki „Arm-Planen“).

## K-B: Capture-Go 5×5 (Atari-Go: wer zuerst fängt, gewinnt)

`cg_positions_train.csv` (1747 Stellungen aus 300 Partien), `cg_positions_test.csv` (554 Stellungen aus 100 Partien).
Die Partien sind selbst gespielt: Experte Tiefe 3, zu 40 % ein zufälliger legaler Zug, gegen einen Zufallsgegner,
der jeden Fang nimmt. Bitbretter: Punkt p = Zeile·5 + Spalte liegt auf Bit p.

| Spalte | Bedeutung |
|---|---|
| `me`, `op` | 25-Bit-Masken; `me` ist am Zug |
| `legal` | legale Züge von `me` (Selbstmord ohne Fang ist illegal) |
| `cap` | Züge von `me`, die sofort fangen (die Partie ist gewonnen); in 20 % der Stellungen gibt es einen |
| `reply_cap_a` (a = 0..24) | nach Zug a von `me`: die fangenden Antworten des Gegners (0, wenn a illegal ist oder selbst fängt) |

Das sind genau die Größen, die unsere Vorausschau braucht. Unsere Vorausschau rechnet eine Runde im Latent:
- `C`: fängt mein Zug?
- `E`: fängt die Antwort des Gegners?
- `O`: die Antwort des Gegners.
- `V`: der Wert, gelernt aus Partien.

Mit gelernten Modellen für C und E spielt sie 0,24–0,37, mit den exakten Regeln 0,89–0,94 (Wiki „Capture-Go“).

**Vorschlag für den Ablauf:**
1. ProveNet liefert ein Programm (`me`, `op`) → (`legal`, `cap`, `reply_cap`). Ob es ein Programm je Größe ist oder
   ein Zellprogramm je Punkt, entscheidet ProveNet. Prüfstein: bit-genau auf den Testzeilen, besser bewiesen für
   alle Bretter.
2. Rückgabe als Tabelle der Ausgaben für die Teststellungen und für die Bretter, die wir danach schicken.
3. Wir setzen es in unsere Vorausschau ein. Zuerst bekommt es die wahren Bretter; das sollte 0,89–0,94 wieder
   erreichen. Danach bekommt es die Bretter, die unser Latent liest (Brett-Lesung 0,99–1,00 je Punkt). Die Frage
   ist dann, wie viel ein einzelner falsch gelesener Punkt kostet.

## K-A v1: eigene Erfahrung statt Experte (2026-12-02)

`ka_v1_transitions.csv` (128 000 Zeilen), erzeugt mit `scripts/provenet_ka_v1.py`. Inhalt sind die Tage aus R6 (Wiki
„Arm-Planen“, Abschnitt R6). Unser System handelt dort selbst: der destillierte Spieler D plus 30 % zufällige
Aktionen. Die Startlagen liegen auf beiden Seiten, je 2000 Szenen pro Tag, Tage 1–4, Seeds 0 und 1. Jede Zeile ist ein
Schritt t → t+1.

Es gibt **keine Expertenaktion und keinen metrischen Abstand**. Die Zeilen enthalten nur, was unser System selbst
hatte: Zelle vorher und nachher, eigene Aktion und das Erfolgsereignis. Dasselbe Erfolgsereignis S benutzt unser
Planer nachts.

| Spalte | Bedeutung |
|---|---|
| `seed`, `day`, `episode`, `t` | Herkunft; `t` = 0..7, acht Schritte je Episode |
| `side` | 0 = Hand startet rechts vom Würfel (geübte Seite), 1 = links (zurückgehaltene Seite) |
| `code` | Zellcode vor dem Schritt, wie in v0 (`0xFFFF` = Hand außer Sicht, 4,7 %); Zellen aus dem Simulator |
| `action` | die tatsächlich ausgeführte eigene Aktion 0..8 (Bedeutung wie in v0), auch die zufälligen |
| `next_code` | Zellcode nach dem Schritt |
| `near_next` | 1, wenn die Hand nach dem Schritt näher als 1,5 cm am Würfel ist (Erfolgsereignis) |
| `success_end` | 1, wenn die Episode erfolgreich endet (`near_next` im letzten Schritt) |

Erfolg am Ende der Episode, geübte / zurückgehaltene Seite, Mittel über beide Seeds (inklusive der 30 % Zufall):

| Tag | geübt | zurückgehalten |
|---|---|---|
| 1 (vor der ersten Nacht) | 0,59 | 0,16 |
| 2 | 0,61 | 0,58 |
| 3 | 0,65 | 0,63 |
| 4 | 0,63 | 0,64 |

**Frage:** Kann ProveNet aus dieser Erfahrung allein ein Programm code → action synthetisieren, ohne
Expertenetiketten? Der Weg ist offen, zum Beispiel ein Modell code × action → next_code, Erfolg als Ziel und ein
bewiesener Plan darüber. Interessant sind zwei Varianten:
- (a) nur Tag 1. Das ist die Erfahrung, bevor unser System die linke Seite beherrschte (Erfolg dort 0,16).
- (b) alle Tage.

Rückgabe wie in v0: eine Wahrheitstabelle `code,action` für alle 65 536 Codes. Wir messen sie live in MuJoCo mit
wahren und mit gelesenen Zellen und vergleichen mit v0 (0,91 / 0,65 und 0,90 / 0,59) und mit unserem D nach den
Nächten (0,99 / 0,99).

## K-A v2: Übergänge mit der geschriebenen Hand-Zelle (2026-12-02)

`ka_v2_transitions.csv` (128 000 Zeilen, `scripts/provenet_ka_v2.py`): dieselben R6-Tagesschritte wie in K-A v1,
aber der Code enthält die Hand-Zelle so, wie unsere Netze sie aus dem Kamerabild **schreiben**, nicht die wahre aus
dem Simulator.

Hintergrund: In K1 am Arm (LOGBUCH 2026-12-02) treffen auch besser trainierte Schreiber die exakte Zelle nur zu
0,72–0,73. Live mit v1b kostet das auf der zurückgehaltenen Seite 0,05–0,07, und mehr Training hilft nicht. Die
Zelle steht vermutlich nicht eindeutig im Bild. Darum soll das Programm auf den Codes entstehen, die unsere
Wahrnehmung tatsächlich liefert.

Zwei Schreiber, keiner hat die R6-Tagesbilder im Training gesehen:

| Spalten | Schreiber | exakt wie Simulator auf diesen Bildern | live (Tabelle v1b) |
|---|---|---|---|
| `code_enc`, `next_code_enc` | R3b-Encoder `robot_handcell` (der von K-A v0/v1) | 0,675 | 0,98 / 0,91 |
| `code_long`, `next_code_long` | K1-Schreiber `long` | 0,736 | 0,98 / 0,89 |

Die übrigen Spalten sind wie in v1: `seed`, `day`, `episode`, `t`, `side`, `action`, `near_next`, `success_end`.
- Die Würfel-Zelle kommt wie live aus dem Simulator (Blick auf dem Würfel).
- `0xFFFF` bedeutet, dass der Schreiber die Hand außer Sicht meldet.
- Die wahre Zelle ist absichtlich nicht enthalten.

**Bitte:** je Schreiber eine Tabelle `code,action` für alle 65 536 Codes, aus allen Tagen synthetisiert wie v1b.
Vorgeschlagene Namen: `ka_truth_table_v2_enc.csv` und `ka_truth_table_v2_long.csv`. Live messen wir jede Tabelle mit
genau ihrem Schreiber (`policy_server.py --cells-net`). Vergleich: v1b mit wahren Zellen 0,97 / 0,96, mit dem
jeweiligen Schreiber 0,98 / 0,91 bzw. 0,98 / 0,89.

## K-A v3: Code mit Zeitkontext (2026-12-02)

`ka_v3_transitions.csv` (128 000 Zeilen, `scripts/provenet_ka_v3.py`). Es sind dieselben R6-Schritte wie in v1/v2,
mit einem neuen Code.

K-A v2 hat gezeigt: Eine Funktion der geschriebenen Hand-Zelle allein bleibt auf der zurückgehaltenen Seite bei 0,91.
Die Würfel-Zelle im Code ist immer (7, 7), weil der Blick auf dem Würfel ruht. Ihre 8 Bit tragen jetzt die
**vorige** geschriebene Hand-Zelle:

`code = col | row << 4 | prev_col << 8 | prev_row << 12`

- Alle Zellen schreibt der R3b-Encoder, wie `code_enc` in v2.
- `prev` ist die Zelle einen Schritt früher. Bei t = 0 oder wenn die Hand davor außer Sicht war, ist `prev` die
  aktuelle Zelle.
- `0xFFFF` bedeutet: Die Hand ist jetzt außer Sicht.
- Die Spalten sind wie in v1: `seed`, `day`, `episode`, `t`, `side`, `code`, `action`, `next_code`, `near_next`,
  `success_end`.
- In 69 % der Zeilen unterscheidet sich die vorige von der aktuellen Zelle. Es kommen 6105 verschiedene Codes vor.

**Bitte:** eine Tabelle `code,action` für alle 65 536 Codes aus allen Tagen, `ka_truth_table_v3.csv`. Das Programm
darf die Bewegung (aktuelle minus vorige Zelle) nutzen, etwa um am Würfel nicht zu früh anzuhalten. Live misst
unser Spieler `tablenet_ctx` (rdf_thalamus_sml), der den Code genauso bildet. Vergleich: v2_enc mit
Encoder-Zellen 0,98 / 0,91, mit wahren Zellen 0,98 / 0,96.

## K2.0 am Arm: freier Code (2026-12-02)

`k2_k20_b16_tuples.csv` und `k2_k20_b8_tuples.csv` (je 288 000 Zeilen, `netresearch/arm_code.py export`). Der Code
hat **keine vorgegebene Bedeutung**. Unser Encoder schreibt ihn mit 16 bzw. 8 Bit, gelernt darauf, die Aktion
unseres Planers D (R6) zu treffen. Bei 8 Bit sind die oberen 8 Bit 0. Kein Code ist reserviert, auch „Hand außer
Sicht“ lernt der Encoder frei mit.

| Spalte | Bedeutung |
|---|---|
| `source`, `seed`, `day`, `episode`, `t` | Herkunft: `r6` (R6-Tage, eigenes Handeln) oder `reachseq` (Trainingsfolgen; dort `seed`, `day` = −1) |
| `side` | 0 = geübte Seite, 1 = nie geübte Seite (Startlage) |
| `code` | der geschriebene Code dieses Bildes |
| `d_action` | die Aktion von D auf diesem Bild, 0..8, Bedeutung wie in K-A |
| `next_code` | der Code des nächsten Bildes der Folge |
| `near_next` | 1, wenn die Hand danach näher als 1,5 cm am Würfel ist |

Offline-Obergrenze (beste Tabelle je Code auf unseren Trainingsbildern, geprüft auf reachseq-Test): 16 Bit 0,896,
8 Bit 0,885 Übereinstimmung mit D, bei 1917 bzw. 145 genutzten Codes.

**Bitte (K2.1):** je Code-Breite T_tiny (≤ 16 Knoten) und T_small (≤ 32 Knoten) als Tabelle `code,action` über alle
65 536 Codes. Namen: `k2_T_<tiny|small>_b<16|8>.csv`. Ziel ist die Übereinstimmung mit `d_action`. Live misst unser
Spieler `tablecode` jede Tabelle mit genau dem Encoder ihrer Code-Breite.

## K-B v1: Leser mit Unsicherheit (2026-12-02)

`kb_queries_v1.csv` / `kb_queries_v1_expected.csv`: alle 11 486 Bretter (me, op), die das Orakel im Lauf K-B v1
gefragt wurde, mit unseren Ausgaben im Schema von v0. `kb_uncertain_v1_expected.csv`: 3980 Tripel
(`me`, `op`, `uncertain`) des Spielers `look_kbsafe` mit:
- `legal`: auf dem gelesenen Brett;
- `legal_pess`: unsichere Punkte als Gegner gelesen;
- `legal_opt`: unsichere Punkte als leer gelesen;
- `safe_legal` = `legal & ~uncertain & legal_pess & legal_opt`.

Bitte wie in v0 bit-genau mit eurem Kernel prüfen.

## K-B v2: pessimistische Taktik (2026-12-02)

`kb_pess_v2_expected.csv`: 3556 Zeilen des Spielers `look_kbpess`. Spalten:
- `me`, `op`;
- `uncertain`: die 6 unsichersten Punkte U';
- `moves`: die erlaubten sicheren Züge;
- `cap_certain`: Züge aus `moves`, die bei jeder der 3^|U'| Belegungen fangen;
- `reply_cap_any_a`: für a in `moves & ~cap_certain` die Vereinigung der gegnerischen Fangantworten über alle
  Belegungen, in denen a legal ist und nicht fängt; sonst 0.

Dazu `kb_queries_v2.csv` / `_expected.csv` (14 192 Bretter, Schema v0). Referenz für kleine |U|:
`kb_v2_reference_small.csv`.

## K-B v3: gewichtete Belegungen (2026-12-02)

`kb_prob_v3_expected.csv`: 4126 Zeilen des Spielers `look_kbprob`. Spalten:
- `me`, `op`, `uncertain` (U', die 6 unsichersten Punkte), `moves`;
- `probs`: je Punkt q aus U' die Wahrscheinlichkeiten des Lesers als `q:p_empty/p_me/p_op`. Das Gewicht einer
  Belegung ist das Produkt, normiert über alle 3^|U'| Belegungen.
- je Zug a: `p_cap_a` (a fängt), `p_rep_a` (a legal, fängt nicht, Gegner kann fangen), `p_ill_a` (a illegal);
  0 für Züge außerhalb von `moves`. Die Werte haben 9 Nachkommastellen.

Dazu `kb_queries_v3.csv` / `_expected.csv` (10 848 Bretter, Schema v0).

## Später: gemeinsamer Code-Bus

v0 legt die Codes von Hand fest (Zelle, Brett). Ziel ist ein gemeinsamer diskreter Teil des Latents. Unser Netz
schreibt die Codes, ein bewiesenes ProveNet-Programm liest sie, und beide lernen abwechselnd: wir per Gradient,
ProveNet per CEGIS. Siehe PLAN_TRAINER.md, Abschnitt „Kopplung mit ProveNet“.
