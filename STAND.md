# Stand der Forschung

Kurzfassung, Stand 2026-11-12 („Wo wir stehen“: 2026-12-01). Der Weg dahin steht chronologisch in [`LOGBUCH.md`](LOGBUCH.md). Details:
[`AGENDA.md`](AGENDA.md) (alle Themen mit Status),
[`PLAN_TRAINER.md`](PLAN_TRAINER.md) (Trainer-Netz, Messungen je Phase), [`results/report.md`](results/report.md)
(Benchmark-Tabellen).

## Ziel

**Übergeordnet (festgehalten 2026-11-12): eine Benchmark-Pipeline, die früh sagt, ob sich eine Architektur lohnt.**
Viele Netz-Architekturen werden auf kleinen, billigen Aufgaben verglichen; nur die interessanten gehen auf die
teuren Roboter-Aufgaben. Dafür muss bekannt sein, welche kleine Aufgabe welche Roboter-Aufgabe vorhersagt. Jede
neue Architektur läuft deshalb auf beiden Seiten der Paare unten, und die Prognose wird VOR dem Roboter-Lauf
notiert und danach geprüft (`scripts/forecast.py`, Abschnitt „Prognose“ unten).

Inhaltlich:
Architekturen mit Gedächtnis, und ein Teacher-Netz, das einem trainierten Netz schnell Neues beibringt, ohne
Backprop und ohne das Alte zu vergessen. Alle Aufgaben laufen über dieselbe Schnittstelle (Bild 16×16×3 rein,
64 Ausgaben raus), alle Netze haben etwa 100k Parameter.

## Was wir wissen

**1. Architekturen (Benchmark, 3 Seeds)**
- Das Gitter mit geteilten Modulen (`layer_s`) ist insgesamt das beste Netz, vor `hier_s`, `layer_i` und `cnn`.
- Geteilte Gewichte gewinnen gegen individuelle vor allem durch die größere Modulbreite bei gleicher
  Parameterzahl.
- Grid-Welten scheitern am Bezugsrahmen, nicht an der Größe: Ist das Bild auf den Spieler zentriert, erreichen
  die Netze das Ziel (8×8: 98 %); bewegt sich der Spieler in einem festen Bild, fast nie.

**2. Gedächtnis**
- Ein Notizblock je Modul (`_sp4`: 4 Werte, geschrieben mit `m ← mult·m + add`) löst lange Verzögerungen
  (`delay` 1.00; ohne Notizblock 0.00) und kostet auf Aufgaben ohne Gedächtnisbedarf fast nichts.
- Ein Notizblock mit Inhaltsadressierung und 4 Köpfen (`layer_s_am4`) löst die ganze Gedächtnis-Batterie
  (recall, delay, crossmem, cycle_mem je 1.00, 1 Seed).

**3. Schnelles Nachlernen (Phasen A und B des Trainer-Plans)**
- Normales Nachtrainieren (Adam) vergisst die alte Aufgabe zu 50–99 %.
- Schnelle Gewichte auf dem eingefrorenen Netz, die nur im passenden Kontext wirken, vergessen nichts.
- Der Kontext lässt sich aus dem Fehlervergleich bestimmen (mit und ohne schnelle Gewichte), ohne Orakel.
- **Bibliothek:** mehrere Sätze schneller Gewichte, Auswahl per Fehlervergleich, Verdrängung des am längsten
  unbenutzten Satzes, Schutz gegen schädliches Teilen, Abspalten bei schleichender Veränderung.
  - 6 Aufgaben: 0.77 gegen Orakel 0.80. 12 Aufgaben: 0.68 gegen 0.72. Drift: 0.72 gegen 0.73.
  - Servo-Aufgabe (6 Geräte-Kalibrierungen): 0.63 gegen 0.65, ohne jede Anpassung der Bibliothek.
- **Lernregel zweiter Ordnung am Kopf** (rekursive kleinste Quadrate, ohne Backprop): hebt die Bibliothek auf
  servo von 0.63 auf 0.86, mit nichtlinearer Erweiterung auf 0.91; die sechs Zahlenfolgen-Aufgaben von 0.77
  auf 0.89, zwölf Aufgaben von 0.68 auf 0.85, Drift von 0.72 auf 0.86.
- **Offene Grenze:** Das *Verwalten* der Fähigkeiten ist fast gelöst, das *Lernen* nur am Kopf.
  - Die lokale Regel am Ausgabe-Kopf lernt nur, was linear aus dem Kopf-Eingang ablesbar ist (Umordnungen
    0.9; Vorzeichen, Versatz, Verstärkung 0.5; lineare Obergrenze 0.74, mit nichtlinearer Erweiterung 0.93).
    **Im Populations-Code (2026-11-23) zum großen Teil aufgehoben:** Die Kalibrierungen sind dort Umordnungen
    der Ausgänge; `rls_rf` löst jedes servo-Gerät mit einem Update (0,89–1,00), Delta-Regel 0,79–0,98, Adam
    auf flipx, offx, weak 0,89–0,93. Bibliothek servo mit `rls_rf` 0,96 / Orakel 0,99 (Bits 0,91 / 0,94),
    robot-Kalibrierungen 0,94 / 0,98. Achsen tauschen (swap, rot90) lernen Adam und Gradient in 200 Updates
    kaum (0,20–0,34). Ein anderes Ziel (grün / blau) bleibt in jedem Code unlernbar.
  - Neue Rechenregeln lernt bisher keine Methode in 200 Updates, auch Adam nicht.
  - Die Regel für innere Schichten (DFA) hilft bei Kopier-Aufgaben, versagt aber auf der Servo-Aufgabe ganz.

**4. Netzgröße und Modulzahl (Nacht 2026-11-10, `scripts/size_summary.py`)**
- 25k → 100k Parameter bringt fast überall viel. 100k → 400k bringt noch etwas bei `count` und `push_easy`,
  nichts bei `grid_follow`, und kostet die dreifache Rechenzeit.
- Individuelle Module (`layer_i`) holen erst mit 400k auf.
- `vit` löst die Servo-Aufgabe schon mit 25k, scheitert aber in jeder Größe an Zahlenfolgen und Gedächtnis:
  eine Frage der Architektur, nicht der Größe.
- Die Spaltenzahl des Gitters wirkt stärker als die Größe: 16 statt 8 Spalten hebt `count` von 0.63 auf 0.84
  und `push_easy` von 0.56 auf 0.82, senkt aber `servo` von 0.99 auf 0.41. Die Zeilenzahl ist fast egal.
- Nachgemessen mit vierfacher Trainingszeit (`results/grid_slow.jsonl`): Die Spaltenzahl ändert vor allem das
  Lerntempo, und zwar je Aufgabe verschieden. 16 Spalten lernen Roboter-Bilder am schnellsten und `servo` am
  langsamsten (am Ende trotzdem 0.96); 4 Spalten umgekehrt.
- Gedächtnis (`cycle_mem`): Gitter-Netze 1.00 ab 100k, `vit` / `cnn` 0.00 in jeder Größe, `gru` erst mit 400k.
  `hier_s` bricht mit 400k ein (0.01), Ursache offen.

**5. Brücke zum Roboter-Projekt (rdf_thalamus_sml)**
- Fovea-Bilder des MuJoCo-Arms sind als Aufgaben eingehängt. „Wo ist der rote Würfel“ (`robot_gaze`) lösen die
  Netze (0.93–1.00), „Schritt von der Hand zum Würfel“ (`robot_reach`) noch nicht (um 0.10).
- `robot_reach` scheitert am Verrechnen: Hand (0.90) und Würfel (0.70) werden einzeln gelesen.
- Die Bibliothek lernt auf Roboter-Bildern Kalibrierungen des Blicks (0.91, Orakel 0.96), aber kein anderes
  Ziel (grün statt rot: 0.01). Das geht mit Schreiben nur am Kopf prinzipiell nicht.
- Mit einem **Ziel-Eingang** (Kommando = Farbe des gesuchten Würfels als Vektor) finden die Netze den
  kommandierten Würfel (cnn 0.72, Gitter-Netze ~0.5, ohne Eingang 0.04) und folgen dem Kommando. Mit
  gewürfelten Farben im Training verallgemeinert das Kommando auf einen nie gesehenen Farbton (cnn 0.31
  gegen 0.42 bei trainierten Farbtönen). Mit vierfacher Trainingszeit: vit 0.64, cnn 0.62, Gitter-Netz 0.56
  (16 Spalten 0.59); die Gitter-Netze brauchen dafür etwa dreimal so viele Updates wie das cnn.
- Das Ziel kann auch als **Bild des Objekts** gezeigt werden: Ein kleiner Encoder bildet daraus selbst eine
  Adresse (16 Werte). Das ist so gut wie die vorgegebene Farbe (vit 0.59) und verallgemeinert besser auf einen
  nie gesehenen Farbton (92–97 % der Kontrolle).
- Bei Objekten gleicher Farbe und verschiedener Form trägt die Adresse die Form (zwei Bilder desselben
  Körpers geben in 74–83 % die nächstliegende Adresse), aber die Suche in einem einzigen Blick scheitert
  (0.05–0.09).
- **Anschauen und vergleichen** löst das: Erst das Bild des gesuchten Körpers, dann der Blick nacheinander
  auf die drei Kandidaten. Der Attention-Speicher wählt in 82 % den richtigen Körper (beim nie gesehenen Y
  56 %), das GRU in 68 %. Die Gitter-Netze scheitern daran vollständig, auch mit Notizblock: Sie können
  Gespeichertes wiedergeben, aber nicht mit dem Gesehenen vergleichen. Synthetische Aufgaben zeigen den Grund
  (`results/match.jsonl`): Steht das Muster immer am selben Ort (`match`), vergleichen alle Gitter-Netze
  fehlerfrei. Wandert es (`match_shift`), bleiben sie bei „immer nein“; GRU und Attention-Speicher
  schaffen dort etwa die Hälfte.
- Die Zerlegung (`results/match_parts.jsonl`) zeigt: Lesen und Merken eines wandernden Musters können die
  Gitter-Netze fehlerfrei. Gebrochen ist das Vergleichen zweier wandernder Muster, schon in einem einzigen
  Bild und bei allen Architekturen (auch vit und cnn). Mit vierfacher Trainingszeit lösen es die
  Gitter-Netze dann doch, und zwar am besten von allen (Hierarchie-Gitter 0.96, GRU 0.71, vit / cnn /
  Attention-Speicher höchstens 0.13). Die Teilleistungen sind da, das Zusammensetzen wird nur sehr spät
  gefunden: ein Fall für Lehrplan und Teacher, nicht für einen Umbau der Netze.
- **Lehrplan** (`scripts/curriculum.py`, erster Durchgang auf den Abstimm-Seeds): Lernt ein Netz erst Merken und
  Vergleichen wandernder Muster, löst es danach den Vergleich mit Gedächtnis (Gitter-Netze 0.00 → 1.00).
  Dieselbe synthetische Vorstufe öffnet auch die Roboter-Aufgabe mit den drei Kandidaten: Das
  Hierarchie-Gitter wählt danach in 86 % den richtigen Körper (nie gesehenes Y: 60 %) und ist damit das
  beste Netz auf dieser Aufgabe (Attention-Speicher 82 % / 56 %; Test-Seeds 0–2). Das flache Gitter-Netz
  schafft es in zwei von drei Seeds.
- Bestätigt auf den Test-Seeds für acht Netze: Der Vergleich mit Gedächtnis (`match_shift`) geht allein bei
  keinem Gitter-Netz (0.00) und mit Vorstufe bei allen (0.97–1.00), bei gleicher Gesamtzahl an Updates. Als
  Vorstufe reichen 3000 Updates „ein wanderndes Muster merken“. Beim Vergleichen in einem Bild hebt Lesen als
  Nebenaufgabe das cnn von 0.00 auf 1.00.
- **Einfrieren und Andocken (Phase C, erster Test 2026-11-21, `results/route.jsonl`):** Ein eingefrorenes Netz
  mit dem Können `keep_shift`, seitlich gelesen von einem neuen Modul, macht `match_shift` lernbar (ohne Können 0
  von 9, mit 0,32–0,97). Für die Gitter ist es aber schwächer und langsamer als Feintuning (gelöst 2 von 6 gegen 6
  von 6). Feintuning vergisst `keep_shift` sofort und ganz. Mischen beider Aufgaben gibt den Gittern beides (keep
  1,00, match 0,73–1,00): Sind die alten Daten da, schlägt Mischen das Einfrieren. Der Verbund verliert
  `keep_shift`, weil das Gate die Aufgabe nicht kennt; es fehlt die Auswahl nach Aufgabe.
- **Schwäche der Gitter beim Andocken geklärt (2026-11-21):** Der Engpass ist, dass das neue Modul nur die
  oberste Darstellung liest. Liest jede neue Zelle ihre eingefrorene Zelle (`freeze:pcell`), lösen beide Gitter
  `match_shift` in 9 von 10 Läufen (sonst 4 von 10, Mittel 0,90 statt 0,63), am Ende fast wie Feintuning, aber
  langsamer. Ein breiterer Port hilft nicht (64 Werte gleich, die ganze Darstellung schadet hier_s). Der
  Null-Start der zweiten Zellschicht von layer_s erklärt einen Teil (2 von 5 Seeds). Das Gate ist zum Lernen
  nicht nötig.
  Beides zusammen (`freeze:pcell+fc2`) macht layer_s schneller und sicherer: 9 von 10 Seeds gelöst (`pcell`
  allein 7, `freeze` 0), bei Update 7500 im Mittel 0,56 statt 0,33. Das Feintuning bleibt schneller.
  Der einzige ungelöste Seed braucht nur länger (etwa 9000 Updates Anlauf, mit 24000 Updates 0,96); die lange
  Anlaufzeit kommt vom eingefrorenen Netz, warum ist offen.
  **Mit langer zweiter Stufe (24000 Updates, 2026-11-22) relativiert:** Auch `freeze` löst dann 8 von 10, `fc2`
  9, `pcell` und `pcell+fc2` 10 von 10. „Nur oben“ verlangsamt also vor allem; `pcell` bleibt schneller und
  rettet die zwei langsamsten Seeds (0,97 statt 0,59/0,68), nicht gesichert. `pcell+fc2` erreicht 0,8 im Median
  nach 5875 Updates, etwa so schnell wie Feintuning. Lösequoten beim Andocken brauchen eine Budgetangabe.
- **Blickschleifen-Leiter, erste Sprosse `cue → blind` (2026-11-22):** Mit eigener Netzhaut und eigenem
  Adress-Encoder je Netz und der Summe im Port hilft das Andocken layer_s_sp4 (`blind` schneller als von null an,
  `near` 0,94–0,96), aber Feintuning ist klar besser (schneller, `near` 0,96–0,97). Bei vitmem schadet das
  Andocken (`near` 0,76–0,86 gegen 0,81–0,87 von null an; Feintuning 0,92). Der Verbund verliert `cue` wie das
  Feintuning. Die beiden Aufgaben sind fast gleich. Mischen (Sperre gelockert) gibt als einzige Variante beide
  Aufgaben ganz (layer_s_sp4 `near` 0,95–0,96 in beiden). Nächster Engpass: die Auswahl nach Aufgabe.
- **Zweite Sprosse `blind → two` (2026-11-23, Seeds 0–1):** Das Können aus `blind` hilft über Feintuning:
  layer_s_sp4 erreicht 0,68 nach 2250 / 4000 statt 7000–7250 Updates (Ende 0,73–0,74, `near` 0,92), vitmem
  schafft `two` erstmals (0,68–0,69, `near` 0,90–0,91 gegen 0,70–0,80 von null an). Das Andocken nutzt es kaum
  (layer_s_sp4 `freeze` so schnell wie von null an, `pcell` etwas schneller; vitmem `near` 0,78–0,80), und der
  Verbund verliert `blind` stärker als das Feintuning. Mischen gibt layer_s_sp4 wieder beide Aufgaben ganz
  (`two` 0,74, `blind` 0,82–0,83); vitmem lernt `two` beim Mischen langsamer.
- **Auswahl nach Aufgabe (`freeze:sel`, 2026-11-23, Seeds 0–1), Phase C damit abgeschlossen:** Der Eintrag legt
  beim Einfrieren eine Statistik seiner Aufgabe ab; der Verbund gibt die Ausgabe des eingefrorenen Netzes allein
  weiter, solange die Episode vertraut aussieht. Die alte Aufgabe bleibt so in allen 12 Läufen ganz (höchstens
  0,004 unter dem eingefrorenen Netz, ohne Auswahl 0,1–0,4 Verlust). Die Auswahl über Vertrautheit trennt aber
  nur Aufgaben mit verschiedener Darstellung: `cue → blind` fast ohne Schaden an der neuen Aufgabe, bei
  `blind → two` (gleicher Anfang, späte Zustände ähnlich) gehen gerade die späten `two`-Schritte ans alte Netz
  (Schritt 5: 47 %), `two` fällt auf 0,55–0,62 (vitmem 0,27–0,34). Gleiche Eingaben brauchen eine Auswahl nach
  Fehler (wie `slots.py`). Mischen bleibt am besten, wenn alte Daten da sind.
- **Lesart:** Die langen Plateaus sind fehlende Zwischenziele. Verlangt eine Hilfsaufgabe die Zwischengröße als
  Ausgabe, verschwinden sie bei allen Architekturen. Das ist die Rolle, die ein Teacher übernehmen soll.
- Auf den Roboter-Aufgaben trägt das Prinzip bisher nur teilweise: Bei „Hand zum Würfel“ hebt die Hilfsaufgabe
  (Zelle der Hand, Zelle des Würfels) das vit von 0.12 auf 0.40; danach begrenzt das genaue Lesen, nicht mehr
  das Verrechnen. Bei der Form-Suche in einem Blick hilft sie nicht (0.03–0.10): Die
  Netze erkennen die Form im Zeigebild (0.96), lesen aber in der Szene mit drei gleichfarbigen Körpern weder
  deren Positionen (0.10–0.21) noch deren Formen (kaum über Zufall). Der Engpass ist die Wahrnehmung in einem
  Blick. Und die kurze Vorstufe, die
  bei den Pixel-Wörtern reichte, reicht den Gitter-Netzen auf Roboter-Bildern nicht. Dort braucht die Vorstufe
  Merken UND Vergleichen zusammen (je allein: 0.00 bzw. höchstens 0.32); 6000 Updates davon genügen.
- `robot_reach` liest seit 2026-11-12 den Datensatz `reachcells_*` (gleicher Generator, andere Szenen).
- **„Hand zum Würfel“ hängt an der Datenmenge und am Lesen des Würfels** (reach_read, Seeds 5 / 6, bestätigt
  auf Seeds 0–2: vit 0.62, vitmem 0.59, layer_s 0.44, cnn 0.40, hier_s 0.24 mit 48000 Bildern und Hilfsaufgabe; 24000
  Updates je Aufgabe). Viermal so viele Bilder (48000) heben jedes Netz: allein 0.08–0.13 → 0.18–0.31, mit der
  Hilfsaufgabe 0.12–0.45 → 0.23–0.64 (vit 0.59, vit@400k 0.64, cnn@400k 0.50, layer_s 0.45, hier_s 0.23).
  Viermal so viele Parameter bringen wenig (+0.03 bis +0.08). Mit Hilfsaufgabe liegt die Hauptaufgabe beim vit
  fast auf der Höhe des Lesens (0.59 gegen 0.61): Das Verrechnen ist gelöst, begrenzt wird durch das Lesen.
  Gelesen wird die Hand zu 0.78–0.92, der Würfel nur zu 0.54–0.72.
- **Die Auflösung der Fovea begrenzt das Erkennen der Form nicht, wenn der Blick auf dem Körper liegt**
  (`robot_shape`, 5 Formen, Zufall 0.2, Seeds 0–2, 6000 Updates): Standard-Fovea 0.93–0.99, doppelte
  Vergrößerung 0.94–0.99, vierfache 0.91–0.98. Mit 32 × 32 über dasselbe Blickfeld und zwei bis drei gelernten
  Schichten davor 0.98–1.00, mit bloßem Mitteln 0.93–0.98 (wie Standard), mit nur einer Schicht schlechter
  (0.76–0.94). Der Gewinn durch doppelte Auflösung ist also klein (rund ein Prozentpunkt beim cnn, fünf beim
  vit und beim Hierarchie-Gitter). Einschränkung: Der Blick liegt hier höchstens eine Zelle neben dem Körper;
  die Netze können die Form auch an der Fläche statt am Umriss erkennen.
- **Abseits der Mitte lohnt die doppelte Auflösung** (`robot_shape_edge`, ein Körper bis 7 Zellen neben der
  Mitte, Seeds 0–2): Standard-Fovea 0.55–0.62, 32 × 32 mit drei gelernten Schichten davor 0.65–0.77. In den
  zwei groben Außenringen fallen beide ab (0.43–0.55 gegen 0.54–0.72). Vorbehalte: Vier von zwölf Läufen mit
  Vorschalt-Stufe lernen gar nicht, und die Netze lernen die 12000 Bilder auswendig.
  Mit 48000 statt 12000 Bildern: Standard-Fovea 0,58–0,73, 32×32 mit `+rez3` 0,78–0,89 (innerhalb Ring 5
  0,88–0,98). Mehr Bilder allein helfen der Standard-Fovea kaum; der Engpass ist die Auflösung.
- **Die Form-Suche gewinnt deutlich durch doppelte Auflösung** (`robot_finds_f32`, Seeds 0–2): von 0,07–0,09
  auf 0,21–0,35 (vit 0,35, Gitter 0,23–0,32, cnn 0,21). Meine Vorhersage vor dem Lauf (kein Netz über
  0,25) war falsch. Gelöst ist die Aufgabe damit nicht; die Hilfsaufgabe schadet mit 32×32.
- **In der Suchszene wird die Form kaum gelesen** (`robot_shape_at`: Ort eines Körpers als Kommando ->
  Form, Seeds 0–2): 0,22–0,41 bei Zufall 0,2. Die Fehler sind blind, keine Verwechslung der Körper.
  70 % der Körper liegen außerhalb von Ring 5; innen liest nur cnn brauchbar (0,63).
- **Liegen alle Körper im scharfen Bereich, wird die Suchszene gelesen** (`gazeshapein`, Seeds 0–2): Form an
  genannter Stelle 0,88–0,95 mit `+rez3` und 48000 Szenen (vit 0,69). Die Form-Suche steigt von 0,07–0,09
  auf 0,63–0,70 (layer_s 0,70). Der richtige Körper wird dabei in 0,87–0,90 der Fälle gefunden; was zur
  exakten Wertung fehlt, ist fast nur eine Zelle Schrittgenauigkeit. Der Vergleich mit dem Zeigebild kostet
  0,00–0,07, ein falscher Körper wird in 0,02–0,03 gewählt.
  Die fehlende Zelle hat zwei Ursachen: die Zellgrenze (dort ist der Schritt ein Münzwurf; ein Fünftel der
  Körper liegt weniger als 0,5 px daneben) und die Form (T und L 0,15–0,29 schlechter als der Würfel).
  Der Formeffekt kommt aus der Zielgröße: Der Körper-Ursprung liegt bei U, T, L 1,8–3,5 px neben dem
  Schwerpunkt. Schritt-Aufgaben melden seit 2026-11-14 neben der exakten Wertung `near` und `step_err`.
- **Die Bit-Kodierung des Schritts ist selbst ein Hindernis** (2026-11-14): Mit 16 Ausgängen je Achse statt
  4 Bits lernen vier von fünf Netzen servo in 1500 Updates (0,96–1,00 statt 0,03–0,84); die Formsuche steigt
  exakt auf 0,71–0,79 (`_hot`), der richtige Körper wird in 0,93–0,97 gefunden. Varianten `*_pop` / `*_hot`;
  seit 2026-11-14 sind die Schritt-Aufgaben umgestellt (Glocke; zuerst Breite 1 nach Regel auf Seeds 5 / 6,
  dann auf Entscheidung des Nutzers Breite 0,5; servo als Stufe mit 1500 Updates);
  die alte Form heißt `<name>_bits`. Alle Schritt-Zahlen in diesem Dokument vor diesem Datum sind Bit-Werte.
  Neu gerechnet (Seeds 0–2, `results/step_pop_compare.json`): exakt meist +0,05 bis +0,22 (robot_reach_big
  0,41–0,52 statt 0,18–0,33, `near` 0,94–0,97); vit / vitmem verlieren bis 0,05; servo steht bei 6000 Updates
  für alle lernenden Netze auf 1,00 und trennt nicht mehr.
  Mit Breite 0,5 (2026-11-15, `results/step_p05_compare.json`; **das sind die gültigen Zahlen**): Suchaufgaben
  exakt +0,04 bis +0,11 gegenüber Breite 1 (robot_findc cnn+cmd 0,77, vit+cmd 0,72; robot_finds_in_f32 cnn
  0,78, layer_s 0,77; robot_finds_c_f32 layer_s 0,80, cnn 0,79, vit 0,77, hier_s 0,76); vit / vitmem liegen
  nirgends mehr unter ihrem Bit-Wert. robot_reach_big unverändert (0,41–0,52), robot_reach exakt 0,21–0,29
  (bis 0,05 schlechter als mit Breite 1: die schmale Glocke kostet dort, wo das Netz den Ort nur ungefähr
  kennt). servo mit 1500 Updates trennt (vit, vitmem, attnmem 1,00; Gitter 0,90–0,97; gru 0,55; mlp 0,40;
  lstm 0,37; cnn 0,01), misst aber Lerntempo: cnn erreicht nach 6000 Updates 1,00.
- **Formsuche in der Schleife** (2026-11-15, `scripts/finds_loop_eval.py`, `results/finds_loop.jsonl`): Der
  Blickschritt wird ausgeführt, das nächste Bild kommt vom neuen Blickpunkt (`netresearch/tasks/fovea.py`,
  bitgenaue Kopie der Roboter-Fovea; Kamerabilder aus dem Export mit `--images`). Mit den gespeicherten
  Einzelschritt-Netzen: Schritt 1 landet in 0,94–0,96 höchstens eine Zelle neben dem Körper, danach verlassen
  die Netze ihn wieder (`near` nach 4 Schritten cnn 0,88, layer_s 0,67, vit 0,63, hier_s 0,57; Blick auf einem
  anderen Körper bis 0,33). Ursache: Im Trainingssatz liegt der gesuchte Körper nie in der Mitte (0,2 % der
  Ziele höchstens eine Zelle entfernt), „bleiben“ wurde nie gelernt. Das Orakel erreicht 1,00 nach zwei
  Schritten. **Die Einzelschritt-Zahl sagt die Schleife nicht vorher, solange die Szenen die Zustände der
  Schleife nicht enthalten.**
  Mit solchen Szenen (`robot_finds_m_f32`: halb `gazeshapec`, halb `gazeshapeu` mit dem Ziel 0–5 Zellen von der
  Mitte, 2026-11-15): alle vier Netze bleiben auf dem Körper, `near` nach 4 Schritten cnn 0,95, layer_s 0,94,
  vit 0,93, hier_s 0,90 (exakt 0,58–0,69), und der Einzelschritt sagt das je Netz auf 0,02 vorher. Die Schleife
  bringt aber nichts über den ersten Schritt hinaus: falscher Körper bleibt (0,04–0,09), und die Netze sagen
  „bleib“, auch wenn der Körper eine Zelle daneben liegt (Orakel: exakt 1,00 nach zwei Schritten).
  Mit Training auf Blickfolgen (`robot_loop_f32`, verrauschter Lehrer, 2026-11-15) wird der zweite Schritt
  nützlich: exakt nach 4 Schritten cnn 0,75, layer_s_sp4 0,75, layer_s 0,74 (`near` 0,93–0,94); der falsche
  Körper bleibt (0,06–0,07). **Gedächtnis bringt hier keinen Vorteil** (beste Netze mit Gedächtnis = cnn;
  vitmem 0,82, attnmem 0,76 in `near`). Die Netze mit Gedächtnis hängen trotzdem am Zustand (gelöscht: `near`
  0,60–0,72), aber als Schrittzähler („frischer Zustand = erster Schritt, weit springen“), nicht als Erinnerung.
  **Schleife, die ohne Erinnerung nicht lösbar ist** (`robot_loop_cue_f32`, `robot_loop_blind_f32`: Vorlage nur
  an einem Hinweis-Schritt vor dem Lauf, 2026-11-15): ohne Gedächtnis `near` 0,32–0,33; gelöste Läufe von layer_s
  und layer_s_sp4 0,91–0,93 (wie mit Vorlage). Ein Lauf löst ganz oder gar nicht: hier_s 6 von 6 (0,83–0,88),
  layer_s 3, sp4 4, am4 4, attnmem 4, vitmem 3 von 6. Engpass ist das Finden der Lösung im Training, nicht das
  Behalten. Mittel über Seeds taugt hier nicht; Lösequote und Wert der gelösten Läufe berichten.
  Mit acht Seeds (2026-11-16): hier_s löst 16 von 16 Läufen, layer_s 11, layer_s_sp4 11, attnmem 11,
  layer_s_am4 10, vitmem 7. hier_s lernt zuverlässiger, endet aber tiefer (`near` 0,80–0,88 gegen 0,89–0,93 bei
  layer_s). Der Hinweis-Schritt mit Bild ist für die layer_s-Familie schwerer (10 von 24 gegen 22 von 24).
  **Ursache der ungelösten Gitter-Läufe (2026-11-16): der Eingang, nicht das Gedächtnis.** Der Vorlagen-Encoder
  (`+ref`, endet in tanh) gibt dort für jede Vorlage dasselbe gesättigte Muster aus (15 von 15 Läufen am Boden;
  bei gelösten nie); im Zustand kommt nichts an. Die Lösequoten messen also, wie oft der Eingang hängen bleibt.
  vitmem und attnmem scheitern auch mit lebendem Encoder.
  Reihenfolge belegt (2026-11-16, `ref_curve`): Die layer_s-Familie sättigt den Encoder in den ersten 500–1000
  Updates, gelöst wird frühestens ab 2750. Sättigung bei Update 1000 von mindestens 0,96 = bleibt hängen (6 von
  6), höchstens 0,65 = löst (4 von 4). hier_s sättigt in dieser Phase gar nicht.
  **Ursache belegt (2026-11-16): Variante `+refl` (Encoder ohne tanh), gleiche Seeds und Startgewichte: 9 von 9
  Läufen der layer_s-Familie lösen** (mit tanh 3), auch alle 6 zuvor ungelösten; hier_s unverändert. Die
  Lösequoten mit `+ref` beschreiben also den Eingang, nicht das Gedächtnis.
  **Vergleich mit `+refl`, Seeds 0–2 (2026-11-17), `near` nach 4 Schritten `cue` / `blind`:** layer_s 0,89 / 0,91,
  layer_s_sp4 0,88 / 0,91, hier_s 0,86 / 0,86, layer_s_am4 0,81 / 0,85, attnmem 0,68 / 0,72, vitmem 0,53 / 0,65
  (3 von 6 Läufen gelöst), ohne Gedächtnis 0,32. Alle 24 Gitter-Läufe gelöst. Die Reihenfolge ist die des
  ersten Schritts; sp4 und am4 bringen keinen Vorteil; nur vitmem leidet deutlich unter dem Merken. Für die
  Gitter-Netze ist die Aufgabe als Gedächtnis-Test zu leicht (ein Inhalt, vier Schritte).
  **`+refl` ist ab 2026-11-17 der Standard für Aufgaben mit Vorlage** (Entscheidung des Nutzers); `+ref` nur noch
  für den Vergleich mit älteren Ergebnissen.
  **Zwei Ziele nacheinander (`robot_loop_two_f32`, 2026-11-17, Seeds 0–2):** beide Vorlagen nur vor dem Lauf,
  3 Schritte zu A, 3 zu B. `near_both` layer_s = layer_s_sp4 0,72 > layer_s_am4 0,57 ≈ hier_s 0,55 >> attnmem
  0,25 ≈ vitmem 0,23 (A 0,77–0,86, B 0,65–0,79 bei den Gitter-Netzen). Diese Stufe trennt die Bauarten; alle 12
  Gitter-Läufe lösen beide Ziele, attnmem und vitmem in 4 von 6 Läufen nur Zufall. Notizblock und
  Inhaltsadressierung bringen nichts gegenüber layer_s.
  **Fehler aufgeteilt:** Der Wechsel A → B gelingt immer (bei gelöstem A bleiben höchstens 2 % bei A). Fehler
  der Gitter-Netze: Reihenfolge vertauscht 0,05–0,09, Form verwechselt (dritter Körper) 0,13–0,20 am Ende.
  attnmem und vitmem in den gescheiterten Läufen: verlassen A sicher, wählen dann blind zwischen B und C, sie
  behalten keine Form.
  **Drei Ziele nacheinander (`robot_loop_three_f32`, 2026-11-18, Seeds 0–2, 12000 Updates):** Folgen A, B, C und
  A, B, A (das letzte Ziel nicht per Ausschluss). `near_all` layer_s = sp4 0,44 > vitmem 0,28 ≈ attnmem 0,25 >
  am4 0,19 > hier_s 0,14 (Zufall 0,08). Die Stufe ist für 12000 Updates zu steil: layer_s und sp4 streuen je Seed
  von 0,18 bis 0,61, Seed 2 bricht bei beiden ein (A gelingt, B und das dritte Ziel nahe Zufall, Trainingskurve
  bleibt stehen). hier_s und am4 neigen dazu, zum ersten Ziel zurückzukehren. attnmem und vitmem lernen je Seed
  ganz oder gar nicht (je 2 von 3), verlieren dann aber über die drei Ziele nichts.
  **Mit 24000 Updates (2026-11-18, nur layer_s und sp4):** sp4 löst alle drei Seeds, `near_all` 0,71–0,75
  (Mittel 0,73), drittes Ziel bei gelöstem A und B 0,91–0,93. layer_s Mittel 0,52, wieder 2 von 3 gelöst, aber
  ein anderer Seed bricht ein (Seed 1 0,21 statt Seed 2): Ob der Sprung gelingt, hängt bei layer_s vom
  Trainingsweg ab. Erstmals liegt der Notizblock (sp4) klar vor layer_s; auf dieser Stufe entscheidet die
  Trainingslänge über die Rangfolge.
  **Lösequote mit sechs Seeds (2026-11-18, 24000 Updates):** sp4 6 von 6 gelöst (`near_all` 0,71–0,76), layer_s
  3 von 6 (gelöste 0,64–0,74, eingebrochene 0,21–0,24; Fisher einseitig p = 0,09). Eingebrochene Läufe behalten nur
  A und gehen beim dritten Ziel meist zurück; der Trainingswert trennt beide Zustände sauber (0,651 gegen 0,717).
  Der Notizblock hilft beim Lernen, kaum beim Ergebnis (gelöste Läufe +0,04).
  **Warum layer_s nur A behält (Auslese des Zustands, 2026-11-18):** Alle Läufe schreiben die drei Formen ins
  Gedächtnis (nach den Hinweisen 0,86–0,97 lesbar). Die eingebrochenen verlieren B und C in den ersten Schritten
  des Laufs (nach drei Schritten am Boden), die gelösten halten sie (B 0,50–0,61), sp4 am besten direkt nach dem
  Losgehen. Ursache: Die ersten echten Bilder verdrängen die gemerkten Formen; der Encoder ist es nicht.
  **Form oder Lage (2026-11-18):** Gemerkt wird die Form, nicht die Lage. Alle Netze, auch die eingebrochenen,
  bauen über die Schritte eine Karte der Szene mit Verlauf (wo A war, welcher Körper noch nicht besucht ist); ohne
  die Form können sie A, B, C aber nicht von A, B, A unterscheiden. Bei sp4 teilt sich die Arbeit von selbst:
  Gitter = Karte, Notizblock = Formen (B direkt nach dem Losgehen aus 128 Notizblock-Werten 0,66–0,75 lesbar,
  aus 128 Gitter-Werten 0,42–0,47).
  **attnmem und vitmem, ganz oder gar nicht (2026-11-18):** Die Läufe bei Zufall scheitern am Eingang: Der
  Vorlagen-Encoder bleibt fast ohne Streuung (0,04 gegen 0,09–0,24), die Form kommt kaum ins Gedächtnis. Alle
  Encoder beginnen bei 0,01; bei den Gitter-Netzen wächst die Streuung in den ersten 2000 Updates, bei attnmem und
  vitmem erst ab etwa 4000. (Korrigiert 2026-11-19: Dass sie die Formen „besser halten“, folgt aus dem Bau. Ihr
  Zustand ist ein Puffer der rohen Bild-Einbettungen, die Auslese misst dort nur den Encoder.) Die Ports sind nicht
  gleich: Bei attnmem und vitmem erreicht die Vorlage die Laufschritte nur als ein 48-Werte-Eintrag im Puffer, und
  `ref_enc(0)` liegt als konstantes Muster auf jedem Bild. Ihr Rückstand ist zum Teil eine Frage der
  Schnittstelle.
  Prüfung mit breitem Port-Anfang (`+pw`, 2026-11-19): **negativ**, 0 von 12 Läufen lösen (ohne: attnmem 3/6,
  vitmem 2/6); die größere Anfangs-Streuung wird im Training zuerst wieder gedämpft. Die Henne-Ei-Deutung ist in
  dieser Form nicht bestätigt; `+pw` vergrößert auch das Muster auf dem Bild, beides ist nicht getrennt.
  **Variante `+rv` (2026-11-19 bis 21, kein Standard):** Ein Schritt ohne Vorlage sendet keinen Befehl mehr (vorher ging
  `ref_enc(0)` als konstanter Befehl in den Port). Etappe 1, drei Ziele: Bei 24000 Updates gleicher Endstand (sp4
  6/6, layer_s 3/6, gelöste Läufe −0,02). Bei 12000 Updates liegen die Gitter-Netze eher etwas tiefer (Mittel
  layer_s −0,13, sp4 −0,06, am4 −0,05, hier_s 0), vor allem bei den Zielen 2 und 3. attnmem und vitmem 4 von 12
  gelöst (ohne 5), aber andere Seeds: Ob sie lernen, ist dort Zufall des einzelnen Laufs. Etappe 2 (2026-11-20):
  Mit nur einem Hinweis-Schritt (cue, blind) lernen mehr Läufe die Adresse nicht (vitmem 4 von 6 auf Zufall, ohne
  0 von 6; sp4 Seed 0 halb), bei zwei Hinweis-Schritten (two) löst vitmem dagegen 3 von 3 (ohne 1 von 3). `+rv`
  ist also nicht neutral; ob es Standard wird, ist offen. Ungeprüfte Vermutung: Ohne `+rv` gab `ref_enc(0)` in
  jedem Laufschritt Gradient in den Vorlagen-Weg und half, ihn früh in Gang zu bringen.
  Nachmessung mit 6 Seeds je Variante (2026-11-21): bei vitmem bestätigt (cue und blind zusammen 6 von 12 auf
  Zufall, ohne 0 von 12, p = 0,007), bei sp4 nicht (2 von 12, beide Seed 0, p = 0,24). Die Wirkung von `+rv` hängt
  an Bauart und Zahl der Hinweis-Schritte. Gelerntes Zeichen „keine Vorlage“ statt `ref_enc(0)` (`+rvt`,
  2026-11-21): vitmem weiter 4 von 12 auf Zufall (ohne `+rv` 0 von 12, p = 0,047; gegen `+rv` kein messbarer
  Unterschied), sp4 2 von 12 eingebrochen. Ein Zeichen allein ersetzt also nicht, was ohne `+rv` da war; das passt
  zur Gradient-Vermutung, belegt sie aber nicht.
  **Beschluss (Nutzer, 2026-11-21): Port-Standard bleibt ohne `+rv`** (`+refl`; Schritte ohne Vorlage senden
  `ref_enc(0)` als konstanten Befehl, das ist eine bekannte Eigenschaft, kein Fehler). `+rv` und `+rvt` bleiben als
  geprüfte Varianten im Code. Das Thema Vorlagen-Port ist geschlossen; die Ursache bleibt ungeprüft.
  **Falscher Körper (2026-11-18, nachgemessen 2026-11-19 auf allen Stufen):** Wer nach dem ersten Schritt auf einem
  falschen Körper steht, bleibt dort meist (`robot_loop_f32` 0,64–0,89, mit gemerkter Vorlage und bei drei Zielen
  0,80–0,98); Netze ohne Gedächtnis kommen öfter weg (0,26–0,32) als Netze mit (0,03–0,18). Vom richtigen Körper
  driftet praktisch niemand weg (höchstens 0,009). Die Schleife korrigiert keine Verwechslung.
  **Erster Live-Test im Roboter-Simulator (2026-11-19, Brücke Stufe b):** Drei Ziele, 12 gespeicherte Netze steuern
  den Blick in MuJoCo (`rdf_thalamus_sml/src/pc_cvnn/netresearch_live_loop.py` gegen `scripts/policy_server.py`;
  150 frische Szenen). Mit ruhendem Arm gleich dem Prüfstand (Abweichung höchstens 0,04); Prüfstand ordnet die
  Netze auch live richtig (Spearman 0,97). Fährt der Arm nach jedem Ziel über den angeblickten Körper (Hand im
  Bild), verlieren die Gitter-Netze 0,14–0,21 `near_all` (21–28 %), vitmem / attnmem 13–18 %; sp4 verliert am
  meisten (live 0,55–0,56, layer_s Seed 0 0,60). **Der Prüfstand sagt die Rangfolge vorher, nicht die Größe der
  Störung durch den Arm.**
  Kontrolle (2026-11-19, Bedingung `away`): Schwebt die Hand über einer freien Stelle im Bild statt über dem
  Körper, ist der Verlust gleich groß (0,96–1,17-fach). **Der Arm stört durch Ablenkung, nicht durch Verdecken**;
  mit Arm im Bild bleibt der Blick auch öfter auf dem gerade gefundenen Körper hängen (verfehlte Strecken 0,07–0,16
  statt 0,01–0,05). Arm-Bilder gehören in Training oder Prüfung des Prüfstands.
  **Neu gemessen mit richtiger Szenenfarbe (2026-11-21):** Bis dahin lief jede Szene in der Farbe der zuletzt
  erzeugten (Robot-Commit 17c0b19 korrigiert). Die Befunde halten: Spearman Prüfstand–live 0,95, Gitter-Netze
  verlieren mit Arm 23–30 %, `away` gleich `live` (0,92–1,05) bei allen 10 Netzen über Zufall. Die falsche Farbe
  kostete nur sp4 etwas (`static` +0,02–0,04). Zahlen: `results/robot_live_loop_v3.jsonl`. Video einzelner Läufe:
  `rdf_thalamus_sml/src/pc_cvnn/netresearch_live_video.py`.
- **Blickziel am Flächenschwerpunkt** (`robot_finds_c_f32`, 2026-11-14): exakt +0,04–0,05 (layer_s 0,74), der
  Formeffekt schrumpft von bis zu 0,29 auf bis zu 0,18, verschwindet aber nicht (L und U bleiben zurück).
  Zusammen mit einem Ausgang je Wert addiert sich beides: Formsuche exakt 0,76–0,81 (layer_s 0,81).
- **Die Greif-Decke von 0,62 ist großteils Wertung:** Die besten Netze liegen in 0,79–0,87 der Fälle
  höchstens eine Zelle daneben (`results/step_error.jsonl`).
- **Vorlauf im Spiele-Training (Review agy 3.1) ändert die Rangfolgen nicht:** Nur layer_i_sp4 gewinnt auf den
  Gedächtnis-Spielen (+0,06 / +0,08); die Gitter mit geteilten Gewichten und `push_easy` bleiben innerhalb der
  Streuung. Die Option `--burn` ist aus; alte Zahlen gelten weiter.
- **Null-Start des Restpfads hilft dem Hierarchie-Gitter nicht** (`hier_sz`, cycle_mem 0,03 gegen 0,80);
  der Einbruch von `hier_s@400k` bleibt ungeklärt.
- **`vitmem` (vit je Bild, dann Aufmerksamkeit über die letzten Bilder) löst „Anschauen und vergleichen“ ohne
  Vorstufe am besten:** richtiger Körper in 93 % (12000 Updates, Seeds 0–2), beim nie gesehenen Y 64 %. Die
  Vorstufe bringt ihm nichts (90 %). Das Y bleibt bei allen Netzen um 60 %.
- Der Vergleich über die Adresse aus dem Zeigebild („ist es das?“ in einem Blick) gelingt keinem Netz (0.50).
- Plan: Stufe b MuJoCo-Regelkreis mit Teacher als Experten, Stufe c Lieferquote als End-Benchmark; dazu die
  Servo-Stufe in Gelenkwinkeln (Fernziel physischer Arm, Abgleich über die Kamera).

## Prognose: welche kleine Aufgabe sagt welche Roboter-Aufgabe vorher?

Stand 2026-11-12 abends, `python scripts/forecast.py` (Rangübereinstimmung rho über die Architekturen, die
beides gerechnet haben; 6–14 Architekturen je Paar, also eine Beschreibung, noch kein Beweis).

| kleine Aufgabe | Roboter-Aufgabe | rho | Befund |
|---|---|---|---|
| `match_shift` | `robot_lookmem` (Kandidaten nacheinander vergleichen) | +0.88 | Dieselben zwei Netze kommen ohne Hilfe durch (attnmem, gru), alle anderen 0. Auch das Heilmittel (Vorstufe) übertrug sich. Aber: nach dem Roboter-Befund gebaut, keine blinde Prognose |
| `push_easy` | `robot_findc` (Ziel per Kommando suchen) | +0.70 (n = 14) | Gleiche Rangfolge über cnn und die Gitter-Varianten; attnmem, gru, mlp scheitern an beidem. **Die blinde Prognose für das vit ist gescheitert:** `push_easy` 0.11, `robot_findc` 0.65 (bestes Netz). Auch hier_s fällt heraus (−0.01 gegen 0.43). Die Aufgabe sagt also nur für cnn und flache Gitter vorher |
| `count` | `robot_findc` | +0.65 (n = 14) | ähnlich: stimmt für die Gitter, vit ist die Ausnahme (0.19 gegen 0.65) |
| `servo` | `robot_gaze` (Blick zentrieren) | +0.21 (n = 11) | Sieb in einer Richtung: wer `servo` nicht löst (mlp, gru), löst `robot_gaze` nicht. Umgekehrt gilt es nicht: attnmem löst `servo` (1.00) und bleibt auf `robot_gaze` bei 0.51. 16 Spalten sind nur langsam auf `servo`. Das sind Bit-Werte. Im Populations-Code (1500 Updates, 2026-11-15): Rangkorrelation +0,27 (n = 13), ohne cnn +0,53; cnn lernt `servo` langsam (0,01) und ist auf `robot_gaze` das beste Netz |
| `servo` | `robot_reach` (Hand zum Würfel) | (+0.81) | Scheinbar: `robot_reach` löst niemand (0.05–0.13). `servo` ist als Vorhersage zu leicht |
| `servo` | `robot_findc` | +0.31 | keine Vorhersage |
| `cycle_mem`, `recall`, `keep_shift`, `same_shift` | `robot_lookmem` | −0.5 … +0.3 | **keine Vorhersage**: Die Gitter lösen die Gedächtnis-Batterie und scheitern am Vergleichen auf Roboter-Bildern |

**Blinde Prognose für die drei neuen Netze** (aufgeschrieben 2026-11-12 vor den Roboter-Läufen; kleine
Ergebnisse in results/new3.jsonl, Seeds 0–2):

| Netz | kleine Aufgaben | Prognose `robot_lookmem` | Prognose `robot_findc` | Prognose `robot_gaze` |
|---|---|---|---|---|
| vitmem | `match_shift` 0.50, `push_easy` 0.61, `servo` 1.00 | deutlich über 0 (um 0.4–0.5, je Seed verschieden) | 0.5–0.6, bei cnn und Gittern | über 0.9 |
| lstm | `match_shift` 0.60, `push_easy` 0.09, `servo` 0.61 | deutlich über 0 (um 0.5) | um 0.1 | um 0.4–0.5 wie gru |
| esn | `match_shift` 0.00, `push_easy` −0.03, `servo` 0.01 | 0.00 | um 0.1 | unter 0.4 |

Für `robot_reach` gibt es keine kleine Entsprechung, also keine Prognose.

**Ergebnis** (2026-11-12, results/new3.jsonl und new3_lookmem.jsonl, Seeds 0–2): acht von neun Prognosen
treffen, eine nur in der Richtung.

| Netz | `robot_lookmem` (6000) | `robot_findc` (24000) | `robot_gaze` (6000) | `robot_reach` (6000) |
|---|---|---|---|---|
| vitmem | 0.87 (alle Seeds; Richtung richtig, Höhe unterschätzt) | 0.61 (trifft) | 0.97 (trifft) | 0.10 |
| lstm | 0.21 (0.29 / 0.00 / 0.33; schwächer als vorhergesagt) | 0.09 (trifft) | 0.40 (trifft) | 0.04 |
| esn | 0.00 (trifft) | 0.03 (trifft) | 0.09 (trifft) | 0.02 |

Damit über 10 bzw. 17 Netze: `match_shift` → `robot_lookmem` rho +0.86, `push_easy` → `robot_findc` +0.76,
`servo` → `robot_gaze` +0.43. **vitmem ist das beste Netz auf `robot_lookmem` ohne Vorstufe** (0.87 gegen
attnmem / gru 0.48 bei gleichen Updates) und zugleich vorn auf `robot_findc` und `robot_gaze`.

Erfahrungen, die in die Pipeline gehören:
- **Das Trainingsprotokoll entscheidet mit.** Rangfolgen kippen zwischen 6000 und 24000 Updates und mit einer
  Vorstufe (Hierarchie-Gitter auf `robot_lookmem`: 0.00 allein, bestes Netz mit Vorstufe). Ein „lohnt sich
  nicht“ gilt erst, wenn auch die Variante mit Zwischenzielen gescheitert ist.
- **Eine kleine Aufgabe sagt nur vorher, wenn sie denselben Engpass hat** wie die Roboter-Aufgabe. Die alte
  Gedächtnis-Batterie prüft Wiedergeben, die Roboter-Aufgabe braucht Vergleichen.
- **Für `robot_reach` und `robot_finds` gibt es noch keine kleine Entsprechung**, und beide löst bisher niemand:
  Dort kann die Pipeline noch nichts unterscheiden.

## Wo wir stehen

- Erledigt: Benchmark-Plattform, Gedächtnis-Varianten, Phase A, Phase B bis zur Bibliothek mit Servo-Stufe 1.
- Als Nächstes: `robot_reach` verstehen, die Bibliothek auf den Roboter-Aufgaben, die Regel zweiter Ordnung
  für innere Schichten.
- Danach: Servo mit Verzögerung und Regelkreis, Wahrnehmung als eigene Stufe, Lehrplan ohne Freeze,
  einheitliches Port-Interface, dann der gelernte Teacher (Phasen D–F).
- Gelernter Teacher (Phase D) begonnen 2026-11-23: Eine per ES gefundene lokale Regel für die inneren schnellen
  Gewichte von layer_s@25k lernt die ausgelassene Aufgabe `prev` (64 Beispiele) ohne Backprop schneller als
  Backprop (0,85 nach 20 Updates, grad 0,79, dfa 0,16). Sie überträgt sich nicht auf eine fernere Aufgabe
  (`diff`). Ein geteilter Teacher mit Schicht-Kennung kann Kopf- und Innen-Aufgaben zugleich (prev 0,66,
  xmFF 0,58 nach 20 Updates); ohne Kennung scheitert er. Der Innen-Gewinn kommt aus einem Hebb-Term mit
  globalem Modulator, nicht aus dem rückprojizierten Fehler. Unverändert überträgt sich die Regel auf ein
  viermal größeres Netz derselben Architektur (prev 0,81, Backprop 0,82), auf die Hierarchie hier_s nur am
  Kopf. Eine zweite ES-Saat bestätigt das Ergebnis; Meta-Training auf beiden Architekturen (mit Name oder
  Rollen-Kennung der Schicht) erschließt das Innere der Hierarchie nicht und kostet Innen-Leistung auf dem
  ersten Netz. Auch eine Suche allein auf der Hierarchie findet dort keine Innen-Regel, auch nicht, wenn der
  Teacher die wiederholten Aufrufe einer Abbildung unterscheiden kann (2026-11-26). Mit 100 statt 20 Updates
  in der Fitness findet ES dort einen Innen-Teil, der bis etwa 50 Updates schneller als dfa lernt (prev 0,20
  nach 20, dfa 0,10), dann aber bei 0,26–0,30 stehen bleibt (dfa erreicht 0,60 nach 200). Eine Fortsetzung
  hebt das auf 0,39 nach 100 Updates (dfa 0,47) und verliert dafür den schnellen Teil (2026-11-27).
  Ausführlich: `PHASE_D.md`.
- Wach- und Schlafphase (Phase F) begonnen 2026-11-27: Eine wach mit schnellen Gewichten gelernte
  Innen-Fähigkeit (prev) wandert im Schlaf allein über Träume des Vorhersage-Netzes, beschriftet vom wachen
  Netz, in ein zweites Modul und wird dabei besser (0,77–0,83 gegen 0,68); auf der Kopf-Aufgabe xmFF
  scheitert der Schlaf-Lerner (Adam), nicht der Traum. Mit rls_rf als Schlaf-Lerner (ohne Backprop) wandern
  auch Kopf-Fähigkeiten. Ein Kreislauf über mehrere Tage verbessert sich aber nicht: Die Wach-Regel aus
  Phase D stört ein Netz, das die Aufgabe schon kann. Mit einem Überraschungs-Schalter (die Wach-Regel lernt
  nur, solange genug Beispiele falsch sind) wird der Kreislauf auf Kopf-Aufgaben von Tag zu Tag besser
  (xmFF 0,49 → 0,66). Nach 8 Tagen liegt er gleichauf mit direktem Training derselben Kopf-Regel auf allen
  echten Beispielen, nicht darüber; Schlaf allein verbessert S ohne neue Beschriftungen um etwa 0,10. Eine per ES
  im Kreislauf geformte Wach-Regel zerfällt nicht mehr und schlägt auf einer neuen Kopf-Aufgabe direktes Training
  (0,85 gegen 0,74), auf einer anderen nicht; dort liegt der Gewinn in der Wach-Regel (ohne Schlaf 0,88), auf der
  anderen trägt der Schlaf +0,20. Im
  geschlossenen Blick-Regelkreis auf Kamerabildern bringen Träume den Blick in einer nie gesehenen Hälfte des
  Blickfelds nach 3 Schritten zu 0,96 an den Würfel (direktes Training 0,60), auch mit einer über viele
  Kalibrierungen gelernten Abbildung ohne Wissen über die Test-Geräte (0,95). Live im MuJoCo-Simulator, in frischen
  Szenen, trägt das genauso (0,93 gegen 0,57); die Prüfung auf gespeicherten Bildern sagt das Live-Ergebnis bis auf
  0,02 voraus. Auf den
  Roboter-Bildern übertragen Träume im Latent-Space Blick-Kalibrierungen fast verlustfrei, solange sie nahe an
  den Erinnerungen bleiben. Ein gelernter Latent-Prädiktor sagt den nächsten Latent nach einem Blick-Schritt
  brauchbar vorher; seine Träume tragen die Fähigkeit, wenn ihre Beschriftung stimmt. Die Folge eines Blick-Schritts
  lässt sich aus den eigenen Augenbewegungen lernen (so gut wie die Geometrie). Legitim beschriftete Träume
  schlagen direktes Training nur nach der ersten Nacht; echte unbeschriftete Bilder mit derselben Beschriftung
  sind besser. Wo Erfahrung fehlt, leisten Träume aber, was nichts anderes leistet: In einer nie gesehenen Hälfte
  des Blickfelds tragen sie die Kalibrierung zu 0,52 (ohne vorgestellte Blick-Schritte 0,03).
- Capture-Go (2026-11-29/30, G0–G2c): Das Brett ist im eingefrorenen Latent linear lesbar, ein Weltmodell im Latent
  trägt es 4 Züge weit (0,98). Ein gelernter Wert für Vorausschau scheitert an verrauschten Ergebnis-Zielen
  (Spieler 0,24–0,35, mit den Regeln als Modell 0,89–0,94). Ausführlich: Wiki „Capture-Go“.
- Planen im Latent am Arm (Phase F, 2026-11-30/12-01, R0–R4): Weltmodell P(h, a) im Latent trägt die Hand 4 Schritte;
  Vorausschau mit Erfolgs- und Wert-Kopf aus eigener Erfahrung bringt die Hand live in MuJoCo zum Würfel (0,975). Übt
  das wache Netz nur auf einer Seite, kommt die Vorausschau auf der nie geübten Seite an (0,98), wenn Bewegung und
  Erfolg dort erlebt wurden; das gilt auch für reines Zufalls-Bewegen mit 2,7 % Erfolgen (0,93–0,97), dann aber nur
  mit dem im Schlaf aus Träumen gelernten Wert (Monte-Carlo-Wert 0,36–0,81). Das eingeübte Netz: 0,27. Im Schlaf vom
  Planer gelernt, kommt ein schneller Kopf ohne Suche dort zu 0,84 / 0,95 an (R5), auch aus nur geträumten Zuständen
  (0,84 / 0,94). Im Wechsel von Tag (selbst handeln, aufzeichnen) und Nacht (neu lernen, Planer übertragen) lernt
  das System die nie geübte Seite selbst: nach einer Nacht 0,91–0,92, nach zwei 0,99 (R6). Ausführlich: Wiki
  „Arm-Planen“.
- Kopplung mit ProveNet (ab 2026-12-01): bewiesene Programme als eingefrorene Module an einem diskreten Port;
  erste Austausch-Daten K-A (Arm) und K-B (Capture-Go) übergeben (PLAN_TRAINER Abschnitt 10). K-A v0 live: ein
  bewiesenes Programm von 544 Byte steuert den Arm mit der Hand-Zelle, die unser Netz liest, zu 0,90 auf der
  geübten und 0,59 auf der nie geübten Seite (mit wahren Zellen 0,91 / 0,65). K-B v0: Ein bewiesenes
  Taktik-Orakel ersetzt in der Capture-Go-Vorausschau die Regeln (0,88 gegen 0,89); mit dem aus dem Latent gelesenen
  Brett 0,77, weil ein falsch gelesener Punkt zu illegalen Zügen führt. ProveNets Kernel stimmt auf allen 4688 im Spiel
  abgefragten Brettern bit-genau. K-A v1: Aus unseren R6-Tagesdaten (nur eigene Erfahrung, Erfolg statt Experte)
  synthetisiert, steuert das bewiesene Programm live 0,97 / 0,96 mit wahren und 0,98 / 0,91 mit gelesenen Zellen;
  schon Tag 1 allein gibt 0,94 / 0,91. K-B v1: Ein Leser, der unsichere Punkte meldet, beseitigt fast alle abgelehnten
  Züge, der Ertrag steigt aber kaum, weil falsch gelesene Punkte auch die Bewertung verfälschen. K-B v2: Die Taktik
  über die unsicheren Punkte pessimistisch zu rechnen (jede Belegung) schadet stark (0,35 statt 0,79); die
  Unsicherheit braucht Wahrscheinlichkeiten, nicht nur eine Maske. K-B v3: Mit den Wahrscheinlichkeiten des Lesers
  gewichtet, ist der Absturz weg, aber kaum Gewinn über v1; die Fehler des Lesers entstehen mit Zuversicht, der
  Engpass ist die Wahrnehmung. K-B v4: Lernt der Leser auf Stellungen gegen den Tiefe-1-Gegner nach, liest er dort
  0,93 statt 0,81 der Bretter richtig, und die Orakel-Spieler kommen bis auf 0,07–0,11 an das wahre Brett heran.
  K1: Schreibt unser Netz den Brett-Code selbst (Kopie mit Schreib-Kopf, Ende zu Ende), ist jedes Brett richtig,
  und die Vorausschau mit dem bewiesenen Orakel spielt exakt wie auf dem wahren Brett. Am Arm hilft ein besserer
  Schreiber nicht: Die Hand-Zelle steht nicht eindeutig im Bild (exakt 0,73), live bleibt es bei 0,89–0,91 auf der
  nie geübten Seite. K-A v2: Auch Tabellen, die ProveNet auf unseren geschriebenen Zellen synthetisiert, bleiben bei
  0,91. Die Lücke liegt im groben Code selbst. K-A v3: Auch die vorige Zelle als Zeitkontext im Code hilft nicht
  (0,90); der Weg geht zu K2, gemeinsam gefundenen Codes. K2.1: Auf einem frei gelernten 8-Bit-Code führt ein
  bewiesener Entscheidungsbaum von 49 Byte die Hand live auf beiden Seiten zum Würfel (0,97 / 0,98, 0,6 cm), besser
  als jeder feste Zellcode.
- HexaPush (ab 2026-12-02): echter Hexapod RaspClaws schiebt Dosen in Tore. Das gemeinsame Repo `HexaPush` hat
  eine SPEC (Retina 48×48 + 16×16, 13 Aktionen, 16-Bit-Port mit 12 freien Bits für uns und 4 festen
  Sicherheitsbits). ProveNet hält die Hardware und die Sicherheitsbits. Wir haben die MuJoCo-Simulation in
  `HexaPush/sim/` gebaut und an echten Kalibrierbildern eingemessen (`sim_s1_v3`: fovy 41°, Neigung −4,5°,
  Schild wie auf dem Roboter). Eigene Wahrnehmung aus Babble-Erfahrung (S2b-1b, 3000 kurze Episoden mit
  Augmentierung): Dosen in Sicht auf neuen Szenen 10,4 cm genau (nah 5,7 cm); auf echten Bildern wird die rote Dose
  bei 20 und 40 cm erkannt (9 / 2 cm daneben). Weltmodell, Erfolgssignal und Traumwert im Latent (S2b-2) bewerten gut, planen aber live nicht besser als Zufall; ohne Gedächtnis findet der Roboter eine Dose außer Sicht nicht. Ein gelerntes Gedächtnis (GRU, nur aus Vorhersage künftiger Latents, S2b-3) bringt den Planner live auf 17,5 % (ohne Gedächtnis 0 %, Zufall 3,7 %). ProveNets bewiesene Automaten auf unserem lesbaren Code v0 sind in der Sim weit besser (bis 71 %). Mit unserem Encoder `v5look_aug` (Sim-Dosen mit zufälligen Bändern und Deckeln) fängt der echte Roboter die rote Dose am 2026-12-04 zweimal sauber, auch aus voller Suche. Neu: Rückkehr in die Startlage (Arena-Mitte, Blick zum anderen Tor) mit eigenem Code `h0`; ProveNets `home_h2` schafft das in der Sim nach einer Episode in 66 %. Der neue Encoder `v5scene_aug` (Sim mit Störobjekten und richtiger Zielscheibe) erkennt die echte Zielscheibe als Tor B (72 % statt 17 %) und hält die Holztür nicht mehr dafür; eine Lötstation verwechselt er noch. Ein Encoder mit echterem Sim-Aussehen (`v6real_aug`, Kamera-Störungen, wechselnde Hintergründe) senkt die B-Fehlalarme auf echten Bildern nicht (0,48); nächster Weg sind echte Fehlalarm-Bilder als harte Negative. Eine gelernte Fang-Policy (GRU auf dem Port-Wort, DAgger von v8) erreicht v8 genau, und ProveNet übersetzt sie fast verlustfrei in einen bewiesenen Automaten. Mit der Überkopf-Kamera als Lehrer für echte Bilder liest der Encoder `v12a` den Abstand zu Tor B auf unbekannten Läufen deutlich genauer (Umschaltpunkt 0,88 statt 0,80 m, Soll 0,90), bei etwas schwächerer Leistung in der Simulation; die Simulation zeigt dieselbe Szene etwa 10 cm näher als die Wirklichkeit, die Geometrie wird nach Maßband-Werten angepasst (`sim_s1_v6`). Mit der gemessenen Kamera und den aus echten Bildern gemessenen Farben von Tisch und Bande (`sim_s1_v6`) sieht ein Encoder, der nie ein echtes Bild gesehen hat, die echte blaue Dose zum ersten Mal (85 % statt 3 %). Echte Läufe mit Ziel grün, blau und gelb (Datenblock C) bringen Gelb von 19 auf 69 %; schon drei Läufe genügen dafür, mehr derselben Art helfen kaum. Die grüne Dose wird weiter oft für die gelbe gehalten, und der gelernte Schieber-Kopf erkennt Grün und Gelb auf neuen Läufen noch nicht. Ein eigener Entfernungs-Kopf (`v16`, 2026-12-11) liest ferne Dosen und Tore auf ungesehenen Läufen jetzt richtig (Dose bei 1 m: 0,9 statt 0,6 m; typischer Fehler 2,5 statt 15 cm); mit 40 weiteren echten Läufen im Training erkennt der Encoder Grün zu 84–91 % statt 17 %. Sehr nahe Tore liest er noch zu weit. Mit gezielten Anfahrtsläufen von ProveNet (`v17a`, 2026-12-12) halbiert sich der Entfernungsfehler auf einer ganz neuen Serie (Tore 2 statt 4 cm), und die gelbe Dose wird dort zu 74 % statt 27 % erkannt. 36 weitere Live-Läufe mit frei gestellten Dosen (2026-12-13) helfen dem Encoder auf neuen Aufbauten kaum: Gelb bleibt bei etwa 50 %, und Grün am einen Torende wird weiter für Gelb gehalten. Der Encoder braucht Aufbauten, in denen jede Farbe an jedem Ort steht. Der nachtrainierte Schieber-Kopf `v16acz` erkennt dagegen eine gelbe Dose im Schieber jetzt meist rechtzeitig (im Nachspielen 4 von 4 neuen Fängen statt 1, ohne zusätzliche Fehlfänge). Ein Lateinisches Quadrat (jede Farbe einmal an jedem Ort, 2026-12-14) bringt dem Encoder auf neuen Aufbauten nicht mehr Gelb (weiter etwa 55 %), beseitigt aber fast alle Verwechslungen von Grün mit Gelb (15 % → 4 %) und Phantom-Grün; das Netz mit allen Daten (`v17h`) ist der neue Live-Kandidat. Live fängt der Roboter damit Rot, Grün und Blau fast immer (23 von 24), Gelb in 3 von 7 Läufen; Gelb nah am einen Torende bleibt schwer, und weitere Läufe derselben Art verbessern das auf neuen Aufbauten nicht messbar. Mit ProveNets Läufen vom 14.12. nachtrainiert (`v17l`, 2026-12-15) peilt der Encoder Gelb am Tor-A-Ende auf ungesehenen Aufbauten deutlich genauer (mehr als 15° daneben: 16 % statt 39 %) und verfolgt die Dose dort richtig, erkennt Gelb aber seltener (55 % statt 68 %); mehr echte Bilder je Trainingsschritt (`v17m`) holen die Erkennung zurück (66 %) bei mittlerer Peilung. Blau am Tor-A-Ende wird von allen Netzen um 11–16° zu weit links gelesen. Live fing der Roboter Gelb dort dann trotzdem nicht: helles gelbes Holz eines Nachbartischs hinter Tor A wurde für die gelbe Dose gehalten. Ein einziger Lauf mit diesem Hintergrund im Training (`v17p`) stellt den Fehlalarm auf einem anderen Lauf ab (33 % → 1 %), ohne dass Gelb seltener erkannt wird. Ein Fehlfang an der Bande (der Roboter hielt 24 cm vor der Dose) liegt nicht an der Wahrnehmung: das Netz misst den Abstand auf 1–2 cm genau, „nah“ ist im festen Code so festgelegt; näher heranfahren muss die Steuerung entscheiden. Eine helle Tischecke am anderen Tischende löste ebenfalls falsches Gelb aus; mehr Läufe mit ihr im Training (`v17t`) halbieren diesen Fehlalarm auf ungesehenen Läufen (25 % → 13 %, bei zwei Trainings-Seeds gleich), ganz weg ist er nicht. Eine zweite Runde mit noch mehr Ecken-Läufen bringt nichts mehr; die Netze legen die gelbe Dose dann eher noch stärker in Richtung Ecke. Für den neuen übergeordneten Planer misst eine erste Gedächtnis-Rechnung ohne Deckenkamera (nur Schritte, Tore und erkannte Dosen) die Roboterlage auf ~4 cm genau und kennt zwei Drittel der Dosen auch außer Sicht; das ist die Messlatte für ein gelerntes Gedächtnis. Diese Rechnung gibt es jetzt als eigenen Baustein, der die Aufgabe nicht kennen muss, mit gleichen Zahlen. Gezieltes Nachtrainieren der gelben Peilung (eigener Fehlerterm für die Richtung zu Gelb) senkt die grob falschen Gelb-Richtungen um etwa ein Viertel, macht die anderen Farben aber leicht unschärfer; das Live-Netz bleibt vorerst. Ein gelerntes Gedächtnis, das die Rechnung als Eingang bekommt, weiß die eigene Lage noch genauer (Ausreißer 6,5 statt 10 cm), verwischt aber gerade gesehene Dosen; beides zusammen ist der nächste Schritt. Nimmt man die gelernte Lage und rechnet die Dosen-Karte damit fest weiter, ist das Gedächtnis in allem besser als die reine Rechnung (eigene Lage in den Ausreißern 6,7 statt 10 cm, erinnerte Dosen 28 statt 33 cm). Mit den Bahnen des neuen Planers nachtrainiert, halbiert das Gedächtnis auch dort die groben Lagefehler (8 statt 13 cm). Ein neuer Encoder rechnet im Blickfeld der Kamera und dreht die Lagen danach mit dem tatsächlichen Kopfwinkel: bei geschwenktem Kopf liegt die Peilung jetzt im Median bei 8 statt 20° daneben, die Position bei 9,5 statt 16 cm, ohne Verlust bei Kopf geradeaus. Die Lageschätzung auf diesem Encoder nachtrainiert wird aber noch nicht besser, weil der Roboter beim Schieben den Kopf bisher nicht dreht und der neue Encoder geradeaus etwa 1° ungenauer peilt; das lohnt sich erst mit Kopfblicken beim Schieben. Mit zusätzlichen Sim-Fahrten mit Kopfblicken und realistischem Rutschen an Dose und Bande trainiert, wird sie auf echten Schiebeläufen in den groben Ausreißern deutlich besser (25 statt 36 cm), im Mittel etwa gleich. Auf den ersten echten Läufen mit Kopfblicken schätzt dieses Modell die eigene Lage besser als das alte (p90 22 statt 31 cm); die Dosenkarte bei geschwenktem Kopf wird dadurch noch nicht besser. Einsatzgewichte H7all enthalten diese Läufe im Training. Für das Schieben selbst gibt es jetzt eine gelernte Strategie: In der Simulation mit dem gemessenen Rauschen des echten Roboters bringt sie die Dose in 95 % der Testläufe ans Ziel, der bisherige handgeschriebene Planer in 55 %, und sie bleibt auch bei starkem Rauschen bei 95 % (Planer 18 %). Sie schiebt dabei fremde Dosen noch etwas mehr herum; in der Pixel-Simulation liefert sie 70 % statt 40 %. Eine Variante mit härteren Strafen schiebt fremde Dosen nicht mehr herum als der Planer, liefert aber nur noch 82 % und wird bei starkem Rauschen unsicher; ein Mittelweg liefert wieder 95 % und schiebt fremde Dosen kaum mehr als der Planer; der Test am echten Roboter steht aus. PPO E (Fremddosen-Strafe −5/−6) liefert im State-Env 92–96 % und ist unter Stress über die Seeds stabil (87–88 %); in der Pixel-Simulation liefert E6 63 % (B 69 %, Skript 40 %) mit weniger Fehlgriffen als B und ist mit realistischem Schlupf vorn. Zwei an die Live-Dosenkarte angepasste Rauschmodelle (v3 zufällig, v4 bleibender Versatz) lassen den Lehrer nur 8–13 % statt live etwa 42 % liefern, deshalb bleibt v2 der Trainingsstandard. Nach Phase getrennt ist live die freie Zieldose recht genau (10 cm) und erst im Schieber stark daneben; ein danach getrennt geeichtes v5 rückt die RL-Policies näher an die Pixel-Werte, trennt B, E5, E6 und D aber nicht. Ein nachtrainierter Schieber-Kopf erkennt Gelb öfter, aber nur, weil er großzügiger stimmt; der Encoder selbst trennt Gelb im Schieber schlecht von Gelb kurz davor. Eine mit v5-Rauschen trainierte Policy (PPO F) schneidet in der Zustands-Simulation nicht besser ab als E6; auch in Pixeln liefert sie nicht mehr (62 gegen 63 %, mit realem Schlupf 55 gegen 65 %). Im Live-Vergleich gegen B schob E6 weniger Fremddosen weg (rund 39 gegen 92 cm), die Lieferquote ist bei vier Läufen nicht zu trennen; Gelb lieferten beide nicht, weil die Gelb-Erkennung im Schieber versagt. Ein mit den Live-Gelb-Bildern feingetunter Encoder (v17sfy) trennt „Gelb im Schieber“ von „Gelb kurz davor“ auf ungesehenen Episoden deutlich besser, meldet mit den heutigen Live-Schwellen aber zu früh; er braucht eine eigene Gelb-Schwelle, bevor er live fährt. Mit dieser Schwelle (v17sfyc) liegen Simulation und Wirklichkeit bei Gelb nahe beieinander; mit den bisherigen Netzen war Gelb in der Simulation viel leichter als live. Ein Deckenlicht wie im Labor ändert daran nichts: Die echte Kamera gleicht das gelbe Licht aus und wird dabei grünstichig, das bildet eine feste Farbkorrektur besser nach als jedes Licht. Der eigentliche Unterschied liegt im Nahbereich: Live erscheint eine Dose im Schieber größer und höher im Bild als in der Simulation, und die echte gelbe Dose sieht dort blass gelbgrün aus, fast wie das helle Holz, während sie in der Simulation satt ocker ist. Färbt man die Sim-Dose so blass, erkennen die Netze Gelb in der Simulation genauso schlecht wie live: Die Netze haben Gelb als Ocker gelernt. Eine Studie mit starkem Weißabgleich- und Sättigungs-Zufall im Training macht das Netz deutlich lichtfester, ohne auf den zurückgehaltenen Live-Daten etwas zu kosten (v17sfl: Gelb unter blassen Farben 0,68 statt 0,46, Rot/Grün/Blau schwanken nur noch um 0,05); Gelb selbst lernt es aber nur aus den Live-Gelb-Bildern, die Augmentierung allein reicht nicht, und für live bräuchte v17sfl wieder eine Gelb-Kalibrierung gegen zu frühe Fänge. Mit derselben Kalibrierung wie v17sfyc (v17sflc) bleibt es bildweise lichtfester, fängt beim Nachspielen der Live-Fahrten aber in der Hälfte der Fälle 4–5 Schritte zu früh; für den Live-Test bleibt daher v17sfyc der Kandidat. Im Live-Test (je 4 Läufe) waren v17sfyc und v17s bei Gelb gleich gut: beide fangen fast sofort, wenn die Dose im Schieber ist, und nie falsch; der Hauptfehler liegt jetzt in der Positionsschätzung am Tor. Nach der neuen, strengeren Torschwelle (Dose höchstens 10 cm vor dem Tor) schafft die RL-Policy E6 im State-Env weiter rund drei Viertel der Episoden; die falschen Fertig-Meldungen entstehen erst, wenn der Roboter aus seiner geschätzten Position entscheidet. Der Abstand zur Torplatte lässt sich dagegen schon aus dem Kamerabild auf 2–3 cm genau ablesen, mit dem vorhandenen Netz und ohne neues Training. Ein Test mit vertauschtem oder verrauschtem Hintergrund zeigt: Das Netz liest den Abstand vor allem an der Torplatte ab, lässt sich vom Hintergrund aber noch um 1–4 cm verschieben; ein eigener Torabstands-Kopf müsste deshalb mit wechselndem Hintergrund trainiert werden. Neu verankern nach einem Gier-Kipper (Diagnose auf 31 Live-Läufen): E3aH1 übernimmt eine vorgegebene Gier über yaw0 und bleibt danach 35 Schritte richtig, eine vorgegebene Position nur nach neuem Training; allein (unverankerte Hypothesen) fängt sich E3a nicht zuverlässig; die eigene Gier-Streuung zeigt Kipper nur teilweise an (Schwelle 0,5 rad: halbe Trefferquote, 9 % Fehlalarm). Die Pose von außen ist seit 2026-12-23 erlaubt; der policy_server nimmt sie jetzt in `hexa_e3a_reset` an (Brücke ohne Training), die Wirkung hält aber nur etwa 30 Schritte. Ursache der Gier-Kipper bei Kreuzaufgaben (Diagnose 2026-12-23): Das GRU von H8all zählt Drehungen ohne Torsicht zu kurz, und zwar umso stärker, je länger es kein Tor gesehen hat (schon im Trainingssatz nach ≥ 30 blinden Schritten nur 56 %). Kreuzaufgaben haben doppelt so viele lange blinde Strecken. Ein Nachtraining mit Tor-Ausfall-Augmentierung ist vorgeschlagen, aber nicht gestartet. Die Orientierung an den Banden steckt im Encoder-Latent nur zur Hälfte: Der Abstand zur Bande ist lesbar und hält gegen den Hintergrund, der Bandenwinkel modulo 90° kaum. Das Nachtraining H9 (Tor-Ausfall, gewählt s0) trifft 3 von 5 Vorhersagen: In künstlichen torlosen Sim-Fenstern hält es die Drehung besser (0,79 → 0,90) und nutzt sichtbare bekannte Dosen etwas als Halt, auf den alten Live-Sätzen ist es gleich gut oder besser. Die Kipper der Kreuzaufgaben vd1/vd3 bleiben aber 9/11: 3 sind Läufe ohne Heimstart, der Rest schleichende Drift in blinden Strecken, nicht gedämpfte Drehungen. In HighLevels geschlossenem Sim-Test auf 60 Kreuzszenen kam H9-s0 nur 17-mal ans Tor, H8all-s1 28-mal; H9 ist verworfen, live bleibt H8all-s1. Nach HighLevels Messungen fehlt es beim Kreuzen an Blicken zum Tor, nicht an Schätzung oder Erkennung; Bandenkopf und weitere E3a-Trainings ruhen, bis sein Selbstalarm geprüft ist. v18c@1 staucht Richtungen zur Mitte, in der Sim wie live (Tor 0,65 × wahr, mit Dose im Schieber 0,37): keine Geometriefrage, die Information geht vor dem Latent verloren; Abhilfe ohne Training im EKF (Stauchung im Messmodell), sonst eigener Richtungskopf mit Hintergrund-Tests, nur mit Thomas' Go. Die EKF-Abhilfe brachte in HighLevels Nachrechnung höchstens rund 1 cm; der Richtungskopf b1 ist trainiert (24.12.): Torrichtung mit Dose im Schieber im Test 4,4° statt 13,9° mittlerer Fehler (nur 59 Sichtungen), aber nicht abgenommen, denn starkes Rauschen im Raum kostet mehr als erlaubt, der Nur-Raum-Test ist um Haaresbreite verfehlt und die gemeldete Streuung ist zu klein (Vorhersage 2 von 6). In HighLevels Sim-Test kommen mit b1 92 statt 79 von 120 Szenen ans Tor (p = 0,06), mit wahrer Pose 89; b2 ist zurückgestellt, eine Live-Messung wartet auf Thomas' Go. **26.12.: Eigendrehung aus zwei Live-Bildern ohne Training gemessen (Schritt 2 im Fahrplan der Architektin): Median 1,0°, Gyro 0,8°, Tabelle je Aktion 1,9°; Stillstand bei Vorwärtsschritten so nicht erkennbar (AUC 0,55).** **26.12.: Auflösungsvergleich fertig: 64 und 128 Zellen helfen in der Simulation nicht (gesamt +2 % / −3 % Richtungsfehler), kein neuer Encoder dafür; 48×48 gleichmäßig verteilt schlägt die heutige Fovea in vier neuen Seeds (Simulation: Richtungsfehler gesamt −21 %, fern −27 %, je 4 von 4; live ohne Nachtraining −5 % / −12 %, je 3 von 4); gleichmäßig 64/96 nehmen die Hürde nicht (gesamt +2 % / −5 %, fern −5 % / −10 %), also geht 48×48 gleichmäßig in den Encoder-Vergleich; die Fovea am Roboter bleibt bis dahin. Rohbilder für Live-Training gibt es erst von 35 Läufen; die 592 alten lassen sich umrechnen, aber ferne Tore leiden zu sehr (fern +9,5 %, Grenze 5 %), daher vorerst nur für den Kern.** **Banden-Serie vd14: 2 von 4 ohne Hilfe, 4 von 4 mit; der Lagefehler von 22 cm entstand in rund 100 Schritten ohne Torsicht, nicht an der Bande. Abnahmen 2a, 2b und Umrechnung brauchen weitere Läufe.** **Vertrag obs_v2 geprüft, Änderungen vorgeschlagen (Greif-Schleife in der Belohnung, Ende nach geschätzter Lage).** **Schieber-Kopf v17sfyc auf 65 neuen Läufen: Gelb 22 statt 15 %, Schwelle verfehlt, live bleibt v17s.** **vd15 (8 Läufe): 2 ohne Hilfe, 4 mit, 2 nicht geliefert; Drehung aus Bildern (2a) angenommen, Umrechnung alter Bilder bestanden, Stillstand (2b) weiter offen.** **Stillstand aus dem Bild (2b) auf 18 neuen Läufen knapp nicht angenommen: 44 statt 45 % gefunden, 2,4 % Fehlalarm; bleibt reine Aufzeichnung.** **Encoder-Vergleich r48 gegen u48 (Schritt 1 b): Plan bestätigt, Vorhersage steht, 6 Trainings warten auf dem Worker hinter dem Rendern.** **vd16 (8 Läufe, Profil robot_v2 mit korrigierter Torrichtung): 6 von 8 ohne Hilfe, vd15 waren es 2 von 8 (p = 0,13, nicht gesichert).** **Encoder-Vergleich (2026-12-28): gleichmäßige Fovea mit allen Live-Läufen (evC) schlägt die heutige nach der festen Regel (Richtung gesamt −7,5 %, fern −13 %), die Aufteilung allein nicht. Gelb im Schieber 42 statt 13 % bei weniger falschen Meldungen (evC@0, Schwellen aus vd16; live noch zu bestätigen).** **evC@0 ist Kandidat für das Schieber-Netz (antigravity); hinter der Live-Regel Gelb 57 statt 5 % je Schritt, aber nur ohne die Pixel-Bit-Pflicht. Fehlerdatei v1b dafür liegt vor (v1 hatte einen Zuordnungsfehler bei Rot).** **Schiebe-Netz obs_v2: Plan und Vorhersage stehen, Start erst mit Thomas' Go; Ausgangswert in der Übungswelt 51 % allein, andere Zielpunkte als die Tore 10 %.** **Diagnose dazu: an freien Zielen begrenzen eigene Position und ein DONE genau am Rand der Toleranz (18,5 % → 55 % mit exakter Position und 2 cm Reserve); Vorschlag, die Reserve vor dem Training einzubauen, liegt bei antigravity und HighLevel.** **Bildnetz mit liegenden Dosen (evD): liegendes Rot live 30 statt 11 %, Regel (40 %, kein Schaden) verfehlt, evC@0 bleibt Kandidat; 38 % der liegenden Dosen sind bei geradem Kopf nicht im Bild. Blick nach unten (Simulator, evC@0): 64 statt 10 %; antigravity stimmt zu, kleine Prüfung am Roboter wartet auf Thomas. obs_v2: beide Änderungen eingebaut (HexaPush bcb7310), neuer Ausgangswert 56,4 % (freie Ziele 25,5 %), neue Vorhersage steht; Go von Thomas am 2026-12-28. Vorversuch fertig: P1 60,4 % und P3 60,5 % gegen 54,6 % ohne Training (freie Ziele 30 gegen 20 %), beide im Hauptlauf (3 Seeds) auf HexaPush 237a129 mit korrigierter Suche. Hauptlauf fertig (2026-12-29): P1 im Mittel 65,6 % gegen 59,4 % ohne Training (Tor 86,6 gegen 76,1, freie Ziele 36,5 gegen 28,3 %), Meiden unverändert schwach; gewählt `o2m_p1_s3`, in der Pixel-Sim **nicht angenommen** (Tor 178 → 190 von 240, Bande 37 → 32 von 48, freie Ziele 13 → 17 von 60, nichts davon gesichert); mit exakter Pose freie Ziele 39 statt 22 von 60: Es bremst die eigene Position, nicht das Fahren. Ein genauerer Torblick lohnt im Fahren nicht. Die Sim ist an den Banden zu streng: Die starren Schieberdrähte stoßen an, der Roboter steht dort viel öfter als live. Die Sim ist seit HexaPush `4ac3c44` korrigiert (HighLevel; Drähte frei über der Bande, Torplatten fest, alle drei Grenzen erfüllt); ältere Sim-Zahlen sind damit nicht vergleichbar. Torblicke zählen für die eigene Position jetzt erst ab Sicherheit 0,9 (`9053827`; Position 4,9 → 4,4 cm, live noch offen). Vergleich auf dem berichtigten Simulator: das neue Netz ist nicht sicher besser, das heutige bleibt. Um eine markierte Dose herum fährt es 25 von 240 Mal, ein Wegplaner auf derselben Karte 84 Mal. Training mit diesem Planer als Lehrer (`PLAN_OBSV2_LEHRER.md`, Thomas' Go 2026-12-30): nach Regel 3 gestoppt (Schüler 49 von 240, andere Aufgaben −5 Punkte). Ursache war ein Fehler im Lernprogramm; repariert löst der Schüler 78 von 240 (Lehrer 82, altes Netz 32), verliert bei den anderen aber noch 3,5 Punkte. Als zweites Netz nur nahe einer markierten Dose eingesetzt (Schalter, Bauform von antigravity entschieden) auf neuen Aufgaben 69 (Lehrer 90, altes Netz 27), andere −3,75. Kein PPO, Roboter unverändert. Zweiter Versuch (Schüler `t2_r2` nur aus Planer-Schritten, mit Schalter): beide Prüfsätze knapp bestanden (61 und 76 von 240 gegen 22 und 35, andere −2,0 und −2,75), die Dose kommt dabei aber seltener ans Ziel (92 gegen 148). Thomas' Vorgabe danach: lieber abliefern und die andere Dose wegschieben. Mit Übergabe an das alte Netz bei Stillstand (10-40, kein Lernen) auf neuen Aufgaben 145 gegen 136 am Ziel und 55 gegen 26 gelöst, andere −0,5: bestanden. Auf dem heutigen Netz `ppo_e6_s0` als Grundlage ebenfalls bestanden (gelöst 28 statt 17 %, am Ziel 67 statt 71 %). Grundlage ist `ppo_e6_s0` (antigravity, 2026-12-30). Abnahme im Pixelsimulator mit und ohne Gyro bestanden (gelöst 54 → 107 und 50 → 110 von 400, abgeliefert nicht seltener), `robot_v5` ist Standardprofil (2026-12-30). Blick nach unten am stehenden Roboter: liegende Dosen 6 statt 0 von 12 erkannt, knapp bestanden, Gelb nie. Er wird nicht gebaut: Die Fahrnetze verlieren liegende Dosen beim Drehen, auch mit richtigem Schieber-Signal. Live ohne Gyro 4 von 4 am Tor (Bericht HighLevel / ProveNet). Zweiter Umfahr-Versuch nah an der Dose (S35) am 2026-12-31 angenommen (gelöst 119 → 143 und 135 → 159 von 400, abgeliefert gleich oft). S35 ist seit 2026-12-31 in `robot_v5`. Fürs nächste Encoder-Training vorgemerkt: Dosen nah am Tor, Grün wird dort in 9 von 94 Schritten als Gelb gemeldet. Etappe 6.1 (Encoder, `PLAN_ENCODER_61.md`): trainiert und geprüft am 2027-01-01, nicht angenommen. `e61G@0` sieht Dosen am Tor viel besser (88,7 statt 67,8 % richtige Bilder), hält aber öfter Grün für Gelb (23 statt 12 von 277); `v18c@1` bleibt. Etappe 6.2 (Schiebenetz, `PLAN_PUSH_62.md`): drei Netze nachtrainiert, am 2027-01-02 ohne Gewinn gegenüber dem Startnetz (64,2 zu 63,8 % von 2 000 Aufgaben; `robot_v5` 53,4 %). Das Startnetz `o2m_p1_s3` mit `t2_r2` hat HighLevels Abnahme im Bild-Simulator am 2027-01-02 bestanden (507 statt 444 von 850), Profil `robot_v6`, live 4 von 8. Etappe 6.3b (Vorstudie Aktions-JEPA): am 2027-01-02 in Stufe A gescheitert und beendet: Das Netz nutzt die Bewegung, liest den Dosenabstand aber schlechter als ein untrainiertes (42,2 gegen 36,3; mit Beschriftung gelernt 17,2) und merkt sich das Zimmer. Gelb wird meist übersehen, wenn eine andere Dose daneben steht (`v18c@1` 77 % gegen 24 % allein): Plan `PLAN_YELLOW.md`, Training eingereiht, für die Abnahme fehlen 36 neue Prüf-Aufstellungen. Schieber-Netz evC@0 live bestätigt (vd17, 2026-12-30): Gelb 78 statt 23 %, kein Fehlgriff in 14 Griffen.** **Baustein für die Eigendrehung gebaut (`netresearch/hexa_vo.py`, 4 ms je Schritt): ohne Gyro über 10 Schritte 2,6° statt 7,2° mit der Tabelle; mit Gyro bleibt der Gyro allein besser (1,3°).** **Stillstand über 3 Schritte: seitlich ausgerichteter Bildvergleich trennt mit 0,89 statt 0,82, findet 59 % bei 5 % Fehlalarm.**
