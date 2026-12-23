# Labor-Logbuch

Chronologisches Protokoll der Forschung in NetResearch: was gefragt wurde, was gemacht wurde, was herauskam und
was wir daraus geschlossen haben. Auch Irrwege und verworfene Hypothesen stehen hier, damit der Weg zu den
Ergebnissen nachvollziehbar bleibt (Ziel: Grundlage für eine spätere Veröffentlichung).

Abgrenzung zu den anderen Dokumenten:

| Dokument | Inhalt |
|---|---|
| `LOGBUCH.md` (dieses) | der Weg: Einträge in zeitlicher Reihenfolge, nachträglich nicht umgeschrieben |
| [`STAND.md`](STAND.md) | der aktuelle Wissensstand, kurz |
| [`AGENDA.md`](AGENDA.md) | alle Themen mit Status und Priorität, Kandidaten-Liste |
| [`PLAN_TRAINER.md`](PLAN_TRAINER.md) | Plan zum Trainer-Netz und die ausführlichen Messtabellen je Phase |
| [`results/report.md`](results/report.md) | Benchmark-Tabellen |

**Regeln für Einträge**

- Ein Eintrag je Untersuchung: Frage, Vorgehen, Ergebnis, Schluss, Belege (Ergebnis-Datei, Commit).
- Alte Einträge werden nicht geändert. Stellt sich etwas später als falsch heraus, bekommt der alte Eintrag
  einen Verweis „→ korrigiert in …“, und die Korrektur steht im neuen Eintrag.
- Zahlen nennen immer Seeds und Updates. Abstimm-Seeds sind 5 und 6, Test-Seeds 0–2. Ergebnisse nur auf den
  Abstimm-Seeds gelten als vorläufig.
- Prognosen werden VOR dem Lauf eingetragen und danach geprüft.

**Feste Versuchsbedingungen** (soweit nicht anders vermerkt)

- Einheitliche Schnittstelle: Bild 16×16×3 rein, 64 Ausgaben in festen Bereichen (Motor, Klasse, Bits, Symbol).
- Alle Netze etwa 100k Parameter; Größen-Varianten tragen den Zusatz `@25k` / `@400k`.
- Score: 0 = Zufall, 1 = gelöst.
- Rechner: ein lokaler PC und ein Rechen-PC („Worker“), der Aufträge per Commit aus dem Repository holt.
- Die Aufgaben bilden eine Leiter von leicht bis unlösbar; es gibt keine aufgabenspezifischen Reparaturen.

**Namen der wichtigsten Netze**

| Name | Netz |
|---|---|
| `mlp`, `cnn`, `vit`, `gru`, `lstm` | Standard-Netze als Bezug |
| `attnmem` | Attention-Speicher über frühere Bilder |
| `vitmem` | vit je Bild, dann Aufmerksamkeit über die letzten 16 Bilder |
| `esn` | Reservoir: festes Zufallsnetz, nur die Auslese lernt |
| `layer_s` / `layer_i` | Gitter aus Modulen in Schichten, geteilte / individuelle Gewichte |
| `hier_s` | Hierarchie-Gitter |
| `_sp4`, `_am4`, `_ar4` | Gitter mit Notizblock je Modul / mit Inhaltsadressierung / mit Überschreiben nach Alter |
| `_c16`, `_r8` … | Gitter mit anderer Spalten- / Zeilenzahl |
| `+cmd`, `+cell`, `+ref`, `+retN` | Kommando-Eingang / je Zelle / Adresse aus einem Bild / Vorschalt-Stufe für 32×32 |

---

## 2026-11-06 — Benchmark-Plattform

- **Frage:** Wie vergleicht man sehr verschiedene Architekturen fair?
- **Gemacht:** Plattform mit einheitlicher Schnittstelle, 15 Aufgaben (Muster, Zählen, Zahlenfolgen,
  Gedächtnis-Spiele), Standard-Netze und modulare Netze (Bus, Schicht-Gitter, Hierarchie), GUI.
- **Belege:** f60104f, 46d462e.

## 2026-11-07 — Architektur-Vergleich, Gewichte teilen, Multi-Task

- **Frage:** Welche Architektur ist bei 100k Parametern insgesamt am besten? Hilft es, Gewichte zwischen
  Modulen zu teilen?
- **Ergebnis (3 Seeds):** Das Gitter mit geteilten Modulen (`layer_s`) liegt insgesamt vorn, vor `hier_s`,
  `layer_i` und `cnn`. Geteilte Gewichte gewinnen vor allem, weil die Module bei gleicher Parameterzahl
  breiter sind.
- **Multi-Task** (ein Netz, alle 15 Aufgaben): gerechnet für 11 Netze; `hier_s` verliert dabei sein Gedächtnis
  (`cycle_mem` 0.78 → 0.01), Ursache offen.
- **Belege:** 8aa392f, d096cb3, 46a2676; `results/report.md`.

## 2026-11-07 / 08 — Gedächtnis-Varianten

- **Frage:** Welcher Speicher im Modul löst welche Gedächtnis-Aufgabe?
- **Gemacht:** Notizblock je Modul (`_sp`, Schreiben mit `m ← mult·m + add`), Lesen von Nachbarn oder per
  gelernter Adresse, Schlüssel-Wert-Speicher (`_kv`), zuweisender Speicher (`_am`), Überschreiben nach Alter
  (`_ar`); Gedächtnis-Batterie (recall, delay, crossmem, cycle_mem).
- **Ergebnis:** Der Notizblock löst lange Verzögerungen (`delay` 1.00 gegen 0.00) und kostet sonst fast
  nichts. `_kv` bricht zusammen. `layer_s_am4` löst die ganze Batterie (1 Seed). `_ar` bringt keinen Vorteil
  gegenüber `_am`.
- **Review:** Codex fand in `_am` eine Sättigung der Belegung und ein doppelt angewandtes beta; daraus entstand
  `_ar`.
- **Belege:** ac39286 … 798d712, 2a7ad7b, 75d85ef.

## 2026-11-08 — Grid-Welten, Sieb, Bezugsrahmen

- **Frage:** Können die Netze in kleinen Welten zu einem Ziel laufen?
- **Ergebnis 1:** Erster Lauf (14 Netze, 3 Seeds): zu schwer; die Aufgaben prüfen Planen, nicht Gedächtnis.
- **Gemacht:** „Sieb“ aus gestuften Aufgaben (Pfad A ohne, Pfad M mit Gedächtnis), bestanden ab 0.75;
  später auf 50 Architekturen erweitert.
- **Bezugsrahmen-Test:** dieselben 8×8-Welten mit festem Bild und mit auf den Spieler zentriertem Bild.
- **Ergebnis 2:** Die Welten scheitern am Bezugsrahmen, nicht an der Größe. Zentriert erreichen alle Netze
  0.80–0.99 (z. B. mlp 0.22 → 0.80, gru 0.46 → 0.98); CoordConv hilft nicht.
- **Belege:** 0475534, b86c362, 5fd85f1, 90b45fe, f52da2c; `results/frame.jsonl`.

## 2026-11-09 — Schnelles Nachlernen (Phasen A und B des Trainer-Plans)

- **Frage:** Wie lernt ein trainiertes Netz schnell Neues, ohne Backprop und ohne Altes zu vergessen?
- **Phase A:** Nachtrainieren mit Adam vergisst die alte Aufgabe zu 50–99 %; neue Rechenregeln lernt keine
  Methode in 200 Updates.
- **Phase B:** Schnelle Gewichte auf dem eingefrorenen Netz, die nur im passenden Kontext wirken, vergessen
  nichts. Der Kontext lässt sich aus dem Fehlervergleich (mit / ohne schnelle Gewichte) bestimmen, ohne Orakel.
- **Bibliothek:** mehrere Sätze schneller Gewichte, Auswahl per Fehlervergleich, Verdrängung, Schutz gegen
  schädliches Teilen, Abspalten bei Drift. 6 Aufgaben 0.77 (Orakel 0.80), 12 Aufgaben 0.68 (0.72), Drift 0.72
  (0.73).
- **Irrwege:** Eingabe-Gates versagen bei gleichen Eingaben; ein Probe-Update trennt verwandte Aufgaben nicht;
  der erste Konsistenztest verwarf schwache Sätze auf verrauschten Batches (behoben mit einer Rauschgrenze).
- **Belege:** 76a534b … ecf0e0b; `results/library.jsonl`; PLAN_TRAINER Phasen A und B.

## 2026-11-10 — Servo, Lernregel zweiter Ordnung, Größe und Modulzahl

- **Servo-Aufgabe** (6 Geräte-Kalibrierungen): Bibliothek 0.63 gegen Orakel 0.65.
- **Lernregel zweiter Ordnung am Kopf** (rekursive kleinste Quadrate): servo 0.63 → 0.86, mit nichtlinearer
  Erweiterung 0.91; sechs Aufgaben 0.77 → 0.89, zwölf 0.68 → 0.85, Drift 0.72 → 0.86 (Test-Seeds).
- **Grenze:** Das Verwalten der Fähigkeiten ist fast gelöst, das Lernen nur am Kopf. Die Regel für innere
  Schichten (DFA) versagt auf servo.
- **Größe:** 25k → 100k bringt fast überall viel, 100k → 400k wenig. `vit` scheitert in jeder Größe an
  Zahlenfolgen und Gedächtnis. Die Spaltenzahl des Gitters wirkt stärker als die Größe (16 Spalten: `count`
  0.63 → 0.84, `servo` 0.99 → 0.41).
- **Nachmessung mit vierfacher Trainingszeit:** Die Spaltenzahl ändert vor allem das Lerntempo, je Aufgabe
  verschieden; kein allgemeines Wahrnehmungs-Defizit der Gitter.
- **Belege:** 3cb8799, c2c5fd0, 182f4b1, f5ce85c, d294278; `results/grid_slow.jsonl`.

## 2026-11-10 — Brücke zum Roboter-Projekt (Stufe a)

- **Gemacht:** Fovea-Bilder des MuJoCo-Arms aus `rdf_thalamus_sml` als Aufgaben: `robot_gaze` (Blick auf den
  roten Würfel), `robot_reach` (Schritt von der Hand zum Würfel).
- **Ergebnis:** `robot_gaze` 0.93–1.00; `robot_reach` um 0.10.
- **Erste Diagnose:** `robot_reach` scheitert am Verrechnen, Hand und Würfel werden einzeln gelesen.
  → präzisiert am 2026-11-12 (mit Hilfsaufgabe begrenzt das Lesen des Würfels).
- **Kommando-Eingang** (`+cmd`, `robot_findc`): Mit der Farbe des gesuchten Würfels als Vektor finden die
  Netze ihn (ohne Eingang 0.04); verallgemeinert auf einen nie gesehenen Farbton. Mit vierfacher Trainingszeit
  vit 0.64, cnn 0.62, `layer_s` 0.56. Kommando je Zelle (`+cell`) bringt nichts.
- **Adresse aus einem Bild** (`+ref`): so gut wie die vorgegebene Farbe, verallgemeinert besser.
- **Negativ:** Suche nach Form in einem einzigen Blick (`robot_finds`) scheitert (0.05–0.09), obwohl die
  Adresse die Form trägt.
- **Belege:** 5ea8274, aeeae44, a36bb6a, d6a50f8, eb37ce8, 030b512.

## 2026-11-10 / 11 — Anschauen und Vergleichen

- **Idee:** Statt in einem Blick zu suchen, erst den gesuchten Körper zeigen, dann nacheinander die drei
  Kandidaten anschauen (`robot_lookmem`).
- **Ergebnis:** `attnmem` wählt in 82 % den richtigen Körper (nie gesehenes Y: 56 %), `gru` 68 %; Gitter und
  `vit` 0.00. Der Vergleich über die Adresse in einem Blick (`robot_look`) gelingt niemandem (0.50).
- **Synthetische Gegenstücke:** `match` (Muster am festen Ort) lösen alle Gitter mit 1.00; `match_shift`
  (wanderndes Muster) 0.00; `gru` / `attnmem` 0.42–0.44.
- **Fehler unterwegs:** Ein verschobenes Wort ohne Markierung war mehrdeutig; behoben mit einer Linie unter
  jedem Wort. Die Zahlen blieben gleich.
- **Belege:** 5fabb19, 6636d20, 3f6b443; `results/match.jsonl`.

## 2026-11-11 — Zerlegung und eine verworfene Hypothese

- **Hypothese:** Den Gittern fehlt eine ortsunabhängige Beschreibung; ein Lesekopf über die Spalten könnte
  helfen.
- **Einwand des Nutzers:** keine Lösung um das Unvermögen eines Netzes herum bauen.
- **Gemacht:** `match_shift` zerlegt in Lesen (`read_shift`), Merken (`keep_shift`) und Vergleichen in einem
  Bild (`same_fixed`, `same_shift`).
- **Ergebnis:** Die Hypothese ist widerlegt: Gitter lesen und merken ein wanderndes Wort mit 1.00. Gebrochen
  ist `same_shift`, und zwar bei allen Architekturen. Mit 24000 Updates lösen es die Gitter am besten
  (`hier_s` 0.96, `layer_s` 0.89, `gru` 0.71, `vit` / `attnmem` höchstens 0.13).
- **Schluss:** Die Teilleistungen sind da, das Zusammensetzen wird nur sehr spät gefunden. Lesekopf verworfen.
- **Belege:** 80eef23, 1febd88; `results/match_parts.jsonl`.

## 2026-11-11 / 12 — Lehrplan

- **Frage:** Öffnet eine Vorstufe mit den Teilaufgaben die zusammengesetzte Aufgabe?
- **Ergebnis (Seeds 0–2, 8 Netze, gleiche Gesamtzahl Updates):** `match_shift` allein 0.00 (Gitter) bzw.
  0.43–0.57 (`attnmem`, `gru`); mit Vorstufe `keep_shift+same_shift` 0.97–1.00. Für `match_shift` reichen 3000
  Updates nur Merken. Lesen als Nebenaufgabe hebt `cnn` auf `same_shift` von 0.00 auf 1.00.
- **Übertrag auf den Roboter:** Mit derselben synthetischen Vorstufe wählt `hier_s` auf `robot_lookmem` in
  86 % den richtigen Körper (Y 60 %) und liegt vor `attnmem` (81 % / 51 % mit derselben Vorstufe).
- **Inhalt der Vorstufe (Seeds 5 / 6):** nur Merken 0.00, nur Vergleichen höchstens 0.32, beides zusammen
  0.56–0.85; 6000 Updates reichen.
- **Schluss:** Lange Plateaus sind fehlende Zwischenziele. Das ist die Rolle, die ein Teacher übernehmen soll.
- **Belege:** 7a7597a, 8601cce, 4faedc8, f65c260; `results/curriculum.jsonl`.

## 2026-11-12 — Zwischenziele auf den Roboter-Aufgaben

- **Gemacht:** Hilfsaufgaben, die die Zwischengrößen als Ausgabe verlangen (`robot_reach_parts`: Zelle der
  Hand und des Würfels; `robot_finds_parts`), Auswertung je Teil.
- **Ergebnis `robot_reach` (Seeds 5 / 6):** vit 0.12 → 0.40, `layer_s` 0.11 → 0.19.
- **Ergebnis `robot_finds`:** negativ. Die gezeigte Form wird gelesen (0.96), die Suchszene nicht (Positionen
  0.10–0.21, Formen 0.22–0.32 bei Zufall 0.2).
- **Schluss:** Bei der Form-Suche ist die Wahrnehmung in einem Blick der Engpass; das stützt „nacheinander
  anschauen“.
- **Belege:** dee5236, 7c309bc, 2a2d656; `results/curriculum_parts.jsonl`.

## 2026-11-12 — Projektziel: Pipeline mit Prognose

- **Ziel (Nutzer):** Viele Architekturen auf kleinen Aufgaben vergleichen, nur die interessanten auf die
  Roboter-Aufgaben schicken; herausfinden, welche kleine Aufgabe welche Roboter-Aufgabe vorhersagt.
- **Gemacht:** `scripts/forecast.py` (Rangübereinstimmung rho über die Architekturen, die beides gerechnet
  haben).
- **Erste Tabelle:** `match_shift` → `robot_lookmem` +0.88 (n = 7, nachträglich gebaut); `push_easy` →
  `robot_findc` +0.85 (n = 9); `servo` → `robot_gaze` nur als Sieb; die alte Gedächtnis-Batterie sagt
  `robot_lookmem` nicht vorher.
- **Belege:** 4ccc39b; STAND.md Abschnitt „Prognose“.

## 2026-11-12 — `robot_reach`: Daten, Größe, Lesen

- **Frage:** Was begrenzt „Hand zum Würfel“, wenn die Hilfsaufgabe das Verrechnen öffnet?
- **Ergebnis (Seeds 5 / 6, 24000 Updates je Aufgabe):** 48000 statt 12000 Bilder heben jedes Netz (vit mit
  Hilfsaufgabe 0.42 → 0.59, cnn 0.14 → 0.42, `layer_s` 0.20 → 0.45). 400k statt 100k Parameter bringen nur
  +0.03 bis +0.08 (vit@400k 0.64). Beim vit liegt die Hauptaufgabe fast auf der Lesequote (0.59 / 0.61). Die
  Hand wird zu 0.78–0.92 gelesen, der Würfel zu 0.54–0.72.
- **Schluss:** Engpass sind Datenmenge und das Lesen des Würfels, nicht die Netzgröße. Vorläufig; Bestätigung
  auf Seeds 0–2 läuft.
- **Belege:** ecb2920; `results/reach_read.jsonl`.

## 2026-11-12 — Auflösung der Fovea

- **Anlass (Nutzer):** Im Fovea-Bild wirkt die Auflösung zu gering, um einen Körper an der Form zu erkennen;
  Vorschlag: doppelte Auflösung mit ein bis drei Schichten davor.
- **Gemacht:** `robot_shape` (Blick auf einem von drei gleichfarbigen Körpern, 5 Formen) in vier Abtastungen:
  Standard, Zoom 2×, Zoom 4×, 32×32 über dasselbe Blickfeld mit Vorschalt-Stufe `+ret0..3`.
- **Ergebnis (Seeds 0–2, 6000 Updates):** Standard 0.93–0.99; Zoom 2× +0.00 bis +0.03; Zoom 4× eher
  schlechter; 32×32 mit 2–3 Schichten 0.98–1.00; mit einer Schicht schlechter als bloßes Mitteln.
- **Schluss:** Liegt der Blick auf dem Körper, begrenzt die Auflösung das Erkennen nicht. Die Vorschalt-Stufe
  funktioniert, der Gewinn ist klein. Offen: Körper am Rand des Blickfelds; Fläche statt Umriss.
- **Belege:** 81c70e0, ecb2920; `results/resolution.jsonl`.

## 2026-11-12 — Prognose-Lücken und eine gescheiterte blinde Prognose

- **Prognose vorab:** Wenn `push_easy` `robot_findc` vorhersagt, muss vit auf `push_easy` gut sein.
- **Ergebnis:** vit `push_easy` 0.11 bei `robot_findc` 0.65: Prognose gescheitert. rho fällt auf +0.70
  (n = 14). `attnmem` löst `servo` (1.00), aber nicht `robot_gaze` (0.51): Das Sieb gilt nur in einer Richtung.
- **Belege:** ecb2920; `results/gap.jsonl`.

## 2026-11-12 — Vergleicher-Zelle (negativ)

- **Hypothese:** Dem Gitter fehlt zum Vergleichen eine multiplikative Verknüpfung von Eingabe und Gehaltenem.
- **Gemacht:** Zelle mit Produkten (`layer_s_x`, `_sp4x`, `_am4x`), gleiche Parameterzahl.
- **Ergebnis (Seeds 5 / 6, 12000 Updates):** `match_shift` 0.00 mit und ohne; `same_shift` nicht besser (ohne
  Speicher 0.10 / 0.03 gegen 0.83 / 0.00).
- **Schluss:** Das Plateau liegt nicht an fehlender Multiplikation. Nicht auf die Test-Seeds genommen.
- **Belege:** f643156, 9f3ea79; `results/comparator.jsonl`.

## 2026-11-12 — Drei neue Netze mit blinder Prognose

- **Anlass (Nutzer):** Architektur heißt sowohl das Innere eines Moduls als auch die Verschaltung der Module;
  die Kandidaten-Liste war zu sehr auf Bilderkennung ausgerichtet (Tabelle der Ebenen in AGENDA.md).
- **Gemacht:** `lstm`, `vitmem`, `esn` durch die kleine Batterie (Seeds 0–2), Prognose notiert (ebeba6e), dann
  die Roboter-Aufgaben.
- **Ergebnis:**

  | Netz | `match_shift` / `push_easy` / `servo` | `robot_lookmem` | `robot_findc` | `robot_gaze` | `robot_reach` |
  |---|---|---|---|---|---|
  | vitmem | 0.50 / 0.61 / 1.00 | 0.87 (Prognose 0.4–0.5) | 0.61 (0.5–0.6) | 0.97 (> 0.9) | 0.10 |
  | lstm | 0.60 / 0.09 / 0.61 | 0.21 (um 0.5) | 0.09 (um 0.1) | 0.40 (0.4–0.5) | 0.04 |
  | esn | 0.00 / −0.03 / 0.01 | 0.00 (0.00) | 0.03 (um 0.1) | 0.09 (< 0.4) | 0.02 |

- **Schluss:** Die Reihenfolge der drei Netze stimmte auf allen drei Roboter-Aufgaben, die Höhe nicht immer
  (`vitmem` unterschätzt, `lstm` überschätzt). rho jetzt: `match_shift` → `robot_lookmem` +0.86 (n = 10),
  `push_easy` → `robot_findc` +0.76 (n = 17). `vitmem` ist ohne Vorstufe das beste Netz auf `robot_lookmem`.
- **Belege:** 1d22f39, ebeba6e, 9eeaca8; `results/new3.jsonl`, `results/new3_lookmem.jsonl`.

## 2026-11-12 — `vitmem` auf `robot_lookmem`: braucht keine Vorstufe

- **Frage:** Wie gut wählt `vitmem` den richtigen Körper, auch beim nie gesehenen Y, und hilft ihm die Vorstufe?
- **Ergebnis (Seeds 0–2; Anteil der Szenen mit richtig gewähltem Körper):**

  | Training | trainierte Formen | Szenen mit Y, Y gesucht | Szenen mit Y, anderer gesucht |
  |---|---|---|---|
  | allein, 6000 Updates | 0.89 | 0.59 | 0.76 |
  | allein, 12000 Updates | 0.93 | 0.64 | 0.80 |
  | Vorstufe `keep_shift+same_shift:12000`, dann 12000 | 0.90 | 0.60 | 0.78 |

  Zum Vergleich: `hier_s` mit Vorstufe 0.86 / Y 0.60, `attnmem` allein (24000 Updates) 0.82 / Y 0.56.
- **Schluss:** `vitmem` ist das beste Netz auf dieser Aufgabe und braucht keine Vorstufe; sie schadet eher
  (0.90 gegen 0.93). Das Y bleibt bei allen Netzen bei etwa 0.6: Die Verallgemeinerung auf eine neue Form ist
  die gemeinsame Grenze, nicht das Vergleichen.
- **Belege:** `results/curriculum.jsonl`, `results/robot_lookmem_eval.jsonl`,
  `results/robot_lookmem_curV_eval.jsonl`, `results/robot_lookmem_aloneV_eval.jsonl`.

## 2026-11-12 — `robot_reach` auf den Test-Seeds bestätigt

- **Gemacht:** dieselben vier Pläne wie am Vormittag, Seeds 0–2, dazu `vitmem` (Rechen-PC, `reach_confirm`).
- **Ergebnis (Score auf `robot_reach`; in Klammern die Lesequote der Hilfsaufgabe):**

  | Netz | 12000 Bilder allein | 12000 mit Hilfsaufgabe | 48000 allein | 48000 mit Hilfsaufgabe |
  |---|---|---|---|---|
  | vit | 0.15 | 0.47 (0.50) | 0.33 | 0.62 (0.63) |
  | vitmem | 0.13 | 0.40 (0.42) | 0.31 | 0.59 (0.61) |
  | layer_s | 0.12 | 0.20 (0.33) | 0.25 | 0.44 (0.55) |
  | cnn | 0.09 | 0.14 (0.29) | 0.21 | 0.40 (0.59) |
  | hier_s | 0.08 | 0.12 (0.17) | 0.18 | 0.24 (0.41) |

  Lesen bei 48000 Bildern: Hand 0.79–0.89, Würfel 0.53–0.71.
- **Schluss:** Das Bild von den Abstimm-Seeds hält. Mehr Daten und die Hilfsaufgabe wirken zusammen (vit 0.15 →
  0.62). Die beiden vit-Netze setzen das Gelesene fast verlustfrei um, cnn und Gitter verlieren beim
  Verrechnen 0.11–0.19. `vitmem` liegt knapp unter dem vit.
- **Belege:** `results/reach_read.jsonl`.

## 2026-11-12 — Form am Rand des Blickfelds: erster Versuch fehlerhaft

- **Gemacht:** `robot_shape_edge`: der Körper liegt bis 7 Zellen neben der Mitte.
- **Fehler:** Die anderen beiden gleichfarbigen Körper lagen oft mit im Blickfeld, ohne dass die Aufgabe sagt,
  welcher gemeint ist. Die Zahlen (0.28–0.57 über alle Ringe) messen deshalb nicht die Auflösung am Rand.
- **Behoben:** Der Export verwirft jetzt Szenen mit einem zweiten Körper im Blickfeld; Lauf wiederholt.
- **Belege:** `results/edge_ambiguous/` (der fehlerhafte Lauf, nur zur Nachvollziehbarkeit).

## 2026-11-13 — Form am Rand des Blickfelds (zweiter Lauf)

- **Frage:** Reicht die Auflösung auch, wenn der Körper nicht in der Mitte des Blickfelds liegt?
- **Gemacht:** `robot_shape_edge`: ein einzelner Körper bis 7 Zellen neben der Mitte (bis 5 Zellen volle
  Auflösung, außen gröber); Standard-Fovea, 32×32 gemittelt (`+ret0`) und 32×32 mit drei gelernten Schichten
  (`+ret3`). Seeds 0–2, 6000 Updates, 12000 Bilder. Auswertung je Ring (`scripts/shape_ring_eval.py`).
- **Ergebnis** (Trefferquote, Zufall 0.2; bei `+ret3` nur die Läufe, die gelernt haben):

  | Netz | Ringe 1–3 | Ringe 4–5 | Ring 6 | Ring 7 | gesamt |
  |---|---|---|---|---|---|
  | cnn | 0.72 | 0.69 | 0.52 | 0.43 | 0.58 |
  | cnn+ret3 (1 von 3 Seeds) | 0.88 | 0.82 | 0.66 | 0.54 | 0.72 |
  | layer_s | 0.76 | 0.71 | 0.55 | 0.47 | 0.62 |
  | layer_s+ret3 (2 von 3) | 0.89 | 0.86 | 0.72 | 0.61 | 0.77 |
  | hier_s | 0.66 | 0.67 | 0.53 | 0.45 | 0.58 |
  | hier_s+ret3 (3 von 3) | 0.88 | 0.85 | 0.71 | 0.61 | 0.76 |
  | vit | 0.64 | 0.60 | 0.53 | 0.43 | 0.55 |
  | vit+ret3 (2 von 3) | 0.74 | 0.70 | 0.61 | 0.54 | 0.65 |

  `+ret0` liegt überall auf der Höhe der Standard-Fovea (0.54–0.59 gesamt).
- **Beobachtungen:**
  1. Abseits der Mitte fällt die Erkennung schon bei voller Auflösung von 0.93–0.99 auf 0.60–0.76 und in den
     groben Ringen weiter auf 0.43–0.55.
  2. Die doppelte Auflösung mit gelernter Vorstufe bringt hier 0.10–0.18, in allen Ringen.
  3. Vier der zwölf `+ret3`-Läufe lernen gar nicht (Verlust bleibt beim Zufallswert): Die Vorstufe ist im
     Training instabil.
  4. Die Netze lernen die 12000 Trainingsbilder auswendig (cnn: Verlust im Training 0.06, im Test etwa 2).
     Ein Teil der Lücke zur Mitte ist also Datenmangel, nicht Auflösung.
- **Schluss:** Die Vermutung des Nutzers trifft abseits der Mitte zu, auf dem angeblickten Körper nicht. Ob
  die Lücke an der Auflösung oder an der Datenmenge liegt, ist noch nicht getrennt.
- **Belege:** `results/resolution.jsonl`, `results/shape_ring.jsonl`; Roboter-Projekt f866d7a.

## 2026-11-13 — Vorschalt-Stufe stabilisiert (`+rezN`)

- **Problem:** Vier von zwölf `+ret3`-Läufen lernten nichts (Ausgabe über eine Sigmoid-Funktion, Start beliebig).
- **Gemacht:** `+rezN`: Ausgabe = 2×2-Mittel + gelernte Korrektur, deren letzte Schicht bei null startet. Das
  Training beginnt also genau als `+ret0`.
- **Ergebnis** (`robot_shape_edge_f32`, 12000 Bilder, Seeds 0–2, 6000 Updates; Trefferquote):

  | Netz | Ringe 1–5 | Ring 6 | Ring 7 | gesamt | Standard-Fovea gesamt |
  |---|---|---|---|---|---|
  | layer_s+rez3 | 0.92–0.96 | 0.80 | 0.68 | 0.84 | 0.62 |
  | hier_s+rez3 | 0.89–0.96 | 0.76 | 0.63 | 0.80 | 0.58 |
  | cnn+rez3 | 0.82–0.88 | 0.66 | 0.59 | 0.73 | 0.58 |
  | vit+rez3 | 0.60–0.67 | 0.54 | 0.47 | 0.58 | 0.55 |

  Alle zwölf Läufe lernen. Streuung je Seed: cnn 0.67–0.81, vit 0.43–0.70, Gitter 0.77–0.85.
- **Schluss:** Mit stabiler Vorstufe ist der Gewinn der doppelten Auflösung größer als im ersten Durchgang:
  +0.22 bei beiden Gittern, +0.15 beim cnn, beim vit kaum. In den Ringen mit voller Auflösung erreichen die
  Gitter über 0.9. Das vit profitiert nicht und streut stark.
- **Belege:** f6c4d62; `results/resolution.jsonl`, `results/shape_ring.jsonl`.

## 2026-11-13 — Form abseits der Mitte mit 48000 Bildern: Daten gegen Auflösung

**Frage.** Mit 12000 Bildern lernten die Netze die Trainingsbilder auswendig. Liegt der Gewinn der doppelten
Auflösung nur daran, oder bleibt er mit viermal so vielen Bildern?

**Gemacht.** 48000 Trainingsbilder exportiert (`shapeedge48_train`, gleicher Testsatz), cnn, vit, layer_s, hier_s
mit Standard-Fovea (`robot_shape_edge_big`) und mit `+rez3` auf 32×32 (`robot_shape_edge_f32_big`), Seeds 0–2,
6000 Updates. Auswertung nach Ring mit `scripts/shape_ring_eval.py --suffix _big`.

**Ergebnis.** Trefferquote (Zufall 0,2), Mittel über drei Seeds; innen = Ringe 1–5, außen = Ringe 6–7.

| Netz | Standard 12000 | Standard 48000 | `+rez3` 12000 | `+rez3` 48000 | `+rez3` 48000 innen / außen |
|---|---|---|---|---|---|
| cnn | 0,58 | 0,73 | 0,73 | 0,89 | 0,97 / 0,81 |
| vit | 0,55 | 0,58 | 0,58 | 0,78 | 0,88 / 0,70 |
| layer_s | 0,62 | 0,65 | 0,84 | 0,89 | 0,98 / 0,81 |
| hier_s | 0,58 | 0,62 | 0,80 | 0,89 | 0,97 / 0,82 |

Standard 48000 innen / außen: cnn 0,87 / 0,61, vit 0,66 / 0,51, layer_s 0,76 / 0,56, hier_s 0,71 / 0,53.
Der Testverlust liegt mit 48000 Bildern bei 0,27–0,54 (`+rez3`) und 0,64–0,97 (Standard); mit 12000 Bildern
lag er bei 0,66–2,0.

**Schluss.** Beides zählt, aber die Auflösung mehr. Mehr Bilder allein heben die Standard-Fovea nur um 0,03–0,04
(cnn um 0,15); die doppelte Auflösung bringt bei gleicher Bildzahl 0,16–0,27 dazu. Mit beidem zusammen sind
innerhalb von Ring 5 alle Gitter-Netze und cnn bei 0,97–0,98, im vergröberten Rand bei 0,81. Die Standard-Fovea
verliert also schon im voll aufgelösten Teil Forminformation, sobald der Körper nicht in der Mitte liegt.
Einschränkung: Die Standard-Läufe waren nach 6000 Updates noch nicht ausgelernt (Trainingsverlust fiel noch).

**Belege.** `results/resolution.jsonl`, `results/shape_ring.jsonl`.

## 2026-11-13 — Form-Suche (`robot_finds`) mit 32×32 und Vorschalt-Stufe

**Frage.** Scheitert die Form-Suche (0,03–0,10) am Sehen oder am Vergleichen mit dem Zeigebild?

**Vorhersage vor dem Lauf (2026-11-13, Commit 6f4480c).** Die Auflösung ist nicht der Engpass. Standard bleibt
bei 0,03–0,10; 32×32 hebt kein Netz über 0,25, der Gewinn liegt unter 0,10.

**Gemacht.** Suchszenen neu exportiert, zeichengleich zu den alten, dazu die Szene in 32×32 über dasselbe
Blickfeld (Zeigebild bleibt 16×16). Aufgaben `robot_finds_f32`, `robot_finds_parts_f32`. Auf dem Worker, Seeds
0–2: fünf Netze mit Standard-Fovea und dieselben mit `+rez3`, jeweils allein (24000 Updates) und mit
Hilfsaufgabe (48000 Updates).

**Ergebnis.** Wertung der Suche, Mittel über drei Seeds.

| Netz | Standard | Standard + Hilfsaufgabe | 32×32 | 32×32 + Hilfsaufgabe |
|---|---|---|---|---|
| vit+ref | 0,07 | 0,08 | 0,35 (0,25 / 0,33 / 0,46) | 0,24 |
| layer_s_sp4+cell+ref | 0,09 | 0,10 | 0,32 | 0,27 |
| layer_s+cell+ref | 0,09 | 0,12 | 0,30 | 0,27 |
| hier_s+cell+ref | 0,07 | 0,06 | 0,23 | 0,17 |
| cnn+ref | 0,07 | 0,04 | 0,21 | 0,12 |

Teile der Hilfsaufgabe (Mittel über Netze, Standard → 32×32): erster Blickschritt 0,17–0,26 → 0,30–0,45;
Form der Kandidaten 0,20–0,34 → 0,24–0,45; Form im Zeigebild bei beiden 0,93–0,98 (cnn 0,61 → 0,93).

**Schluss.** Die Vorhersage war falsch. Die doppelte Auflösung verdrei- bis verfünffacht die Wertung
(Gewinn 0,14–0,28), drei Netze liegen über 0,25. Die Auflösung ist also ein echter Engpass der Form-Suche,
aber nicht der einzige: Auch mit 32×32 bleibt die Suche bei 0,2–0,35, und die Form der Kandidaten wird nur zu
0,24–0,45 gelesen. Die Hilfsaufgabe schadet mit 32×32 bei jedem Netz (bei gleicher Zahl von Updates je Aufgabe).
Die Streuung über die Seeds ist außer bei vit klein (±0,01–0,02).

**Belege.** `results/finds_res.jsonl` (Worker-Aufträge finds_std2, finds_f32b; Commit d0c5ff0).

## 2026-11-13 — Form an einer genannten Stelle der Suchszene lesen (`robot_shape_at`)

**Frage.** In `robot_finds` wird die Form der Kandidaten nur zu 0,24–0,45 gelesen, ein Körper allein abseits der
Mitte aber zu 0,6–0,9. Liegt das an der Verwechslung mehrerer gleichfarbiger Körper?

**Vorhersage vor dem Lauf (2026-11-13, Commit 4d5e0cb).** Standard 0,40–0,55, 32×32 0,45–0,65. Mindestens 70 %
der Fehler nennen die Form eines der beiden anderen Körper der Szene (Zufall 50 %).

**Gemacht.** Aufgabe `robot_shape_at` / `robot_shape_at_f32`: Suchszene plus Ort eines der drei Körper als
Kommando (Schritt von der Mitte in Zellen, je Achse acht überlappende Werte) -> Form dieses Körpers (5 Klassen).
cnn, vit (`+cmd`), layer_s, hier_s (`+cell`), Standard gegen `+rez3`, Seeds 0–2, 12000 Updates, auf dem Worker.
Auswertung über alle 9000 Paare (Szene, Körper) des Testsatzes: `scripts/shape_at_eval.py`; Gegenprobe mit
vertauschtem Ort: `scripts/shape_at_swap.py`.

**Ergebnis.** Trefferquote (Zufall 0,2), Mittel über drei Seeds. innen = bis Ring 5 (30 % der Körper), außen =
Ring 6–8; „andere“ = Anteil der Fehler, die die Form eines anderen Körpers der Szene nennen. In Klammern zum
Vergleich ein Körper allein (`robot_shape_edge`, 12000 Bilder, innen = Ringe 1–5, außen = Ringe 6–7).

| Netz | gesamt | innen | außen | nächster Körper < 4 Zellen / weiter | andere |
|---|---|---|---|---|---|
| cnn | 0,39 | 0,63 (0,71) | 0,30 (0,47) | 0,32 / 0,40 | 0,50 |
| vit | 0,25 | 0,27 (0,62) | 0,24 (0,48) | 0,24 / 0,25 | 0,51 |
| layer_s | 0,27 | 0,35 (0,74) | 0,24 (0,51) | 0,24 / 0,27 | 0,51 |
| hier_s | 0,29 | 0,39 (0,66) | 0,25 (0,49) | 0,24 / 0,30 | 0,51 |
| cnn `+rez3` | 0,41 | 0,63 (0,85) | 0,32 (0,63) | 0,33 / 0,42 | 0,50 |
| vit `+rez3` | 0,22 | 0,24 (0,65) | 0,22 (0,50) | 0,21 / 0,22 | 0,51 |
| layer_s `+rez3` | 0,34 | 0,44 (0,94) | 0,30 (0,74) | 0,28 / 0,35 | 0,51 |
| hier_s `+rez3` | 0,37 | 0,48 (0,92) | 0,32 (0,70) | 0,29 / 0,38 | 0,49 |

Gegenprobe: Nennt das Kommando den Ort eines anderen Körpers, ändert sich die Antwort in 62–79 % der Fälle und
trifft die Form des ersten Körpers nur noch zu 0,15–0,20. Die Netze benutzen den Ort also. Testverlust
1,48–1,61 (ln 5 = 1,61), Trainingsverlust am Ende um 0,9: Die Netze lernen die 12000 Szenen auswendig.

**Schluss.** Beide Teile der Vorhersage waren falsch. (1) Die Trefferquote liegt mit 0,22–0,41 weit unter der
Erwartung; vit bleibt beim Zufall. (2) Die Fehler sind blind: Sie nennen die anderen Körper der Szene genau so
oft wie beim Raten (0,50). Es ist also keine Verwechslung der Körper; die Netze wissen bei einem Fehler nicht
einmal, welche Formen in der Szene liegen. Zwei Ursachen sind sichtbar: 70 % der Körper liegen außerhalb von
Ring 5, wo fast nichts gelesen wird (0,22–0,32), und auch innen lesen Gitter und vit viel schlechter als bei
einem Körper allein (0,24–0,48 gegen 0,62–0,94); nur cnn hält innen 0,63. Ein naher Nachbar kostet 0,01–0,09.
Nicht getrennt: ob Gitter und vit an drei Körpern im Bild oder an der Ortsangabe über das Kommando scheitern
(sie benutzen es, aber wie gut, ist offen), und wie viel mehr Szenen bringen würden.

**Belege.** `results/shape_at_runs.jsonl`, `results/shape_at.jsonl` (Worker-Aufträge shape_at, shape_at_f32).

## 2026-11-13 — Review von agy, Punkt 3.1: Trainingsfenster der Spiele starten bei Zustand null

**Frage.** Google agy fand im Review (REVIEW-2026-11-13.md): `ControlLearner._sample` setzt den Zustand zu Beginn
jedes 16-Schritte-Fensters zurück, die Auswertung läuft dagegen hunderte Schritte ohne Reset. Erklärt das
schwache oder unruhige Gedächtnis-Netze in den Spielen? (Fundstelle von Claude bestätigt; die Wirkung war
Vermutung.)

**Vorhersage vor dem Lauf (2026-11-13, Commit 914a58a).** Auf bricks_mem und paddle_mem ändert sich wenig
(±0,05). Auf crossing, racer und maze gewinnt gru höchstens 0,2 und bleibt unter cnn.

**Gemacht.** Option `NETRESEARCH_BURN` (Standard 0 = wie bisher): Ein Netz mit Zustand läuft erst die letzten
16 Schritte des vorangehenden Fensters ohne Gradient und geht mit diesem Zustand und den echten Resets ins
Trainingsfenster. Vergleich 0 gegen 16, Seeds 0–2, 1500 Updates, lokal.

**Ergebnis.** Wertung, Mittel über drei Seeds (ohne → mit Vorlauf).

| Netz | bricks_mem | paddle_mem | maze | crossing | racer |
|---|---|---|---|---|---|
| gru | 0,87 → 0,87 | 0,99 → 0,98 | 0,46 → 0,43 | 0,00 → 0,04 | 0,21 → 0,23 |
| layer_i_sp4 | 0,85 → 0,91 | 0,91 → 0,98 | 0,42 → 0,45 | – | – |

layer_i_sp4 je Seed: bricks_mem 0,93 / 0,82 / 0,81 → 0,94 / 0,90 / 0,90; paddle_mem 0,98 / 0,87 / 0,86 →
0,99 / 0,97 / 0,98. In allen neun Paaren ist der Lauf mit Vorlauf mindestens so gut.

**Schluss.** Für gru trifft die Vorhersage zu: kein Effekt, der Rückstand auf crossing, racer und maze hat
eine andere Ursache. Für das Gitter mit Notizblock hat agy recht: Der Vorlauf hebt die schwachen Seeds und
halbiert die Streuung (+0,06 und +0,08 auf den Gedächtnis-Spielen). Das erklärt einen Teil der Unruhe von
layer_i_sp4, nicht aber das Niveau auf maze. Die Option bleibt vorerst aus, damit alte Zahlen vergleichbar
bleiben; ob sie Standard wird, ist offen.

**Belege.** `results/burnin_b0.jsonl`, `results/burnin_b16.jsonl`.

## 2026-11-13 — Suchszenen mit allen Körpern im scharfen Bereich (`gazeshapein`)

**Frage.** In den alten Suchszenen liegen 70 % der Körper außerhalb von Ring 5 und werden dort kaum gelesen.
Was bleibt von den beiden Aufgaben (Form an genannter Stelle, Form-Suche) übrig, wenn alle drei Körper
höchstens 5 Zellen neben der Bildmitte liegen? Scheitern die Netze an drei Körpern im Bild oder am Rand?

**Vorhersage vor dem Lauf (2026-11-13).** Form an genannter Stelle: mit 12000 Szenen cnn 0,6–0,7, Gitter
0,35–0,5, vit unter 0,3; mit 48000 Szenen und `+rez3` cnn und Gitter 0,75–0,9, vit unter 0,5. Form-Suche mit
48000 Szenen und `+rez3`: bestes Netz 0,5–0,7, nicht gelöst (unter 0,8).

**Gemacht.** Export im Roboter-Projekt erweitert (`gazeshapein`: Blick auf den Schwerpunkt der drei Körper
± 3 Zellen, Szenen mit einem Körper jenseits von Ring 5 verworfen; 48000 Trainingsszenen). Aufgaben
`robot_shape_at_in*` und `robot_finds_in*` (`_in12` = die ersten 12000 Szenen), jeweils Standard-Fovea und
32×32 mit `+rez3`. Seeds 0–2; Form an genannter Stelle 12000 Updates, Suche 24000 Updates.

**Ergebnis.** Form an genannter Stelle, Trefferquote (Zufall 0,2):

| Netz | alte Szenen, bis Ring 5 | innen 12000 | innen 48000 | innen 12000 `+rez3` | innen 48000 `+rez3` |
|---|---|---|---|---|---|
| cnn | 0,63 | 0,81 | 0,90 | 0,85 | 0,95 |
| layer_s | 0,35 | 0,74 | 0,78 | 0,91 | 0,94 |
| hier_s | 0,39 | 0,71 | 0,76 | 0,84 | 0,88 |
| vit | 0,27 | 0,56 | 0,56 | 0,52 | 0,69 |

Der Anteil der Fehler, die einen anderen Körper der Szene nennen, bleibt überall bei 0,47–0,51 (Raten 0,5).
vit `+rez3` streut stark (48000: 0,62 / 0,66 / 0,80).

Form-Suche, Wertung (exakter Blickschritt, Zufall 0):

| Netz | alte Szenen | alte Szenen `+rez3` | innen 12000 | innen 48000 | innen 12000 `+rez3` | innen 48000 `+rez3` |
|---|---|---|---|---|---|---|
| layer_s+cell+ref | 0,09 | 0,30 | 0,38 | 0,47 | 0,62 | 0,70 |
| cnn+ref | 0,07 | 0,21 | 0,31 | 0,45 | 0,52 | 0,66 |
| vit+ref | 0,07 | 0,35 | 0,25 | 0,30 | 0,54 | 0,65 |
| hier_s+cell+ref | 0,07 | 0,23 | 0,32 | 0,38 | 0,53 | 0,63 |

Die drei Seeds liegen bei der Suche je Netz höchstens 0,04 auseinander.

**Schluss.** Vorhersage für das Lesen verfehlt, in die pessimistische Richtung: Schon mit 12000 Szenen und
Standard-Fovea lesen cnn und Gitter 0,71–0,81, vit 0,56. Mit 48000 Szenen und `+rez3` liegen cnn und layer_s
über dem vorhergesagten Band (0,94–0,95), vit über 0,5 (0,69). Die Vorhersage für die Suche trifft: bestes
Netz 0,70, nicht gelöst. Daraus folgt: (1) Drei Körper im Bild sind nicht das Hindernis. In den alten Szenen
lasen Gitter und vit auch innen schlecht, weil die meisten Trainingsbeispiele im unlesbaren Rand lagen.
(2) Die Suche steigt von 0,07–0,09 auf 0,63–0,70, wenn Rand, Auflösung und Datenmenge stimmen; alle drei
Hebel wirken und addieren sich. (3) Zwischen Lesen (0,88–0,95) und Suchen (0,63–0,70) bleibt eine Lücke von
etwa 0,25. Sie steckt im Vergleich mit dem Zeigebild und im exakten Blickschritt; welcher Teil wie viel
kostet, ist nicht getrennt. (4) Die Rangfolge kippt mit der Auflösung: vit ist bei der Suche mit Standard-
Fovea letzter und mit `+rez3` gleichauf mit cnn, liest aber die Form an genannter Stelle am schlechtesten.
Einschränkung: Die inneren Szenen sind eine leichtere Aufgabe, kein Ersatz für die alten; der Roboter sieht
Körper auch am Rand.

**Belege.** `results/shape_at_runs.jsonl`, `results/shape_at.jsonl`, `results/finds_res.jsonl`
(Worker-Aufträge at_in_f32b, finds_in, finds_in_f32b; Standard-Läufe der Form-Aufgabe lokal).

## 2026-11-13 — Review von agy, Punkt 3.4: Schritt als zwei 4-Bit-Zahlen, Wertung nur bei exaktem Treffer

**Frage.** agy vermutet zwei Schwächen der Schritt-Ausgabe (dx, dy als Zweierkomplement, alle 8 Bits müssen
stimmen): (a) Knapp-daneben zählt wie völlig falsch, die Wertung unterschätzt die Netze; (b) zwischen −1 und
0 kippen alle vier Bits, dort sollten die Netze schlechter sein. Gemessen an vorhandenen Netzen, ohne neues
Training der Blick-Aufgaben. Keine Vorhersage notiert (Messung an fertigen Netzen).

**Gemacht.** `scripts/step_error_eval.py`: für alle gespeicherten Netze einer Aufgabe exakte Treffer, Anteil
höchstens eine Zelle je Achse daneben, mittlerer Abstand in Zellen, Anteil der Fehler mit höchstens einer
Zelle Abstand, Achsen-Trefferquote bei wahrem Wert −1/0 gegen sonst. Für `robot_reach_big` die besten Netze
mit Hilfsaufgabe neu trainiert (48000 Updates), weil ihre Gewichte nicht gespeichert waren.

**Ergebnis.** `robot_reach_big`, Mittel über die Seeds:

| Netz | exakt | höchstens 1 Zelle | mittlerer Fehler (Zellen) | Achse bei −1/0 | Achse sonst |
|---|---|---|---|---|---|
| vit | 0,62 | 0,87 | 0,69 | 0,69 | 0,78 |
| vitmem | 0,60 | 0,86 | 0,75 | 0,69 | 0,76 |
| layer_s | 0,45 | 0,79 | 1,05 | 0,59 | 0,66 |
| cnn | 0,41 | 0,79 | 1,10 | 0,50 | 0,65 |

Bei `robot_find` und `robot_findc` liegt etwa die Hälfte der falschen Antworten eine Zelle daneben, und bei
−1/0 sind die Netze nicht schlechter als sonst. Bei `robot_finds` (alte Szenen) sind die Fehler groß (5–6
Zellen): Dort wird nicht knapp verfehlt, sondern der falsche Körper oder gar keiner gewählt.

**Schluss.** (a) trifft für das Greifen zu: Zwei Drittel der Fehler der besten Netze liegen eine Zelle
daneben; „höchstens eine Zelle“ ergibt 0,79–0,87 statt 0,41–0,62. Die Decke bei 0,62 ist also zum großen
Teil Wertung. Für die Form-Suche auf den alten Szenen gilt das nicht. (b) ist nur beim Greifen zu sehen
(−0,07 bis −0,15) und dort nicht von einer zweiten Ursache getrennt: Bei −1/0 liegen Hand und Würfel fast
übereinander. Bei den Blick-Aufgaben gibt es keinen Nachteil; die Kodierung allein erklärt ihn also nicht.
Die exakte Wertung bleibt die Hauptzahl (alte Ergebnisse bleiben vergleichbar); mittlerer Fehler und
„höchstens eine Zelle“ stehen als Nebenzahlen über das Skript bereit.

**Belege.** `results/step_error.jsonl`, `results/reach_ckpt.jsonl`.

## 2026-11-13 — Review von agy, Punkt 3.5: Null-Start des Restpfads im Hierarchie-Gitter (`hier_sz`)

**Frage.** `hier_s@400k` bricht auf cycle_mem ein (0,01 gegen 0,80 bei 100k). agy schlägt vor, den Restpfad
bei null starten zu lassen (letzte Schicht der Zelle mit Null-Gewichten), wie bei tiefen Restnetzen üblich.

**Vorhersage vor dem Lauf (2026-11-13).** Der Einbruch verschwindet; `hier_sz@400k` erreicht mindestens 0,5.

**Gemacht.** Modell `hier_sz` (HierGrid mit `zero_init=True`). cycle_mem, 1500 Updates, Seeds 0–2: `hier_sz`,
`hier_sz@400k`, zum Vergleich `hier_s@400k` neu.

**Ergebnis.**

| Netz | Wertung (Seeds 0 / 1 / 2) | Mittel |
|---|---|---|
| hier_s (100k, früher) | 0,78 / 0,70 / 0,92 | 0,80 |
| hier_sz (100k) | 0,00 / 0,01 / 0,07 | 0,03 |
| hier_s@400k | 0,02 / 0,00 / 0,01 | 0,01 |
| hier_sz@400k | 0,00 / 0,00 / 0,01 | 0,00 |

Der Trainingsverlust von `hier_sz` bleibt 500 bis 1100 Updates beim Ratewert 0,693 stehen; ein Seed fängt ab
Update 600 an zu lernen (0,41 am Ende), `hier_sz@400k` bis Update 1500 gar nicht.

**Schluss.** Vorhersage klar verfehlt. Der Null-Start behebt den Einbruch nicht und zerstört zusätzlich das
Netz in Standardgröße (0,80 → 0,03). Vermutete Ursache, nicht geprüft: Im Gitter ist die genullte Schicht
der einzige Weg des Signals von Reihe zu Reihe; solange sie null ist, erhalten die Schichten davor keinen
Gradienten, das Lernen startet spät. Der Vorschlag passt zu Restnetzen mit eigenem Durchgangspfad, nicht zu
diesem Gitter. `hier_sz` bleibt als Modell im Code, wird aber nicht weiter verfolgt. Der Einbruch von
`hier_s@400k` bleibt ungeklärt.

**Belege.** `results/hier_sz.jsonl` (Worker-Auftrag hier_sz).

## 2026-11-13 — Vorlauf (Burn-in), Schritt 1: Welche Gitter profitieren?

**Frage.** Der Vorlauf half layer_i_sp4 (+0,06 und +0,08 auf den Gedächtnis-Spielen), gru nicht. Gilt der
Gewinn für alle Gitter, nur für die mit Notizblock, oder nur für dieses eine Netz?

**Vorhersage vor dem Lauf (2026-11-13).** Netze mit Notizblock (layer_s_sp4, layer_s_am4) gewinnen wie
layer_i_sp4 0,03–0,08 auf bricks_mem und paddle_mem; layer_s und hier_s ändern sich um höchstens 0,03.

**Gemacht.** layer_s, hier_s, layer_s_sp4, layer_s_am4 auf bricks_mem, paddle_mem, maze; Vorlauf 0 gegen 16,
Seeds 0–2, 1500 Updates (Worker-Aufträge burn_who_b0, burn_who_b16).

**Ergebnis.** Wertung, Mittel über drei Seeds (ohne → mit Vorlauf).

| Netz | bricks_mem | paddle_mem | maze |
|---|---|---|---|
| layer_s | 0,94 → 0,96 | 0,98 → 0,97 | 0,49 → 0,48 |
| layer_s_sp4 | 0,93 → 0,93 | 0,97 → 0,98 | 0,45 → 0,50 |
| layer_s_am4 | 0,83 → 0,85 | 0,96 → 0,98 | 0,46 → 0,48 |
| hier_s | 0,90 → 0,82 | 0,97 → 0,98 | 0,44 → 0,46 |
| layer_i_sp4 (früher) | 0,85 → 0,91 | 0,91 → 0,98 | 0,42 → 0,45 |

hier_s auf bricks_mem je Seed: 0,92 / 0,88 / 0,90 → 0,87 / 0,70 / 0,88. layer_s_sp4 auf maze: 0,45 / 0,47 /
0,44 → 0,50 / 0,50 / 0,48 (alle drei Seeds besser).

**Schluss.** Vorhersage für die Notizblock-Netze verfehlt: Auf bricks_mem und paddle_mem gewinnen
layer_s_sp4 und layer_s_am4 nur 0,00–0,02, das liegt in der Seed-Streuung. Für layer_s trifft sie zu. hier_s
verliert auf bricks_mem 0,08, getragen von einem Seed; ob das ein Effekt ist, entscheiden drei Seeds nicht.
Der Gewinn von layer_i_sp4 ist also kein Merkmal des Notizblocks, sondern dieses einen Netzes (einzelne
Gewichte je Zelle und Notizblock); die Netze mit geteilten Gewichten waren ohne Vorlauf schon stabil und nahe
an der Decke. Einziger weiterer Hinweis: layer_s_sp4 auf maze +0,04 in allen drei Seeds. Die Rangfolge der
Netze ändert sich auf keinem der drei Spiele so, dass ein Schluss kippt. Der Vorlauf ist damit kein
allgemeiner Fehler der bisherigen Zahlen; die Option bleibt aus.

**Belege.** `results/burnin_b0.jsonl`, `results/burnin_b16.jsonl`.

## 2026-11-13 — Vorlauf (Burn-in), Schritt 2: `push_easy`

**Frage.** Ändert der Vorlauf die Zahlen auf `push_easy`, dem Spiel, das die Roboter-Aufgaben vorhersagen
soll? Davon hängt ab, ob alle Spiele neu gerechnet werden müssen (Schritt 3).

**Vorhersage vor dem Lauf (2026-11-13, Commit d2c537a).** layer_i_sp4 bleibt mit und ohne Vorlauf unter 0,2;
layer_s und layer_s_sp4 ändern sich im Mittel um höchstens 0,1, ihre Reihenfolge gegenüber den anderen
Netzen bleibt.

**Gemacht.** layer_i_sp4, layer_s_sp4, layer_s auf `push_easy`, Vorlauf 0 gegen 16, Seeds 0–2, 1500 Updates
(Worker-Aufträge burn_push_b0, burn_push_b16).

**Ergebnis.** Wertung (Seeds 0 / 1 / 2, Mittel).

| Netz | ohne Vorlauf | mit Vorlauf |
|---|---|---|
| layer_s_sp4 | 0,61 / 0,58 / 0,77 → 0,66 | 0,61 / 0,61 / 0,71 → 0,65 |
| layer_s | 0,68 / 0,52 / 0,68 → 0,62 | 0,58 / 0,61 / 0,61 → 0,60 |
| layer_i_sp4 | −0,03 / 0,00 / 0,03 → 0,00 | 0,00 / 0,06 / −0,03 → 0,01 |

Nebenbefund: layer_s ohne Vorlauf, Seed 0, ergab hier 0,68, im früheren Lauf 0,48. Gleicher Seed heißt auf
`push_easy` also nicht gleiche Zahl (anderer Rechner oder Code-Stand); die Streuung eines Einzellaufs liegt
bei etwa 0,1–0,2.

**Schluss.** Vorhersage trifft in allen Teilen. Der Vorlauf ändert auf `push_easy` nichts: Die Unterschiede
(−0,01 und −0,02) sind viel kleiner als die Streuung, und layer_i_sp4 bleibt bei null. Schritt 3 entfällt;
die bisherigen Spiel-Zahlen und die Prognose-Rangfolgen gelten weiter. Review-Punkt 3.1 ist damit
abgeschlossen: Die Fundstelle stimmt, die Wirkung beschränkt sich auf layer_i_sp4 in den Gedächtnis-Spielen.
Die Option `--burn` bleibt im Code und ist standardmäßig aus.

**Belege.** `results/burnin_b0.jsonl`, `results/burnin_b16.jsonl`.

## 2026-11-14 — Innere Suchszenen: Was fehlt zwischen Lesen und Suchen?

**Frage.** In den inneren Szenen wird die Form an genannter Stelle zu 0,88–0,95 gelesen, die Suche erreicht
aber nur 0,63–0,70. Steckt die Lücke im Vergleich mit dem Zeigebild oder im exakten Blickschritt?

**Vorhersage vor dem Lauf (2026-11-14, Commit 80be21b).** Mit genannter Form liegen cnn und layer_s 0,05–0,15
über den Netzen mit Zeigebild. Von den Fehlern der Netze mit Zeigebild liegt mindestens die Hälfte beim
richtigen Körper eine Zelle daneben, 20–35 % bei einem anderen Körper; „richtiger Körper gefunden“ erreicht
0,82–0,90.

**Gemacht.** `robot_finds_in_f32` (48000 Szenen, `+rez3`, 24000 Updates, Seeds 0–2) mit Zeigebild (`+ref`) und
mit der Form als Kommando (`+cmd` / `+cell`), Gewichte gespeichert. `scripts/finds_error_eval.py` teilt jede
Antwort auf 9000 Testpaaren ein: exakt / richtiger Körper, höchstens eine Zelle je Achse daneben / höchstens
eine Zelle neben einem anderen Körper der Szene / sonstwo.

**Ergebnis.** Anteile, Mittel über drei Seeds.

| Netz | Form | exakt | richtiger Körper, 1 Zelle daneben | anderer Körper | sonstwo | richtiger Körper gesamt |
|---|---|---|---|---|---|---|
| layer_s | gezeigt | 0,69 | 0,21 | 0,02 | 0,08 | 0,90 |
| layer_s | genannt | 0,73 | 0,20 | 0,01 | 0,07 | 0,93 |
| cnn | gezeigt | 0,66 | 0,22 | 0,03 | 0,09 | 0,88 |
| cnn | genannt | 0,66 | 0,23 | 0,01 | 0,09 | 0,90 |
| vit | gezeigt | 0,64 | 0,22 | 0,03 | 0,10 | 0,87 |
| vit | genannt | 0,71 | 0,21 | 0,01 | 0,07 | 0,92 |
| hier_s | gezeigt | 0,62 | 0,25 | 0,03 | 0,10 | 0,87 |
| hier_s | genannt | 0,66 | 0,25 | 0,01 | 0,09 | 0,90 |

Die neu trainierten Netze mit Zeigebild treffen die Wertungen vom Vortag auf 0,00–0,01.

**Schluss.** Die Lücke ist der exakte Blickschritt, nicht der Vergleich. (1) Der Bildvergleich kostet wenig:
genannt gegen gezeigt +0,00 (cnn) bis +0,07 (vit), layer_s +0,03; die Vorhersage (0,05–0,15 für cnn und
layer_s) war zu hoch. (2) Ein falscher Körper wird fast nie gewählt (0,02–0,03 aller Antworten, 6–9 % der
Fehler); vorhergesagt waren 20–35 % der Fehler, verfehlt. (3) Zwei Drittel der Fehler liegen beim richtigen
Körper eine Zelle daneben (getroffen), und der richtige Körper wird in 0,87–0,90 der Fälle gefunden
(getroffen). Das entspricht der Lesequote von 0,88–0,95: Wer die Form liest, findet den Körper auch. Die
Form-Suche ist in den inneren Szenen also bis auf die Schrittgenauigkeit gelöst; die exakte Wertung
unterschätzt sie, wie beim Greifen (Review-Punkt 3.4). Offen: die 0,07–0,10 „sonstwo“ (nicht aufgeteilt in
zwei Zellen daneben gegen ganz verloren) und warum die eine Zelle fehlt (Körpermitte nahe einer Zellgrenze
oder Grenze der Netze).

**Belege.** `results/finds_gap.jsonl`, `results/finds_error.jsonl` (Worker-Auftrag finds_in_gap2).

## 2026-11-14 — Innere Suchszenen: Woher kommt die eine Zelle Fehler beim Blickschritt?

**Frage.** Die Netze finden den richtigen Körper in 0,87–0,93 der Fälle, treffen den Schritt aber in 0,20–0,25
nur auf eine Zelle genau. Liegt das an der Zellgrenze (die „richtige“ Zelle hängt an einem Bruchteil eines
Pixels) oder an den Netzen?

**Vorhersage vor der Messung (2026-11-14, Commit 3a563f1).** Überwiegend die Zellgrenze: bei Rand unter
0,25 px höchstens 0,6 exakt, bei Rand ab 2 px mindestens 0,9. L, U und T höchstens 0,05 schlechter als Würfel
und Kreuz.

**Gemacht.** Export im Roboter-Projekt speichert den Pixelort jedes Körpers (`pos`); Testsatz neu erzeugt, mit
dem alten Bild für Bild gleich, alle gespeicherten Schritte stimmen mit der nächsten Zelle überein. Rand =
Abstand des Körperorts zur zweitnächsten minus zur nächsten Abtastzelle (Zelle 4 px, ein Bildpunkt der
32×32-Ansicht 2 px). `scripts/finds_cell_eval.py` auf den Netzen von `robot_finds_in_f32`, 9000 Testpaare,
Seeds 0–2. Alle Zahlen: Anteil exakter Schritte unter den Antworten beim richtigen Körper.

**Ergebnis.** Der Rand liegt bei 11 % der Körper unter 0,25 px, bei 21 % unter 0,5 px, bei 31 % über 2 px.

| Netz (Form gezeigt) | Rand < 0,25 | 0,25–0,5 | 0,5–1 | 1–2 | ≥ 2 px |
|---|---|---|---|---|---|
| layer_s | 0,53 | 0,61 | 0,69 | 0,81 | 0,91 |
| cnn | 0,51 | 0,60 | 0,69 | 0,79 | 0,86 |
| vit | 0,52 | 0,61 | 0,68 | 0,77 | 0,87 |
| hier_s | 0,50 | 0,59 | 0,63 | 0,74 | 0,85 |

| Netz (Form gezeigt) | Würfel | Kreuz | U | L | T |
|---|---|---|---|---|---|
| layer_s | 0,87 | 0,82 | 0,79 | 0,72 | 0,62 |
| cnn | 0,88 | 0,82 | 0,75 | 0,67 | 0,59 |
| vit | 0,85 | 0,82 | 0,74 | 0,66 | 0,60 |
| hier_s | 0,82 | 0,78 | 0,73 | 0,63 | 0,57 |

Die Netze mit genannter Form liegen überall 0,00–0,06 darüber, mit demselben Muster. Der Fehler liegt etwa
gleich oft in dx (0,42–0,48) und dy (0,38–0,43), in 0,13–0,15 in beiden Achsen.

**Schluss.** Zwei Ursachen, nicht eine. (1) Die Zellgrenze: Direkt an der Grenze ist der Schritt ein Münzwurf
(0,50–0,54), mit wachsendem Rand steigt die Quote stetig; dieser Teil der Vorhersage trifft. Ab 2 px erreichen
aber nur layer_s (0,91) und vit mit genannter Form (0,90) die vorhergesagten 0,9, cnn und hier_s bleiben bei
0,85–0,86. (2) Die Form: T und L sind 0,15–0,29 schlechter als der Würfel; vorhergesagt waren höchstens 0,05,
klar verfehlt. Vermutung, nicht geprüft: Bei den unsymmetrischen Körpern fällt der Bezugspunkt, dessen Zelle
verlangt wird, nicht mit der sichtbaren Mitte zusammen und wandert mit der Drehung. Für die Wertung heißt
das: Bei rund einem Fünftel der Körper (Rand unter 0,5 px, ein Viertel eines Bildpunkts der 32×32-Ansicht)
ist „exakt“ aus dem Bild kaum entscheidbar; die exakte Wertung hat hier eine Decke unter 1. „Höchstens eine
Zelle daneben“ misst, ob der Körper gefunden wurde, und sollte bei Blick- und Greifschritten als zweite Zahl
neben der exakten stehen. Der Formeffekt ist dagegen echte, lernbare Ungenauigkeit der Netze oder eine
Eigenschaft der Zielgröße; das ist offen.

**Belege.** `results/finds_cell.jsonl`; `data/robot/gazeshapein_test_pos.npz` (nicht im Repository).

## 2026-11-14 — Bezugspunkt der Körper; zweite Zahl für Schritt-Aufgaben

**Frage.** (1) Liegt bei L, U und T der Punkt, dessen Zelle der Blickschritt treffen soll, neben der sichtbaren
Mitte? Das war die Vermutung zum Formeffekt im vorigen Eintrag. (2) Auftrag des Nutzers: „höchstens eine Zelle
daneben“ als zweite Zahl in die Wertung.

**Gemacht.** (1) Im Roboter-Modell je Körper den Abstand zwischen Körper-Ursprung (den der Export projiziert)
und Flächenschwerpunkt seiner Quader gemessen (`scripts/robot_body_origin.py`, läuft im Roboter-Projekt);
Maßstab am Tisch 471 px je Meter, eine Zelle = 4 px = 8,5 mm. (2) `TaskSpec.step`: Für Aufgaben mit einem
Schritt als Ziel (servo, robot_gaze, robot_reach*, robot_find, robot_findc, robot_findi, robot_finds*) meldet
die Auswertung zusätzlich `near` (höchstens eine Zelle je Achse daneben, exakte eingeschlossen) und `step_err`
(mittlerer Abstand in Zellen); in Lehrplan-Läufen steht beides im Feld `near`. `score` bleibt die exakte
Wertung.

**Ergebnis.**

| Körper | Ursprung → Flächenschwerpunkt | exakt unter „gefunden“ (layer_s, voriger Eintrag) |
|---|---|---|
| Würfel | 0,0 px | 0,87 |
| Kreuz | 0,0 px | 0,82 |
| U | 1,8 px | 0,79 |
| T | 2,6 px | 0,62 |
| L | 3,5 px | 0,72 |

Die Körper sind 24–60 mm groß, also 3–7 Zellen. Probe der neuen Zahl an gespeicherten Netzen von
`robot_finds_in_f32` (Seed 0): layer_s mit Zeigebild exakt 0,71, `near` 0,91, `step_err` 0,63.

**Schluss.** Die Vermutung stimmt: Bei den drei unsymmetrischen Körpern liegt der verlangte Punkt 1,8–3,5 px
neben dem Schwerpunkt, bis fast eine Zelle, und er dreht sich mit dem Körper. Würfel und Kreuz haben den
Ursprung in der Mitte, und genau sie werden am genauesten getroffen. Die Reihenfolge innerhalb von U, T, L
folgt dem Abstand nicht streng (T schlechter als L); der Abstand ist also nicht die einzige Größe. Der
Formeffekt ist damit überwiegend eine Eigenschaft der Zielgröße: Der Ursprung ist ein willkürlicher Punkt des
Modells, aus dem Bild nur über Form und Drehung zu erschließen. Ob der Blick besser auf den Schwerpunkt zielen
sollte, ist eine Entscheidung über die Aufgabe und hier nicht getroffen; die Daten sind unverändert.
Einschränkung: Der Flächenschwerpunkt zählt überlappende Quader doppelt, die Abstände sind Näherungen.

**Belege.** `scripts/robot_body_origin.py` (Ausgabe oben), `netresearch/spec.py`, `netresearch/train.py`.

## 2026-11-14 — Schritt als Populations-Code statt 8 Bits

**Frage.** Idee von agy (IDEAS-agy-2026-11-14.md), Auftrag des Nutzers: Lernt ein Netz den Blick- oder
Greifschritt schneller oder genauer, wenn er nicht als zwei 4-Bit-Zahlen, sondern je Achse über 16 Ausgänge
(einer je Wert −8..7) ausgegeben wird?

**Gemacht.** `TaskSpec.pop`, `pop_variant` (`netresearch/tasks/servo.py`): Ziel je Achse entweder eine Glocke
um den wahren Wert (`_pop`, Breite eine Zelle) oder ein einzelner Ausgang (`_hot`); gelesen wird der stärkste
Ausgang je Achse; Wertung = beide Achsen richtig. Gleiche Bilder, gleiche Schritte, gleicher Verlust (BCE).
servo 1500 Updates; robot_findc und robot_finds_in_f32 24000 Updates; Seeds 0–2.
Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Schritt als Populations-Code statt 8 Bits (Idee agy, IDEAS-agy-2026-11-14.md; Auftrag Nutzer 2026-11-14):
> je Achse 16 Ausgänge für −8..7 im Symbol-Bereich, Ziel = Glocke um den wahren Wert (`_pop`, Breite eine
> Zelle) oder ein einzelner Ausgang (`_hot`, ohne Nachbarschaft), gelesen wird der stärkste Ausgang je Achse.
> Gleiche Bilder, gleiche Schritte, gleicher Verlust (BCE). Aufgaben: servo, robot_findc, robot_finds_in_f32,
> jeweils Bits / `_pop` / `_hot`, Seeds 0–2.
> **Vorhersage vor dem Lauf (2026-11-14):** (1) servo: kein großer Tempogewinn; `_pop` braucht bis Wertung 0,5
> mindestens halb so viele Updates wie Bits (kein Faktor 2, schon gar nicht 50), Endwert nach 1500 Updates
> innerhalb ±0,1. (2) robot_finds_in_f32: exakt innerhalb ±0,03 der Bits (0,63–0,70), weil Zellgrenze und
> Bezugspunkt die Decke setzen; `near` +0,00 bis +0,03, mittlerer Fehler mindestens 10 % kleiner. (3)
> robot_findc: `_pop` innerhalb ±0,05 der Bits. (4) `_hot` ist auf den Roboter-Aufgaben nicht besser als
> `_pop` und im Mittel mindestens 0,03 schlechter.

**Ergebnis.** servo, exakt nach 1500 Updates (in Klammern: Updates bis Wertung 0,5, aus der Kurve in
250er-Schritten):

| Netz | Bits | `_pop` | `_hot` |
|---|---|---|---|
| vit | 0,84 (1000) | 1,00 (750) | 0,97 (1000) |
| layer_s | 0,22 (nie) | 0,98 (750) | 0,67 (1250) |
| hier_s | 0,23 (nie) | 0,99 (750) | 0,91 (1000) |
| mlp | 0,03 (nie) | 0,96 (750) | 0,21 (nie) |
| cnn | 0,22 (nie) | 0,22 ± 0,18 (nie) | 0,01 (nie) |

robot_findc (Farbe genannt), exakt / `near` / `step_err`:

| Netz | Bits | `_pop` | `_hot` |
|---|---|---|---|
| cnn+cmd | 0,63 / 0,83 / 1,09 | 0,68 / 0,94 / 0,69 | 0,75 / 0,91 / 0,83 |
| vit+cmd | 0,64 / 0,82 / 1,17 | 0,63 / 0,92 / 0,82 | 0,74 / 0,90 / 0,85 |
| layer_s+cell | 0,45 / 0,72 / 1,87 | 0,59 / 0,91 / 0,99 | 0,64 / 0,85 / 1,45 |
| hier_s+cell | 0,26 / 0,62 / 2,46 | 0,42 / 0,82 / 1,78 | 0,46 / 0,72 / 2,60 |

robot_finds_in_f32 (Form gezeigt, `+ref+rez3`), exakt / richtiger Körper (exakt oder eine Zelle daneben) /
verloren (`scripts/finds_error_eval.py`). Für Bits über alle vier Netze: richtiger Körper 0,87–0,90, verloren
0,07–0,10 (Eintrag „Was fehlt zwischen Lesen und Suchen?“).

| Netz | Bits exakt | `_pop` | `_hot` |
|---|---|---|---|
| cnn | 0,66 | 0,73 / 0,97 / 0,01 | 0,79 / 0,95 / 0,02 |
| layer_s+cell | 0,70 | 0,70 / 0,97 / 0,01 | 0,77 / 0,96 / 0,02 |
| hier_s+cell | 0,63 | 0,63 / 0,96 / 0,02 | 0,71 / 0,94 / 0,03 |
| vit | 0,65 | 0,61 / 0,94 / 0,02 | 0,72 / 0,93 / 0,03 |

`step_err`: `_pop` 0,49–0,81, `_hot` 0,45–0,73; für Bits liegt nur layer_s Seed 0 vor (0,63; layer_s mit
`_pop` 0,49, mit `_hot` 0,45 im Mittel über drei Seeds). Exakt unter „gefunden“ mit `_hot`
(`scripts/finds_cell_eval.py`): Abstand zur Zellgrenze < 0,25 px 0,54–0,56, ≥ 2 px 0,90–0,95; Würfel
0,84–0,89, T 0,63–0,74. Der falsche Körper wird weiter in 0,02–0,04 gewählt.

**Vergleich mit der Vorhersage.** (1) servo: klar verfehlt. Vier von fünf Netzen erreichen mit `_pop` 0,96–1,00,
mit Bits 0,03–0,84. (2) robot_finds_in_f32: `_pop` exakt −0,04 bis +0,07 gegenüber Bits (für zwei von vier
Netzen innerhalb ±0,03), aber der richtige Körper wird um 0,05–0,09 öfter gefunden statt höchstens 0,03:
verfehlt. (3) robot_findc: verfehlt für die Gitter (+0,14 / +0,16), getroffen für cnn und vit. (4) Verfehlt:
`_hot` ist exakt auf beiden Roboter-Aufgaben 0,04–0,11 besser als `_pop`; nur bei `near` und `step_err` auf
robot_findc liegt `_pop` vorn.

**Schluss.** Die Bit-Kodierung des Schritts war selbst ein Hindernis, größer als gedacht. Drei Befunde: (a)
Auf servo ist der Unterschied eine Frage von Lernen oder Nicht-Lernen in 1500 Updates. (b) Der Anteil
„verloren“ der Suche (0,07–0,10) war fast ganz ein Effekt der Bits (ein falsches hohes Bit wirft den Schritt
weit weg); mit je einem Ausgang je Wert bleiben 0,01–0,03. (c) Zellgrenze und Formeffekt bleiben bestehen;
sie sind Eigenschaften der Zielgröße, nicht der Kodierung. `_hot` ist exakt besser, `_pop` lernt auf servo
schneller und liegt näher; vermutlich drückt die breite Glocke (Nachbar 0,61 gegen 1,0) die exakte Wertung,
geprüft ist das nicht (eine schmalere Glocke wäre die Probe). Das cnn auf servo hat von keiner Kodierung
etwas; ungeklärt. Ob die Schritt-Aufgaben der Leiter auf die neue Kodierung umgestellt werden, ist eine
Entscheidung über die Aufgaben (alle bisherigen Zahlen wären nicht mehr vergleichbar) und hier nicht
getroffen; die alten Aufgaben sind unverändert.

**Belege.** `results/pop_servo.jsonl`, `results/pop_findc.jsonl`, `results/finds_pop.jsonl`,
`results/finds_error.jsonl`, `results/finds_cell.jsonl`; Worker-Jobs `pop_servo`, `pop_findc`, `pop_finds`,
`hot_finds` (Commit 08efb9d).

## 2026-11-14 — Innere Suchszenen mit dem Flächenschwerpunkt als Ort (`gazeshapec`)

**Frage.** Auftrag des Nutzers: Blickziel auf den Flächenschwerpunkt statt auf den Körper-Ursprung, als neue
Variante der inneren Szenen. Verschwindet damit der Formeffekt beim Blickschritt? (Hinweis des Nutzers: Hier
geht es um das Erkennen; fürs Greifen werden später andere Punkte der Form wichtig, etwa gut greifbare Zinken.)

**Gemacht.** Export `gazeshapec` im Roboter-Projekt (Commit 3650f5d): wie `gazeshapein`, aber alle Orte
(Schritte, Blick, Ausschnitte, Zeigebilder) am Flächenschwerpunkt der Vereinigung der Quader; 48000
Trainings- und 3000 Testszenen, neu gewürfelt (also andere Szenen als `gazeshapein`). Aufgabe
`robot_finds_c_f32`, 24000 Updates, vier Netze mit Zeigebild (`+ref+rez3`), Seeds 0–2, Bit-Kodierung wie
bisher. Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Innere Suchszenen mit dem Flächenschwerpunkt als Ort jedes Körpers (`gazeshapec`, 48000 Szenen neu
> exportiert; `robot_finds_c_f32`, Netze wie bei `robot_finds_in_f32`, Seeds 0–2). Genauer gemessen (Vereinigung
> der Quader, ohne Doppelzählung) liegt der Ursprung bei L / U / T 3,3 / 2,2 / 1,6 px neben dem Schwerpunkt.
> **Vorhersage vor dem Lauf (2026-11-14):** Der Formeffekt schrumpft, verschwindet aber nicht: exakt unter
> „gefunden“ liegen L, U, T höchstens 0,10 unter dem Würfel (bisher bis 0,29). Die exakte Wertung von layer_s
> mit Zeigebild steigt von 0,70 auf 0,74–0,80; `near` bleibt bei 0,88–0,93. An der Zellgrenze bleibt es beim
> Münzwurf.

**Ergebnis.** Exakt / richtiger Körper / verloren (`scripts/finds_error_eval.py`), in Klammern der alte Ort:

| Netz | exakt | richtiger Körper | verloren |
|---|---|---|---|
| layer_s+cell | 0,74 (0,70) | 0,90 | 0,07 |
| cnn | 0,71 (0,66) | 0,89 | 0,08 |
| vit | 0,69 (0,65) | 0,87 | 0,08 |
| hier_s+cell | 0,68 (0,63) | 0,88 | 0,09 |

`near` aus dem Lauf 0,88–0,90, `step_err` 0,69–0,90. Exakt unter „gefunden“ nach Form
(`scripts/finds_cell_eval.py`), Spanne über die vier Netze, in Klammern der alte Ort (Eintrag „Woher kommt
die eine Zelle Fehler“):

| Würfel | Kreuz | T | L | U |
|---|---|---|---|---|
| 0,84–0,89 (0,82–0,88) | 0,83–0,87 (0,78–0,82) | 0,76–0,81 (0,57–0,62) | 0,71–0,76 (0,63–0,72) | 0,71–0,76 (0,73–0,79) |

Nach Abstand zur Zellgrenze: < 0,25 px 0,52–0,54, ≥ 2 px 0,92–0,95 (alt 0,85–0,91).

**Vergleich mit der Vorhersage.** Exakt layer_s 0,73 (Lauf) / 0,74 (Auswertung): unterer Rand der Spanne
0,74–0,80, knapp. `near` 0,88–0,90: getroffen. Münzwurf an der Grenze: getroffen. Formeffekt „höchstens 0,10
unter dem Würfel“: verfehlt; T liegt 0,07–0,12 darunter, L 0,11–0,18, U 0,12–0,16.

**Schluss.** Der Schwerpunkt als Ziel hilft allen vier Netzen um 0,04–0,05 exakt, und der Formeffekt
schrumpft von bis zu 0,29 auf bis zu 0,18. Er verschwindet nicht. Das Bild je Form ist uneinheitlich: T
gewinnt am meisten (+0,19), obwohl sein Ursprung am wenigsten neben dem Schwerpunkt lag; L gewinnt wenig, U
gar nicht. Der Abstand Ursprung → Schwerpunkt erklärt den Formeffekt also nur zum Teil; bei L und U ist auch
der Schwerpunkt ein Punkt, der aus dem Bild schwer genau zu lesen ist (er liegt neben oder außerhalb des
Materials). Geprüft ist diese Deutung nicht. Einschränkung: Die Szenen sind neu gewürfelt, der Vergleich
alt / neu ist nicht szenengleich. Zusammen mit dem Eintrag zum Populations-Code: Kodierung (+0,07–0,13 mit
`_hot`) und Bezugspunkt (+0,04–0,05) sind zwei getrennte Anteile; ob sie sich addieren, ist nicht gemessen
(`robot_finds_c_f32_hot` gibt es, ist aber nicht gelaufen).

**Belege.** `results/finds_c.jsonl`, `results/finds_error.jsonl`, `results/finds_cell.jsonl`; Worker-Job
`finds_c` (Commit 08efb9d); `data/robot/gazeshapec_*.npz` (nicht im Repo).

## 2026-11-14 — Schwerpunkt und ein Ausgang je Wert zusammen (`robot_finds_c_f32_hot`)

**Frage.** Addieren sich die Gewinne aus der Kodierung (+0,07–0,13) und aus dem Bezugspunkt (+0,04–0,05)?

**Gemacht.** `robot_finds_c_f32_hot`, 24000 Updates, vier Netze mit Zeigebild, Seeds 0–2. Vorhersage vor dem
Lauf (wörtlich aus „Laufend / offen“):

> - Schwerpunkt-Szenen mit einem Ausgang je Wert (`robot_finds_c_f32_hot`, Netze und Seeds wie oben): Addieren
> sich Kodierung (+0,07–0,13) und Bezugspunkt (+0,04–0,05)?
> **Vorhersage vor dem Lauf (2026-11-14):** Ungefähr additiv: exakt 0,75–0,84 über die vier Netze, layer_s
> 0,80–0,84; richtiger Körper 0,93–0,97; verloren höchstens 0,03. L und U bleiben mindestens 0,08 unter dem
> Würfel, an der Zellgrenze (< 0,25 px) bleibt es bei 0,50–0,60.

**Ergebnis.** Exakt in den vier Kombinationen (`scripts/finds_error_eval.py`):

| Netz | Ursprung, Bits | Ursprung, `_hot` | Schwerpunkt, Bits | Schwerpunkt, `_hot` | richtiger Körper | verloren |
|---|---|---|---|---|---|---|
| layer_s+cell | 0,70 | 0,77 | 0,74 | 0,81 | 0,96 | 0,02 |
| cnn | 0,66 | 0,79 | 0,71 | 0,80 | 0,94 | 0,02 |
| vit | 0,65 | 0,72 | 0,69 | 0,78 | 0,94 | 0,02 |
| hier_s+cell | 0,63 | 0,71 | 0,68 | 0,76 | 0,93 | 0,03 |

Exakt unter „gefunden“ (`scripts/finds_cell_eval.py`): Würfel 0,86–0,90, Kreuz 0,86–0,89, T 0,81–0,84,
L 0,77–0,81, U 0,76–0,81; Abstand zur Zellgrenze < 0,25 px 0,54–0,57, ≥ 2 px 0,96–0,98. Der falsche Körper
wird in 0,02–0,04 gewählt.

**Vergleich mit der Vorhersage.** Alle Punkte getroffen: exakt 0,76–0,81 (Spanne 0,75–0,84), layer_s 0,81,
richtiger Körper 0,93–0,96, verloren 0,02–0,03, L und U 0,08–0,11 unter dem Würfel, Zellgrenze 0,54–0,57.

**Schluss.** Die beiden Anteile addieren sich ungefähr (cnn etwas weniger). Die Formsuche auf den inneren
Szenen liegt damit bei 0,76–0,81 exakt statt 0,63–0,70. Was übrig bleibt, ist benannt: die Zellgrenze (weit
weg von ihr trifft das Netz in 0,96–0,98 die richtige Zelle), ein Rest Formeffekt bei L und U und 0,02–0,04
falscher Körper.

**Belege.** `results/finds_c.jsonl`, `results/finds_error.jsonl`, `results/finds_cell.jsonl`; Worker-Job
`finds_c_hot` (Commit a322c18).

## 2026-11-14 — Schritt-Aufgaben auf den Populations-Code umgestellt; Wahl der Glockenbreite

**Frage.** Auftrag des Nutzers: Schritt-Aufgaben auf die neue Kodierung umstellen. Welche der drei Varianten
(Glocke Breite 1, Glocke Breite 0,5, ein Ausgang je Wert)?

**Gemacht.** Auswahl auf den Abstimm-Seeds 5 und 6. Regel und Vorhersage vor dem Lauf (wörtlich aus „Laufend
/ offen“):

> - Auftrag des Nutzers (2026-11-14): Schritt-Aufgaben auf die neue Kodierung umstellen. Vorher Wahl der
> Kodierung auf den Abstimm-Seeds 5 und 6: `_pop` (Glocke, Breite 1 Zelle), `_p05` (Breite 0,5: Nachbar 0,14
> statt 0,61) und `_hot` auf servo (5 Netze, 1500 Updates), robot_findc (4 Netze) und robot_finds_in_f32
> (4 Netze, je 24000 Updates). **Regel, vorab festgelegt:** Es gewinnt die Kodierung mit der höchsten exakten
> Wertung, gemittelt erst über die Netze je Aufgabe, dann über die drei Aufgaben. Liegen zwei innerhalb 0,02,
> entscheidet `near` im selben Mittel.
> **Vorhersage vor dem Lauf (2026-11-14):** `_p05` gewinnt: auf den Roboter-Aufgaben exakt innerhalb ±0,03
> von `_hot`, auf servo wie `_pop` (layer_s, hier_s, mlp mindestens 0,85; `_hot` dort im Mittel mindestens
> 0,15 darunter).

**Ergebnis.** Exakt / `near`, Mittel über die Netze je Aufgabe:

| Aufgabe | `_pop` (Breite 1) | `_p05` (Breite 0,5) | `_hot` |
|---|---|---|---|
| servo (5 Netze, 1500 Updates) | 0,83 / 0,91 | 0,63 / 0,80 | 0,49 / 0,70 |
| robot_findc (4 Netze) | 0,57 / 0,90 | 0,65 / 0,88 | 0,64 / 0,84 |
| robot_finds_in_f32 (4 Netze) | 0,67 / 0,96 | 0,74 / 0,96 | 0,75 / 0,95 |
| Mittel der drei Aufgaben | 0,691 / 0,922 | 0,673 / 0,877 | 0,627 / 0,831 |

servo je Netz (exakt): mlp 0,93 / 0,35 / 0,17; layer_s 0,96 / 0,86 / 0,78; vit 1,00 / 0,96 / 0,54; hier_s
0,99 / 0,98 / 0,94; cnn 0,28 / 0,00 / 0,00.

**Vergleich mit der Vorhersage.** Verfehlt: Es gewinnt `_pop`, nicht `_p05`. Richtig war, dass `_p05` auf den
Roboter-Aufgaben exakt wie `_hot` liegt (±0,01); falsch, dass es auf servo wie `_pop` lernt (mlp 0,35, cnn
0,00).

**Schluss.** Nach der Regel: `_pop` und `_p05` liegen exakt innerhalb 0,02, `near` entscheidet für `_pop`.
`STEP_SIGMA = 1.0`. Das ist ein Tausch, kein klarer Sieg: Die breite Glocke lernt servo in 1500 Updates
deutlich besser und landet öfter in der Nachbarzelle statt weit weg, kostet aber auf den beiden
Roboter-Aufgaben 0,07–0,08 exakt gegenüber `_p05` / `_hot`. Die Entscheidung hängt an der servo-Messung nach
nur 1500 Updates (Lerntempo); bei längeren Läufen kann das Bild anders sein. Die Breite ist eine Konstante
(`netresearch/tasks/servo.py`), `*_p05` und `*_hot` bleiben als Varianten für vier Aufgaben.

Umgestellt (Register `netresearch/tasks/registry.py`, `STEP_TASKS`): servo, robot_gaze, robot_reach,
robot_reach_big, robot_find, robot_findc, robot_findi, robot_finds, robot_finds_f32, robot_finds_in*,
robot_finds_c*. 32 Ausgänge im Symbol-Bereich (26–58), gelesen wird der stärkste Ausgang je Achse, Wertung
= beide Achsen richtig; `near` und `step_err` wie bisher. Die alte Form heißt `<name>_bits` (Bezug für alle
Zahlen vor diesem Eintrag; gespeicherte Netze lokal nach `results/checkpoints/<name>_bits` verschoben, sie
liefern dort die alten Zahlen). Nicht umgestellt: die Hilfsaufgaben `*_parts` (liegen im selben Bereich, drei
Schritte passen nicht hinein; gemeinsame Lehrpläne nur mit `<name>_bits`, sonst bricht der Lehrplan mit
Hinweis ab) und die Anpassungs-Studien (`adapt`, `fastweights`, `library`, `context`: eigene Bit-Ausgabe der
Servo-Geräte). Auswerteskripte und GUI lesen beide Kodierungen über `decode_step`.

**Belege.** `results/step_code_tune.jsonl`, `results/step_code_tune_finds.jsonl`; Worker-Jobs `tune_servo`,
`tune_findc`, `tune_finds` (Commit 1316b69).

## 2026-11-14 — Neuberechnung der Schritt-Aufgaben im Populations-Code

**Frage.** Wie sehen die Schritt-Aufgaben der Leiter nach der Umstellung aus, Netz für Netz gegen die
Bit-Werte?

**Gemacht.** 13 Worker-Jobs (Commit dd11d68), Seeds 0–2, gleiche Netze und Update-Zahlen wie die Bezugsläufe.
Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Neuberechnung der Schritt-Aufgaben im Populations-Code, Seeds 0–2, gleiche Netze und Update-Zahlen wie die
> Bezugsläufe in Bits: servo, robot_gaze, robot_reach (je 6000), robot_find (6000), robot_findc, robot_findi
> (24000); als Lehrplan mit gespeicherten Netzen robot_reach, robot_reach_big, robot_finds, robot_finds_f32,
> robot_finds_in, robot_finds_in_f32, robot_finds_c_f32 (je 24000). Nicht neu gerechnet: Größen-Studie,
> langsame Gitter, `in12`, Lehrpläne mit `*_parts`.
> **Vorhersage vor dem Lauf (2026-11-14):** (1) Kein Netz fällt auf einer Aufgabe exakt um mehr als 0,03
> unter seinen Bit-Wert. (2) servo nach 6000 Updates: alle Netze außer cnn mindestens 0,95; cnn unter 0,6.
> (3) Roboter-Aufgaben: `near` steigt bei jedem Netz, das in Bits exakt über 0,2 lag, um mindestens 0,05;
> exakt steigt im Mittel über die Netze um 0,03–0,12. (4) Gitter-Netze (layer_s, hier_s) gewinnen exakt mehr
> als cnn und vit. (5) robot_reach_big bleibt exakt unter 0,75 (die Greif-Decke war großteils Zellgrenze,
> nicht Kodierung).

**Ergebnis.** Exakt neu (in Klammern Bits), dann `near` neu. Vollständige Tabelle mit allen Netzen:
`results/step_pop_compare.json`.

| Aufgabe (Updates) | cnn | vit | layer_s | hier_s | `near` neu |
|---|---|---|---|---|---|
| servo (6000) | 1,00 (0,99) | 1,00 (1,00) | 1,00 (0,99) | 1,00 (0,92) | 1,00 |
| robot_gaze (6000) | 0,99 (0,98) | 0,96 (0,97) | 0,97 (0,98) | 0,94 (0,93) | 0,99–1,00 |
| robot_reach (24000) | 0,29 (0,09) | 0,29 (0,15) | 0,31 (0,12) | 0,25 (0,08) | 0,80–0,87 |
| robot_reach_big (24000) | 0,52 (0,21) | 0,51 (0,33) | 0,49 (0,25) | 0,41 (0,18) | 0,94–0,97 |
| robot_find (6000; +cmd / +cell) | 0,74 (0,72) | 0,58 (0,54) | 0,66 (0,53) | 0,52 (0,34) | 0,91–0,99 |
| robot_findc (24000; +cmd / +cell) | 0,68 (0,63) | 0,63 (0,65) | 0,59 (0,45) | 0,42 (0,26) | 0,82–0,94 |
| robot_findi (24000; +ref) | 0,67 (0,52) | 0,56 (0,58) | – | – | 0,88–0,93 |
| robot_finds (24000; +ref) | 0,17 (0,07) | 0,16 (0,06) | 0,26 (0,09) | 0,19 (0,07) | 0,46–0,59 |
| robot_finds_f32 (+ref+rez3) | 0,37 (0,20) | 0,36 (0,35) | 0,43 (0,30) | 0,33 (0,23) | 0,67–0,75 |
| robot_finds_in (+ref) | 0,57 (0,45) | 0,43 (0,30) | 0,54 (0,47) | 0,47 (0,38) | 0,80–0,91 |
| robot_finds_in_f32 (+ref+rez3) | 0,72 (0,66) | 0,61 (0,65) | 0,70 (0,70) | 0,62 (0,63) | 0,94–0,97 |
| robot_finds_c_f32 (+ref+rez3) | 0,76 (0,72) | 0,64 (0,69) | 0,74 (0,73) | 0,68 (0,69) | 0,94–0,97 |

Weitere Netze: servo mlp 1,00 (0,25), lstm 1,00 (0,61), layer_i 1,00 (0,75), gru 1,00 (0,87), esn 0,01
(0,01). robot_gaze mlp 0,57 (0,36), esn 0,40 (0,09), vitmem 0,93 (0,97). robot_findc mlp+cmd 0,21 (0,09),
vitmem+cmd 0,56 (0,61). Einige Bit-Bezugswerte bei 6000 Updates haben nur einen Seed (cnn, vit auf servo
und robot_gaze; fast alle auf robot_reach). `near` in Bits liegt nur für wenige alte Läufe vor (robot_findc
hier_s 0,62 → 0,82; robot_finds_c_f32 0,88–0,90 → 0,94–0,97; robot_reach_big aus `results/step_error.jsonl`
0,79–0,87 → 0,94–0,97).

**Vergleich mit der Vorhersage.** (1) Verfehlt: vier Fälle fallen um 0,04–0,05 (vitmem+cmd auf robot_findc,
vit auf robot_finds_c_f32 und robot_finds_in_f32, vitmem auf robot_gaze). (2) Verfehlt: Auf servo erreichen
alle Netze 1,00, auch cnn; nur esn bleibt bei 0,01. (3) Exakt im Mittel je Aufgabe: +0,05 bis +0,14 auf den
meisten, +0,22 auf robot_reach_big, ±0,00 auf robot_finds_in_f32 und robot_finds_c_f32; die Spanne 0,03–0,12
trifft also nur teilweise. `near` war mangels alter Werte nur in drei Fällen prüfbar, dort +0,06 bis +0,20.
(4) Teilweise: Gitter gewinnen auf robot_find und robot_findc mehr als cnn und vit, auf robot_reach und
robot_findi gewinnt cnn am meisten. (5) Getroffen: robot_reach_big exakt 0,41–0,52.

**Schluss.** (a) Die Umstellung hebt fast überall die exakte Wertung, am stärksten dort, wo Netze in Bits
schwach waren (Greifen, alte Suchszenen, mlp / lstm / gru). (b) vit und vitmem sind die Ausnahme: Sie kamen
mit den Bits gut zurecht und verlieren mit der breiten Glocke bis 0,05; die Reihenfolge der Netze verschiebt
sich damit zugunsten von cnn und den Gittern. Ein Teil der früheren „vit vorn“-Befunde auf Schritt-Aufgaben
war also ein Vorteil beim Bit-Kodieren, nicht beim Sehen. (c) servo trennt bei 6000 Updates nicht mehr: alle
lernenden Netze stehen auf 1,00. Als Stufe der Leiter taugt servo nur noch mit weniger Updates (bei 1500
trennt es: cnn 0,22, mlp 0,96) oder als Tempo-Maß. (d) Greifen: `near` 0,94–0,97 bei exakt 0,41–0,52 auf
robot_reach_big; der richtige Bereich wird fast immer getroffen, es fehlt die eine Zelle (Zellgrenze, zwei
Körper im Spiel). (e) Auf den inneren Szenen mit feinem Bild ändert die breite Glocke exakt nichts (dort
hatte `_hot` +0,07–0,13 gebracht); das ist der Preis der Wahl von Breite 1.

**Belege.** `results/step_pop.jsonl`, `results/step_pop_cur.jsonl`, `results/step_pop_compare.json`;
Bezugsläufe in `results/servo_arch.jsonl`, `gap.jsonl`, `new3.jsonl`, `robot.jsonl`, `reach_read.jsonl`,
`finds_res.jsonl`, `finds_c.jsonl`, `grid_slow.jsonl`, `pop_findc.jsonl`.

## 2026-11-15 — Schritt-Aufgaben mit Glockenbreite 0,5; servo als Stufe mit 1500 Updates

**Frage.** Was ändert die schmalere Glocke (0,5 statt 1 Zelle) Netz für Netz, und trennt servo mit 1500
Updates wieder?

**Gemacht.** 14 Worker-Jobs (Commit eff150a), Seeds 0–2, gleiche Netze und Update-Zahlen wie die
Neuberechnung mit Breite 1; servo mit 1500 und mit 6000 Updates (13 Netze). Vorhersage vor dem Lauf
(wörtlich aus „Laufend / offen“):

> - Entscheidung des Nutzers (2026-11-14): Glockenbreite 0,5 statt 1 (`STEP_SIGMA = 0.5`), und servo als Stufe
>   mit 1500 statt 6000 Updates (bei 6000 trennt es nicht mehr). Neuberechnung wie im vorigen Eintrag, Seeds
>   0–2; servo zusätzlich mit 1500 Updates. Netze mit Breite 1 lokal in `results/checkpoints/<name>_pop1`.
>   **Vorhersage vor dem Lauf (2026-11-14):** (1) Gegenüber Breite 1 exakt +0,05 bis +0,10 im Mittel der Netze
>   auf robot_find, robot_findc, robot_findi und allen robot_finds*; `near` dort −0,00 bis −0,04. (2) vit und
>   vitmem liegen auf keiner Aufgabe mehr als 0,03 unter ihrem Bit-Wert. (3) robot_reach_big exakt 0,50–0,62.
>   (4) servo bei 1500 Updates trennt: vit, hier_s, layer_s mindestens 0,85; mlp 0,2–0,5; cnn unter 0,1; bei
>   6000 Updates alle außer esn mindestens 0,98. (5) robot_gaze: kein Netz ändert sich um mehr als 0,03
>   gegenüber Breite 1, außer mlp / esn / gru / lstm (die fallen um bis zu 0,15).

**Ergebnis.** Exakt, Mittel über 3 Seeds; Änderung gegenüber Breite 1, Bit-Werte in Klammern.

| Aufgabe | exakt mit Breite 0,5 | exakt gegen Breite 1 | `near` gegen Breite 1 |
|---|---|---|---|
| servo, 1500 Updates | vit, vitmem, attnmem 1,00; layer_i 0,97; hier_s 0,96; layer_s_sp4 0,93; layer_s 0,92; layer_s_am4 0,90; gru 0,55; mlp 0,40; lstm 0,37; cnn 0,01; esn 0,00 | – | – |
| servo, 6000 Updates | alle 1,00 außer esn 0,01 | ±0,00 | ±0,00 |
| robot_gaze | cnn 0,99; vit 0,98; layer_s 0,98; vitmem 0,97; hier_s 0,96; layer_i 0,91; attnmem 0,64; mlp 0,55; gru 0,51; lstm 0,49; esn 0,37 | +0,00 bis +0,04, attnmem +0,06; mlp −0,01, esn −0,03 | −0,00 bis −0,06 |
| robot_reach (6000 / 24000) | 0,21–0,29 (Bits 0,08–0,15) | **−0,01 bis −0,05**, nur vitmem bei 24000 +0,02 | −0,01 bis −0,08 |
| robot_reach_big | cnn 0,52; vit 0,50; vitmem 0,50; layer_s 0,48; hier_s 0,41 (Bits 0,18–0,33) | −0,02 bis +0,01, vitmem +0,04 | −0,00 bis −0,02 |
| robot_find | cnn+cmd 0,78; layer_s_sp4+cell 0,72; layer_s+cell 0,71; vit+cmd 0,67; hier_s+cmd 0,61 (Bits 0,34–0,72) | +0,04 bis +0,09 | −0,00 bis −0,02 |
| robot_findc | cnn+cmd 0,77; vit+cmd 0,72; layer_s_sp4+cmd 0,69; vitmem+cmd 0,67; layer_s+cell 0,66; hier_s+cell 0,49 | +0,07 bis +0,11; mlp / gru / lstm +0,03 | −0,01 bis −0,04; mlp / gru / lstm −0,05 bis −0,07 |
| robot_findi | cnn+ref 0,71; cnn+cmd 0,67; vit+ref 0,65; vit+cmd 0,65; layer_s_sp4+cell+ref 0,62 | +0,04 bis +0,09 | −0,01 bis −0,02 |
| robot_finds | layer_s_sp4 0,29; layer_s 0,28; vit 0,20; cnn 0,19; hier_s 0,19 (Bits 0,06–0,09) | +0,01 bis +0,04 | −0,02 bis −0,06 |
| robot_finds_f32 | layer_s 0,47; vit 0,46; cnn 0,43; hier_s 0,37 | +0,04 bis +0,10 | −0,04 bis +0,03 |
| robot_finds_in | cnn 0,61; layer_s 0,61; layer_s_sp4 0,61; hier_s 0,54; vit 0,48 | +0,04 bis +0,07 | −0,03 bis +0,00 |
| robot_finds_in_f32 | cnn 0,78; layer_s 0,77; hier_s 0,70; vit 0,70 (Bits 0,63–0,70) | +0,07 bis +0,09 | −0,01 bis +0,00 |
| robot_finds_c_f32 | layer_s 0,80; cnn 0,79; vit 0,77; hier_s 0,76 (Bits 0,69–0,73) | +0,04 bis +0,13 | −0,01 bis +0,02 |

vit und vitmem liegen jetzt auf jeder Aufgabe auf oder über ihrem Bit-Wert (+0,00 bis +0,15); gegenüber
Breite 1 gewinnen sie am meisten (robot_findc +0,09 / +0,11, robot_finds_c_f32 +0,13). Rangkorrelation
servo (1500 Updates) gegen robot_gaze über 13 Netze: +0,27; ohne cnn +0,53.

**Vergleich mit der Vorhersage.** (1) Großteils getroffen: Suchaufgaben exakt +0,04 bis +0,11 für die
lernenden Netze, `near` −0,00 bis −0,04. Daneben: robot_finds (alte Szenen, grobes Bild) nur +0,01 bis
+0,04 bei `near` bis −0,06; vit auf robot_finds_c_f32 +0,13; die schwachen Netze auf robot_findc nur +0,03.
(2) Getroffen: vit / vitmem nirgends unter dem Bit-Wert. (3) Verfehlt für zwei von fünf Netzen: layer_s
0,48, hier_s 0,41; die Breite ändert robot_reach_big praktisch nicht. (4) Getroffen: vit 1,00, hier_s 0,96,
layer_s 0,92, mlp 0,40, cnn 0,01; bei 6000 alle außer esn 1,00. (5) Verfehlt: vitmem und layer_i +0,04,
attnmem +0,06; mlp / esn / gru / lstm fallen nicht um bis zu 0,15, sondern ändern sich um −0,03 bis +0,01.
Nicht vorhergesagt: robot_reach wird mit der schmalen Glocke schlechter (exakt −0,01 bis −0,05).

**Schluss.** (a) Breite 0,5 ist auf allen Suchaufgaben die bessere Wahl und hebt den Nachteil von vit /
vitmem gegenüber den Bits auf; die Verschiebung der Rangfolge zugunsten von cnn und den Gittern, die Breite 1
zeigte, war zum Teil eine Folge der breiten Glocke. (b) Der Preis liegt dort, wo die Netze ungenau sind:
auf robot_reach (mittlerer Fehler über eine Zelle) kostet die schmale Glocke exakt bis 0,05 und `near` bis
0,08, auf robot_finds `near` bis 0,06. Die breite Glocke hilft, solange das Netz den Ort nur ungefähr kennt.
(c) servo trennt mit 1500 Updates wieder, misst aber Lerntempo: cnn 0,01 nach 1500 und 1,00 nach 6000
Updates. Als Sieb für robot_gaze taugt es damit nicht (cnn ist dort das beste Netz).
(d) Die besten Werte der Formsuche: innere Szenen 0,78 (cnn), mit Schwerpunkt 0,80 (layer_s); das entspricht
den `_hot`-Werten vom Vortag (0,76–0,81).

**Belege.** `results/step_p05.jsonl`, `results/step_p05_cur.jsonl`, `results/step_p05_compare.json`
(je Netz: Breite 0,5, Breite 1, Bits); Breite 1 in `results/step_pop*.jsonl`. Netze in
`results/checkpoints/<Aufgabe>`, die mit Breite 1 lokal in `<Aufgabe>_pop1`.

## 2026-11-15 — Formsuche in der Schleife: Der Blickschritt wird ausgeführt

**Frage.** Sagen die Einzelschritt-Zahlen der Formsuche vorher, ob der Blick in der Schleife auf dem
gesuchten Körper landet und dort bleibt?

**Gemacht.** Export im Roboter-Projekt um `--images` erweitert: Die Testszenen von `gazeshapec` werden mit dem
ganzen Kamerabild gespeichert (240 × 240 und 480 × 480; die ersten 1500 Szenen, identisch mit dem bisherigen
Testsatz). `netresearch/tasks/fovea.py` tastet daraus die Fovea an jedem Blickpunkt neu ab, eine Kopie der
Geometrie des Roboters, bitgenau gegen die exportierten Bilder geprüft (auch im Test). Ein Schritt (dx, dy)
verschiebt den Blick so, dass der Abtastpunkt der gewählten Zelle auf den der Mittelzelle fällt.
`scripts/finds_loop_eval.py`: gespeicherte Einzelschritt-Netze von `robot_finds_c_f32` (Breite 0,5, Seeds
0–2), nichts trainiert, kein Gedächtnis zwischen den Schritten; 1500 Szenen × 3 Körper, 4 Schritte, das
Zeigebild bleibt gleich. „Orakel“ nimmt jedes Mal den wahren Schritt. Vorhersage vor dem Lauf (wörtlich
aus „Laufend / offen“, Commit 1549e56):

> - Formsuche in der Schleife (Auftrag Nutzer 2026-11-15): Der Blickschritt des Netzes wird ausgeführt, das
>   nächste Bild kommt vom neuen Blickpunkt (`netresearch/tasks/fovea.py` tastet das Kamerabild wie der Roboter
>   ab, bitgenau gegen die exportierten Bilder geprüft; `scripts/finds_loop_eval.py`). Gespeicherte
>   Einzelschritt-Netze von `robot_finds_c_f32` (Breite 0,5, Seeds 0–2), nichts wird trainiert; 1500 Testszenen
>   × 3 Körper, 4 Schritte. Vorab bekannt (40 Szenen, nur Geometrie, kein Netz): Ein wahrer Schritt landet nur
>   in 0,62 der Fälle in der Mittelzelle, weil die Zellen ab 5 Zellen neben der Mitte gröber werden.
>   **Vorhersage vor dem Lauf (2026-11-15):** (1) Nach Schritt 1 exakt (Körper in der Mittelzelle) 0,45–0,60,
>   `near` 0,92–0,97. (2) Nach den Schritten 2–4 exakt 0,60–0,75 und zwischen Schritt 2 und 4 nicht mehr
>   steigend (Änderung unter 0,03); `near` 0,92–0,97; Median-Abstand höchstens 2,5 px. (3) Die Netze pendeln:
>   bei Schritt 3 und 4 ist der Schritt in 0,10–0,25 der Läufe die genaue Umkehr des vorigen. (4) Blick auf dem
>   falschen Körper: 0,02–0,06, über die Schritte gleichbleibend (Änderung unter 0,02); Blick aus dem Bild
>   unter 0,01. (5) Für die Prognose-Kette: `near` des Einzelschritts sagt `near` nach 4 Schritten auf ±0,03
>   vorher, je Netz; die Reihenfolge der vier Netze bleibt die des Einzelschritts, Abstand der Netze nach 4
>   Schritten höchstens 0,05 in exakt. (6) Orakel (wahrer Schritt): nach 2 Schritten exakt mindestens 0,97.

**Ergebnis.** Mittel über 3 Seeds, nach Schritt 1 / 2 / 3 / 4.

| | exakt (Körper in der Mittelzelle) | `near` (höchstens eine Zelle) | Blick auf falschem Körper | Median-Abstand px |
|---|---|---|---|---|
| Orakel | 0,67 / 1,00 / 1,00 / 1,00 | 0,99 / 1,00 / 1,00 / 1,00 | 0 | 1,8 / 1,5 / 1,5 / 1,5 |
| cnn | 0,54 / 0,48 / 0,59 / 0,53 | 0,95 / 0,86 / 0,90 / 0,88 | 0,03 / 0,10 / 0,06 / 0,09 | 2,0 / 2,2 / 1,8 / 2,0 |
| layer_s | 0,54 / 0,32 / 0,44 / 0,36 | 0,96 / 0,68 / 0,78 / 0,67 | 0,03 / 0,25 / 0,11 / 0,22 | 2,0 / 2,9 / 2,3 / 2,8 |
| vit | 0,51 / 0,28 / 0,42 / 0,34 | 0,94 / 0,60 / 0,77 / 0,63 | 0,04 / 0,29 / 0,12 / 0,26 | 2,1 / 3,7 / 2,5 / 3,2 |
| hier_s | 0,50 / 0,22 / 0,34 / 0,28 | 0,94 / 0,57 / 0,68 / 0,57 | 0,04 / 0,33 / 0,17 / 0,30 | 2,1 / 4,3 / 3,0 / 3,9 |

Der Blick verlässt das Kamerabild nie. Das Netz antwortet „bleib“ (0, 0) bei Schritt 2 in 0,14–0,31 der Läufe
(richtig wäre es in etwa 0,55), bei Schritt 4 in 0,27–0,53. Genaue Umkehr des vorigen Schritts: bei Schritt 3
und 4 in 0,09–0,15.
Diagnose (300 Szenen, Seed 0): Liegt der Körper nach Schritt 1 in der Mittelzelle, macht vit in 0,40 der
Läufe einen Schritt von 5 oder mehr Zellen (cnn 0,12); nach solchen großen Schritten liegt der Blick in
0,69–0,79 auf einem anderen Körper. **Im Trainingssatz liegt der gesuchte Körper nie in der Mitte:** Anteil
der Ziele mit größtem Schritt 0 / 1 / 2 / 3 / 4 / 5 Zellen: 0,000 / 0,002 / 0,019 / 0,076 / 0,215 / 0,687
(der Blick liegt beim Export nahe am Schwerpunkt der drei Körper, die mindestens 60 mm auseinanderliegen).

**Vergleich mit der Vorhersage.** (1) Getroffen: nach Schritt 1 exakt 0,50–0,54, `near` 0,94–0,96.
(2) Verfehlt: exakt nach den Schritten 2–4 0,22–0,59 statt 0,60–0,75, und es schwankt mit dem Schritt
(gerade Schritte schlechter); `near` 0,57–0,90; Median-Abstand nur bei cnn und layer_s (ungerade Schritte)
unter 2,5 px. (3) Großteils getroffen: Umkehr 0,09–0,15 (hier_s bei Schritt 4 mit 0,09 knapp darunter).
(4) Verfehlt, und das ist der Hauptbefund: falscher Körper nach Schritt 2 in 0,10–0,33 statt gleichbleibend
0,02–0,06. (5) Verfehlt: `near` des Einzelschritts (0,95–0,97) sagt `near` nach 4 Schritten nicht vorher
(cnn 0,88, die anderen 0,57–0,67); die Reihenfolge ändert sich (Einzelschritt layer_s 0,80, cnn 0,79, vit
0,77, hier_s 0,76; Schleife cnn weit vorn), Abstand 0,25 statt höchstens 0,05. (6) Getroffen: Orakel 1,00
nach 2 Schritten.

**Schluss.** (a) Der erste Schritt hält, was die Einzelschritt-Zahl verspricht. Danach verlassen die Netze
den Körper wieder: Den Zustand „ich sehe ihn schon an“ gibt es im Trainingssatz nicht, also haben sie nie
gelernt zu bleiben. Das ist eine Lücke der Aufgabe, kein Unvermögen der Netze – geprüft ist das aber erst,
wenn Netze mit solchen Szenen trainiert sind. (b) Für die Prognose-Kette: Eine Einzelschritt-Aufgabe sagt
die Schleife nur vorher, wenn ihre Szenen die Zustände enthalten, die die Schleife besucht. Die bisherige
Leiter tat das nicht; die Unterschiede der Netze außerhalb der Trainingsverteilung (cnn robust, vit und
hier_s nicht) waren im Einzelschritt unsichtbar. (c) Die Geometrie selbst erlaubt 1,00 nach zwei Schritten;
ein wahrer Schritt allein trifft die Mittelzelle nur in 0,67, weil die Zellen ab 5 Zellen neben der Mitte
gröber sind – die Schleife ist also nötig, nicht nur Kontrolle. (d) Nächster Schritt: Suchszenen, in denen
der Abstand des gesuchten Körpers zur Mitte gleichmäßig von 0 bis zum Rand reicht (Export-Variante), damit
trainieren, Schleife erneut messen.

**Belege.** `results/finds_loop.jsonl` (je Netz und Seed, Listen über die Schritte);
`scripts/finds_loop_eval.py`, `netresearch/tasks/fovea.py`; Daten `data/robot/gazeshapec_test_img.npz`
(lokal, 124 MB, nicht im Repository).

## 2026-11-15 — Schleife mit Szenen, die das Ziel auch in der Mitte zeigen (`robot_finds_m_f32`)

**Frage.** Bleiben die Netze auf dem gefundenen Körper, wenn das Training den Zustand „ich sehe ihn schon an“
enthält – und sagt der Einzelschritt die Schleife dann vorher?

**Gemacht.** Export-Variante `gazeshapeu` im Roboter-Projekt (Blick hängt an einem Körper, Abstand zur Mitte
gleichmäßig 0–5 Zellen mit Versatz in der Zelle; die zwei anderen irgendwo im Blickfeld). Aufgabe
`robot_finds_m_f32`: 24000 Szenen `gazeshapec` + 24000 `gazeshapeu` (`scripts/merge_robot_sets.py`), Test
1500 + 1500. Vier Netze, 24000 Updates, Seeds 0–2 (Worker, Commit ab03005; der erste Job lief leer durch,
weil die Daten noch nicht synchronisiert waren). Danach `scripts/finds_loop_eval.py --task robot_finds_m_f32`
auf denselben 1500 Startszenen wie im vorigen Eintrag und `scripts/finds_mixed_eval.py` (Einzelschritt je
Szenenart). Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Formsuche in der Schleife mit Szenen, die das Ziel auch in der Mitte zeigen (Auftrag Nutzer 2026-11-15).
>   Neue Export-Variante `gazeshapeu`: Der Blick hängt an einem Körper, dessen Abstand zur Mitte gleichmäßig 0–5
>   Zellen ist (je etwa ein Sechstel, mit Versatz in der Zelle); die anderen zwei liegen irgendwo im Blickfeld
>   (Probe: zu 90 % in den groben Ringen 6–8). Aufgabe `robot_finds_m_f32`: 24000 Szenen `gazeshapec` + 24000
>   `gazeshapeu` (gleiche Gesamtzahl wie bisher), Test 1500 + 1500. Gleiche vier Netze, 24000 Updates, Seeds
>   0–2; danach dieselbe Schleife auf denselben 1500 Startszenen wie im vorigen Eintrag.
>   **Vorhersage vor dem Lauf (2026-11-15):** (1) Schleife, `near` nach 4 Schritten: jedes Netz mindestens
>   0,90, cnn 0,93–0,97; `near` fällt von Schritt 1 zu Schritt 2 um höchstens 0,03. (2) Exakt nach den
>   Schritten 2–4: 0,65–0,85 (Rest ist die Zellgrenze: der Körper liegt irgendwo in der Mittelzelle). (3) Blick
>   auf dem falschen Körper höchstens 0,06 bei jedem Schritt; „bleib“ bei Schritt 4 in mindestens 0,55 der
>   Läufe. (4) Abstand zwischen bestem und schlechtestem Netz in `near` nach 4 Schritten höchstens 0,06.
>   (5) Einzelschritt auf den alten Testszenen (`gazeshapec`): exakt höchstens 0,05 unter den bisherigen
>   0,76–0,80. (6) Einzelschritt auf den neuen Szenen: Körper am Blick (Abstand 0–5) `near` mindestens 0,93;
>   die zwei Körper im groben Rand exakt nur 0,25–0,50.

**Ergebnis.** Schleife, Mittel über 3 Seeds, nach Schritt 1 / 2 / 3 / 4; in Klammern der Wert nach Schritt 4
mit den alten Netzen (`robot_finds_c_f32`).

| | `near` | exakt | falscher Körper | „bleib“ bei Schritt 2 / 3 / 4 |
|---|---|---|---|---|
| cnn | 0,93 / 0,93 / 0,94 / 0,95 (0,88) | 0,50 / 0,65 / 0,68 / 0,69 (0,53) | 0,05 / 0,06 / 0,04 / 0,04 (0,09) | 0,63 / 0,88 / 0,93 |
| layer_s | 0,94 / 0,91 / 0,93 / 0,94 (0,67) | 0,50 / 0,63 / 0,65 / 0,66 (0,36) | 0,04 / 0,07 / 0,05 / 0,05 (0,22) | 0,61 / 0,86 / 0,91 |
| vit | 0,93 / 0,92 / 0,93 / 0,93 (0,63) | 0,49 / 0,63 / 0,65 / 0,66 (0,34) | 0,04 / 0,07 / 0,06 / 0,05 (0,26) | 0,62 / 0,87 / 0,92 |
| hier_s | 0,90 / 0,87 / 0,89 / 0,90 (0,57) | 0,45 / 0,54 / 0,57 / 0,58 (0,28) | 0,07 / 0,11 / 0,09 / 0,09 (0,30) | 0,60 / 0,82 / 0,88 |

Umkehr des vorigen Schritts 0,01 (vorher 0,09–0,15); Median-Abstand nach Schritt 4 1,7–1,9 px (Orakel 1,5).
Einzelschritt (exakt / `near`):

| | alte Szenen (`gazeshapec`, 1500) | Körper am Blick (neu) | davon genau in der Mitte, exakt | zwei Körper im Rand (neu) |
|---|---|---|---|---|
| cnn | 0,75 / 0,94 | 0,63 / 0,90 | 0,90 | 0,50 / 0,73 |
| layer_s | 0,76 / 0,95 | 0,64 / 0,91 | 0,86 | 0,46 / 0,73 |
| vit | 0,75 / 0,94 | 0,61 / 0,89 | 0,90 | 0,50 / 0,77 |
| hier_s | 0,69 / 0,92 | 0,55 / 0,87 | 0,85 | 0,35 / 0,62 |

Liegt der Körper am Blick 1–5 Zellen neben der Mitte, ist der Schritt nur in 0,44–0,71 exakt.

**Vergleich mit der Vorhersage.** (1) Getroffen, knapp: `near` nach 4 Schritten 0,90–0,95 (hier_s genau 0,90),
cnn 0,95; Rückgang von Schritt 1 zu 2 höchstens 0,03. (2) Teilweise: exakt nach den Schritten 2–4 cnn
0,65–0,69, layer_s und vit 0,63–0,66, hier_s 0,54–0,58 (unter der Spanne). (3) Teilweise: falscher Körper bei
cnn höchstens 0,06, bei layer_s und vit 0,07 bei Schritt 2, bei hier_s 0,07–0,11; „bleib“ bei Schritt 4
0,88–0,93 (weit über den vorhergesagten 0,55). (4) Getroffen: Abstand der Netze 0,05. (5) Für drei Netze
getroffen (−0,02 bis −0,04), hier_s verliert 0,07. (6) Verfehlt im ersten Teil: Körper am Blick `near`
0,87–0,91 statt mindestens 0,93; Rand exakt 0,35–0,50 getroffen.

**Schluss.** (a) Die Lücke lag in den Szenen, nicht in den Netzen: Mit dem Ziel auch in der Mitte bleiben alle
vier Netze auf dem Körper; `near` nach vier Schritten steigt von 0,57–0,88 auf 0,90–0,95, das Pendeln
verschwindet. (b) Jetzt sagt der Einzelschritt die Schleife vorher: `near` auf den Startszenen 0,92–0,95,
`near` nach vier Schritten 0,90–0,95, gleiche Reihenfolge, je Netz höchstens 0,02 Unterschied. Bedingung
dafür ist, dass die Einzelschritt-Szenen die Zustände der Schleife enthalten. (c) Die Schleife gewinnt aber
nichts gegenüber dem ersten Schritt: Wer nach Schritt 1 auf dem falschen Körper sitzt (0,04–0,09), bleibt dort,
und exakt bleibt bei 0,58–0,69, obwohl die Geometrie 1,00 erlaubt. Die Netze antworten „bleib“ in 0,9 der
Läufe, auch wenn der Körper eine Zelle daneben liegt: die Zellgrenze entscheidet weiter wie ein Münzwurf.
(d) Preis der Mischung: Auf den alten Szenen exakt −0,02 bis −0,07 bei halb so vielen Szenen dieser Art.
(e) Offen: Der Körper am Blick wird neben der Mitte schlechter getroffen (0,44–0,71 exakt) als auf den
alten Szenen in gleicher Entfernung; nicht untersucht (Kandidaten: zwei Körper im groben Rand, Versatz in
der Zelle).

**Belege.** `results/finds_loop.jsonl` (Zeilen mit `robot_finds_m_f32`), `results/finds_mixed.jsonl`,
`results/finds_loop_train.jsonl`; Netze in `results/checkpoints/robot_finds_m_f32`; Daten
`data/robot/gazeshapem_*.npz`, `gazeshapeu_*.npz` (lokal und in der Freigabe).

## 2026-11-15 — Gedächtnis zwischen den Blickschritten (`robot_loop_f32`)

**Frage.** Korrigiert die Blickschleife, wenn die Netze auf Folgen entlang eines Blicklaufs lernen – und bringt
ein Gedächtnis über die Schritte etwas gegenüber Netzen ohne?

**Gemacht.** Aufgabe `robot_loop_f32` (Folgen von 4 Bildern, Schritte dazwischen von einem verrauschten Lehrer,
`scripts/make_loop_set.py`), 48000 Trainingsfolgen aus 16000 Szenen. Acht Netze, 12000 Updates, Seeds 0–2
(Worker, Commit a681719, 173 Minuten). Danach `scripts/finds_loop_eval.py --task robot_loop_f32` auf denselben
1500 Startszenen wie in den zwei vorigen Einträgen: einmal behalten die Netze ihren Zustand über die Schritte,
einmal wird er vor jedem Schritt gelöscht (`--amnesia`). Vorhersage vor dem Lauf (wörtlich aus „Laufend /
offen“):

> - Gedächtnis zwischen den Blickschritten (Auftrag Nutzer 2026-11-15). Neue Aufgabe `robot_loop_f32`: Folgen
>   von 4 Bildern einer Suchszene entlang eines Blicklaufs (`scripts/make_loop_set.py`: erstes Bild wie
>   `gazeshapec`, danach je ein Schritt eines verrauschten Lehrers – 0,70 wahrer Schritt, 0,20 eine Zelle
>   daneben, 0,10 auf einen der anderen Körper; netz-unabhängig), Ziel an jedem Bild der wahre Schritt vom
>   jetzigen Blick. 16000 Trainingsszenen × 3 Körper = 48000 Folgen (Kamerabilder aus dem Export mit `--images`),
>   Test 4500 Folgen. Netze je `+ref+rez3`: ohne Gedächtnis cnn, vit; mit Gedächtnis layer_s+cell, hier_s+cell,
>   layer_s_sp4+cell, layer_s_am4+cell, vitmem, attnmem. 12000 Updates (Batch 64 Folgen), Seeds 0–2. Gemessen
>   wird die geschlossene Schleife auf den 1500 Startszenen der vorigen Einträge (`finds_loop_eval.py`, Netze
>   behalten ihren Zustand; Gegenprobe `--amnesia`). Hinweis: Wer immer „bleib“ sagt, ist auf den Folgen schon
>   in etwa 0,44 der Bilder exakt; die Folgen-Wertung ist deshalb nicht die Hauptzahl.
>   **Vorhersage vor dem Lauf (2026-11-15):** (1) Die Schleife korrigiert jetzt: bei cnn steigt exakt von
>   Schritt 1 (um 0,50) auf mindestens 0,72 nach Schritt 4, und der Anteil „falscher Körper“ fällt von Schritt 1
>   zu Schritt 4 um mindestens ein Drittel; `near` nach 4 Schritten cnn 0,95–0,98. (2) Gedächtnis bringt in
>   dieser Form nichts Messbares: das beste Netz mit Gedächtnis liegt in `near` nach 4 Schritten innerhalb von
>   ±0,02 um das beste ohne (cnn oder vit), in exakt innerhalb von ±0,03. (3) attnmem liegt in `near` nach 4
>   Schritten mindestens 0,05 unter cnn; vitmem innerhalb von ±0,03 um vit. (4) Gegenprobe: Mit gelöschtem
>   Zustand verlieren die Gitter-Netze (layer_s, hier_s, sp4, am4) in `near` nach 4 Schritten höchstens 0,03 –
>   sie nutzen den Zustand also kaum. (5) layer_s_am4 und layer_s_sp4 sind nicht besser als layer_s (±0,02).

**Ergebnis.** Schleife, Mittel über 3 Seeds. Folgen-Wertung = Anteil exakter Schritte auf den Testfolgen
(„immer bleib“ liegt bei etwa 0,44).

| | Folgen-Wertung | `near` nach Schritt 1 / 2 / 4 | exakt nach Schritt 1 / 2 / 4 | falscher Körper nach Schritt 1 / 4 | gelöschter Zustand: `near` / exakt nach Schritt 4 |
|---|---|---|---|---|---|
| layer_s_sp4 | 0,81 | 0,90 / 0,93 / 0,94 | 0,46 / 0,73 / 0,75 | 0,07 / 0,06 | 0,70 / 0,50 |
| layer_s | 0,81 | 0,90 / 0,93 / 0,93 | 0,46 / 0,72 / 0,74 | 0,07 / 0,07 | 0,70 / 0,50 |
| cnn (ohne Gedächtnis) | 0,79 | 0,87 / 0,91 / 0,93 | 0,45 / 0,72 / 0,75 | 0,09 / 0,07 | 0,93 / 0,75 |
| layer_s_am4 | 0,78 | 0,86 / 0,89 / 0,90 | 0,42 / 0,68 / 0,70 | 0,10 / 0,09 | 0,60 / 0,39 |
| vit (ohne Gedächtnis) | 0,77 | 0,82 / 0,87 / 0,90 | 0,38 / 0,67 / 0,72 | 0,13 / 0,09 | 0,90 / 0,72 |
| hier_s | 0,79 | 0,84 / 0,88 / 0,89 | 0,40 / 0,68 / 0,71 | 0,12 / 0,10 | 0,67 / 0,47 |
| vitmem | 0,75 | 0,73 / 0,80 / 0,82 | 0,31 / 0,61 / 0,65 | 0,20 / 0,17 | 0,72 / 0,51 |
| attnmem | 0,72 | 0,65 / 0,73 / 0,76 | 0,25 / 0,53 / 0,58 | 0,25 / 0,23 | 0,64 / 0,46 |

Spanne über die Seeds in `near` nach Schritt 4 höchstens 0,02 (vit 0,03). Umkehr des vorigen Schritts 0,00–0,01;
kein Lauf verlässt das Bild. „bleib“ bei Schritt 4: 0,93–0,99. Mit gelöschtem Zustand sagen die Netze mit
Gedächtnis bei Schritt 2 nur in 0,25–0,35 „bleib“ (mit Zustand 0,36–0,59), der Anteil „falscher Körper“ steigt
auf 0,22–0,31, Umkehr 0,05–0,09. Zum Vergleich die Einzelschritt-Netze des vorigen Eintrags
(`robot_finds_m_f32`, 24000 Updates, 48000 Szenen): cnn `near` 0,93 / 0,93 / 0,95, exakt 0,50 / 0,65 / 0,69,
falscher Körper 0,05 / 0,04.

**Vergleich mit der Vorhersage.** (1) Teilweise: cnn exakt steigt von 0,45 auf 0,75 (getroffen, Start etwas
unter „um 0,50“); der Anteil „falscher Körper“ fällt bei cnn nur von 0,09 auf 0,07 (ein Viertel, nicht ein
Drittel; bei vit 0,13 auf 0,09, bei den übrigen kaum) – verfehlt; `near` nach 4 Schritten cnn 0,93 statt
0,95–0,98 – verfehlt. (2) Getroffen: bestes Netz mit Gedächtnis (layer_s_sp4) `near` 0,94 gegen cnn 0,93, exakt
0,75 gegen 0,75. (3) attnmem getroffen (0,17 unter cnn); vitmem verfehlt (0,82 gegen vit 0,90, also −0,08).
(4) Klar verfehlt: Mit gelöschtem Zustand verlieren die Gitter-Netze 0,23–0,30 in `near`, nicht höchstens 0,03.
(5) Getroffen: layer_s_sp4 +0,01, layer_s_am4 −0,03 gegenüber layer_s.

**Schluss.** (a) Folgen-Training macht den zweiten Schritt nützlich: exakt steigt von Schritt 1 zu Schritt 2 um
0,26–0,30 bei allen Netzen (vorher 0,09–0,15) und endet bei cnn, layer_s, layer_s_sp4 auf 0,74–0,75 (vorher
höchstens 0,69). Die letzte Zelle wird jetzt öfter nachgeführt; das Orakel liegt aber bei 1,00. (b) Der falsche
Körper wird weiter kaum verlassen (Rückgang höchstens 0,04), obwohl der Lehrer in 0,10 der Schritte genau
dorthin führt und die Folge den Rückweg zeigt. (c) Gedächtnis bringt in dieser Aufgabe keinen Vorteil: Die
besten Netze mit Gedächtnis (layer_s, layer_s_sp4) enden gleich wie cnn; der Vorsprung in `near` nach Schritt 1
(0,90 gegen 0,87) ist ein Einzelschritt-Vorsprung, den es schon ohne Folgen gab. (d) Die Gegenprobe zeigt
trotzdem, dass die Netze den Zustand benutzen – nur nicht als Erinnerung an die Szene: Im Training kommt ein
frischer Zustand nur beim ersten Bild vor, und dort liegt das Ziel nie in der Mitte. Ein frischer Zustand heißt
für sie „erster Schritt, weit springen“; mit gelöschtem Zustand springen sie deshalb vom gefundenen Körper
wieder weg. Der Zustand dient als Schrittzähler, eine Abkürzung aus dem Aufbau des Datensatzes. Die Gegenprobe
misst hier also Abhängigkeit vom Zustand, nicht Nutzen des Gedächtnisses; meine Vorhersage (4) hatte das nicht
bedacht. (e) vitmem und attnmem sind schon im ersten Schritt deutlich schlechter als vit (0,73 und 0,65 gegen
0,82) und holen das nicht auf. (f) Preis des Folgen-Trainings: Der erste Schritt ist schwächer als bei
`robot_finds_m_f32` (cnn `near` 0,87 gegen 0,93, falscher Körper 0,09 gegen 0,05) – ein Drittel der
Startszenen, und nur jedes vierte Bild ist ein Startbild. Deshalb bleibt `near` nach 4 Schritten bei 0,93 statt
0,95. (g) Die Folgen-Wertung ordnet die Netze ähnlich wie die Schleife, überschätzt aber hier_s und trennt
schwächer (0,72–0,81 gegen `near` 0,76–0,94).

**Belege.** `results/finds_loop.jsonl` (Zeilen `robot_loop_f32` und `robot_loop_f32/amnesia`),
`results/finds_loop_train.jsonl`; Netze in `results/checkpoints/robot_loop_f32`; Daten
`data/robot/gazeloop_*.npz` (lokal und in der Freigabe).

## 2026-11-15 — Blickschleife, die ohne Erinnerung nicht lösbar ist (`robot_loop_cue_f32`, `robot_loop_blind_f32`)

**Frage.** Welche Netze behalten über die Blickschritte, welcher Körper gesucht ist, wenn die Vorlage nur einmal
vor dem Lauf gezeigt wird?

**Gemacht.** Zwei Aufgaben auf den Folgen von `robot_loop_f32` (5 Schritte): Vorlage nur an einem
Hinweis-Schritt vor dem Lauf, danach leer. `cue`: Hinweis-Schritt mit erstem Bild; `blind`: Hinweis-Schritt nur
mit Vorlage, Bild leer. Acht Netze, 12000 Updates, Seeds 0–2 (Worker, Commit a48b5a6, zwei Jobs). Danach
`scripts/finds_loop_eval.py` auf den 1500 Startszenen (Hinweis-Schritt, dann 4 Schritte ohne Vorlage), je mit
behaltenem und gelöschtem Zustand. Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Blickschleife, die ohne Erinnerung nicht lösbar ist (Auftrag Nutzer 2026-11-15). Zwei Aufgaben auf den
>   Folgen von `robot_loop_f32` (gleiche Daten, 5 Schritte): Die Vorlage des gesuchten Körpers gibt es nur an einem
>   Hinweis-Schritt vor dem Lauf (Blick bewegt sich dort nicht, Antwort zählt nicht), an den 4 Schritten des Laufs
>   ist die Vorlage leer. `robot_loop_cue_f32`: der Hinweis-Schritt zeigt auch das erste Bild (das Netz kann den
>   Schritt dort ausrechnen und behalten); `robot_loop_blind_f32`: der Hinweis-Schritt zeigt nur die Vorlage, das
>   Bild ist leer (das Netz muss behalten, WAS gesucht ist). Acht Netze wie zuvor, 12000 Updates, Seeds 0–2.
>   Hauptzahl: geschlossene Schleife auf den 1500 Startszenen (`finds_loop_eval.py`, Hinweis-Schritt, dann 4
>   Schritte ohne Vorlage), Gegenprobe `--amnesia`.
>   **Vorhersage vor dem Lauf (2026-11-15):** (1) Ohne Gedächtnis (cnn, vit) liegt `near` nach 4 Schritten in
>   beiden Aufgaben bei 0,28–0,42 (ein Körper von dreien geraten); mit gelöschtem Zustand landen alle Netze in
>   dieser Spanne. (2) `robot_loop_cue_f32`: layer_s und layer_s_sp4 erreichen `near` nach 4 Schritten 0,80–0,92
>   (unter den 0,93–0,94 mit dauernder Vorlage), hier_s 0,70–0,88. (3) `robot_loop_blind_f32` ist schwerer:
>   layer_s und layer_s_sp4 0,65–0,88, je Netz 0,03–0,15 unter der cue-Variante. (4) vitmem `near` 0,50–0,75,
>   attnmem 0,42–0,70 in der cue-Variante; beide unter layer_s. (5) Erstmals trennen sich die Gedächtnis-Varianten
>   kaum: layer_s_sp4 innerhalb ±0,03 um layer_s, layer_s_am4 0,02–0,10 darunter. (6) Der falsche Körper bleibt
>   das Hauptproblem: Anteil nach 4 Schritten bei layer_s in der blind-Variante mindestens 0,10.

**Ergebnis.** `near` nach 4 Schritten je Seed (0 / 1 / 2); „gelöst“ = `near` über 0,6.

| | `cue`: Seeds | gelöst | `blind`: Seeds | gelöst | Zustand gelöscht (Mittel `cue` / `blind`) |
|---|---|---|---|---|---|
| hier_s | 0,87 / 0,86 / 0,88 | 3 | 0,85 / 0,83 / 0,87 | 3 | 0,22 / 0,28 |
| layer_s_sp4 | 0,31 / 0,32 / 0,92 | 1 | 0,84 / 0,91 / 0,92 | 3 | 0,21 / 0,26 |
| layer_s | 0,91 / 0,32 / 0,31 | 1 | 0,93 / 0,91 / 0,31 | 2 | 0,22 / 0,24 |
| layer_s_am4 | 0,84 / 0,31 / 0,50 | 1 | 0,87 / 0,85 / 0,77 | 3 | 0,22 / 0,23 |
| attnmem | 0,69 / 0,31 / 0,31 | 1 | 0,74 / 0,74 / 0,71 | 3 | 0,19 / 0,26 |
| vitmem | 0,72 / 0,31 / 0,31 | 1 | 0,32 / 0,76 / 0,72 | 2 | 0,28 / 0,29 |
| cnn (ohne Gedächtnis) | 0,33 / 0,33 / 0,33 | – | wie `cue` | – | 0,33 |
| vit (ohne Gedächtnis) | 0,32 / 0,32 / 0,32 | – | wie `cue` | – | 0,32 |

Ungelöste Läufe sitzen genau auf dem Boden der Netze ohne Gedächtnis: `near` 0,31–0,33, falscher Körper 0,667
(sie steuern einen Körper an, unabhängig von der Vorlage). Gelöste Läufe von layer_s und layer_s_sp4: `near`
0,91–0,93, exakt 0,72–0,75, falscher Körper 0,07–0,09 – wie mit dauernd sichtbarer Vorlage (0,93–0,94; 0,74–0,75;
0,06–0,07). Folgen-Wertung im Training: ungelöst 0,62–0,66, gelöst 0,70–0,81; die Trainingskurve verlässt die
Stufe 0,64 bei den gelösten Läufen nach 2500–4500 Updates (Gitter-Netze) bzw. 5750–7250 (vitmem, attnmem); zwei
ungelöste Läufe (`cue`: layer_s_sp4 s0, layer_s_am4 s2) beginnen erst nach 10000 Updates zu steigen.

**Vergleich mit der Vorhersage.** (1) Getroffen für cnn und vit (0,32–0,33); mit gelöschtem Zustand liegen die
Netze mit Gedächtnis darunter (0,19–0,29, unter der Spanne): sie sagen seltener „bleib“. (2) Verfehlt im Mittel:
layer_s 0,51 und layer_s_sp4 0,52 in `cue`, weil je zwei von drei Seeds die Lösung nicht finden; die gelösten
Seeds liegen mit 0,91–0,92 am oberen Rand der Spanne. hier_s getroffen (0,87). (3) Verfehlt, Richtung falsch:
`blind` ist nicht schwerer, sondern wird öfter gelöst (16 von 18 Läufen gegen 8 von 18 in `cue`). (4) vitmem
0,45 unter der Spanne, attnmem 0,44 darin; beide knapp unter layer_s – wegen der Seed-Streuung ohne Aussage.
(5) Nicht prüfbar: Die Mittel unterscheiden sich um bis zu 0,18, aber nur, weil unterschiedlich viele Seeds
lösen. (6) Verfehlt im Kern: Bei den gelösten Läufen ist der falsche Körper mit 0,07–0,09 kein größeres Problem
als mit Vorlage; das Mittel 0,27 kommt vom ungelösten Seed.

**Schluss.** (a) Die Aufgabe trennt sauber: ohne Gedächtnis 0,32–0,33, mit gelöschtem Zustand alle am Boden,
mit Gedächtnis bis 0,93. Erstmals in der Blickschleife ist das Gedächtnis nötig und wird nachweislich benutzt.
(b) Wer die Lösung findet, verliert durch das Merken nichts: layer_s und layer_s_sp4 erreichen ohne Vorlage
dieselben Werte wie mit. Das Behalten über vier Schritte ist für diese Netze nicht der Engpass. (c) Der Engpass
ist das Finden der Lösung im Training: Ein Lauf löst die Aufgabe ganz oder gar nicht. Nur hier_s löst alle
sechs Läufe (bei etwas schwächerem Endwert 0,83–0,88); layer_s 3 von 6, layer_s_sp4 und layer_s_am4 4 von 6,
attnmem 4 von 6, vitmem 3 von 6. Bei drei Seeds je Aufgabe sind diese Quoten grob; die Reihenfolge zwischen den
Gitter-Varianten ist damit nicht belegt, der Abstand von hier_s (6 von 6) zu den übrigen (3–4 von 6) ist ein
Hinweis. Das Mittel über Seeds ist hier die falsche Zahl; berichtet werden müssen Lösequote und Wert der
gelösten Läufe. (d) Unerwartet: Der Hinweis-Schritt MIT Bild wird seltener gelöst als der ohne. Nicht
untersucht; Vermutung: Ohne Bild ist die Vorlage das einzige Signal im Zustand, mit Bild konkurriert sie mit
der Szene. (e) vitmem und attnmem lösen später und enden tiefer (0,69–0,76); das passt zu ihrem schwächeren
ersten Schritt aus dem vorigen Eintrag. (f) Für die Vorhersage-Pipeline: Die Folgen-Wertung im Training sagt
je Lauf vorher, ob die Schleife gelöst ist (über 0,67 = gelöst, in allen 36 Läufen außer layer_s_am4 s2 in `cue`
mit 0,67 und `near` 0,50).

**Belege.** `results/finds_loop.jsonl` (Zeilen `robot_loop_cue_f32`, `robot_loop_blind_f32`, je auch
`/amnesia`), `results/finds_loop_train.jsonl` (Kurven); Netze in `results/checkpoints/robot_loop_cue_f32` und
`robot_loop_blind_f32`.

## 2026-11-16 — Lösequoten der Gedächtnis-Schleife mit acht Seeds

**Frage.** Lernt hier_s die Aufgabe mit einmal gezeigter Vorlage wirklich zuverlässiger als die anderen Netze
mit Gedächtnis, und bleibt der Hinweis-Schritt mit Bild der schwerere?

**Gemacht.** `robot_loop_cue_f32` und `robot_loop_blind_f32`, sechs Netze mit Gedächtnis, fünf weitere Seeds
3, 4, 7, 8, 9, 12000 Updates (Worker, Commit 5d37ef0); Schleife auf den 1500 Startszenen wie im vorigen
Eintrag. Zusammen mit den Seeds 0–2 acht Läufe je Netz und Aufgabe. „Gelöst“ = `near` nach 4 Schritten über
0,6. Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Lösequoten mit mehr Seeds (Auftrag Nutzer 2026-11-15): `robot_loop_cue_f32` und `robot_loop_blind_f32`, die
>   sechs Netze mit Gedächtnis, fünf weitere Seeds 3, 4, 7, 8, 9 (5 und 6 bleiben Abstimm-Seeds), 12000 Updates;
>   Schleife wie zuvor, „gelöst“ = `near` nach 4 Schritten über 0,6. Zusammen mit den Seeds 0–2 dann 8 Läufe je
>   Netz und Aufgabe.
>   **Vorhersage vor dem Lauf (2026-11-15), für die 10 neuen Läufe je Netz (beide Aufgaben zusammen):**
>   (1) hier_s löst mindestens 9 von 10. (2) layer_s, layer_s_sp4, layer_s_am4 lösen je 4–8 von 10; vitmem und
>   attnmem je 3–7 von 10. (3) `cue` bleibt seltener gelöst als `blind`: über alle sechs Netze höchstens 18 von
>   30 Läufen in `cue`, mindestens 22 von 30 in `blind`. (4) Gelöste Läufe von layer_s und layer_s_sp4 liegen in
>   `near` bei 0,89–0,94, gelöste von hier_s bei 0,82–0,89. (5) Die Folgen-Wertung im Training (über 0,67 =
>   gelöst) stimmt in mindestens 57 der 60 Läufe mit der Schleife überein.

**Ergebnis.** Gelöste Läufe von 8 (in Klammern: von den 5 neuen) und `near` der gelösten Läufe.

| | `cue` gelöst | `blind` gelöst | zusammen von 16 | `near` gelöst | exakt gelöst | falscher Körper gelöst |
|---|---|---|---|---|---|---|
| hier_s | 8 (5) | 8 (5) | 16 | 0,80–0,88 | 0,63–0,70 | 0,11–0,19 |
| layer_s | 4 (3) | 7 (5) | 11 | 0,89–0,93 | 0,69–0,74 | 0,07–0,11 |
| layer_s_sp4 | 4 (3) | 7 (4) | 11 | 0,75–0,92 | 0,59–0,74 | 0,07–0,24 |
| attnmem | 5 (4) | 6 (3) | 11 | 0,64–0,76 | 0,48–0,59 | 0,22–0,34 |
| layer_s_am4 | 2 (1) | 8 (5) | 10 | 0,77–0,89 | 0,60–0,70 | 0,10–0,22 |
| vitmem | 4 (3) | 3 (1) | 7 | 0,63–0,78 | 0,48–0,60 | 0,21–0,35 |

Ungelöste Läufe der Gitter-Netze liegen bei 0,31–0,32 (Boden), mit einer Ausnahme (layer_s_am4 `cue` s2: 0,50).
Bei vitmem und attnmem gibt es Zwischenstände: sechs Läufe mit `near` 0,38–0,59. Neue Läufe je Aufgabe über
alle Netze: `cue` 19 von 30, `blind` 23 von 30; alle Läufe: `cue` 27 von 48, `blind` 39 von 48.

**Vergleich mit der Vorhersage.** (1) Getroffen: hier_s 10 von 10. (2) Getroffen: layer_s 8, layer_s_sp4 7,
layer_s_am4 6, attnmem 7, vitmem 4 von 10. (3) `blind` getroffen (23), `cue` um einen Lauf verfehlt (19 statt
höchstens 18); die Richtung stimmt. (4) layer_s getroffen (0,89–0,92); layer_s_sp4 hat zwei gelöste Läufe
darunter (0,75 und 0,79), hier_s einen (0,80). (5) Um einen Lauf verfehlt: 56 von 60 stimmen überein; die vier
Abweichungen sind Zwischenstände von attnmem und vitmem (`near` 0,52–0,59 bei Folgen-Wertung 0,67–0,68).

**Schluss.** (a) hier_s lernt die Aufgabe zuverlässig: 16 von 16 Läufen, die übrigen Gitter-Netze 10–11 von 16
(hier_s gegen layer_s: exakter Fisher-Test zweiseitig p = 0,04). Der Unterschied sitzt in `cue`: hier_s 8 von 8,
layer_s und layer_s_sp4 4 von 8, layer_s_am4 2 von 8. (b) Dafür ist der Endwert von hier_s tiefer: `near`
0,80–0,88 gegen 0,89–0,93 bei gelösten Läufen von layer_s, falscher Körper 0,11–0,19 gegen 0,07–0,11. Das ist
der bekannte Einzelschritt-Abstand von hier_s, kein Gedächtnis-Effekt. Zuverlässigkeit des Lernens und Güte des
Ergebnisses sind hier zwei getrennte Eigenschaften der Architektur. (c) Der Hinweis-Schritt mit Bild ist für
die layer_s-Familie klar schwerer zu lernen (10 von 24 gegen 22 von 24), für hier_s, attnmem und vitmem nicht
(17 von 24 gegen 17 von 24). Die Ursache ist nicht untersucht. (d) layer_s_sp4 und layer_s_am4 sind in der
Lösequote nicht besser als layer_s; am4 ist in `cue` eher schlechter (2 gegen 4 von 8, bei dieser Zahl nicht
belegt). (e) vitmem und attnmem lösen weicher (Zwischenstände) und enden tiefer; vitmem ist das schwächste
Netz (7 von 16). (f) Die Folgen-Wertung im Training sagt die Schleife je Lauf weiter gut vorher (bei den
Gitter-Netzen in allen 64 Läufen bis auf einen), an der Grenze 0,67–0,68 nicht.

**Belege.** `results/finds_loop.jsonl` (Zeilen `robot_loop_cue_f32`, `robot_loop_blind_f32`, Seeds 3, 4, 7, 8,
9), `results/finds_loop_train.jsonl`; Netze in `results/checkpoints/robot_loop_cue_f32` und
`robot_loop_blind_f32`.

## 2026-11-16 — Ungelöste Läufe der Gedächtnis-Schleife: Die Vorlage kommt nicht an

**Frage.** Geht die Vorlage in den ungelösten layer_s-Läufen im Zustand verloren, oder kommt sie nie hinein?

**Gemacht.** `scripts/loop_state_probe.py`: layer_s und hier_s, je 8 Seeds, beide Aufgaben, 4500 Testfolgen;
lineare Auslese (Ridge, halb anpassen, halb messen) der gesuchten Form (Zufall 0,2) und des richtigen ersten
Schritts (R²) aus dem Zustand nach jedem Schritt und aus dem Ausgang des Vorlagen-Encoders. Danach für alle 96
Läufe der sechs Netze mit Gedächtnis: Streuung des Encoder-Ausgangs über 1500 Vorlagen und Anteil der
Ausgangswerte mit Betrag über 0,95 (der Encoder endet in einem tanh) → `results/loop_ref_encoder.json`.
Zusätzlich drei frisch angelegte Netze je Bauart. Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Was behalten die ungelösten layer_s-Läufe vom Hinweis? (Auftrag Nutzer 2026-11-16.) `scripts/loop_state_probe.py`:
>   die gespeicherten Netze (layer_s und hier_s, je 8 Seeds, beide Aufgaben) laufen über die 4500 Testfolgen;
>   nach jedem Schritt liest eine lineare Auslese (Ridge, eine Hälfte der Folgen zum Anpassen, die andere zum
>   Messen) aus dem Zustand die gesuchte Form (5 Formen, Zufall 0,2; 0,33 für jemanden, der nur die drei Körper
>   der Szene sieht) und den richtigen ersten Schritt (R²). Dieselbe Auslese auf dem Ausgang des Vorlagen-Encoders.
>   **Vorhersage vor dem Lauf (2026-11-16):** (1) Am Ausgang des Vorlagen-Encoders ist die Form in gelösten Läufen
>   zu mindestens 0,90 lesbar, in ungelösten zu mindestens 0,70 (auch ein kaum trainierter Encoder trennt die
>   Formen). (2) Im Zustand direkt nach dem Hinweis-Schritt: gelöst mindestens 0,90, ungelöst 0,40–0,80 – die
>   Vorlage kommt an. (3) Nach dem ersten Schritt des Laufs: gelöst mindestens 0,85, ungelöst höchstens 0,45 – sie
>   geht beim ersten Bild ohne Vorlage verloren. (4) hier_s: in allen 16 Läufen an allen Schritten mindestens
>   0,85. (5) In gelösten `cue`-Läufen von layer_s ist der erste Schritt nach dem Hinweis-Schritt mit R² von
>   mindestens 0,5 aus dem Zustand lesbar (das Netz rechnet ihn am Hinweis-Schritt aus), in ungelösten höchstens
>   0,2.

**Ergebnis.** Form-Auslese (Anteil richtig), Spanne über die Läufe.

| | Encoder-Ausgang | Zustand nach Hinweis | nach Schritt 1 | nach Schritt 4 | Schritt-R² nach Hinweis |
|---|---|---|---|---|---|
| layer_s `cue`, gelöst (4) | 0,80–0,85 | 0,74–0,81 | 0,73–0,76 | 0,74–0,75 | 0,25–0,35 |
| layer_s `cue`, ungelöst (4) | 0,31–0,34 | 0,23–0,25 | 0,23–0,24 | 0,66–0,69 | 0,05–0,07 |
| layer_s `blind`, gelöst (7) | 0,75–0,84 | 0,91–0,95 | 0,80–0,86 | 0,74–0,79 | – |
| layer_s `blind`, ungelöst (1) | 0,34 | 0,32 | 0,24 | 0,67 | – |
| hier_s `cue` (8, alle gelöst) | 0,73–0,87 | 0,70–0,83 | 0,68–0,79 | 0,72–0,75 | 0,22–0,41 |
| hier_s `blind` (8, alle gelöst) | 0,72–0,85 | 0,92–0,94 | 0,82–0,87 | 0,71–0,78 | – |
| frisch angelegt (6) | 0,30–0,35 | | | | |

Die 0,66–0,69 der ungelösten Läufe nach Schritt 4 sind keine Erinnerung: Der Lehrer hat den Blick dann meist
auf den gesuchten Körper gestellt, die Form steht im Bild. Encoder-Ausgang der Gitter-Netze (64 Läufe):

| | Streuung über Vorlagen | Anteil Werte mit Betrag über 0,95 |
|---|---|---|
| gelöste Läufe (48) | 0,24–0,72 | 0,37–0,69 |
| ungelöste Läufe am Boden (15; dazu ein Zwischenstand) | 0,00–0,17 | 0,69–1,00 (10 davon ab 0,90) |
| frisch angelegt | 0,01 | 0,00 |

In den ungelösten layer_s-Läufen liegt der Wert vor dem tanh im Mittel bei Betrag 3,5–5,4 mit Streuung
0,6–0,95: Der Ausgang ist für jede Vorlage dasselbe Muster aus ±1. Kein Lauf mit zusammengefallenem Encoder
(Streuung unter 0,05; 15 von 96) ist gelöst. Bei vitmem und attnmem gibt es dagegen ungelöste Läufe mit
lebendem Encoder (in `blind` alle: Streuung 0,09–0,25, kein Wert gesättigt).

**Vergleich mit der Vorhersage.** (1) Verfehlt: gelöst 0,73–0,87 statt mindestens 0,90; ungelöst 0,31–0,34
statt mindestens 0,70 – wie ein frisch angelegter Encoder. (2) Verfehlt im Kern: In ungelösten Läufen kommt die
Vorlage nicht im Zustand an (0,23–0,32); gelöst nur in `blind` über 0,90. (3) Ungelöst höchstens 0,45 getroffen,
aber aus anderem Grund (es war nie etwas da); gelöst 0,73–0,86, überwiegend unter 0,85. (4) Verfehlt: hier_s
0,68–0,94, fallend über die Schritte. (5) Gelöst verfehlt (R² 0,25–0,35 statt mindestens 0,5), ungelöst
getroffen. Meine Annahme „die Vorlage kommt an und geht dann verloren“ war falsch.

**Schluss.** (a) Die ungelösten Läufe der Gitter-Netze scheitern am Eingang, nicht am Gedächtnis: Der
Vorlagen-Encoder gibt für jede Vorlage dasselbe gesättigte Muster aus. Im Zustand ist dann nichts zu behalten.
(b) Gemessen ist der Zusammenhang (ungelöst = Encoder gesättigt und ohne Streuung, 15 von 15 am Boden; gelöst
nie), nicht die Reihenfolge. Naheliegend, aber nicht belegt: Der Ausgang läuft früh in die Sättigung des tanh,
dort ist die Steigung um drei Größenordnungen kleiner, und der Encoder lernt die Formen nicht mehr. Dafür
fehlen Zwischenstände aus dem Training. (c) Folge für den vorigen Eintrag: Die Lösequoten der Gitter-Netze
messen, wie oft der gemeinsame Vorlagen-Eingang (`+ref`) hängen bleibt, nicht die Güte des Gedächtnisses. Dass
hier_s nie hängen bleibt und die layer_s-Familie in `cue` oft, ist damit eine Aussage über das Zusammenspiel
von Bauart und Eingang; warum, ist offen. (d) Wer den Eingang lernt, behält genug: Die Form bleibt über vier
Schritte linear lesbar (0,71–0,79), mit Abfall von 0,91–0,95 direkt nach dem Hinweis in `blind`. (e) In `cue`
wird der erste Schritt am Hinweis-Schritt nur teilweise vorausgerechnet (R² 0,22–0,41); die Netze behalten
vor allem, was gesucht ist. (f) vitmem und attnmem scheitern anders: in `blind` mit lebendem Encoder. Dort
liegt der Engpass hinter dem Eingang. (g) Die lineare Auslese unterschätzt: gelöste Läufe handeln besser
(`near` 0,89–0,93), als 0,75–0,85 Form-Auslese am Encoder vermuten lässt.

**Belege.** `results/loop_state_probe.json`, `results/loop_ref_encoder.json`; Skript
`scripts/loop_state_probe.py`.

## 2026-11-16 — Vorlagen-Encoder im Trainingsverlauf: erst die Sättigung, dann das Hängenbleiben

**Frage.** Geht die Sättigung des Vorlagen-Encoders dem Hängenbleiben voraus, oder ist sie eine Folge davon?

**Gemacht.** `netresearch/curriculum.py` schreibt bei `+ref`-Netzen alle 250 Updates den Encoder mit
(`ref_curve`, 512 Vorlagen). `robot_loop_cue_f32`, 12000 Updates: layer_s, layer_s_sp4, layer_s_am4, hier_s auf
den Seeds 5 und 6; layer_s auf den Seeds 0–2 als Wiederholung (Worker, Commit 4f06cfe). Nebenbei: Der Worker
stürzte zwischen den zwei Jobs an einer von OneDrive gesperrten Job-Datei ab; behoben (db27fd4). Vorhersage vor
dem Lauf (wörtlich aus „Laufend / offen“):

> - Reihenfolge belegen: Sättigung des Vorlagen-Encoders im Trainingsverlauf (Auftrag Nutzer 2026-11-16).
>   `netresearch/curriculum.py` schreibt bei `+ref`-Netzen alle 250 Updates mit (`ref_curve`): Streuung des
>   Encoder-Ausgangs über 512 Vorlagen, Anteil der Ausgangswerte mit Betrag über 0,95, mittlerer Betrag und
>   Streuung vor dem tanh. Läufe auf `robot_loop_cue_f32`, 12000 Updates: layer_s, layer_s_sp4, layer_s_am4,
>   hier_s auf den Abstimm-Seeds 5 und 6; dazu layer_s auf den Seeds 0–2 als Wiederholung mit bekanntem Ausgang
>   (0 gelöst, 1 und 2 ungelöst). Vorab gesehen (lokaler Kurztest des Mitschreibens, layer_s Seed 5, 600 Updates):
>   Anteil gesättigt 0,00 / 0,30 / 0,83 bei Update 0 / 250 / 500, Streuung 0,01 / 0,04 / 0,02.
>   **Vorhersage vor dem Lauf (2026-11-16):** (1) Alle Läufe gehen früh in die Sättigung, gelöste wie ungelöste:
>   bei Update 500 Anteil gesättigt mindestens 0,6 und Streuung unter 0,05. Die Sättigung allein entscheidet also
>   nicht. (2) In gelösten Läufen steigt die Streuung über 0,1, bevor oder spätestens im selben Messpunkt, in dem
>   die Folgen-Wertung 0,67 übersteigt: Erst wacht der Encoder auf, dann löst das Netz. (3) In ungelösten Läufen
>   bleibt die Streuung nach Update 1000 unter 0,05, und der mittlere Betrag vor dem tanh endet bei mindestens
>   3,5. (4) Unsicher: Bei Update 1000 liegt der mittlere Betrag vor dem tanh in jedem später gelösten
>   layer_s-Lauf unter dem jedes später ungelösten. (5) Die Wiederholung von layer_s auf den Seeds 0–2 endet wie
>   zuvor (gelöst, ungelöst, ungelöst). (6) Von den sechs Läufen der layer_s-Familie auf den Seeds 5 und 6 lösen
>   2–4, hier_s löst beide.

**Ergebnis.** Je Lauf: Anteil gesättigter Ausgangswerte bei Update 500 / 1000, mittlerer Betrag vor dem tanh bei
Update 1000, erstes Update mit Streuung über 0,1, erstes Update mit Folgen-Wertung über 0,67, Endwert.

| | gesättigt 500 / 1000 | Betrag 1000 | Streuung > 0,1 | Wertung > 0,67 | Ende |
|---|---|---|---|---|---|
| hier_s s5 | 0,00 / 0,00 | 0,4 | 1750 | 3500 | 0,77 |
| hier_s s6 | 0,00 / 0,00 | 0,3 | 2750 | 4500 | 0,75 |
| layer_s s0 | 0,00 / 0,45 | 1,4 | 2000 | 3250 | 0,80 |
| layer_s_sp4 s6 | 0,39 / 0,65 | 2,0 | 1750 | 2750 | 0,81 |
| layer_s s5 | 0,77 / 0,92 | 2,8 | 8000 | 8250 | 0,68 |
| layer_s s1 | 0,79 / 0,96 | 3,0 | nie | nie | 0,65 |
| layer_s s6 | 0,58 / 1,00 | 3,3 | nie | nie | 0,65 |
| layer_s_sp4 s5 | 0,94 / 1,00 | 3,3 | nie | nie | 0,65 |
| layer_s_am4 s6 | 0,90 / 1,00 | 3,3 | nie | nie | 0,64 |
| layer_s_am4 s5 | 0,91 / 1,00 | 4,6 | nie | nie | 0,65 |
| layer_s s2 | 0,97 / 1,00 | 5,4 | nie | nie | 0,66 |

In den sechs ungelösten Läufen bleibt die Streuung nach Update 1000 bei höchstens 0,02, der Betrag vor dem tanh
steigt bis 5,3–8,1 (Update 2750–5250) und endet bei 3,6–5,3. In layer_s s5 sinkt er ab Update 2750 von 6,8 auf 2,9;
bei Update 8000 trennt der Encoder die Formen. Bei Update 0 und 250 ist in allen Läufen nichts gesättigt. Die
Wiederholung von layer_s auf den Seeds 0–2 trifft die früheren Endwerte auf vier Stellen (0,8010 / 0,6487 /
0,6561).

**Vergleich mit der Vorhersage.** (1) Verfehlt: hier_s sättigt bei Update 500 und 1000 gar nicht, layer_s s0
bei 500 auch nicht; nur die später ungelösten Läufe (0,58–0,97) und layer_s s5 liegen über 0,6. Der eine vorab
gesehene Lauf war nicht typisch für die gelösten. (2) Getroffen: In allen fünf gelösten Läufen steigt die
Streuung 250–1750 Updates vor der Folgen-Wertung. (3) Getroffen: Streuung höchstens 0,02, Betrag am Ende
3,6–5,3. (4) Getroffen, knapp: gelöst 1,4 und 2,8, ungelöst 3,0 / 3,3 / 5,4. (5) Getroffen, auf vier Stellen.
(6) Knapp: 2 von 6 der layer_s-Familie (einer davon spät und mit Endwert 0,68), hier_s beide.

**Schluss.** (a) Die Reihenfolge ist belegt: Die Sättigung steht bei Update 500–1000, das Lösen beginnt
frühestens bei 2750. Wer bei Update 1000 zu mindestens 0,96 gesättigt ist, bleibt hängen (6 von 6); wer bei
höchstens 0,65 liegt, löst bis Update 4500 (4 von 4); der Lauf dazwischen (0,92) löst spät. Der Ausgang eines
Laufs steht damit nach einem Zwölftel des Trainings fest. (b) Der Unterschied der Bauarten liegt in den ersten
1000 Updates: Die layer_s-Familie treibt den Encoder-Ausgang für alle Vorlagen gleich auf große Werte, hier_s
lässt ihn klein (Betrag 0,3–0,4), bis er die Formen trennt. Das erklärt, warum hier_s nie hängen bleibt.
(c) Die Sättigung ist kein endgültiger Zustand: Der Betrag sinkt in mehreren Läufen langsam wieder, in einem
reicht das zum späten Lösen. Längeres Training würde die Lösequote vermutlich heben; nicht gemessen. (d) Belegt
ist die zeitliche Reihenfolge, nicht die Ursache. Der Eingriff (Encoder-Ausgang ohne tanh) steht aus.
(e) Vermutung, nicht geprüft: Die layer_s-Netze benutzen den Encoder-Ausgang zuerst als Marke für den
Hinweis-Schritt (Vorlage da gegen leer); dafür genügt ein großer konstanter Wert. Dazu passt, dass `blind`
(dort markiert das leere Bild den Hinweis-Schritt) seltener hängen bleibt. (f) Die Läufe sind auf dem Worker
bitgenau wiederholbar; ein Seed ist also eine feste Eigenschaft des Laufs, kein Rauschen der Maschine.

**Belege.** `results/loop_refcurve.jsonl` (11 Läufe mit `ref_curve`).

## 2026-11-16 — Ursachen-Probe: Ohne tanh am Vorlagen-Encoder lösen alle Läufe

**Frage.** Ist die Sättigung des tanh am Ausgang des Vorlagen-Encoders die Ursache der ungelösten Läufe?

**Gemacht.** Modell-Variante `+refl` (wie `+ref` ohne den tanh; gleiche Startgewichte bei gleichem Seed).
Dieselben elf Läufe wie im vorigen Eintrag auf `robot_loop_cue_f32`, 12000 Updates (Worker, Commit 8990e1b);
danach die geschlossene Schleife auf den 1500 Startszenen. Vorhersage vor dem Lauf (wörtlich aus „Laufend /
offen“):

> - Ursachen-Probe: Vorlagen-Encoder ohne tanh (Auftrag Nutzer 2026-11-16). Neue Modell-Variante `+refl`
>   (wie `+ref`, der tanh am Ausgang des Encoders fehlt; gleiche Startgewichte bei gleichem Seed, geprüft). Dieselben
>   elf Läufe wie im vorigen Eintrag auf `robot_loop_cue_f32`, 12000 Updates: layer_s, layer_s_sp4, layer_s_am4,
>   hier_s auf den Seeds 5 und 6, layer_s auf den Seeds 0–2; je Lauf direkter Vergleich mit dem `+ref`-Lauf
>   gleichen Seeds (dort lösten von den neun Läufen der layer_s-Familie drei, einer davon spät). Danach die
>   geschlossene Schleife. Vorab gesehen (lokaler Kurztest, layer_s Seed 5, 300 Updates): Betrag des Ausgangs
>   0,33 bei Update 250 (mit tanh davor 0,3).
>   **Vorhersage vor dem Lauf (2026-11-16):** (1) Ohne tanh lösen mindestens 7 der 9 Läufe der layer_s-Familie
>   (Folgen-Wertung am Ende über 0,67), darunter mindestens 4 der 6, die mit tanh ungelöst blieben. (2) Die
>   gelösten Läufe überschreiten 0,67 vor Update 5000. (3) Die layer_s-Familie treibt den Ausgang weiter früh auf
>   große gemeinsame Werte: mittlerer Betrag bei Update 1000 mindestens 2 in mindestens 6 der 9 Läufe (der Antrieb
>   bleibt, nur die Sackgasse fehlt). (4) hier_s löst beide Läufe, Endwert innerhalb ±0,03 um den `+ref`-Lauf
>   (0,77 und 0,75). (5) Gelöste layer_s- und layer_s_sp4-Läufe enden bei 0,78–0,82 und in der Schleife bei
>   `near` nach 4 Schritten 0,88–0,93.

**Ergebnis.** Je Lauf mit tanh (`+ref`) und ohne (`+refl`): Folgen-Wertung am Ende, erstes Update über 0,67,
mittlerer Betrag des Encoder-Werts bei Update 1000 (mit tanh: vor dem tanh); Schleife `near` nach 4 Schritten.

| | Ende `+ref` → `+refl` | über 0,67 ab `+ref` → `+refl` | Betrag bei 1000 `+ref` → `+refl` | Schleife `+refl` (`+ref`) |
|---|---|---|---|---|
| layer_s s0 | 0,80 → 0,80 | 3250 → 3500 | 1,4 → 0,5 | 0,90 (0,91) |
| layer_s s1 | 0,65 → 0,80 | nie → 3000 | 3,0 → 0,9 | 0,89 (0,32) |
| layer_s s2 | 0,66 → 0,79 | nie → 3750 | 5,4 → 1,6 | 0,87 (0,31) |
| layer_s s5 | 0,68 → 0,79 | 8250 → 3500 | 2,8 → 0,9 | 0,88 |
| layer_s s6 | 0,65 → 0,80 | nie → 2750 | 3,3 → 0,8 | 0,90 |
| layer_s_sp4 s5 | 0,65 → 0,79 | nie → 3250 | 3,3 → 1,5 | 0,88 |
| layer_s_sp4 s6 | 0,81 → 0,80 | 2750 → 2500 | 2,0 → 0,7 | 0,90 |
| layer_s_am4 s5 | 0,65 → 0,76 | nie → 3750 | 4,6 → 1,0 | 0,84 |
| layer_s_am4 s6 | 0,64 → 0,75 | nie → 4750 | 3,3 → 1,2 | 0,82 |
| hier_s s5 | 0,77 → 0,77 | 3500 → 3750 | 0,4 → 0,4 | 0,85 |
| hier_s s6 | 0,75 → 0,75 | 4500 → 4750 | 0,3 → 0,3 | 0,81 |

Falscher Körper in der Schleife: layer_s und layer_s_sp4 0,10–0,12, layer_s_am4 0,15–0,17, hier_s 0,15–0,18.
Am Ende liegt die Streuung des Ausgangs über die Vorlagen bei 0,6–1,5 (mit tanh in gelösten Läufen 0,3–0,5).

**Vergleich mit der Vorhersage.** (1) Getroffen: 9 von 9, alle 6 zuvor ungelösten. (2) Getroffen:
2500–4750. (3) Verfehlt: Der Betrag bei Update 1000 liegt in allen neun Läufen unter 2 (0,5–1,6); ohne tanh
treibt die layer_s-Familie den Ausgang nicht auf große Werte. (4) Getroffen: 0,77 und 0,75, wie mit tanh.
(5) Folgen-Wertung getroffen (0,79–0,80); Schleife 0,87–0,90, ein Lauf knapp unter der Spanne (0,87).

**Schluss.** (a) Die Ursache ist belegt: Bei gleichen Startgewichten und gleichem Seed lösen ohne tanh alle
sechs Läufe, die mit tanh hängen blieben, und zwar so früh wie die anderen (Update 2750–4750). Das Hängenbleiben
war eine Sackgasse des Encoder-Ausgangs, keine Eigenschaft der Gedächtnis-Bauarten. (b) Die großen Werte vor
dem tanh waren selbst eine Folge des tanh: Ohne ihn bleibt der Betrag bei 0,5–1,6. Meine Vermutung aus dem
vorigen Eintrag („der Antrieb zu großen Werten bleibt“) ist in dieser Form widerlegt; naheliegend ist, dass
die Netze einen Ausgang der Größe 1 brauchen und der tanh dafür immer größere Werte verlangt. Nicht geprüft.
(c) Läufe, die schon mit tanh lösten, ändern sich kaum (Endwert ±0,01, Beginn ±250 Updates; hier_s
unverändert). In der Schleife liegt layer_s s0 bei 0,90 gegen 0,91. (d) Die Lösequoten der zwei Einträge davor
(hier_s 16 von 16, layer_s-Familie 10–11 von 16) beschreiben den `+ref`-Eingang, nicht das Gedächtnis. Für den
Vergleich der Gedächtnis-Bauarten müssen `cue` und `blind` mit `+refl` auf den Auswerte-Seeds neu laufen.
(e) Erster Eindruck auf den Abstimm-Seeds (keine Auswertung): layer_s und layer_s_sp4 0,87–0,90,
layer_s_am4 0,82–0,84, hier_s 0,81–0,85 – die Reihenfolge des Einzelschritts. (f) Offen: ob der tanh auch
in den älteren `+ref`-Aufgaben Läufe gekostet hat (dort ist die Vorlage dauernd sichtbar; ein Lauf ohne
Streuung am Encoder wäre aufgefallen als Wert am Boden) und ob vitmem und attnmem von `+refl` profitieren.

**Belege.** `results/loop_refcurve.jsonl` (22 Läufe, je mit `ref_curve`), `results/finds_loop.jsonl` (Zeilen
`robot_loop_cue_f32` mit `+refl`); Netze in `results/checkpoints/robot_loop_cue_f32`.

## 2026-11-17 — Gedächtnis-Bauarten in der Schleife mit einmal gezeigter Vorlage, ohne die Eingangs-Sackgasse

**Frage.** Wie ordnen sich die Netze mit Gedächtnis, wenn der Vorlagen-Eingang nicht mehr hängen bleibt?

**Gemacht.** `robot_loop_cue_f32` und `robot_loop_blind_f32` mit `+refl` (Encoder ohne tanh), sechs Netze mit
Gedächtnis, Seeds 0–2, 12000 Updates (Worker, Commit a2209fd; layer_s auf `cue` aus dem vorigen Eintrag).
Geschlossene Schleife auf den 1500 Startszenen. Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Vergleich der Gedächtnis-Bauarten ohne die Eingangs-Sackgasse (Auftrag Nutzer 2026-11-16):
>   `robot_loop_cue_f32` und `robot_loop_blind_f32` mit `+refl`, sechs Netze mit Gedächtnis (layer_s, hier_s,
>   layer_s_sp4, layer_s_am4, vitmem, attnmem), Auswerte-Seeds 0–2, 12000 Updates (layer_s auf `cue` liegt aus dem
>   vorigen Eintrag schon vor: `near` 0,90 / 0,89 / 0,87). Danach die geschlossene Schleife auf den 1500
>   Startszenen; „gelöst“ = `near` nach 4 Schritten über 0,6.
>   **Vorhersage vor dem Lauf (2026-11-16):** (1) Alle 24 Läufe der vier Gitter-Netze sind gelöst. (2) `near` nach
>   4 Schritten, Mittel über Seeds, in beiden Aufgaben: layer_s und layer_s_sp4 0,87–0,92, layer_s_am4 0,80–0,87,
>   hier_s 0,80–0,87. (3) layer_s_sp4 liegt innerhalb ±0,02 um layer_s, layer_s_am4 mindestens 0,03 darunter: Die
>   Gedächtnis-Varianten bringen keinen Vorteil. (4) Je Gitter-Netz unterscheiden sich `cue` und `blind` im Mittel
>   um höchstens 0,03. (5) vitmem und attnmem lösen weiter nicht alle Läufe (ihr Scheitern in `blind` lag nicht
>   am Encoder): vitmem höchstens 4 von 6, attnmem mindestens 4 von 6; gelöste Läufe 0,60–0,78.

**Ergebnis.** `near` nach 4 Schritten je Seed (0 / 1 / 2) und Mittel; in Klammern das Mittel mit `+ref` (tanh)
auf denselben Seeds.

| | `cue` | Mittel | `blind` | Mittel | `near` nach Schritt 1 (`cue` / `blind`) |
|---|---|---|---|---|---|
| layer_s | 0,90 / 0,89 / 0,87 | 0,89 (0,51) | 0,90 / 0,92 / 0,89 | 0,91 (0,72) | 0,85 / 0,86 |
| layer_s_sp4 | 0,85 / 0,87 / 0,92 | 0,88 (0,52) | 0,89 / 0,92 / 0,92 | 0,91 (0,89) | 0,84 / 0,87 |
| hier_s | 0,86 / 0,86 / 0,87 | 0,86 (0,87) | 0,85 / 0,85 / 0,87 | 0,86 (0,85) | 0,81 / 0,79 |
| layer_s_am4 | 0,85 / 0,78 / 0,81 | 0,81 (0,55) | 0,84 / 0,87 / 0,84 | 0,85 (0,83) | 0,76 / 0,79 |
| attnmem | 0,69 / 0,67 / 0,67 | 0,68 (0,44) | 0,76 / 0,72 / 0,68 | 0,72 (0,73) | 0,53 / 0,57 |
| vitmem | 0,70 / 0,40 / 0,48 | 0,53 (0,45) | 0,64 / 0,57 / 0,74 | 0,65 (0,60) | 0,37 / 0,49 |
| cnn, vit (ohne Gedächtnis, `+ref`) | | 0,32–0,33 | | 0,32–0,33 | 0,20 |

Exakt nach 4 Schritten: layer_s 0,71 / 0,73, layer_s_sp4 0,70 / 0,72, hier_s 0,67 / 0,67, layer_s_am4 0,63 /
0,65, attnmem 0,51 / 0,55, vitmem 0,40 / 0,50. Falscher Körper (Mittel über Seeds): layer_s und layer_s_sp4 0,09–0,12, hier_s
0,13–0,14, layer_s_am4 0,15–0,18, attnmem 0,26–0,30, vitmem 0,33–0,44. Zum Vergleich die Schleife mit dauernd
sichtbarer Vorlage (`robot_loop_f32`, `+ref`): layer_s 0,93, layer_s_sp4 0,94, layer_s_am4 0,90, hier_s 0,89,
vitmem 0,82, attnmem 0,76.

**Vergleich mit der Vorhersage.** (1) Getroffen: 24 von 24. (2) Getroffen: layer_s 0,89 / 0,91, layer_s_sp4
0,88 / 0,91, layer_s_am4 0,81 / 0,85, hier_s 0,86 / 0,86. (3) Getroffen: layer_s_sp4 −0,01 / 0,00, layer_s_am4
−0,08 / −0,06. (4) Für drei Netze getroffen (0,01–0,03), layer_s_am4 0,04. (5) Getroffen: vitmem 3 von 6,
attnmem 6 von 6, gelöste Läufe 0,64–0,76.

**Schluss.** (a) Reihenfolge der Bauarten in der Aufgabe, die Gedächtnis braucht: layer_s = layer_s_sp4
(0,88–0,91) vor hier_s (0,86) und layer_s_am4 (0,81–0,85), dann attnmem (0,68–0,72), dann vitmem (0,53–0,65);
ohne Gedächtnis 0,32–0,33. (b) Das ist die Reihenfolge des ersten Schritts: Die Abstände stehen schon nach
Schritt 1 fest; über die Schritte 2–4 gewinnen die Gitter-Netze 0,04–0,06, attnmem und vitmem 0,15. Die Aufgabe misst bei den Gitter-Netzen vor allem,
wie gut die Vorlage über EINEN Schritt in die Suche eingeht; das Behalten über vier Schritte trennt sie nicht.
(c) Preis des Merkens gegenüber dauernd sichtbarer Vorlage: Gitter-Netze 0,02–0,09 (layer_s 0,02–0,04,
hier_s 0,03, layer_s_am4 0,05–0,09), attnmem 0,04–0,08, vitmem 0,17–0,29 (Vergleich über verschiedene
Encoder-Varianten, daher grob). vitmem ist das einzige Netz, dem das Merken selbst deutlich schadet; es löst
auch mit `+refl` nur 3 von 6 Läufen. (d) layer_s_sp4 und layer_s_am4 bringen gegenüber layer_s keinen
Vorteil; am4 ist 0,06–0,08 schlechter. Für diese Aufgabe genügt das Gedächtnis von layer_s. (e) `+refl`
schadet nirgends: hier_s und attnmem `blind` bleiben gleich (±0,01), alle anderen gewinnen. attnmem löst in
`cue` jetzt 3 statt 1 von 3 Läufen – auch dort hing der Encoder. (f) Der falsche Körper bleibt die Fehlerart:
im Mittel 0,09–0,12 bei den besten Netzen, und die Schleife verlässt ihn kaum (`near` steigt bei den
Gitter-Netzen von Schritt 1 zu 4 nur um 0,04–0,06). (g) Um Gedächtnis-Bauarten zu trennen, ist die Aufgabe für die Gitter-Netze zu leicht: ein Inhalt,
vier Schritte. Schwerere Stufen wären längere Läufe oder mehr als ein zu behaltender Inhalt.

**Belege.** `results/finds_loop.jsonl` (Zeilen `robot_loop_cue_f32`, `robot_loop_blind_f32` mit `+refl`),
`results/loop_refcurve.jsonl`; Netze in `results/checkpoints/robot_loop_cue_f32` und `robot_loop_blind_f32`.

## 2026-11-17 — Zwei Ziele nacheinander: die Gedächtnis-Bauarten trennen sich

**Frage.** Trennen sich die Gedächtnis-Bauarten, wenn zwei Inhalte (die Formen von A und B) in fester
Reihenfolge behalten werden müssen, B über fünf Schritte?

**Gemacht.** `robot_loop_two_f32` (neu, `scripts/make_loop_set.py --two`), sechs Netze mit Gedächtnis, `+refl+rez3`,
Seeds 0–2, 12000 Updates (Worker, Commit e60843c). Geschlossene Schleife auf den 1500 Startszenen mit allen 6
geordneten Paaren je Szene (`scripts/finds_loop_eval.py --task robot_loop_two_f32`). Vorhersage vor dem Lauf
(wörtlich aus „Laufend / offen“):

> - Schwerere Gedächtnis-Stufe: zwei Ziele nacheinander (Auftrag Nutzer 2026-11-17; ab jetzt `+refl` als
>   Standard für Vorlagen-Aufgaben). Aufgabe `robot_loop_two_f32` (`scripts/make_loop_set.py --two`): zwei
>   Hinweis-Schritte mit den Vorlagen von A und B (Bild leer), dann ein Blicklauf mit 6 Bildern ohne Vorlage; an
>   den ersten 3 ist der Schritt zu A richtig, an den letzten 3 der zu B. Der Lehrer wie zuvor, er hält B im
>   Blickfeld, solange er A ansteuert (Paare, bei denen das nicht geht, fallen weg: 4 %). 30736 Trainingsfolgen
>   (2 geordnete Paare je Szene), Test 8615. Sechs Netze mit Gedächtnis, `+refl+rez3`, Seeds 0–2, 12000 Updates.
>   Schleife auf den 1500 Startszenen, alle 6 geordneten Paare je Szene: A nach 3 Schritten (`near_a`), B nach 6
>   Schritten, beide (`near_both`). Orakel: 1,00 / 1,00 / 1,00. Wer immer „bleib“ sagt, ist auf den Folgen in etwa
>   0,33 der Bilder exakt.
>   **Vorhersage vor dem Lauf (2026-11-17):** (1) Alle 12 Läufe von layer_s, layer_s_sp4, hier_s und layer_s_am4
>   lösen A (`near_a` über 0,6). (2) A nach 3 Schritten liegt je Netz höchstens 0,05 unter dem Wert nach 4 Schritten
>   in `blind` mit `+refl` (layer_s 0,91, layer_s_sp4 0,91, hier_s 0,86, layer_s_am4 0,85). (3) B nach 6 Schritten
>   ist die schwere Hälfte: layer_s 0,60–0,85, im Mittel mindestens 0,05 unter A; `near_both` bei layer_s
>   0,55–0,80. (4) Erstmals trennen sich die Gitter-Varianten: Bei B liegen layer_s_sp4 oder layer_s_am4 mindestens
>   0,05 über oder unter layer_s (Richtung offen). (5) Mindestens ein Lauf der Gitter-Netze landet bei B am
>   Boden (B ungefähr Zufall unter den zwei übrigen Körpern: `near` bei B höchstens 0,5), während A gelöst ist.
>   (6) vitmem und attnmem: `near_both` höchstens 0,45.

**Ergebnis.** A = `near` gegen A nach 3 Schritten (`near_a`), B = `near` gegen B nach 6 Schritten, beide =
`near_both`; je Seed 0 / 1 / 2 und Mittel. Letzte Spalte: `near` nach Schritt 1, in Klammern derselbe Wert in
`blind` mit einem Ziel (`+refl`, Eintrag davor).

| | A | Mittel | B | Mittel | beide | Mittel | Schritt 1 (ein Ziel) |
|---|---|---|---|---|---|---|---|
| layer_s | 0,87 / 0,85 / 0,86 | 0,86 | 0,80 / 0,77 / 0,80 | 0,79 | 0,73 / 0,70 / 0,73 | 0,72 | 0,81 (0,86) |
| layer_s_sp4 | 0,85 / 0,86 / 0,85 | 0,85 | 0,78 / 0,81 / 0,79 | 0,79 | 0,71 / 0,73 / 0,71 | 0,72 | 0,80 (0,87) |
| hier_s | 0,79 / 0,75 / 0,77 | 0,77 | 0,67 / 0,63 / 0,66 | 0,65 | 0,57 / 0,52 / 0,55 | 0,55 | 0,68 (0,79) |
| layer_s_am4 | 0,76 / 0,79 / 0,75 | 0,77 | 0,65 / 0,70 / 0,66 | 0,67 | 0,54 / 0,61 / 0,56 | 0,57 | 0,69 (0,79) |
| attnmem | 0,32 / 0,60 / 0,38 | 0,43 | 0,31 / 0,60 / 0,36 | 0,43 | 0,15 / 0,42 / 0,19 | 0,25 | 0,28 (0,57) |
| vitmem | 0,58 / 0,35 / 0,32 | 0,42 | 0,58 / 0,32 / 0,30 | 0,40 | 0,40 / 0,16 / 0,14 | 0,23 | 0,26 (0,49) |
| Orakel | | 1,00 | | 1,00 | | 1,00 | 0,99 |

Der Wechsel ist der schwächste Schritt: `near` gegen B nach Schritt 4 (dem ersten Schritt zu B) layer_s und
layer_s_sp4 0,52–0,53, layer_s_am4 0,39, hier_s 0,36, attnmem und vitmem 0,20–0,22 (Orakel 0,85: B liegt
nicht immer in Reichweite eines Schritts). Falscher Körper am Ende: layer_s und layer_s_sp4 0,20, hier_s und
layer_s_am4 0,32, attnmem und vitmem 0,55–0,57; bei A (nach 3 Schritten) 0,13–0,14 / 0,22–0,23 / 0,54–0,56.
Zufall unter drei Körpern ist `near` 0,33; vier der sechs Läufe von attnmem und vitmem liegen dort (0,30–0,38).
Streuung des Encoder-Ausgangs über die Vorlagen am Ende: Gitter-Netze 0,6–1,4, attnmem und vitmem 0,07–0,16
(mit einem Ziel 0,16–0,47).

**Vergleich mit der Vorhersage.** (1) Getroffen: 12 von 12 (0,75–0,87). (2) Für layer_s knapp getroffen (−0,05),
sonst verfehlt: layer_s_sp4 −0,06, layer_s_am4 −0,08, hier_s −0,09. Das zweite Ziel kostet schon bei A mehr als
erwartet. (3) Getroffen: B layer_s 0,79, 0,07 unter A; `near_both` 0,72. (4) Getroffen, aber nur durch
layer_s_am4 (−0,12); layer_s_sp4 liegt gleichauf (0,79). (5) Verfehlt: Kein Gitter-Lauf fällt bei B ab, der
schwächste liegt bei 0,63 (hier_s Seed 1). (6) Getroffen: attnmem 0,25, vitmem 0,23.

**Schluss.** (a) Die Stufe trennt die Bauarten deutlich stärker als die mit einem Ziel: `near_both` layer_s =
layer_s_sp4 0,72 > layer_s_am4 0,57 ≈ hier_s 0,55 >> attnmem 0,25 ≈ vitmem 0,23. Mit einem Ziel lagen die vier
Gitter-Netze innerhalb von 0,06. (b) Die Gitter-Netze behalten zwei Formen in Reihenfolge; keiner der 12 Läufe
scheitert an B. Der Abfall verteilt sich: Schon A nach Schritt 1 ist 0,05–0,11 schwächer als mit einem Ziel
(ein zweiter Inhalt stört den ersten), B verliert gegenüber A weitere 0,06–0,12. (c) Die Inhaltsadressierung
(layer_s_am4), gebaut für mehrere gleichzeitige Inhalte, hilft hier nicht; sie liegt 0,15 unter layer_s. Auch
der Notizblock (layer_s_sp4) bringt nichts. Die Rekurrenz von layer_s genügt für zwei Formen. hier_s fällt
gegenüber einem Ziel am stärksten zurück (Abstand zu layer_s 0,05 → 0,17). (d) attnmem und vitmem scheitern in
vier von sechs Läufen ganz (Zufall), die anderen zwei erreichen 0,58–0,60. Ihr Encoder-Ausgang unterscheidet die
Vorlagen kaum (Streuung 0,07–0,16); ob das Ursache oder Folge ist, ist nicht geprüft. (e) Die verbleibende
Fehlerart ist wie bisher der falsche Körper; ob der B-Fehler am Ende „bei A geblieben“ oder „zum dritten
Körper“ ist, unterscheidet die Auswertung noch nicht. (f) Prognose-Bezug: Die Reihenfolge mit einem Ziel (layer_s
≈ sp4 > hier_s ≈ am4 > attnmem > vitmem) sagt die mit zwei Zielen richtig vorher, die Abstände aber nicht.

**Belege.** `results/finds_loop.jsonl` (Zeilen `robot_loop_two_f32`), `results/loop_refcurve.jsonl` (18 Läufe mit
`ref_curve`); Netze in `results/checkpoints/robot_loop_two_f32`.

## 2026-11-17 — Zwei Ziele: Woraus die Fehler bestehen

**Frage.** Wenn ein Netz B verfehlt: Ist es bei A geblieben (der Wechsel misslingt) oder zum dritten Körper C
gegangen (die Form von B ist verwechselt oder vergessen)?

**Gemacht.** Reine Auswertung der 18 Netze aus dem Eintrag davor. `scripts/finds_loop_eval.py` ordnet jeden
Lauf zur Halbzeit (nach 3 Schritten) und am Ende (nach 6) ein: nahe dem Ziel, nahe dem anderen Ziel, nahe C, bei
keinem, aus dem Bild (in dieser Rangfolge; „nahe“ = höchstens eine Zelle). Dazu das Ende nur für Läufe, die A zur
Halbzeit erreicht haben. 1500 Startszenen, alle 6 geordneten Paare (Commit 2f9f203). Vorhersage vor dem Lauf
(wörtlich aus „Laufend / offen“):

> - B-Fehler aufteilen (Auftrag Nutzer 2026-11-17), reine Auswertung der Netze aus dem Eintrag davor:
>   `finds_loop_eval.py` ordnet jeden Lauf zur Halbzeit und am Ende ein: nahe A / nahe B / nahe dem dritten Körper C
>   / bei keinem / aus dem Bild; zusätzlich das Ende nur für Läufe, die A gelöst haben. Vor dem vollen Lauf
>   gesehen: ein Probelauf auf 50 Szenen mit layer_s Seed 0 (Ende: B 0,78, bei A 0,05, C 0,15; zur Halbzeit
>   „schon bei B“ 0,05; bei gelöstem A am Ende C 0,16, bei A 0,00).
>   **Vorhersage vor dem Lauf (2026-11-17, für die übrigen Netze):** (1) Bei allen vier Gitter-Netzen ist C am Ende
>   der größte Fehler-Anteil, „bei A geblieben“ höchstens 0,07. (2) Bei gelöstem A ist „bei A geblieben“ bei allen
>   Gitter-Netzen höchstens 0,02: Der Wechsel selbst gelingt, verwechselt wird die Form. (3) Vertauschte
>   Reihenfolge (zur Halbzeit schon bei B) liegt bei den Gitter-Netzen bei 0,03–0,10. (4) attnmem und vitmem: die
>   Fehler verteilen sich ungefähr gleich auf A und C (je 0,20–0,35), sie unterscheiden die Formen kaum.

**Ergebnis.** Anteile aller Läufe, Mittel über die Seeds 0–2 (die Seeds streuen bei den Gitter-Netzen um
höchstens 0,03).

| | Halbzeit: A / schon B / C / keiner | Ende: B / A / C / keiner | Ende bei gelöstem A: B / A / C / keiner |
|---|---|---|---|
| layer_s | 0,86 / 0,05 / 0,07 / 0,02 | 0,79 / 0,05 / 0,13 / 0,03 | 0,83 / 0,00 / 0,14 / 0,03 |
| layer_s_sp4 | 0,85 / 0,05 / 0,08 / 0,02 | 0,79 / 0,05 / 0,13 / 0,03 | 0,84 / 0,00 / 0,13 / 0,02 |
| hier_s | 0,77 / 0,08 / 0,12 / 0,03 | 0,65 / 0,08 / 0,20 / 0,06 | 0,72 / 0,01 / 0,22 / 0,05 |
| layer_s_am4 | 0,77 / 0,09 / 0,12 / 0,03 | 0,67 / 0,09 / 0,19 / 0,04 | 0,74 / 0,01 / 0,21 / 0,04 |
| attnmem | 0,43 / 0,23 / 0,26 / 0,08 | 0,43 / 0,23 / 0,27 / 0,07 | 0,55 / 0,02 / 0,38 / 0,06 |
| vitmem | 0,42 / 0,26 / 0,27 / 0,05 | 0,40 / 0,25 / 0,28 / 0,07 | 0,53 / 0,01 / 0,39 / 0,07 |

Aus dem Bild läuft kein Netz (höchstens 0,0002). In den Läufen von attnmem und vitmem, die bei Zufall liegen
(attnmem Seeds 0 und 2, vitmem Seeds 1 und 2), teilen sich die Läufe mit gelöstem A am Ende fast genau hälftig
auf B und C (0,45–0,50 / 0,42–0,46); bei A bleiben dort 0,01–0,02.

**Vergleich mit der Vorhersage.** (1) Teilweise getroffen: C ist bei allen vier Gitter-Netzen der größte
Fehler-Anteil (0,13–0,20). „Am Ende bei A“ liegt aber bei hier_s (0,08) und layer_s_am4 (0,09) über 0,07; nur
layer_s und layer_s_sp4 (0,05) halten die Grenze. (2) Getroffen: 0,00–0,01. (3) Getroffen: 0,05–0,09.
(4) Getroffen: A 0,23–0,25, C 0,27–0,28; die Deutung („unterscheiden die Formen kaum“) gilt, aber der A-Anteil
ist kein Hängenbleiben, siehe (b).

**Schluss.** (a) Der Wechsel von A zu B gelingt immer: Wer A erreicht hat, bleibt dort in höchstens 2 % der
Läufe, bei allen sechs Netzen. Zähler und Umschalten sind gelernt; die Fehler liegen bei den Formen.
(b) „Am Ende bei A“ entspricht in jedem Netz fast genau „zur Halbzeit schon bei B“ (0,05 / 0,05 bis 0,25 /
0,26), und bei gelöstem A kommt es nicht vor. Das passt zu vertauschter Reihenfolge: zuerst B, dann A, also beide
Formen behalten, nur die Reihenfolge verwechselt. Je Lauf verknüpft habe ich das nicht. (c) Der Hauptfehler der
Gitter-Netze ist C: zur Halbzeit 0,07–0,12 und am Ende bei gelöstem A 0,13–0,22. Die Form von B wird im Lauf
öfter verwechselt oder vergessen als die von A (C-Anteil am Ende etwa doppelt so hoch). Die Fehler bestehen also
aus Reihenfolge (0,05–0,09) und Form (0,13–0,20 am Ende); hier_s und layer_s_am4 verlieren gegenüber layer_s in
beiden. (d) attnmem und vitmem in den Läufen bei Zufall: Sie verlassen A sicher und wählen dann blind zwischen
B und C. Sie behalten also „wo ich war, gehe ich nicht wieder hin“ und die Zeit des Wechsels, aber keine Form.
Das passt zur kaum streuenden Encoder-Ausgabe (Eintrag davor) und spricht dafür, dass bei ihnen die Vorlage
nicht ins Gedächtnis kommt, nicht dass das Gedächtnis fehlt. Geprüft ist das nicht. (e) Für die nächste Stufe
heißt das: Mehr Formen zum Behalten (drei Ziele) trifft die Schwachstelle direkt; längere Läufe allein prüfen
eher den Zähler, der schon trägt.

**Belege.** `results/finds_loop.jsonl` (Zeilen `robot_loop_two_f32` mit `split_half`, `split_end`,
`split_end_a_ok`; die übrigen Werte dieser Zeilen gleichen den Zeilen des Eintrags davor, die Schleife ist
deterministisch).

## 2026-11-18 — Drei Ziele nacheinander: die Stufe ist zu steil für 12000 Updates

**Frage.** Hält die Reihenfolge der Gedächtnis-Bauarten aus zwei Zielen bei drei Zielen, wenn das letzte Ziel
nicht per Ausschluss zu finden ist (Folgen A, B, A)? Trennt die Form-Erinnerung die Netze noch deutlicher?

**Gemacht.** Aufgabe `robot_loop_three_f32`, sechs Netze `+refl+rez3` (die Gitter-Netze mit `+cell`), Seeds 0–2,
12000 Updates auf dem Worker (Job `20261117-220541-three_r2`, Commit 8a9bb27, gut 8 h). Schleife mit
`scripts/finds_loop_eval.py --task robot_loop_three_f32` auf den 1500 Startszenen, alle 12 Folgen je Szene,
9 Schritte. Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Drei Ziele nacheinander (Auftrag Nutzer 2026-11-17): Aufgabe `robot_loop_three_f32`
>   (`scripts/make_loop_set.py --goals 3`): drei Hinweis-Schritte mit drei Vorlagen (Bild leer), dann 9 Bilder
>   eines Blicklaufs ohne Vorlage, je 3 Schritte zum ersten, zweiten, dritten Ziel. Die Ziele sind jede Folge der
>   drei Körper ohne direkte Wiederholung: A, B, C oder A, B, A (12 je Szene). Die Folgen mit Rückkehr sind nötig,
>   weil sonst das dritte Ziel per Ausschluss („wo ich noch nicht war“) ohne Form zu finden wäre; genau das tun
>   attnmem und vitmem auf zwei Zielen. Der Lehrer hält alle noch kommenden Ziele im Blickfeld (Folgen, bei denen
>   das nicht geht, fallen weg: 11 %). 28750 Trainingsfolgen (2 je Szene), Test 16201. Sechs Netze wie bei zwei
>   Zielen, `+refl+rez3`, Seeds 0–2, 12000 Updates. Schleife auf den 1500 Startszenen, alle 12 Folgen je Szene;
>   gemessen je Ziel am Ende seiner Schritte (`near_goal`), alle drei (`near_all`), getrennt nach A, B, C und
>   A, B, A; Fehler-Aufteilung je Ziel. Orakel 1,00 überall. Zufall ohne jede Form, aber mit Wissen um den
>   Wechsel: A 1/3, B 1/2, drittes Ziel 1/2, alle drei etwa 0,08.
>   **Vorhersage vor dem Lauf (2026-11-17):** (1) layer_s: `near_goal` A 0,78–0,86, B 0,68–0,80, drittes Ziel
>   0,60–0,78; `near_all` 0,40–0,62. (2) Reihenfolge wie bei zwei Zielen: layer_s und layer_s_sp4 innerhalb
>   ±0,03 bei `near_all`, hier_s und layer_s_am4 mindestens 0,08 darunter. (3) attnmem und vitmem: `near_all`
>   höchstens 0,20. (4) Bei den Gitter-Netzen ist das dritte Ziel bei gelöstem A und B in den Folgen A, B, A um
>   mindestens 0,03 leichter als in A, B, C (die Form von A kam zweimal). (5) Kein Gitter-Lauf bricht ein: In
>   allen 12 liegt das dritte Ziel bei `near` mindestens 0,5.

**Ergebnis.** `near_goal` = nahe dem jeweiligen Ziel am Ende seiner 3 Schritte; Mittel über die Seeds 0–2, dazu
`near_all` je Seed. Rechts: das dritte Ziel nur in Läufen mit A und B nahe, getrennt nach Folge (A, B, C: nahe C /
zurück zu einem früheren Ziel; A, B, A: nahe A / zum Körper, der kein Ziel ist).

| | A | B | drittes | `near_all` (Seeds 0 / 1 / 2) | A, B, C: C / früher | A, B, A: A / kein Ziel |
|---|---|---|---|---|---|---|
| layer_s | 0,81 | 0,65 | 0,60 | 0,44 (0,54 / 0,59 / 0,18) | 0,69 / 0,29 | 0,75 / 0,22 |
| layer_s_sp4 | 0,77 | 0,66 | 0,61 | 0,44 (0,52 / 0,61 / 0,19) | 0,71 / 0,27 | 0,79 / 0,19 |
| hier_s | 0,63 | 0,40 | 0,35 | 0,14 (0,14 / 0,13 / 0,15) | 0,38 / 0,58 | 0,57 / 0,38 |
| layer_s_am4 | 0,56 | 0,45 | 0,42 | 0,19 (0,14 / 0,35 / 0,08) | 0,48 / 0,49 | 0,64 / 0,32 |
| attnmem | 0,49 | 0,50 | 0,52 | 0,25 (0,07 / 0,32 / 0,37) | 0,67 / 0,30 | 0,75 / 0,22 |
| vitmem | 0,52 | 0,52 | 0,53 | 0,28 (0,45 / 0,07 / 0,32) | 0,67 / 0,30 | 0,76 / 0,21 |

Orakel 1,00 überall, Zufall bei `near_all` etwa 0,08. Aus dem Bild läuft kein Netz. Bei gelöstem A bleibt am
Ende von B kein Netz bei A (0,00–0,01), und in den Folgen A, B, A bleibt am Ende kein Netz bei B (0,00–0,01):
Das Verlassen des eben erreichten Körpers sitzt überall. Die Trainings-Werte (`final`) folgen der Schleife:
layer_s und sp4 Seeds 0/1 0,69–0,71, Seed 2 0,62; ihre Kurven steigen bei Seeds 0/1 zwischen 6000 und 9000
Updates von etwa 0,60 auf 0,70, Seed 2 bleibt bei 0,62 stehen.

**Vergleich mit der Vorhersage.** (1) Teilweise getroffen: A 0,81, drittes Ziel 0,60 (gerade an der unteren
Grenze), `near_all` 0,44 liegen im Bereich; B 0,65 liegt unter 0,68. Beides zieht Seed 2 herunter (B 0,44,
drittes 0,36; Seeds 0/1: B 0,73–0,77, drittes 0,69–0,75, `near_all` 0,54–0,59). (2) Getroffen: layer_s und sp4
beide 0,44; hier_s 0,14 und am4 0,19 liegen 0,25–0,30 darunter. (3) Nicht getroffen: attnmem 0,25 und vitmem
0,28 liegen über 0,20. Je zwei ihrer drei Seeds lernen die Aufgabe (0,32–0,45), je einer bleibt bei Zufall
(0,07). (4) Getroffen bei allen vier Gitter-Netzen: A, B, A ist um 0,06 (layer_s), 0,08 (sp4), 0,16 (am4) und
0,19 (hier_s) leichter; die Deutung stimmt aber nur zum Teil, siehe (c). (5) Nicht getroffen: Das dritte Ziel
liegt in 7 von 12 Gitter-Läufen unter 0,5 (hier_s alle drei 0,34–0,35, am4 Seeds 0 und 2, layer_s und sp4
Seed 2 0,36–0,37).

**Schluss.** (a) Die Reihenfolge aus zwei Zielen hält im Mittel (layer_s = sp4 > am4 ≈ hier_s), die Abstände
wachsen: hier_s fällt von 0,55 (zwei Ziele) auf 0,14, layer_s von 0,72 auf 0,44. (b) Die Stufe liegt für
12000 Updates an der Lernbarkeits-Kante: Bei zwei Zielen streuten die Gitter-Netze um höchstens 0,03, jetzt
layer_s und sp4 von 0,18 bis 0,61. Seed 2 bricht bei beiden gleich ein, und zwar in einem Muster: A gelingt
(0,71–0,77), B und das dritte Ziel fallen nahe Zufall. Die stehenbleibende Trainingskurve passt zu „den Sprung
noch nicht gemacht“, nicht zu „kann es nicht“; geprüft ist das nicht. (c) hier_s und am4 haben eine Neigung
zurück zum ersten Ziel: In A, B, C gehen sie in 0,49–0,58 der Läufe zu A zurück, liegen beim dritten Ziel also
bei oder unter Zufall (0,38–0,48 gegen 0,5). Ihr Vorteil in A, B, A ist diese Neigung, nicht eine bessere
Form-Erinnerung. Bei layer_s und sp4 ist der Unterschied klein (0,06–0,08); dort trägt die Form. (d) attnmem und
vitmem zeigen ein anderes Bild als die Gitter-Netze: Sie verlieren über die drei Ziele nichts (je Ziel 0,49–0,53),
ihr Problem ist schon das erste Ziel, und je Seed lernen sie die Aufgabe ganz oder gar nicht. In ihren guten
Seeds liegen sie mit 0,32–0,45 über layer_s Seed 2 und über hier_s. Bei gelöstem A und B finden sie das
dritte Ziel so gut wie layer_s (0,67–0,76). Die Bauarten unterscheiden sich also darin, ob sie lernen (Seeds),
nicht darin, was sie behalten, sobald sie gelernt haben. Mit drei Seeds ist das ein Hinweis, kein Befund.
(e) Prognose-Bezug: Zwei Ziele sagen die Reihenfolge bei drei Zielen richtig voraus, die Zuverlässigkeit
je Seed aber nicht. Für eine Prognose an den Roboter ist die Streuung je Seed hier die wichtigere Größe.
(f) Offen und naheliegend: dieselbe Stufe mit 24000 Updates (nur layer_s und sp4, Seeds 0–2), um (b) zu
prüfen; nicht gestartet.

**Belege.** `results/finds_loop.jsonl` (Zeilen `robot_loop_three_f32` mit `near_goal`, `near_all`,
`near_all_new`/`_ret`, `split`, `split_prev_ok`, `split_last_new`/`_ret`), `results/loop_refcurve.jsonl`
(18 Läufe `robot_loop_three_f32:12000` mit Kurven); Netze in `results/checkpoints/robot_loop_three_f32`.

## 2026-11-18 — Drei Ziele mit 24000 Updates: sp4 wird verlässlich, layer_s nicht

**Frage.** Hatte Seed 2 von layer_s und layer_s_sp4 bei drei Zielen mit 12000 Updates den Sprung nur noch nicht
gemacht? Wird die Stufe mit doppelt so vielen Updates verlässlich?

**Gemacht.** Dieselbe Aufgabe `robot_loop_three_f32`, layer_s und layer_s_sp4 (`+cell+refl+rez3`), Seeds 0–2,
24000 Updates (Job `20261118-060635-three24k`, Commit 5ad8ba8). Das ist keine Fortsetzung der 12000er-Läufe:
Warm-up und Kosinus-Abfall der Lernrate richten sich nach der Gesamtzahl der Updates, jeder Seed nimmt also einen
eigenen Weg. Schleife wie zuvor (`finds_loop_eval.py --ckpt robot_loop_three_f32_24k`), 1500 Szenen, 12 Folgen.
Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Drei Ziele mit 24000 Updates (Auftrag Nutzer 2026-11-18): dieselbe Aufgabe `robot_loop_three_f32` wie im
>   Eintrag davor, nur layer_s und layer_s_sp4 (`+cell+refl+rez3`), Seeds 0–2, 24000 statt 12000 Updates,
>   Checkpoints unter `robot_loop_three_f32_24k` (`finds_loop_eval.py --ckpt`). Prüft, ob Seed 2 bei 12000 Updates
>   den Sprung (Trainingswert 0,62 → 0,70) nur noch nicht gemacht hatte. Schleife wie zuvor, 1500 Szenen, 12 Folgen.
>   **Vorhersage vor dem Lauf (2026-11-18):** (1) Seed 2 macht den Sprung bei beiden Netzen: `near_all` ≥ 0,45,
>   Trainingswert `final` ≥ 0,68. (2) Seeds 0 und 1 gewinnen höchstens wenig: `near_all` je Lauf zwischen dem
>   12000er-Wert −0,02 und +0,08. (3) Damit streuen die drei Seeds je Netz um höchstens 0,10 bei `near_all`,
>   Mittel 0,52–0,65. (4) layer_s und sp4 bleiben innerhalb ±0,04 im Mittel. (5) Beim dritten Ziel in A, B, C
>   (bei gelöstem A und B) bleibt „zurück zu einem früheren Ziel“ der Hauptfehler, 0,15–0,28.

**Ergebnis.** `near_goal` je Ziel und `near_all` je Seed, in Klammern der Wert mit 12000 Updates; rechts der
Trainingswert `final`.

| | Seed | A | B | drittes | `near_all` (12000) | `final` (12000) |
|---|---|---|---|---|---|---|
| layer_s | 0 | 0,90 | 0,84 | 0,83 | 0,72 (0,54) | 0,74 (0,69) |
| layer_s | 1 | 0,88 | 0,47 | 0,37 | 0,21 (0,59) | 0,65 (0,71) |
| layer_s | 2 | 0,87 | 0,80 | 0,77 | 0,64 (0,18) | 0,72 (0,62) |
| layer_s_sp4 | 0 | 0,89 | 0,84 | 0,83 | 0,71 (0,52) | 0,74 (0,69) |
| layer_s_sp4 | 1 | 0,91 | 0,86 | 0,86 | 0,75 (0,61) | 0,75 (0,71) |
| layer_s_sp4 | 2 | 0,89 | 0,86 | 0,85 | 0,73 (0,19) | 0,75 (0,62) |

Mittel `near_all`: layer_s 0,52 (12000: 0,44), sp4 0,73 (0,44). Drittes Ziel in A, B, C bei gelöstem A und B:
layer_s 0,73, zurück zu einem früheren Ziel 0,26 (Seed 1 allein 0,56, Seeds 0/2 0,08–0,12); sp4 0,91 / 0,07.
In A, B, A: layer_s 0,78 / 0,20 zum Körper ohne Ziel, sp4 0,93 / 0,06. Der eingebrochene Lauf (layer_s Seed 1)
zeigt dasselbe Muster wie Seed 2 bei 12000: A gelingt (0,88), B und das dritte Ziel nahe Zufall, die
Trainingskurve bleibt ab etwa 11000 Updates bei 0,63–0,65 stehen.

**Vergleich mit der Vorhersage.** (1) Getroffen: Seed 2 macht bei beiden den Sprung (`near_all` 0,64 / 0,73,
`final` 0,72 / 0,75). (2) Nicht getroffen: Die Seeds 0 und 1 gewinnen viel mehr als +0,08 (sp4 +0,14 bis +0,19,
layer_s Seed 0 +0,19), und layer_s Seed 1 fällt um 0,38. (3) Nicht getroffen: sp4 streut nur um 0,04, liegt mit
0,73 aber über 0,52–0,65; layer_s liegt mit 0,52 im Bereich, streut aber um 0,51. (4) Nicht getroffen: sp4 liegt
0,21 über layer_s. (5) Teilweise: Bei layer_s ist „zurück zu einem früheren Ziel“ mit 0,26 der Hauptfehler im
Bereich (getragen von Seed 1), bei sp4 bleibt es der Hauptfehler, liegt mit 0,07 aber unter 0,15.

**Schluss.** (a) Die Deutung aus dem Eintrag davor („Seed 2 hatte den Sprung nur noch nicht gemacht“) war
zu eng. Mit mehr Updates lernen alle Läufe mehr, aber ob ein Lauf den Sprung schafft, ist bei layer_s Glückssache
je Trainingsweg: Seed 1 schaffte ihn mit 12000 und verfehlt ihn mit 24000, Seed 2 umgekehrt. Bei layer_s steht es
mit beiden Längen 2 von 3 Läufen gelöst. (b) layer_s_sp4 schafft ihn mit 24000 Updates in allen drei Läufen, eng
beieinander (0,71–0,75), und behält auch die Form des dritten Ziels (0,91–0,93 bei gelöstem A und B). Zum
ersten Mal hebt der Notizblock (sp4) sich klar von layer_s ab; bei einem und zwei Zielen lagen beide gleichauf.
Mit drei Seeds ist „3 von 3 gegen 2 von 3“ allerdings kein Beleg für eine höhere Lösequote; der Abstand der
gelösten Läufe (sp4 0,71–0,75 gegen layer_s 0,64–0,72) ist der festere Teil. (c) Der eingebrochene Lauf hat
immer dasselbe Muster: A gelingt, B und das dritte Ziel nicht. Gelernt wird also zuerst das erste Ziel, der Sprung
ist das Behalten und Abrufen der weiteren Formen. (d) Prognose-Bezug: Bei 12000 Updates waren layer_s und sp4
gleich, bei 24000 nicht. Wie lange trainiert wird, entscheidet hier über die Rangfolge; Vergleiche auf dieser
Stufe brauchen die längere Trainingszeit. (e) Offen: Lösequote mit mehr Seeds (z. B. 6 je Netz) bei 24000
Updates, um (b) zu prüfen; nicht gestartet.

**Belege.** `results/finds_loop.jsonl` (Zeilen `robot_loop_three_f32` mit `"ckpt": "robot_loop_three_f32_24k"`),
`results/loop_refcurve.jsonl` (6 Läufe `robot_loop_three_f32:24000` mit Kurven); Netze in
`results/checkpoints/robot_loop_three_f32_24k`.

## 2026-11-18 — Drei Ziele, Lösequote mit sechs Seeds: sp4 6 von 6, layer_s 3 von 6

**Frage.** Lernt layer_s_sp4 drei Ziele nacheinander bei 24000 Updates zuverlässiger als layer_s, oder war
„3 von 3 gegen 2 von 3“ im Eintrag davor Zufall?

**Gemacht.** Wie im Eintrag davor, drei weitere Seeds 3, 4, 7 je Netz (Job `20261118-121830-three24k_seeds`,
Commit 552a890), Schleife mit `finds_loop_eval.py --ckpt robot_loop_three_f32_24k --seeds 3 4 7`. Zusammen mit
den Seeds 0–2 sechs Läufe je Netz. Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Lösequote bei drei Zielen mit 24000 Updates (Auftrag Nutzer 2026-11-18): layer_s und layer_s_sp4
>   (`+cell+refl+rez3`), drei weitere Seeds 3, 4, 7 (5 und 6 bleiben für Abstimmung frei, wie bei der Studie mit
>   acht Seeds), sonst wie im Eintrag davor; zusammen mit Seeds 0–2 sechs Läufe je Netz. „Gelöst“ = `near_all` ≥ 0,45
>   (bisher liegen eingebrochene Läufe bei 0,18–0,21, gelöste bei 0,52–0,75).
>   **Vorhersage vor dem Lauf (2026-11-18):** (1) sp4 löst 5 oder 6 von 6, layer_s 3 bis 5 von 6; sp4 löst
>   mindestens einen Lauf mehr als layer_s. (2) Die gelösten Läufe von sp4 liegen im Mittel mindestens 0,03 über
>   denen von layer_s. (3) Jeder eingebrochene Lauf hat das bekannte Muster: A ≥ 0,80, drittes Ziel ≤ 0,45,
>   Trainingswert `final` ≤ 0,66. (4) Alle gelösten Läufe beider Netze: `near_all` 0,60–0,78.

**Ergebnis.** Alle sechs Läufe je Netz; Seeds 3, 4, 7 neu.

| | Seed | A | B | drittes | `near_all` | `final` | drittes in A, B, C bei gelöstem A und B: C / früher |
|---|---|---|---|---|---|---|---|
| layer_s | 0 | 0,90 | 0,84 | 0,83 | 0,72 | 0,740 | 0,90 / 0,08 |
| layer_s | 1 | 0,88 | 0,47 | 0,37 | 0,21 | 0,647 | 0,41 / 0,56 |
| layer_s | 2 | 0,87 | 0,80 | 0,77 | 0,64 | 0,717 | 0,86 / 0,12 |
| layer_s | 3 | 0,86 | 0,52 | 0,38 | 0,23 | 0,646 | 0,42 / 0,56 |
| layer_s | 4 | 0,87 | 0,53 | 0,40 | 0,24 | 0,651 | 0,45 / 0,52 |
| layer_s | 7 | 0,91 | 0,86 | 0,84 | 0,74 | 0,752 | 0,90 / 0,08 |
| layer_s_sp4 | 0 | 0,89 | 0,84 | 0,83 | 0,71 | 0,742 | 0,90 / 0,08 |
| layer_s_sp4 | 1 | 0,91 | 0,86 | 0,86 | 0,75 | 0,747 | 0,92 / 0,06 |
| layer_s_sp4 | 2 | 0,89 | 0,86 | 0,85 | 0,73 | 0,745 | 0,92 / 0,07 |
| layer_s_sp4 | 3 | 0,91 | 0,87 | 0,86 | 0,76 | 0,755 | 0,92 / 0,07 |
| layer_s_sp4 | 4 | 0,90 | 0,86 | 0,85 | 0,75 | 0,750 | 0,92 / 0,07 |
| layer_s_sp4 | 7 | 0,89 | 0,85 | 0,84 | 0,73 | 0,738 | 0,92 / 0,07 |

Gelöst (`near_all` ≥ 0,45): sp4 6 von 6 (0,71–0,76, Mittel 0,74), layer_s 3 von 6 (0,64–0,74, Mittel 0,70).
Die Läufe sind klar zweigeteilt: eingebrochen 0,21–0,24 bei `final` 0,646–0,651, gelöst ab 0,64 bei `final` ab
0,717; dazwischen liegt nichts. Exakter Test nach Fisher (einseitig, 6/6 gegen 3/6): p = 0,09.

**Vergleich mit der Vorhersage.** (1) Getroffen: sp4 6 von 6, layer_s 3 von 6 (untere Grenze), sp4 drei Läufe
mehr. (2) Getroffen: gelöste Läufe sp4 0,74 gegen layer_s 0,70, +0,04. (3) Getroffen: alle drei eingebrochenen
Läufe A 0,86–0,88, drittes Ziel 0,37–0,40, `final` 0,646–0,651. (4) Getroffen: gelöste Läufe 0,64–0,76.

**Schluss.** (a) Mit 24000 Updates lernt layer_s_sp4 die Stufe in 6 von 6 Läufen, layer_s in 3 von 6. Das ist der
erste Unterschied zwischen beiden auf der ganzen Leiter der Blickschleife. Mit p = 0,09 bei sechs Läufen je Netz
ist er ein deutlicher Hinweis, aber kein sicherer Befund. Für die Rangfolge der Gedächtnis-Bauarten heißt das:
Der Notizblock hilft hier beim Lernen, kaum beim Ergebnis (gelöste Läufe +0,04). (b) Ein eingebrochener Lauf ist
ein eigener, stabiler Zustand: A sicher, dann beim dritten Ziel in A, B, C mehr als die Hälfte zurück zu einem
früheren Ziel, also dieselbe Neigung wie hier_s und layer_s_am4 im Eintrag „Drei Ziele nacheinander“. Das Netz
behält die Form von A, aber nicht die von B und C. (c) Der Trainingswert trennt gelöst und eingebrochen sauber
(Lücke 0,651 bis 0,717); er reicht hier als Lösungs-Kennzeichen, ohne die Schleife zu fahren. (d) Prognose-Bezug:
Auf dieser Stufe sagt die Bauart die Zuverlässigkeit vorher, nicht die erreichte Höhe. Für den Roboter wäre
das die Frage, ob ein Netz beim Nachtrainieren verlässlich ankommt. (e) Offen: Warum layer_s in einem Teil der
Läufe nur A behält. Vermutung: Die Formen von B und C müssen durch dasselbe Gitter-Gedächtnis, das schon A hält,
und der Notizblock gibt ihnen einen eigenen Platz; geprüft ist das nicht.

**Belege.** `results/finds_loop.jsonl` (Zeilen `robot_loop_three_f32` mit `"ckpt": "robot_loop_three_f32_24k"`,
Seeds 0–4 und 7), `results/loop_refcurve.jsonl` (12 Läufe `robot_loop_three_f32:24000`); Netze in
`results/checkpoints/robot_loop_three_f32_24k`.

## 2026-11-18 — Drei Ziele: Die eingebrochenen layer_s-Läufe schreiben B und C, verlieren sie aber beim Losgehen

**Frage.** Warum behalten drei von sechs layer_s-Läufen (24000 Updates) nur das erste Ziel? Kommen die Formen von
B und C gar nicht ins Gedächtnis, werden sie später überschrieben, oder sind sie da und werden nicht genutzt?

**Gemacht.** Reine Auswertung der 12 Netze aus dem Eintrag davor, lokal. `scripts/loop_goals_probe.py`
(Commit 0470a13): 3000 Testfolgen, die Netze laufen über die Blicke des Lehrers (alle Netze sehen dieselben
Bilder), nach jedem der 12 Schritte (0–2 Hinweise, 3–5 zu A, 6–8 zu B, 9–11 zum dritten Ziel) liest eine lineare
Ridge-Auslese die Form jedes Ziels aus dem ganzen Zustand; Ziel C nur in Folgen A, B, C. Boden (frühere Formen
allein): A 0,19, B 0,26, C 0,33. Panne beim Anlegen: Ich hatte zuerst das vorhandene `scripts/loop_state_probe.py`
mit dem neuen Skript überschrieben; aus git wiederhergestellt, unverändert, nicht committet.
Nachtrag zu früheren Einträgen dieses Tages (Bedienfehler und verworfene Entwürfe, die dort fehlen): (i) Der erste
Datensatz für drei Ziele enthielt nur Folgen A, B, C; während des Bauens verworfen, weil das dritte Ziel dort per
Ausschluss ohne Form zu finden wäre; ersetzt durch A, B, C und A, B, A. (ii) Der erste Trainingsjob für drei Ziele
(`three_r1`) brach nach einer Minute ab, weil ich ein überzähliges `run` übergab („unrecognized arguments: run“);
neu eingereicht als `three_r2`. (iii) Die Commit-Nachricht zu drei Zielen mit 12000 Updates zählt die Vorhersage
als „3 of 5 hit“; richtig sind 2 getroffen, 1 teilweise, 2 nicht (so steht es auch im Eintrag).
Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Warum layer_s oft nur das erste Ziel behält (Auftrag Nutzer 2026-11-18): reine Auswertung der 12 Netze mit
>   24000 Updates (layer_s und sp4, Seeds 0–4, 7; layer_s 1, 3, 4 eingebrochen). Neues Skript
>   `scripts/loop_goals_probe.py`: die Netze laufen mit Lehrer-Blicken über 3000 Testfolgen (Vorlagen-Ansicht 0); nach
>   jedem der 12 Schritte liest eine lineare Auslese (Ridge wie in `loop_state_probe.py`, auf der Hälfte der Szenen
>   angepasst, auf der anderen gemessen) die Form jedes Ziels aus dem Zustand. Ziel C nur in Folgen A, B, C. Boden =
>   was die früheren Formen allein verraten: A 0,17, B 0,27, C 0,35 (Probe an hier_s 12000, 400 Folgen, nur zum
>   Testen des Skripts). Dazu Streuung und Auslese des Vorlagen-Encoders. Unterscheidet: nicht geschrieben (gleich
>   nach dem eigenen Hinweis-Schritt nicht lesbar), überschrieben (danach nicht mehr), nicht genutzt (lesbar, aber
>   das Netz geht woandershin).
>   **Vorhersage vor dem Lauf (2026-11-18):** (1) Der Encoder ist nicht die Ursache: Streuung und Encoder-Auslese
>   der eingebrochenen layer_s-Läufe liegen innerhalb ±20 % (relativ) der gelösten. (2) Überschrieben, nicht
>   ungeschrieben: In den eingebrochenen Läufen ist B direkt nach seinem Hinweis-Schritt (Schritt 1) lesbar (≥ 0,50),
>   am Ende der A-Strecke (nach Schritt 5) aber höchstens 0,10 über dem Boden. (3) In allen gelösten Läufen (layer_s
>   und sp4) ist B nach Schritt 5 ≥ 0,50 und C nach Schritt 8 ≥ 0,50 lesbar. (4) A ist in allen 12 Läufen nach
>   Schritt 2 (letzter Hinweis) ≥ 0,60 lesbar. (5) sp4 hält B nach Schritt 5 im Mittel mindestens so gut wie die
>   gelösten layer_s-Läufe.

**Ergebnis.** Lesbarkeit der Form (Anteil richtig) nach ausgewählten Schritten, je Gruppe Spanne über die Läufe.

| | A nach 2 | B nach 1 | C nach 2 | B nach 3 | B nach 5 | C nach 5 | C nach 8 | A nach 11 |
|---|---|---|---|---|---|---|---|---|
| layer_s eingebrochen (1, 3, 4) | 0,94 | 0,92–0,94 | 0,86–0,92 | 0,47–0,49 | 0,28–0,38 | 0,28–0,29 | 0,23–0,24 | 0,24–0,26 |
| layer_s gelöst (0, 2, 7) | 0,90–0,96 | 0,91–0,97 | 0,89–0,95 | 0,54–0,64 | 0,50–0,61 | 0,47–0,53 | 0,44–0,51 | 0,27–0,28 |
| sp4 (alle 6) | 0,94–0,96 | 0,94–0,96 | 0,93–0,95 | 0,65–0,73 | 0,55–0,59 | 0,46–0,54 | 0,45–0,51 | 0,40–0,45 |

Vorlagen-Encoder: Streuung 1,06–1,70, Auslese 0,57–0,66, ohne Unterschied zwischen eingebrochen (1,14–1,60) und
gelöst (1,11–1,70). In allen Netzen steigt die Lesbarkeit eines Ziels wieder, sobald der Blick auf ihm liegt
(B nach 7–8, C nach 10–11, auch in den eingebrochenen Läufen bis 0,61 bzw. 0,54): Das ist das Bild, nicht das
Gedächtnis. Sauber trennt nur die Zeit, bevor das Ziel angeblickt wird: B nach 3–5, C nach 5–8.

**Vergleich mit der Vorhersage.** (1) Getroffen: Der Encoder unterscheidet sich nicht. (2) Teilweise: B ist nach
seinem Hinweis-Schritt lesbar (0,92–0,94); nach Schritt 5 liegt B bei zwei Läufen höchstens 0,10 über dem Boden
(0,28, 0,34), bei Seed 4 mit 0,38 aber 0,12 darüber. (3) Nicht getroffen: B nach 5 ist in allen gelösten Läufen
≥ 0,50 (0,50–0,61), C nach 8 aber nur in 2 von 9 (0,44–0,51), obwohl diese Läufe das dritte Ziel in 0,77–0,86 finden.
(4) Getroffen: A nach dem letzten Hinweis 0,90–0,97. (5) Getroffen: sp4 B nach 5 im Mittel 0,58, gelöste
layer_s 0,56.

**Schluss.** (a) Die eingebrochenen Läufe schreiben alle drei Formen ins Gedächtnis (nach dem letzten Hinweis
0,86–0,94 lesbar, wie die gelösten), verlieren B und C aber in den ersten Schritten der Strecke zu A: schon nach
dem ersten Lauf-Schritt fällt B auf 0,47–0,49, nach dem dritten liegen B und C am Boden. Es ist also
„überschrieben“, nicht „nicht geschrieben“ und nicht der Eingang. Die Ursache ist der Übergang von Hinweis zu
Lauf: Mit den ersten echten Bildern verdrängt der Blick die gemerkten Formen. (b) A überlebt in den eingebrochenen
Läufen nur, weil der Blick ohnehin auf A zuläuft; das passt zum Fehlerbild „A sicher, danach zurück“. (c) Die
gelösten layer_s-Läufe halten B und C nach dem ersten Lauf-Schritt etwas besser (0,54–0,64), sp4 am besten
(0,65–0,73). Der Unterschied zwischen gelöst und eingebrochen entsteht also in den ersten Lauf-Schritten; der
Notizblock hilft genau dort, danach liegen sp4 und gelöste layer_s gleichauf. sp4 hält außerdem A bis zum Ende
(0,40–0,45 gegen 0,24–0,28), braucht es aber nicht mehr. (d) Die Auslese unterschätzt, was die gelösten Netze
vom dritten Ziel wissen: Lesbar ist C vor dem Hinblicken nur zu 0,44–0,51, gefunden wird das dritte Ziel zu 0,77–0,86.
Naheliegende Deutung, nicht geprüft: Sobald die Szene sichtbar ist, merken die Netze nicht mehr die Form, sondern
wo der Körper liegt. Das wäre mit einer Auslese der Lage (statt der Form) zu prüfen. (e) Zur Frage „eigener
Platz für B und C“ aus dem Eintrag davor: Die Vermutung trifft den Ort (Verdrängung durch die laufende
Eingabe), aber nicht ganz den Mechanismus: Der Notizblock von sp4 ist klein (4 Werte je Zelle, 128 von 2304),
und ob B und C dort liegen, ist nicht gemessen. Eine Auslese nur aus dem Notizblock würde das klären.

**Belege.** `results/loop_goals_probe.jsonl` (12 Zeilen: `probe[t][k]`, `floor`, `enc_spread`, `enc_probe`),
Skript `scripts/loop_goals_probe.py`.

## 2026-11-18 — Form oder Lage: Die Netze merken die Form, die Lage aller Körper kennen alle; der Notizblock trägt die Formen

**Frage.** Merken sich die gelösten Netze nach dem Losgehen die Lage der kommenden Ziele statt ihrer Form (Vermutung
aus dem Eintrag davor)? Liegen bei sp4 die Formen im Notizblock?

**Gemacht.** Reine Auswertung der 12 Netze mit 24000 Updates, lokal, `scripts/loop_where_probe.py` (Commit
03dddba), 3000 Orakel-Läufe. Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Form oder Lage, und der Notizblock (Auftrag Nutzer 2026-11-18): reine Auswertung derselben 12 Netze (24000
>   Updates). Neues Skript `scripts/loop_where_probe.py`: Orakel-Läufe (der Blick nimmt den wahren Schritt, alle Netze
>   sehen dieselben Bilder), 3000 Läufe über alle 12 Folgen. Lineare Ridge-Auslese nach jedem Schritt: Form jedes
>   Ziels (Anteil richtig) und Lage jedes Ziels als Pixel-Abstand vom Blickpunkt (R², Mittel beider Achsen); Kontrolle:
>   Lage des Körpers, der kein Ziel ist (Folgen A, B, A). Boden „view“: dieselbe Auslese aus dem Zustand nach nur dem
>   aktuellen Bild, frisches Gedächtnis, leere Vorlage. Bei sp4 zusätzlich getrennt aus dem Gitter (2176 Werte), aus
>   dem Notizblock (128 Werte) und aus 128 zufälligen Gitter-Werten. Vor dem Lauf gesehen nur Probeläufe zum Testen
>   des Skripts an hier_s und sp4 mit 12000 Updates (300 Läufe), nicht an den untersuchten Netzen.
>   **Vorhersage vor dem Lauf (2026-11-18):** (1) Lage statt Form: In allen 9 gelösten Läufen ist die Lage von C nach
>   Schritt 8 (Blick auf B) um mindestens 0,15 R² besser lesbar als im Boden „view“. (2) In den 3 eingebrochenen
>   layer_s-Läufen liegt die Lage von C nach Schritt 8 höchstens 0,05 über dem Boden. (3) Der Boden für die Lage
>   eines Ziels liegt nach den Schritten 5 und 8 bei höchstens 0,30 R². (4) Notizblock: Bei sp4 ist die Form von B
>   nach Schritt 5 aus dem Notizblock allein um mindestens 0,10 besser lesbar als aus 128 zufälligen Gitter-Werten,
>   in mindestens 5 der 6 Läufe. (5) Die Form-Auslese auf Orakel-Läufen wiederholt das Bild der Lehrer-Läufe: B nach
>   Schritt 5 in den eingebrochenen Läufen höchstens 0,12 über 0,26, in den gelösten mindestens 0,45.

**Ergebnis.** (i) Lage, ganzer Zustand gegen Boden „view“, R². Nach Schritt 5 liegt der Blick auf A, B und C sind
noch nicht angeblickt; nach Schritt 8 liegt er auf B, A ist besucht, C nicht.

| | Lage B nach 5 (view) | Lage C nach 5 (view) | Lage A nach 8 (view) | Lage C nach 8 (view) | kein Ziel nach 8 |
|---|---|---|---|---|---|
| layer_s eingebrochen (1, 3, 4) | 0,34–0,39 (0,40–0,43) | 0,04–0,14 (0,31–0,36) | 0,85–0,89 (0,37–0,43) | 0,72–0,77 (0,23–0,27) | 0,71–0,78 |
| layer_s gelöst (0, 2, 7) | 0,44–0,49 (0,43–0,48) | 0,23–0,28 (0,33–0,37) | 0,84–0,89 (0,42–0,43) | 0,67–0,75 (0,27–0,33) | 0,70–0,77 |
| sp4 (alle 6) | 0,40–0,44 (0,38–0,44) | 0,22–0,25 (0,28–0,40) | 0,87–0,91 (0,37–0,41) | 0,75–0,78 (0,21–0,28) | 0,74–0,77 |

(ii) Form (Anteil richtig, Boden B 0,26, C 0,33), ganzer Zustand: B nach 5 eingebrochen 0,31–0,39, gelöst
layer_s 0,55–0,64, sp4 0,59–0,64; C nach 8 eingebrochen 0,24–0,27, gelöst 0,46–0,57, sp4 0,51–0,54.

(iii) sp4 nach Teilen des Zustands (Form; Gitter 2176 Werte, Notizblock 128, 128 zufällige Gitter-Werte):

| | Notizblock | Gitter ganz | 128 Gitter-Werte |
|---|---|---|---|
| B nach 3 (erster Lauf-Schritt) | 0,66–0,75 | 0,55–0,59 | 0,42–0,47 |
| B nach 5 | 0,61–0,66 | 0,55–0,59 | 0,52–0,56 |
| C nach 8 | 0,54–0,60 | — | 0,48–0,52 |
| A nach 11 (Ziel erledigt) | 0,57–0,64 | — | 0,33–0,39 |
| Lage C nach 8 (R²) | 0,40–0,54 | — | 0,68–0,72 |

**Vergleich mit der Vorhersage.** (1) In der Zahl getroffen, in der Sache nicht: Die Lage von C nach Schritt 8
liegt in allen gelösten Läufen 0,39–0,54 über dem Boden, aber ebenso in den eingebrochenen und ebenso für den
Körper, der kein Ziel ist; das ist kein Gedächtnis für das Ziel, siehe (a). (2) Nicht getroffen: Die
eingebrochenen Läufe liegen 0,49–0,50 über dem Boden. (3) Nicht getroffen: Der Boden liegt nach Schritt 5 für B
bei 0,38–0,48, für C bei 0,28–0,40; nach Schritt 8 für C bei 0,21–0,33. (4) Nicht getroffen: Der Vorsprung des
Notizblocks vor 128 zufälligen Gitter-Werten beträgt nach Schritt 5 nur in 2 von 6 Läufen mindestens 0,10
(0,07–0,12); nach dem ersten Lauf-Schritt (Schritt 3) ist er aber 0,22–0,29. (5) Teilweise: gelöste 0,55–0,64
(≥ 0,45); eingebrochene 0,31, 0,37, 0,39, also einer 0,01 über der Grenze von 0,38.
Zusammen: 1 getroffen (nur in der Zahl), 1 teilweise, 3 nicht.

**Schluss.** (a) Die Vermutung „Lage statt Form“ ist widerlegt. Bevor B angeblickt wird (nach Schritt 5), weiß
kein Netz, welcher der beiden anderen Körper B ist, mehr als das Bild allein verrät (Lage B gleich dem Boden, Lage
C sogar darunter); die Form von B ist dagegen in den gelösten Netzen lesbar (0,55–0,64). Gemerkt wird also die
Form. (b) Was alle Netze haben, auch die eingebrochenen, ist eine Karte der Szene mit Verlauf: nach Schritt 8 die
Lage des besuchten A (0,84–0,91), des angeblickten B und des übrigen Körpers (0,67–0,78), gleich gut für ein Ziel
C wie für einen Körper ohne Ziel. Der Boden „view“ hat diese Karte nicht; sie entsteht über die Schritte. (c)
Damit wird das Fehlerbild der eingebrochenen Läufe klar: Sie wissen, wo A liegt und welcher Körper noch nicht
besucht ist, kehren in A, B, C aber trotzdem zu 0,52–0,56 zu A zurück. Ohne die Form kann das Netz A, B, C
nicht von A, B, A unterscheiden und rät; die Karte allein reicht nicht, weil im Training auch Rückkehr vorkommt.
Genau dafür wurden die Folgen A, B, A gebaut. (d) Die Lücke aus dem Eintrag davor (C nur zu 0,44–0,51 lesbar,
aber zu 0,77–0,86 gefunden) erklärt sich wahrscheinlich so: Mit der Karte muss das Netz nach Schritt 8 nur noch
zwischen zwei Körpern wählen (zurück zu A oder zum übrigen), nicht zwischen fünf Formen; ungeprüft. (e)
Notizblock: Der Notizblock von sp4 trägt die Formen. Direkt nach dem Losgehen liest man B aus seinen 128 Werten
besser als aus dem ganzen Gitter (0,66–0,75 gegen 0,55–0,59) und weit besser als aus 128 Gitter-Werten
(0,42–0,47); A bleibt dort bis zum Ende. Die Lage dagegen liegt im Gitter (Lage C nach 8: Notizblock 0,40–0,54,
128 Gitter-Werte 0,68–0,72). Die Arbeit teilt sich also: Gitter = Karte der Szene, Notizblock = Auftrag (Formen).
Das passt zum Eintrag davor: Der Notizblock schützt die Formen genau in dem Moment, in dem die ersten Bilder sie
aus dem Gitter verdrängen. (f) Bezug zur Agenda „Spezialisierte Module im Verbund“: Hier hat sich ohne Vorgabe
eine Aufteilung in Karte und Auftrag ergeben; sie spricht für einen eigenen, vor der Wahrnehmung geschützten
Speicher für Aufträge. Geprüft ist das an einer Aufgabe und einer Bauart.

**Belege.** `results/loop_where_probe.jsonl` (12 Zeilen; `read[Quelle][shape|place|nogoal][Schritt][Ziel]`,
Quellen `all`, `view`, bei sp4 `p0` Gitter, `p1` Notizblock, `p0r128`), Skript `scripts/loop_where_probe.py`.

## 2026-11-18 — attnmem und vitmem: ganz oder gar nicht hängt am Vorlagen-Encoder, der zu langsam aus dem Anfang wächst

**Frage.** Warum lernen attnmem und vitmem die Drei-Ziele-Stufe je Seed ganz oder gar nicht, und was
unterscheidet ihre Läufe bei Zufall von den eingebrochenen layer_s-Läufen („nur A“)?

**Gemacht.** Reine Auswertung der 18 Netze mit 12000 Updates (Seeds 0–2), lokal: `loop_goals_probe.py` (3000
Lehrer-Folgen) und `loop_where_probe.py` (3000 Orakel-Läufe), dazu die Encoder-Streuung über das Training aus
`results/loop_refcurve.jsonl` (`ref_curve`, alle 250 Updates aufgezeichnet). Panne: Der lokale Lauf wurde wegen
Speichermangel vom System abgebrochen. Die Form-Auslese ist vollständig (18 Netze), die Lage-Auslese nur für 11
(es fehlen layer_s_am4 Seed 2, layer_s und layer_s_sp4 alle Seeds); nicht neu gestartet. Vorhersage vor dem Lauf
(wörtlich aus „Laufend / offen“):

> - Warum attnmem und vitmem je Seed ganz oder gar nicht lernen (Auftrag Nutzer 2026-11-18): reine Auswertung der
>   18 Netze aus „Drei Ziele nacheinander“ (12000 Updates, Seeds 0–2) mit `scripts/loop_goals_probe.py` (Lehrer-Läufe,
>   Form je Ziel nach jedem Schritt, Encoder) und `scripts/loop_where_probe.py` (Orakel-Läufe, Form und Lage, Boden
>   „view“). Bei Zufall liegen dort drei Läufe in ALLEN Zielen, auch A (0,31–0,36): attnmem Seed 0, vitmem Seed 1,
>   layer_s_am4 Seed 2; das ist ein anderes Fehlerbild als bei layer_s („nur A“).
>   **Vorhersage vor dem Lauf (2026-11-18):** (1) Die drei Läufe bei Zufall schreiben die Form schon nicht: A ist
>   direkt nach seinem Hinweis-Schritt (nach Schritt 0) höchstens 0,35 lesbar. (2) Ursache ist der Eingang: Die
>   Encoder-Streuung dieser Läufe ist höchstens halb so groß wie die der anderen Läufe derselben Bauart. (3) Die
>   gelösten Läufe von attnmem und vitmem (attnmem 1, 2; vitmem 0, 2) halten die Formen über den Lauf: B nach
>   Schritt 5 ≥ 0,45, C nach Schritt 8 ≥ 0,40 (Lehrer-Läufe). (4) hier_s (alle drei Seeds) und layer_s_am4 Seed 0
>   zeigen das Muster der eingebrochenen layer_s-Läufe: A nach Schritt 2 ≥ 0,60, B nach Schritt 5 ≤ 0,38.
>   (5) Die Karte (Lage von A nach Schritt 8, Orakel-Läufe) ist bei attnmem und vitmem um mindestens 0,10 R²
>   schwächer als bei den Gitter-Netzen (Mittel je Bauart).

**Ergebnis.** Form-Auslese (Lehrer-Läufe, Boden A 0,19, B 0,26, C 0,33) und Encoder am Ende des Trainings.

| | Seed | `near_all` | Encoder-Streuung | Encoder-Auslese | A nach 0 | B nach 5 | C nach 8 |
|---|---|---|---|---|---|---|---|
| attnmem | 0 | 0,07 | 0,046 | 0,37–0,40 | 0,42 | 0,39 | 0,37 |
| attnmem | 1 | 0,32 | 0,094 | 0,50–0,54 | 0,71 | 0,66 | 0,62 |
| attnmem | 2 | 0,37 | 0,101 | 0,55–0,57 | 0,80 | 0,74 | 0,67 |
| vitmem | 0 | 0,45 | 0,236 | 0,51–0,55 | 0,89 | 0,86 | 0,82 |
| vitmem | 1 | 0,07 | 0,043 | 0,34–0,37 | 0,39 | 0,38 | 0,34 |
| vitmem | 2 | 0,32 | 0,145 | 0,49–0,56 | 0,79 | 0,74 | 0,71 |
| layer_s_am4 | 0 | 0,14 | 0,51 | 0,53–0,56 | 0,86 | 0,60 | 0,32 |
| layer_s_am4 | 1 | 0,35 | 0,75 | 0,56–0,58 | 0,90 | 0,73 | 0,48 |
| layer_s_am4 | 2 | 0,08 | 0,44 | 0,41–0,42 | 0,51 | 0,35 | 0,35 |
| hier_s | 0–2 | 0,13–0,15 | 0,39–0,41 | 0,51–0,58 | 0,79–0,86 | 0,25–0,28 | 0,22–0,23 |
| layer_s | 0–2 | 0,18–0,59 | 0,82–0,98 | 0,55–0,62 | 0,87–0,93 | 0,30–0,52 | 0,24–0,41 |

Encoder-Streuung über das Training: Alle Netze beginnen bei etwa 0,01. Bei den Gitter-Netzen wächst sie bis
Update 2000 auf 0,02–0,28 (layer_s 0,27–0,28) und bis 4000 auf 0,21–0,80 (außer layer_s_am4 Seed 2). Bei attnmem und vitmem liegt sie bei
Update 2000 noch bei 0,007–0,022 und bei 4000 bei 0,015–0,041; danach wächst sie in den gelösten Läufen auf
0,09–0,24, in den Läufen bei Zufall nur auf 0,043–0,046. Der Trainingswert steigt bis 4000 in allen sechs Läufen
gleich (0,54–0,56) und trennt sich erst danach. layer_s_am4 Seed 2 wächst ebenfalls spät (0,041 bei 4000, 0,44
am Ende). Lage (Orakel-Läufe, R²): A nach Schritt 8 bei attnmem und vitmem 0,95–0,98 (Boden „view“ 0,69–0,71),
bei hier_s und am4 0,91–0,97 (Boden 0,34–0,40).

**Vergleich mit der Vorhersage.** (1) Nicht getroffen: In den drei Läufen bei Zufall ist A nach seinem
Hinweis-Schritt 0,39–0,51 lesbar, nicht höchstens 0,35 (aber weit unter den gelösten Läufen von attnmem und vitmem, 0,71–0,89). (2) Teilweise:
attnmem Seed 0 (0,046 gegen 0,094–0,101) und vitmem Seed 1 (0,043 gegen 0,145–0,236) erfüllen „höchstens halb so
groß“; layer_s_am4 Seed 2 nicht (0,44 gegen 0,51–0,75). (3) Getroffen: B nach 5 0,66–0,86, C nach 8 0,62–0,82.
(4) Teilweise: hier_s getroffen (A nach 2 0,81–0,88, B nach 5 0,25–0,28); layer_s_am4 Seed 0 nicht (B nach 5
0,60; es verliert erst C, nach 8 0,32). (5) Nicht getroffen: Die Karte ist bei attnmem und vitmem nicht schwächer,
sondern stärker (0,95–0,98 gegen 0,91–0,97); gemessen nur gegen hier_s und am4, da die übrigen Zeilen fehlen.
Zusammen: 1 getroffen, 2 teilweise, 2 nicht.

**Schluss.** (a) Die Läufe von attnmem und vitmem bei Zufall scheitern am Eingang: Ihr Vorlagen-Encoder bleibt
fast ohne Streuung (0,043–0,046), die Form kommt kaum ins Gedächtnis (A gleich nach dem Hinweis 0,39–0,42), also
findet das Netz nicht einmal A. Das ist ein anderes Fehlerbild als bei layer_s (dort schreibt der Encoder gut,
die Bilder verdrängen danach B und C). (b) Ursache vermutlich eine Henne-Ei-Falle am Anfang: Alle Encoder
beginnen bei Streuung 0,01. Bei den Gitter-Netzen wächst sie in den ersten 2000 Updates, bei attnmem und vitmem
kaum; erst ab etwa 4000 trennt sie sich, und wer bis 12000 nicht genug Streuung aufgebaut hat, bleibt bei Zufall.
Plausibel: Der Encoder bekommt nur dann Gradient, wenn das Gedächtnis ihn liest, und das Gedächtnis liest ihn
erst, wenn er etwas unterscheidet. Ob die Streuung Ursache oder Folge ist, trennen die Kurven nicht sicher, weil
beide zugleich wachsen; geprüft wäre es mit einem Encoder, der mit größerer Streuung beginnt, oder mit längerem
Training. (c) Gelernt halten attnmem und vitmem die Formen über den ganzen Lauf besser als jedes Gitter-Netz (B nach
5 bis 0,86, C nach 8 bis 0,82, ohne Abfall). Ihr Speicher wird von den Bildern nicht verdrängt. Ihre Schwäche liegt
dann nicht im Behalten, sondern im Nutzen: Je Ziel finden sie es nur zu 0,56–0,70. (d) layer_s_am4 Seed 2 ist ein
dritter Fall: Encoder spät, aber am Ende brauchbar (0,44), A halb lesbar (0,51), trotzdem bei Zufall; die Form wird
nicht genutzt. (e) Die Karte der Szene haben alle Bauarten; bei attnmem und vitmem steckt sie schon im Zustand nach
einem einzigen Bild (Boden 0,69–0,71), bei den Gitter-Netzen entsteht sie über die Schritte. (f) Für die Agenda
„Schnittstelle festlegen“: Neben „kein begrenzender Ausgang am Port“ (tanh-Befund) gehört dazu „genug
Anfangs-Streuung am Port“, sonst hängt das Lernen am Zufall des Trainingswegs.

**Belege.** `results/loop_goals_probe.jsonl` (18 Zeilen `"ckpt": "robot_loop_three_f32"`),
`results/loop_where_probe.jsonl` (11 Zeilen dazu), `results/loop_refcurve.jsonl` (`ref_curve` der Läufe
`robot_loop_three_f32:12000`).

## 2026-11-18 — Falscher Körper: Netze mit Gedächtnis verlassen ihn seltener als Netze ohne (Teil-Messung)

**Frage.** Hält die alte Aussage „der falsche Körper wird kaum verlassen“ auch je Lauf, und ändert ein Gedächtnis
mit gemerkter Vorlage daran etwas?

**Gemacht.** `finds_loop_eval.py` mit der neuen Größe `recover` (Commit 7cd968b). Panne: Der lokale Lauf wurde
wegen Speichermangel vom System abgebrochen; fertig ist nur `robot_loop_f32` (8 Netze, Seeds 0–2, 1500
Startszenen). `robot_loop_cue_f32`, `robot_loop_blind_f32` und drei Ziele fehlen; die Punkte (3) und (4) der
Vorhersage sind daher nicht gemessen und bleiben unter „Laufend / offen“. Vorhersage vor dem Lauf (wörtlich aus
„Laufend / offen“):

> - Wird ein falscher Körper verlassen? (Punkt aus der Agenda, Auftrag Nutzer 2026-11-18): Die alte Aussage „der
>   falsche Körper wird kaum verlassen“ (Eintrag `robot_loop_f32`, 2026-11-15) stützte sich nur auf den Gesamtanteil
>   „falscher Körper“ je Schritt (0,09 → 0,07), nicht auf einzelne Läufe; Wege hinaus und hinein heben sich dort
>   auf. Neu in `finds_loop_eval.py` (`recover`): je Ziel-Strecke die Läufe, die nach dem ersten Schritt der Strecke
>   auf einem falschen Körper stehen (und nicht nahe dem Ziel), und davon der Anteil nahe dem Ziel bzw. noch auf
>   einem falschen Körper am Ende der Strecke; dazu: nahe nach dem ersten Schritt, davon am Ende auf einem falschen
>   Körper. Läufe: `robot_loop_f32` (8 Netze, Seeds 0–2, 4 Schritte), `robot_loop_cue_f32` und
>   `robot_loop_blind_f32` mit `+refl` (Seeds 0–2), `robot_loop_three_f32` mit 24000 Updates (layer_s und sp4, 6
>   Seeds). Vor dem Lauf gesehen nur Probeläufe zum Testen des Codes: cnn Seed 0 auf `robot_loop_f32`, 30 Szenen
>   (falsch nach Schritt 1 0,13, davon am Ende nahe 0,33, noch falsch 0,58), layer_s 24000 Seed 0 auf drei Zielen,
>   5 Szenen.
>   **Vorhersage vor dem Lauf (2026-11-18):** (1) `robot_loop_f32`: Von den Läufen, die nach Schritt 1 auf einem
>   falschen Körper stehen, sind nach Schritt 4 bei allen Netzen höchstens 0,40 nahe dem Ziel und mindestens 0,50
>   noch auf einem falschen Körper. Die alte Aussage hält also auch je Lauf. (2) Abdriften kommt kaum vor: Wer nach
>   dem ersten Schritt nahe ist, steht am Ende in höchstens 0,03 auf einem falschen Körper (alle Aufgaben und Netze).
>   (3) Mit gemerkter Vorlage (`robot_loop_cue_f32`, `robot_loop_blind_f32`) verlassen die Gitter-Netze den falschen
>   Körper nicht öfter: nahe am Ende höchstens 0,10 über cnn auf `robot_loop_f32`. (4) Drei Ziele, sp4: Bei den
>   Strecken zu B und zum dritten Ziel ist von den Läufen auf einem falschen Körper nach dem ersten Schritt am Ende
>   höchstens 0,30 nahe dem Ziel. Grund für (1), (3), (4): Wer auf einem falschen Körper steht, hält ihn für das
>   Ziel; der Fehler liegt in der Erkennung, die bei jedem Schritt gleich ausfällt, nicht in der Schleife.

**Ergebnis.** `robot_loop_f32`, Mittel über die Seeds (Spanne höchstens 0,05).

| | falsch nach Schritt 1 | davon nahe nach 4 | davon noch falsch nach 4 | nahe nach 1 | davon falsch nach 4 |
|---|---|---|---|---|---|
| vit (ohne Gedächtnis) | 0,13 | 0,32 | 0,64 | 0,82 | 0,002 |
| cnn (ohne Gedächtnis) | 0,09 | 0,26 | 0,71 | 0,87 | 0,001 |
| vitmem | 0,20 | 0,16 | 0,82 | 0,73 | 0,001 |
| hier_s | 0,12 | 0,12 | 0,87 | 0,84 | 0,001 |
| layer_s_sp4 | 0,07 | 0,11 | 0,88 | 0,90 | 0,000 |
| attnmem | 0,25 | 0,10 | 0,88 | 0,65 | 0,003 |
| layer_s_am4 | 0,10 | 0,09 | 0,89 | 0,86 | 0,000 |
| layer_s | 0,07 | 0,09 | 0,89 | 0,90 | 0,000 |

**Vergleich mit der Vorhersage.** (1) Getroffen: nahe am Ende 0,09–0,32 (höchstens 0,40), noch falsch 0,64–0,89
(mindestens 0,50). (2) Getroffen für `robot_loop_f32` (0,000–0,003); für die anderen Aufgaben nicht gemessen.
(3) und (4) nicht gemessen.

**Schluss.** (a) Die alte Aussage hält je Lauf: Wer nach dem ersten Schritt auf einem falschen Körper steht, steht
dort nach drei weiteren Schritten in 0,64–0,89 der Fälle noch. Abdriften vom richtigen Körper gibt es praktisch
nicht. (b) Neu: Die Netze ohne Gedächtnis kommen öfter weg (cnn 0,26, vit 0,32) als alle Netze mit Gedächtnis
(0,09–0,16). Das Gedächtnis hält die einmal getroffene Entscheidung fest. Das passt zum Eintrag zu
`robot_loop_f32` (der Zustand dient als Schrittzähler und Zustand „angekommen“). (c) Mit dem Befund zu drei Zielen
zusammen: Die Netze bauen eine Karte mit Verlauf; ein Körper, auf dem der Blick einmal ruht, gilt danach als
„erreicht“. Ob eine gemerkte Vorlage das ändert, sagen erst die fehlenden Läufe.

**Belege.** `results/finds_loop.jsonl` (Zeilen `robot_loop_f32` mit `recover`).

## 2026-11-19 — Erster Live-Test im Roboter-Simulator: Prüfstand sagt die Rangfolge vorher, der Arm im Bild kostet die Gitter-Netze ein Viertel

**Frage.** Sagt der Prüfstand (`robot_loop_three_f32`) vorher, wie die Netze die Blickschleife mit drei Zielen live
im MuJoCo-Simulator des Roboter-Projekts lösen, auch wenn der Arm sich bewegt und ins Bild kommt?

**Gemacht.** `rdf_thalamus_sml/src/pc_cvnn/netresearch_live_loop.py` (Robot-Commit 2c3f7e1) gegen
`scripts/policy_server.py` (Commit 0e93819), 150 Szenen, alle 12 Folgen, 12 Netze, je `static` und `live`.
Laufzeit etwa 75 Minuten lokal. Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Erster Test im Roboter-Projekt: Blickschleife mit drei Zielen live im MuJoCo-Simulator, mit bewegtem Arm
>   (Wunsch Nutzer 2026-11-18). Skript `rdf_thalamus_sml/src/pc_cvnn/netresearch_live_loop.py` (Simulator-Seite)
>   und `scripts/policy_server.py` (Netz-Seite; zwei Prozesse, weil die Umgebungen getrennt sind). 150 frische
>   Szenen (Saat 77000, Aufbau wie `gazeshapec`), alle 12 Folgen, Kamerabild bei jedem Schritt neu gerendert, Fovea
>   mit der NetResearch-Geometrie neu abgetastet. Bedingung `static`: Arm bleibt in der Ruhelage (entspricht dem
>   Prüfstand, aber live). Bedingung `live`: Nach jedem Ziel führt der Arm den Greifpunkt kinematisch 5 cm über den
>   Körper, auf dem der Blick liegt; die Hand ist beim Suchen des nächsten Ziels im Bild (im Prüfstand nie). Netze:
>   layer_s_sp4 und layer_s mit 24000 Updates (Seeds 0–2), vitmem und attnmem mit 12000 (Seeds 0–2). Vor dem Lauf
>   gesehen: Orakel 1,00 in beiden Bedingungen (5 Szenen), hier_s 12000 Seed 0 auf 3 Szenen zum Testen; geprüft,
>   dass im Live-Fall ab dem zweiten Ziel alle Bilder anders sind (Bild des Arms über dem Körper im Notizordner).
>   Kein act23-Lauf, kein Lernzustand berührt.
>   **Vorhersage vor dem Lauf (2026-11-18):** (1) `static` gibt den Prüfstand wieder: `near_all` je Netz innerhalb
>   ±0,06 um den Prüfstandswert (sp4 0,71 / 0,75 / 0,73, layer_s 0,72 / 0,21 / 0,64, vitmem 0,45 / 0,07 / 0,32,
>   attnmem 0,07 / 0,32 / 0,37). (2) `live`: Das erste Ziel bleibt gleich (±0,02), danach fällt es: `near_all` sinkt
>   bei den gelösten Gitter-Läufen um 0,05–0,20. (3) Die Rangfolge der Bauarten (Mittel über die Seeds) bleibt live
>   wie im Prüfstand: sp4 > layer_s > vitmem, attnmem. (4) Über die 12 Netze sagt der Prüfstandswert den Live-Wert
>   vorher: Spearman ρ ≥ 0,8.

**Ergebnis.** Orakel 1,00 in beiden Bedingungen. `near_all` (Prüfstand = `finds_loop_eval`, 1500 Startszenen):

| Netz | Seed | Prüfstand | static | live | Verlust live | Verlust relativ |
|---|---|---|---|---|---|---|
| layer_s_sp4, 24000 | 0 | 0,714 | 0,716 | 0,552 | 0,163 | 23 % |
| | 1 | 0,753 | 0,768 | 0,554 | 0,214 | 28 % |
| | 2 | 0,732 | 0,761 | 0,561 | 0,200 | 26 % |
| layer_s, 24000 | 0 | 0,721 | 0,757 | 0,597 | 0,160 | 21 % |
| | 1 (eingebrochen) | 0,210 | 0,217 | 0,201 | 0,016 | – |
| | 2 | 0,637 | 0,632 | 0,494 | 0,138 | 22 % |
| vitmem, 12000 | 0 | 0,448 | 0,432 | 0,377 | 0,055 | 13 % |
| | 1 (Zufall) | 0,071 | 0,073 | 0,070 | 0,003 | – |
| | 2 | 0,315 | 0,309 | 0,261 | 0,048 | 16 % |
| attnmem, 12000 | 0 (Zufall) | 0,068 | 0,077 | 0,070 | 0,007 | – |
| | 1 | 0,319 | 0,342 | 0,279 | 0,063 | 18 % |
| | 2 | 0,370 | 0,393 | 0,322 | 0,071 | 18 % |

Erstes Ziel in `live` gleich `static` (bis auf die letzte Stelle). Verlust je Ziel bei sp4: zweites Ziel
0,10–0,12, drittes 0,12–0,16. Neue und zurückkehrende Folgen verlieren gleich viel (sp4 live new 0,556–0,563, ret
0,548–0,558). Mittel je Bauart live: sp4 0,556, layer_s 0,431, vitmem 0,236, attnmem 0,224 (`static`: 0,748,
0,535, 0,271, 0,271). Spearman über die 12 Netze: Prüfstand–live 0,97, Prüfstand–`static` 0,99.

**Vergleich mit der Vorhersage.** (1) Getroffen: Abweichung `static` − Prüfstand −0,016 bis +0,036 (Grenze ±0,06).
Die Abweichungen sind meist positiv (9 von 12); ein kleiner Unterschied der Szenen (eigene Saat, eigener
Szenenbau) ist möglich, geprüft wurde er nicht. (2) Teilweise getroffen: Das erste Ziel bleibt gleich, das ist
aber durch den Aufbau festgelegt (der Arm bewegt sich erst nach dem ersten Ziel) und prüft nichts. Verlust der
gelösten Gitter-Läufe: 4 von 5 im Bereich 0,05–0,20 (0,138–0,200), sp4 Seed 1 mit 0,214 darüber. Verfehlt für
diesen Lauf. (3) Getroffen: sp4 > layer_s > vitmem ≈ attnmem, auch live. (4) Getroffen: ρ = 0,97 (mindestens
0,8). Bilanz: 2 getroffen, 1 getroffen ohne Aussagekraft, 1 teilweise verfehlt.

**Schluss.** (a) Die Brücke trägt: Fovea, Szenenbau und Schrittdeutung des Prüfstands stimmen mit dem Simulator
überein (`static` = Prüfstand innerhalb 0,04), und der Prüfstandswert ordnet die Netze auch live richtig (ρ =
0,97). (b) Was der Prüfstand nicht vorhersagt, ist die Größe des Verlusts durch den Arm im Bild. Die
Gitter-Netze verlieren absolut 0,14–0,21 und relativ 21–28 %, vitmem und attnmem nur 13–18 %. sp4 verliert am
meisten: Sein Vorsprung vor layer_s Seed 0 ist live weg (0,552–0,561 gegen 0,597), und die drei sp4-Seeds landen
live fast gleich. Ob der Verlust aus Verdecken kommt (die Hand liegt über einem Körper) oder aus Ablenkung durch
ein unbekanntes Bild, ist nicht gemessen. (c) Für die Pipeline heißt das: Rangfolge ja, Größe nein. Bilder mit Arm
gehören in den Prüfstand, sonst bleibt die Störung unbewertet. Das ist kein Netz-Fix: Der Arm ist im Roboter
immer im Bild. (d) Grenzen: kinematischer Arm ohne Physik (Körper bleiben liegen), feste Schwebehöhe 5 cm,
Stufe b (kein act23-Lauf, kein Lernzustand berührt), nur 150 Szenen (Standardfehler von `near_all` etwa 0,01).

**Belege.** `results/robot_live_loop.jsonl` (26 Zeilen: Orakel und 12 Netze × 2 Bedingungen), Prüfstand in
`results/finds_loop.jsonl`. Robot-Wiki: Nachtrag in `wiki/fragen/netresearch-bruecke.md`.

## 2026-11-19 — Arm im Bild: Ablenkung, nicht Verdecken; die Hand irgendwo im Bild kostet so viel wie über dem Körper

**Frage.** Kommt der Verlust im Live-Test daher, dass die Hand einen Körper verdeckt, oder daher, dass ein nie
gesehenes Bild (Arm und Hand) im Blickfeld liegt?

**Gemacht.** `netresearch_live_loop.py` mit der Bedingung `away` (Robot-Commit 7d8f0ad), fünf gelöste
Gitter-Läufe, dieselben 150 Szenen, Bedingungen `static`, `live`, `away`. Laufzeit etwa 75 Minuten lokal.
Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Arm im Bild: Verdecken oder Ablenkung? (Folgefrage zum Live-Test 2026-11-19, eigene Entscheidung während der
>   Pause des Nutzers.) Neue Bedingung `away` in `netresearch_live_loop.py`: Nach dem ersten Ziel fährt der Arm 5 cm
>   über eine freie Tischstelle derselben Szene und bleibt dort. Gewählt wird sie im Bild: Die Hand liegt im inneren
>   Ring und mindestens 15 px (Median 23 px, eine Zelle = 4 px) von jedem Körper entfernt; in `live` liegt sie über
>   dem angeblickten Körper. Unterschied zu `live`: Dort fährt der Arm nach dem zweiten Ziel noch einmal um, in `away`
>   nicht. Neu je Lauf: `miss_stay_prev`, für verfehlte Strecken zu Ziel 2 und 3 der Anteil, der auf dem Körper endet,
>   auf dem der Blick am Ende der Strecke davor lag (in `live` liegt dort die Hand). Netze: die fünf gelösten
>   Gitter-Läufe (sp4 Seeds 0–2, layer_s Seeds 0 und 2, 24000 Updates), Bedingungen `static`, `live`, `away`, dieselben
>   150 Szenen (geprüft: gleiche Zahl von Versuchen beim Szenenbau, die Wahl der freien Stelle braucht keine
>   Zufallszahlen). Vor dem Lauf gesehen: Orakel 1,00 in allen drei Bedingungen (5 Szenen), Bild der Hand über der
>   freien Stelle (Notizordner).
>   **Vorhersage vor dem Lauf (2026-11-19):** (1) `static` und `live` geben den ersten Lauf exakt wieder (gleiche
>   `near_all` auf vier Stellen). (2) Ablenkung überwiegt: In `away` verliert jedes der fünf Netze mindestens die
>   Hälfte seines `live`-Verlusts gegenüber `static`. Sicherheit gering: Das Bild der Hand ist neu, aber verdeckt
>   keinen Körper. (3) In `live` enden verfehlte Strecken zu Ziel 2 seltener auf dem Körper davor als in `static`
>   (die Hand verdeckt ihn), bei allen fünf Netzen.

**Ergebnis.** `near_all`, Verlust gegenüber `static`, und `miss_stay_prev` für Ziel 2 / Ziel 3:

| Netz | static | live (Verlust) | away (Verlust) | away / live | auf dem Körper davor: static | live | away |
|---|---|---|---|---|---|---|---|
| sp4 Seed 0 | 0,716 | 0,552 (0,163) | 0,543 (0,172) | 1,05 | 0,03 / 0,05 | 0,13 / 0,16 | 0,09 / 0,08 |
| sp4 Seed 1 | 0,768 | 0,554 (0,214) | 0,548 (0,221) | 1,03 | 0,03 / 0,04 | 0,12 / 0,15 | 0,15 / 0,14 |
| sp4 Seed 2 | 0,761 | 0,561 (0,200) | 0,568 (0,193) | 0,96 | 0,04 / 0,06 | 0,16 / 0,16 | 0,11 / 0,14 |
| layer_s Seed 0 | 0,757 | 0,597 (0,160) | 0,570 (0,187) | 1,17 | 0,05 / 0,02 | 0,10 / 0,09 | 0,10 / 0,14 |
| layer_s Seed 2 | 0,632 | 0,494 (0,138) | 0,492 (0,140) | 1,02 | 0,01 / 0,02 | 0,08 / 0,10 | 0,07 / 0,06 |

`static` und `live` sind auf vier Stellen gleich dem ersten Lauf. Verfehlte Strecken zu Ziel 2 verdoppeln sich
etwa (z. B. sp4 Seed 0: 271 → 448 / 477 von 1800); der größte Teil endet weder nahe dem Ziel noch auf dem Körper
davor (84–93 %).

**Vergleich mit der Vorhersage.** (1) Getroffen: exakt gleich. (2) Getroffen: `away` verliert bei allen fünf
Netzen das 0,96- bis 1,17-fache des `live`-Verlusts (vorhergesagt: mindestens die Hälfte); deutlicher als
erwartet, Verdecken trägt nichts Messbares bei. (3) Verfehlt, in die Gegenrichtung: In `live` enden verfehlte
Strecken zu Ziel 2 bei allen fünf Netzen öfter auf dem Körper davor (0,08–0,16) als in `static` (0,01–0,05). Die
Begründung „die Hand verdeckt ihn“ war falsch: In `away` (Hand nicht dort) ist der Anteil ebenso hoch
(0,07–0,15). Bilanz: 2 getroffen, 1 verfehlt.

**Schluss.** (a) Der Verlust durch den Arm ist Ablenkung durch ein unbekanntes Bild im Blickfeld, nicht Verdecken:
Wo die Hand liegt, ist gleich, solange sie im Bild ist. (b) Ein Teil der Ablenkung zeigt sich als Hängenbleiben:
Mit Arm im Bild bleibt der Blick öfter auf dem gerade gefundenen Körper oder kehrt dorthin zurück. Das passt zur
Karte mit Verlauf (Eintrag „Form oder Lage“): Ein geändertes Bild stört offenbar auch die Spur „hier war ich
schon“. Der größere Teil der Fehler landet aber woanders; wohin genau, ist nicht gemessen. (c) Für den Prüfstand
heißt das: Bilder mit Arm im Blickfeld (beliebige Lage) gehören ins Training oder zumindest in die Prüfung. Eine
gezielte Lage über dem Körper ist dafür nicht nötig. Das ist ein Mangel der Trainingsdaten, nicht der
Netze, und kein Fix um ein Unvermögen herum: Im Roboter ist der Arm immer im Bild. (d) Grenzen: nur die fünf
gelösten Gitter-Läufe, kinematischer Arm, eine freie Stelle je Szene.

**Belege.** `results/robot_live_loop_away.jsonl` (18 Zeilen), Vergleich mit `results/robot_live_loop.jsonl`.

## 2026-11-19 — Nachmessung: Auch mit gemerkter Vorlage und bei drei Zielen wird ein falscher Körper kaum verlassen

**Frage.** Rest der Messung „Wird ein falscher Körper verlassen?“ (Eintrag 2026-11-18, Teil-Messung): Gilt das
Ergebnis auch auf `robot_loop_cue_f32`, `robot_loop_blind_f32` und bei drei Zielen? Dazu die 7 Zeilen der
Lage-Auslese (`loop_where_probe.py`, 12000-Netze), die am 2026-11-18 ebenfalls wegen Speichermangel fehlten.

**Gemacht.** Auf Wunsch des Nutzers neu gestartet, lokal und streng nacheinander (jeder Schritt wartet, bis keine
andere Auswertung läuft). `finds_loop_eval.py` mit `recover`: `robot_loop_cue_f32` und `robot_loop_blind_f32` (6
Netze `+refl`, Seeds 0–2, 1500 Startszenen), drei Ziele mit 24000 Updates (layer_s und sp4, 6 Seeds).
`loop_where_probe.py`: layer_s_am4 Seed 2, layer_s und sp4 Seeds 0–2 (12000 Updates). Alle Läufe vollständig.
Offener Punkt (wörtlich aus „Laufend / offen“):

> - Rest der Messung „Wird ein falscher Körper verlassen?“ (abgebrochen 2026-11-18 wegen Speichermangel): die
>   Läufe `robot_loop_cue_f32`, `robot_loop_blind_f32` (6 Netze `+refl`, Seeds 0–2) und drei Ziele (24000
>   Updates) mit `recover`; es gelten die Punkte (3) und (4) der Vorhersage im Eintrag „Falscher Körper“ vom
>   2026-11-18, unverändert.

Die Punkte der Vorhersage vom 2026-11-18: (2) Abdriften kommt kaum vor: Wer nach dem ersten Schritt nahe ist,
steht am Ende in höchstens 0,03 auf einem falschen Körper (alle Aufgaben und Netze). (3) Mit gemerkter Vorlage
verlassen die Gitter-Netze den falschen Körper nicht öfter: nahe am Ende höchstens 0,10 über cnn auf
`robot_loop_f32` (cnn 0,26, Grenze also 0,36). (4) Drei Ziele, sp4: Bei den Strecken zu B und zum dritten Ziel
ist von den Läufen auf einem falschen Körper nach dem ersten Schritt am Ende höchstens 0,30 nahe dem Ziel.

**Ergebnis.** Spannen über die Seeds. „falsch“ = nach dem ersten Schritt der Strecke auf einem falschen Körper,
„davon nahe“ / „davon noch falsch“ = am Ende der Strecke.

| Aufgabe | Netz | falsch | davon nahe | davon noch falsch | Abdriften |
|---|---|---|---|---|---|
| cue | layer_s, sp4, am4, hier_s | 0,08–0,22 | 0,03–0,08 | 0,91–0,96 | ≤ 0,002 |
| cue | attnmem, vitmem | 0,32–0,58 | 0,03–0,12 | 0,86–0,96 | ≤ 0,004 |
| blind | layer_s, sp4, am4, hier_s | 0,08–0,17 | 0,07–0,12 | 0,87–0,93 | ≤ 0,003 |
| blind | attnmem, vitmem | 0,26–0,43 | 0,08–0,13 | 0,84–0,89 | ≤ 0,003 |
| drei Ziele, Strecke B / C | sp4 (6 Seeds) | 0,15–0,19 | 0,13–0,18 | 0,80–0,85 | ≤ 0,003 |
| drei Ziele, Strecke B / C | layer_s gelöst (0, 2, 7) | 0,16–0,25 | 0,10–0,16 | 0,82–0,89 | ≤ 0,004 |
| drei Ziele, Strecke B / C | layer_s eingebrochen (1, 3, 4) | 0,47–0,62 | 0,02–0,03 | 0,96–0,98 | ≤ 0,009 |

Strecke A bei drei Zielen: falsch 0,10–0,14, davon nahe 0,05–0,16. Lage-Auslese, neue Zeilen: Lage A nach
Schritt 8 layer_s 0,90 und sp4 0,92–0,93 (Boden „view“ 0,40–0,47), layer_s_am4 Seed 2 0,95 (0,40).

**Vergleich mit der Vorhersage.** (2) Getroffen, jetzt für alle Aufgaben: höchstens 0,009 (eingebrochene
layer_s-Läufe, dritte Strecke). (3) Getroffen: Gitter-Netze nahe am Ende 0,03–0,12 (Grenze 0,36). Sie kommen sogar
seltener weg als cnn (0,26) und etwa so selten wie auf `robot_loop_f32` (0,09–0,12). (4) Getroffen: sp4
0,13–0,18 (Grenze 0,30). Zusammen mit dem Teil vom 2026-11-18 ((1) getroffen): 4 von 4 getroffen.

**Schluss.** (a) Das Bild ist auf allen Stufen der Schleife dasselbe: Wer nach dem ersten Schritt auf einem
falschen Körper steht, steht dort am Ende in 0,80–0,98 der Fälle noch, und vom richtigen Körper driftet praktisch
niemand weg. Die Schleife korrigiert keine Verwechslung, auch nicht mit gemerkter Vorlage. (b) Eine gemerkte
Vorlage macht das Weglaufen eher seltener (cue: Gitter 0,03–0,08 gegen cnn ohne Gedächtnis 0,26 auf
`robot_loop_f32`). Das stützt die Deutung vom 2026-11-18: Das Gedächtnis hält die einmal getroffene Entscheidung
fest. (c) Die eingebrochenen layer_s-Läufe stehen auf Strecke B und C zu 0,47–0,62 auf einem falschen Körper und
kommen fast nie weg (0,02–0,03). Das passt dazu, dass sie B und C beim Losgehen verlieren (Eintrag „eingebrochene
layer_s-Läufe“). (d) Lage-Auslese: Die neuen Zeilen ändern die Schlüsse des Eintrags „attnmem und vitmem“ nicht.
Auch layer_s und sp4 mit 12000 Updates bauen die Karte erst über die Schritte (0,90–0,93 gegen Boden 0,40–0,47).
(e) Für die Agenda: Ein Netz, das einen Fehlgriff selbst bemerkt und den Körper verlässt, müsste das eigens
lernen. Im Training kommt „auf falschem Körper, geh weg“ nur als einzelner Lehrerschritt vor, nicht als Folge.

**Belege.** `results/finds_loop.jsonl` (Zeilen mit `recover` für `robot_loop_cue_f32`, `robot_loop_blind_f32`,
`robot_loop_three_f32` mit `ckpt` `robot_loop_three_f32_24k`), `results/loop_where_probe.jsonl` (jetzt 18 Zeilen
für `robot_loop_three_f32`).

## 2026-11-19 — Breiter Port-Anfang (`+pw`): kein einziger Lauf löst, die Henne-Ei-Deutung ist in dieser Form nicht bestätigt

**Frage.** Lernen attnmem und vitmem verlässlich, wenn die Adresse mit größerer Anfangs-Streuung startet (Prüfung
der Deutung aus dem Eintrag „attnmem und vitmem: ganz oder gar nicht“)?

**Gemacht.** Worker-Jobs `20261118-231457-pw_attnvit` (12 Läufe `+pw`) und `20261118-231457-base_attnvit` (6
Läufe ohne, Seeds 3, 4, 7), Commit 0428d41, drei Ziele, 12000 Updates. Danach lokal `finds_loop_eval.py` (1500
Startszenen). Die alte automatische Auswertung wurde durch eine gleichwertige mit Wartesperre ersetzt (siehe
Eintrag „Nachmessung“), am Ergebnis ändert das nichts. Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Breiter Port-Anfang für attnmem und vitmem (Prüfung der Henne-Ei-Deutung, 2026-11-18, eigene Entscheidung während
>   der Pause des Nutzers): Bei attnmem und vitmem geht die Adresse durch zwei klein beginnende lineare Abbildungen
>   (Ende des Vorlagen-Encoders, dann `cmd_in` als Muster auf dem Bild); die Gitter-Netze haben `+cell` (eine
>   Abbildung in jede Zelle). Neuer Namens-Zusatz `+pw`: beide Abbildungen starten 4-mal größer (gleiche Parameter;
>   Faktor vorher festgelegt, nicht abgestimmt). Am Anfang: Encoder-Streuung 0,010 → 0,038 (vitmem 0,030), Muster
>   auf dem Bild 0,005 → 0,087. Worker: `attnmem+refl+pw+rez3` und `vitmem+refl+pw+rez3` Seeds 0–4, 7, dazu
>   `attnmem+refl+rez3` und `vitmem+refl+rez3` Seeds 3, 4, 7 (mit den vorhandenen 0–2 sechs je Netz), drei Ziele,
>   12000 Updates. „Gelöst“ = `near_all` ≥ 0,20 (bisher Zufallsläufe 0,07, gelöste 0,32–0,45). Das ist eine Prüfung
>   der Ursache, kein Vorschlag für den Standard; ob `+pw` übernommen wird, entscheidet der Nutzer.
>   **Vorhersage vor dem Lauf (2026-11-18):** (1) Ohne `+pw` lösen attnmem und vitmem je 3 bis 5 von 6. (2) Mit
>   `+pw` lösen sie zusammen mindestens 11 von 12. (3) Mit `+pw` liegt die Encoder-Streuung bei Update 2000 in allen
>   12 Läufen bei mindestens 0,05 (ohne: 0,007–0,022). (4) Die gelösten Läufe mit `+pw` liegen im Mittel innerhalb
>   ±0,08 um die gelösten ohne: Der Anfang entscheidet, ob gelernt wird, kaum wie gut.

**Ergebnis.** `near_all` je Seed (0 / 1 / 2 / 3 / 4 / 7), „gelöst“ = mindestens 0,20:

| Netz | near_all | gelöst |
|---|---|---|
| attnmem | 0,07 / 0,32 / 0,37 / 0,18 / 0,44 / 0,07 | 3 von 6 (Seed 3 knapp darunter) |
| vitmem | 0,45 / 0,07 / 0,32 / 0,20 / 0,07 / 0,07 | 2 von 6 (Seed 3 mit 0,198 knapp darunter) |
| attnmem `+pw` | 0,07 / 0,07 / 0,07 / 0,07 / 0,10 / 0,07 | 0 von 6 |
| vitmem `+pw` | 0,07 / 0,07 / 0,10 / 0,07 / 0,10 / 0,07 | 0 von 6 |

Encoder-Streuung (`loop_refcurve.jsonl`) bei Update 0 / 2000 / 4000 / Ende:
- ohne `+pw`, alle 12 Läufe: 0,006–0,012 / 0,007–0,022 / 0,014–0,052 / 0,043–0,239.
- mit `+pw`: 0,023–0,048 / 0,013–0,082 / 0,012–0,054 / 0,020–0,065.
Die Streuung beginnt also größer, sinkt dann aber in 10 von 12 Läufen bis Update 2000 und wächst danach kaum.
Ohne `+pw` ist sie am Ende in allen Läufen viel größer als am Anfang (mindestens 0,043). Die neuen Basis-Läufe passen nicht ganz zur alten Trennung nach der
End-Streuung: vitmem Seed 4 endet bei 0,094 und liegt trotzdem bei Zufall, attnmem Seed 3 und vitmem Seed 3
liegen mit 0,084 / 0,119 dazwischen (0,18 / 0,20).

**Vergleich mit der Vorhersage.** (1) Teilweise: attnmem 3 von 6 getroffen, vitmem 2 von 6 verfehlt (knapp: Seed
3 0,198). (2) Klar verfehlt: 0 von 12 statt mindestens 11. (3) Verfehlt: Streuung bei Update 2000 nur in 1 von 12
Läufen mindestens 0,05 (vitmem Seed 1, 0,082). (4) Nicht prüfbar, kein Lauf mit `+pw` gelöst. Bilanz: 1 teilweise,
2 verfehlt, 1 nicht prüfbar.

**Schluss.** (a) Der breite Port-Anfang hilft nicht, er schadet: Mit `+pw` kommt kein Lauf über Zufall. Die
Deutung „der Encoder wächst zu langsam aus der kleinen Anfangs-Streuung“ ist in dieser Form nicht bestätigt. Eine
größere Anfangs-Streuung allein bringt die Form nicht ins Gedächtnis; das Training drückt sie zuerst wieder
herunter. (b) Ungeprüfte Vermutung zur Ursache: `+pw` vergrößert zwei Dinge zugleich, das Ende des
Vorlagen-Encoders und `cmd_in`, das Muster auf dem Bild (0,005 → 0,087). Ein so großes, anfangs zufälliges Muster
auf jedem Bild stört die Wahrnehmung. Das Netz lernt vermutlich zuerst, es zu dämpfen, und dämpft dabei den
Weg der Adresse mit. Trennen ließe sich das mit einem Lauf, der nur den Encoder vergrößert. (c) Die alte
Beobachtung bleibt: Gelöste Läufe haben am Ende eine größere Encoder-Streuung. Ob sie Ursache oder Folge des
Lernens ist, ist nach diesem Lauf offener als vorher. Mit sechs Seeds ist sie auch kein sauberer Trenner mehr
(vitmem Seed 4). (d) Lösequote ohne `+pw` mit sechs Seeds: attnmem 3/6, vitmem 2/6; zusammen mit den
Gitter-Netzen (sp4 6/6 bei 24000 Updates) bleibt der Abstand der Bauarten auf dieser Stufe bestehen. (e) `+pw`
wird nicht Standard; der Namens-Zusatz bleibt im Code, damit die Läufe nachvollziehbar sind.

**Belege.** `results/finds_loop.jsonl` (Zeilen `attnmem` / `vitmem` auf `robot_loop_three_f32`),
`results/loop_refcurve.jsonl` (18 neue Zeilen), `results/checkpoints/robot_loop_three_f32/`.

## 2026-11-19 — Korrektur: Die Zustands-Auslese misst bei attnmem und vitmem nur das Eingangs-Archiv

**Frage.** Hinweis aus dem Review von Gemini (REVIEW-2026-11-19.md, Abschnitt 2.2): Ist die Auslese aus dem
Zustand (`loop_goals_probe.py`, `loop_where_probe.py`) bei attnmem und vitmem mit den Gitter-Netzen vergleichbar?

**Gemacht.** Code gelesen (`netresearch/models/basic.py`, `AttnMem.forward`, `ViTMem.forward`), nichts gerechnet.

**Ergebnis.** Der Zustand von attnmem und vitmem ist ein Ringpuffer der letzten 16 Bild-Einbettungen `e_t`, so wie
sie aus dem Bild-Encoder kommen. Die Verarbeitung über die Zeit (Attention des aktuellen Bildes über den Puffer)
rechnet nur die Ausgabe und schreibt nichts zurück. Bei 12 Schritten fällt kein Eintrag heraus; die drei
Hinweis-Bilder liegen bis zum Ende unverändert im Puffer. Bei den Gitter-Netzen ist der Zustand dagegen das
Ergebnis der Rechnung und wird bei jedem Schritt überschrieben.

**Schluss.** Folgende Aussagen sind durch den Bau bedingt und keine Befunde über das Lernen:
- Eintrag „attnmem und vitmem: ganz oder gar nicht“, Schluss (c): „Gelernt halten attnmem und vitmem die Formen
  über den ganzen Lauf besser als jedes Gitter-Netz (nicht verdrängt)“. Gemessen ist nur, wie gut der Bild-Encoder
  die Form in eine Einbettung legt. Dass sie nicht verdrängt wird, folgt aus dem Puffer.
- Derselbe Eintrag, Schluss (e): „Bei attnmem und vitmem steckt die Karte schon im Zustand nach einem einzigen
  Bild“. Der Boden „view“ ist dort die Einbettung eines Bildes; die Karte im ganzen Zustand ist das Archiv aller
  Einbettungen, nicht eine gerechnete Karte.
- Die Folgerung „ihre Schwäche liegt im Nutzen, nicht im Behalten“ bleibt als Vermutung stehen, ist durch diese
  Auslese aber nicht gestützt.

Was gilt weiter: Bei den Läufen bei Zufall ist A schon direkt nach dem Hinweis kaum lesbar (0,39–0,42). Das ist
genau die Einbettung des Hinweis-Bildes, also ein Befund über den Encoder, und stützt die Deutung „Eingang statt
Gedächtnis“. Alle Aussagen über die Gitter-Netze (Verdrängen beim Losgehen, Karte und Notizblock bei sp4) sind
nicht betroffen.

Zusätzlich bestätigt (Review 2.1 und 2.2): Die Ports sind nicht gleich.
- Bei attnmem und vitmem erreicht die Vorlage die Laufschritte nur als ein Eintrag von 48 Werten im Puffer. Das
  aktuelle Bild wird im Bild-Encoder verarbeitet, ohne die gesuchte Form zu kennen.
- In den Laufschritten geht `ref_enc(0)` als konstantes Muster aufs Bild (`attach_cmd`). Bei den Gittern geht es
  als konstanter Vektor in jede Zelle (`+cell`).
- Der Rückstand von attnmem und vitmem auf den Schleifen-Stufen ist deshalb zum Teil eine Frage der Schnittstelle,
  nicht nur der Bauart.

**Belege.** `netresearch/models/basic.py` (AttnMem, ViTMem), `netresearch/train.py` (`run_sequence`: `ref_enc`
wird auch auf das leere Bild angewendet), `netresearch/models/__init__.py` (`attach_cmd`).

## 2026-11-19 — Live-Test mit der Prüfstands-Regel „Bild verlassen“: bitgleich, die Regel erklärt nichts

**Frage.** Ändert die Prüfstands-Regel für Schritte aus dem Bild (Hinweis Review Gemini 2.4) das Live-Ergebnis,
und erklärt sie die leicht höheren `static`-Werte?

**Gemacht.** `netresearch_live_loop.py` mit `out_rule: bench` und einem Bild je Armstellung (Robot-Commit
a892395), dieselben 12 Netze und 150 Szenen, `static` und `live`. Vorhersage vor dem Lauf (wörtlich aus „Laufend /
offen“):

> - Live-Test mit der Prüfstands-Regel für „Bild verlassen“ (2026-11-19, Hinweis Review 2.4): Im Prüfstand
>   (`finds_loop_eval.py`) beendet ein Schritt aus dem Bild den Lauf, alle späteren Ziele zählen als verfehlt. Im
>   Live-Skript blieb der Blick bisher einfach stehen. Jetzt gleich wie im Prüfstand (Feld `out_rule: bench`, dazu
>   `out` = Zahl der Läufe, die das Bild verlassen). Außerdem wird je Schritt nur ein Bild je Armstellung gerendert
>   (Ergebnis unverändert, schneller). Neu gemessen: dieselben 12 Netze, dieselben 150 Szenen, `static` und `live`.
>   Vor dem Lauf gesehen: Orakel 1,00 in allen Bedingungen (5 Szenen).
>   **Vorhersage vor dem Lauf (2026-11-19):** (1) Die Regel ändert fast nichts: `near_all` je Netz und Bedingung
>   höchstens 0,01 unter dem ersten Lauf, weil der Blick in diesen Szenen kaum das Bild verlässt (höchstens 1 % der
>   Läufe). (2) Damit erklärt die Regel die leicht höheren `static`-Werte nicht: Weiterhin liegen mindestens 8 von 12
>   Netzen über dem Prüfstand. (3) Spearman Prüfstand–live bleibt mindestens 0,95. (4) Der Lauf `live` ist mindestens
>   dreimal so schnell wie vorher (vorher 262–356 s je Netz).

**Ergebnis.** Alle 24 Werte `near_all` sind auf vier Stellen gleich dem ersten Lauf. Von 43 200 Läufen
(12 Netze × 2 Bedingungen × 1800) verlässt genau einer das Bild (attnmem Seed 2, `live`), und der war am
betroffenen Ziel ohnehin verfehlt. `static` liegt weiter in 9 von 12 Netzen über dem Prüfstand. Laufzeit je Netz
`live` 47–86 s statt 262–356 s (3,1- bis 7,5-mal schneller), `static` unverändert 34–37 s.

**Vergleich mit der Vorhersage.** (1) Getroffen: Änderung 0,000 (Grenze 0,01), 1 Lauf aus dem Bild. (2) Getroffen:
9 von 12 über dem Prüfstand. (3) Getroffen: Spearman unverändert (die Live-Werte sind bitgleich). (4) Getroffen:
mindestens 3,1-mal schneller. Bilanz: 4 von 4.

**Schluss.** (a) Der Hinweis aus dem Review war ein echter Unterschied im Code, wirkt in diesen Szenen aber nicht:
Der Blick verlässt das Bild praktisch nie. Die Zahlen des ersten Live-Tests bleiben gültig. (b) Die leicht
höheren `static`-Werte (Mittel +0,010) bleiben unerklärt. Übrig sind die eigenen Szenen des Live-Skripts (eigene
Saat, eigener Szenenbau); geprüft ist das nicht. (c) Der schnellere Live-Test macht größere Prüfungen bezahlbar
(12 Netze, beide Bedingungen, etwa 25 statt 75 Minuten).

**Belege.** `results/robot_live_loop_v2.jsonl` (26 Zeilen, Felder `out` und `out_rule`).

## 2026-11-20 — `+rv`, Etappe 1 (drei Ziele): Endstand bei 24000 Updates gleich, bei 12000 eher etwas tiefer

**Frage.** Ändert der neue Standard `+rv` (ein Schritt ohne Vorlage sendet keinen Befehl) die Ergebnisse auf der
Stufe „drei Ziele nacheinander“?

**Gemacht.** Worker-Jobs `20261119-083513-rv_three_grid` (12 Läufe, 346 min mit 6 Prozessen),
`20261119-083513-rv_three_attnvit` (12 Läufe, 167 min) und `20261119-203605-rv_three24k` (12 Läufe, 530 min mit
12 Prozessen; der erste Versuch `154959` scheiterte nach 1 min an einem Fehler beim Einreichen, ohne
`--module curriculum`). Danach lokal `finds_loop_eval.py`, 1500 Startszenen, Vergleich mit denselben Seeds ohne
`+rv`. Die Auswertung von attnmem und vitmem wurde einmal wegen knappen Arbeitsspeichers abgebrochen und
vollständig neu gerechnet. Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Neuer Standard `+rv` für Netze mit Vorlage, Etappe 1: drei Ziele (Nutzer 2026-11-19: „sauber vor Zeit“, Hinweis
>   Review Gemini 2.1). Mit `+rv` sendet ein Schritt ohne Vorlage keinen Befehl: kein Ausgang des
>   Vorlagen-Encoders, kein Muster aufs Bild (auch nicht dessen Bias). Die Schleifen-Aufgaben liefern dafür
>   ausdrücklich `ref_mask`. Ohne `+rv` sieht der Encoder in den Laufschritten das leere Bild, und
>   `ref_enc(0)` geht als konstanter Befehl in den Port. Geprüft (Commit mit dieser Vorhersage):
>   - alte Netze rechnen bitgleich;
>   - `+rv` hat bei gleichem Seed dieselben Anfangsgewichte;
>   - Laufschritte mit `+rv` = Netz ganz ohne Befehl (Unterschied 0);
>   - kein Gradient in den Adress-Weg aus Schritten ohne Vorlage;
>   - Rauchtest 300 Updates für attnmem und sp4.
>   Nebenbefund: Trainierte Netze ohne `+rv` nutzen `ref_enc(0)` stark (Ausgabe ändert sich um bis zu 7,6 bei
>   attnmem, 2,0 bei sp4, 0,7 bei layer_s), offenbar als Zeichen „jetzt Laufphase“. Mit `+rv` müssen sie das aus
>   dem Bild lesen (in den Hinweis-Schritten ist es leer).
>   Worker, 6 Prozesse: (A) layer_s, sp4, am4, hier_s mit `+cell+refl+rv+rez3`, Seeds 0–2, 12000 Updates; (B)
>   attnmem, vitmem mit `+refl+rv+rez3`, Seeds 0–4, 7, 12000 Updates; (C) layer_s, sp4 mit `+rv`, Seeds 0–4, 7, 24000
>   Updates. Vergleich jeweils mit denselben Seeds ohne `+rv`.
>   **Vorhersage vor dem Lauf (2026-11-19):** (1) Gitter-Netze, 12000 Updates: Das Mittel von `near_all` je Bauart
>   liegt innerhalb ±0,08 um den Wert ohne `+rv`. Der konstante Befehl war für sie nur ein Zeichen für die
>   Laufphase, das Bild liefert dasselbe. (2) attnmem und vitmem: Mit `+rv` lösen zusammen 3 bis 7 von 12
>   (`near_all` ≥ 0,20; ohne: 5 von 12). Das Muster `ref_enc(0)` ist am Anfang zu klein, um über Lernen oder
>   Nicht-Lernen zu entscheiden. (3) 24000 Updates: sp4 löst 6 von 6, layer_s 2 bis 4 von 6 (ohne: 6 und 3). (4)
>   Gelöste Läufe liegen je Bauart im Mittel innerhalb ±0,05 um die gelösten ohne `+rv`. Kurz: `+rv` macht die
>   Schnittstelle sauber, ändert die Ergebnisse dieser Stufe aber nicht messbar.

**Ergebnis.** `near_all`, ohne → mit `+rv`. Bei 12000 Updates Seeds 0 / 1 / 2 (attnmem, vitmem: 0 / 1 / 2 / 3 / 4 /
7), „gelöst“ ab 0,20. Bei 24000 Updates Seeds 0 / 1 / 2 / 3 / 4 / 7, „gelöst“ ab 0,45 wie im Eintrag „Lösequote
mit sechs Seeds“.

| Netz | ohne `+rv` | mit `+rv` | Mittel | gelöst |
|---|---|---|---|---|
| layer_s, 12k | 0,54 / 0,59 / 0,18 | 0,21 / 0,52 / 0,18 | 0,435 → 0,303 | 2 → 2 |
| sp4, 12k | 0,52 / 0,61 / 0,19 | 0,27 / 0,65 / 0,25 | 0,443 → 0,388 | 2 → 3 |
| am4, 12k | 0,14 / 0,35 / 0,08 | 0,10 / 0,21 / 0,12 | 0,191 → 0,143 | 1 → 1 |
| hier_s, 12k | 0,14 / 0,13 / 0,15 | 0,15 / 0,15 / 0,13 | 0,142 → 0,141 | 0 → 0 |
| attnmem, 12k | 0,07 / 0,32 / 0,37 / 0,18 / 0,44 / 0,07 | 0,07 / 0,07 / 0,07 / 0,31 / 0,38 / 0,07 | 0,241 → 0,161 | 3 → 2 |
| vitmem, 12k | 0,45 / 0,07 / 0,32 / 0,20 / 0,07 / 0,07 | 0,56 / 0,07 / 0,07 / 0,44 / 0,07 / 0,07 | 0,195 → 0,213 | 2 → 2 |
| layer_s, 24k | 0,72 / 0,21 / 0,64 / 0,23 / 0,25 / 0,74 | 0,71 / 0,21 / 0,19 / 0,21 / 0,60 / 0,72 | 0,463 → 0,440 | 3 → 3 |
| sp4, 24k | 0,71 / 0,75 / 0,73 / 0,76 / 0,75 / 0,73 | 0,64 / 0,78 / 0,73 / 0,75 / 0,73 / 0,69 | 0,739 → 0,719 | 6 → 6 |

- Welche Seeds lösen, wechselt: attnmem verliert Seeds 1 und 2 und gewinnt Seed 3, vitmem verliert Seed 2 und
  gewinnt Seed 3, layer_s 24k verliert Seed 2 und gewinnt Seed 4 (0,60, tiefer als die übrigen gelösten).
- Bei den Gitter-Netzen mit 12000 Updates sinken vor allem die späteren Ziele: `near_goal` für Ziel 2 / 3
  layer_s 0,65 / 0,60 → 0,55 / 0,48, sp4 0,66 / 0,61 → 0,62 / 0,55, am4 0,45 / 0,42 → 0,42 / 0,37. Ziel 1 bleibt
  fast gleich (Abstand höchstens 0,013). hier_s ändert sich nicht.
- Der Trainingswert (`loop_refcurve.jsonl`) unterscheidet sich bei Update 2000 um höchstens 0,02, bei 6000 um
  höchstens 0,04 in beide Richtungen. Bei 12000 liegen layer_s und sp4 Seed 0 mit `+rv` tiefer (0,69 → 0,64). Bei 24000 Updates liegen alle Endwerte innerhalb 0,02,
  außer layer_s Seed 2 (0,72 → 0,63, eingebrochen) und Seed 4 (0,65 → 0,71, gelöst).

**Vergleich mit der Vorhersage.** (1) Teilweise: sp4 −0,06, am4 −0,05, hier_s 0,00 innerhalb ±0,08, layer_s −0,13
verfehlt. (2) Getroffen: 4 von 12 gelöst (Bereich 3–7). (3) Getroffen: sp4 6 von 6, layer_s 3 von 6. Die Schwelle
ist dabei nicht ausdrücklich genannt; gemeint war die des Bezugs „6 und 3“ (0,45). Mit der Schwelle 0,20 käme
layer_s ohne `+rv` auf 6 und mit auf 5 von 6, das liegt außerhalb des Bereichs. (4) Teilweise: bei 24000 Updates
getroffen (layer_s −0,02, sp4 −0,02). Bei 12000 Updates verfehlt bei layer_s (0,56 → 0,37), sp4 (0,57 → 0,39),
am4 (0,35 → 0,21) und vitmem (0,38 → 0,50), getroffen bei attnmem (−0,03). Mit nur 1 bis 3 gelösten Läufen je
Bauart ist dieser Mittelwert allerdings stark vom einzelnen Lauf abhängig. Bilanz: 2 getroffen, 2 teilweise.

**Schluss.** (a) Bei 24000 Updates ändert `+rv` den Endstand nicht: sp4 löst weiter 6 von 6, layer_s 3 von 6, die
gelösten Läufe liegen 0,02 tiefer. Der Unterschied der Bauarten (sp4 verlässlich, layer_s nicht) bleibt. (b) Bei
12000 Updates liegen die Gitter-Netze mit `+rv` eher etwas tiefer, und zwar bei den Zielen 2 und 3. Das passt zu
„lernen etwas langsamer“: Ohne `+rv` hatten sie mit `ref_enc(0)` ein festes Zeichen für die Laufphase, mit `+rv`
müssen sie das selbst aus dem Ablauf lernen. Mit drei Seeds je Bauart und einem einzelnen Lauf (layer_s Seed 0) als
größtem Beitrag ist das ein Hinweis, kein Befund. (c) Bei attnmem und vitmem entscheidet `+rv` nicht über Lernen
oder Nicht-Lernen insgesamt (5 → 4 von 12), es mischt aber neu, welche Seeds lernen. Das Ergebnis auf dieser Stufe
ist bei ihnen also stark vom Zufall des einzelnen Laufs abhängig, und eine Lösequote braucht mehr als sechs Seeds.
(d) Ab jetzt gilt `+rv` für neue Läufe mit Vorlage. Vergleiche nur innerhalb derselben Schnittstelle (mit oder ohne
`+rv`); die alten Zahlen bleiben als Bezug gültig. (e) Zum Worker: 12 Läufe mit 24000 Updates brauchten mit 12
Prozessen 530 min, die beiden 6er-Jobs vorher zusammen 652 min.

**Belege.** `results/finds_loop.jsonl` (36 Zeilen `*+rv*` auf `robot_loop_three_f32`, davon 12 mit `ckpt`
`robot_loop_three_f32_24k`), `results/loop_refcurve.jsonl` (36 neue Zeilen), `results/checkpoints/robot_loop_three_f32/`
und `robot_loop_three_f32_24k/`.

## 2026-11-20 — `+rv`, Etappe 2 (cue, blind, two): mit nur einem Hinweis-Schritt lernen mehr Läufe die Adresse nicht

**Frage.** Ändert `+rv` (ein Schritt ohne Vorlage sendet keinen Befehl) die Ergebnisse auf den Stufen „Hinweis mit
Ansicht“ (cue), „Hinweis allein“ (blind) und „zwei Ziele“ (two)?

**Gemacht.** Worker-Jobs `20261120-060819-rv_cue` (271 min), `20261120-060819-rv_blind` (194 min) und
`20261120-060820-rv_two` (359 min), je 6 Netze × Seeds 0–2, 12000 Updates, 6 Prozesse, Commit dca3bed. Danach
lokal `finds_loop_eval.py`, 1500 Startszenen. Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - `+rv`, Etappe 2: dieselben 6 Netze (layer_s, sp4, am4, hier_s mit `+cell+refl+rv+rez3`, attnmem und vitmem
>   mit `+refl+rv+rez3`), Seeds 0–2, 12000 Updates, auf `robot_loop_cue_f32`, `robot_loop_blind_f32` und
>   `robot_loop_two_f32`. Vergleich mit denselben Seeds ohne `+rv`. Maß: `near` nach dem letzten Schritt (cue,
>   blind), `near_both` (two). Mittel ohne `+rv` (Seeds 0–2):
>   - cue: layer_s 0,888, sp4 0,880, am4 0,812, hier_s 0,861, attnmem 0,680, vitmem 0,528;
>   - blind: layer_s 0,906, sp4 0,907, am4 0,849, hier_s 0,855, attnmem 0,719, vitmem 0,649;
>   - two: layer_s 0,718, sp4 0,718, am4 0,570, hier_s 0,551, attnmem 0,251, vitmem 0,234.
>   **Vorhersage vor dem Lauf (2026-11-20):** (1) cue und blind, Gitter-Netze: Mittel je Bauart innerhalb ±0,03 um
>   den Wert ohne `+rv`. Mit nur einem Ziel gibt es nach dem Hinweis nur eine Laufphase; das Zeichen `ref_enc(0)`
>   trägt dort kaum Information. (2) cue und blind, attnmem und vitmem: Mittel je Bauart innerhalb ±0,10 (sie
>   streuen schon ohne `+rv` stark, vitmem cue 0,40–0,70). (3) two, Gitter-Netze: Mittel je Bauart höchstens 0,08
>   unter dem Wert ohne `+rv` und höchstens 0,03 darüber; im Mittel der vier Bauarten tiefer (wie bei drei Zielen,
>   Etappe 1, Schluss b). (4) two, attnmem und vitmem: innerhalb ±0,12. (5) In allen drei Aufgaben liegen die vier
>   Gitter-Netze im Mittel weiter über attnmem und vitmem.

**Ergebnis.** Je Seed 0 / 1 / 2, ohne → mit `+rv` (cue, blind: `near` nach dem letzten Schritt; two: `near_both`):

| Netz | cue | blind | two |
|---|---|---|---|
| layer_s | 0,90 / 0,90 / 0,87 → 0,85 / 0,89 / 0,81 (−0,04) | 0,90 / 0,92 / 0,89 → 0,92 / 0,91 / 0,87 (−0,01) | 0,73 / 0,70 / 0,73 → 0,70 / 0,74 / 0,72 (0,00) |
| sp4 | 0,85 / 0,87 / 0,92 → 0,57 / 0,85 / 0,89 (−0,11) | 0,89 / 0,92 / 0,92 → 0,45 / 0,91 / 0,93 (−0,14) | 0,71 / 0,73 / 0,71 → 0,73 / 0,76 / 0,75 (+0,03) |
| am4 | 0,85 / 0,78 / 0,81 → 0,79 / 0,77 / 0,77 (−0,03) | 0,84 / 0,87 / 0,84 → 0,86 / 0,86 / 0,76 (−0,02) | 0,54 / 0,61 / 0,56 → 0,40 / 0,57 / 0,48 (−0,09) |
| hier_s | 0,86 / 0,86 / 0,87 → 0,71 / 0,85 / 0,86 (−0,05) | 0,85 / 0,85 / 0,87 → 0,85 / 0,86 / 0,88 (+0,01) | 0,58 / 0,53 / 0,55 → 0,62 / 0,56 / 0,63 (+0,05) |
| attnmem | 0,69 / 0,68 / 0,67 → 0,71 / 0,73 / 0,64 (+0,02) | 0,76 / 0,72 / 0,68 → 0,67 / 0,80 / 0,77 (+0,03) | 0,15 / 0,42 / 0,19 → 0,14 / 0,43 / 0,32 (+0,05) |
| vitmem | 0,70 / 0,40 / 0,48 → 0,45 / 0,31 / 0,31 (−0,17) | 0,64 / 0,57 / 0,74 → 0,42 / 0,31 / 0,32 (−0,30) | 0,40 / 0,16 / 0,14 → 0,40 / 0,50 / 0,53 (+0,24) |

Mittel der vier Gitter-Netze ohne → mit: cue 0,861 → 0,801, blind 0,879 → 0,838, two 0,639 → 0,637. attnmem und
vitmem: cue 0,604 → 0,525, blind 0,684 → 0,547, two 0,242 → 0,386.

- Die Einbrüche bei cue und blind sind Läufe, die einen Körper ansteuern, aber nicht sicher den gesuchten
  (`near` + `other` am Ende 0,96–0,99). Bei Zufall unter drei Körpern läge `near` bei etwa 0,31.
  - Auf Zufall: vitmem cue Seeds 1 und 2 (0,308), blind Seeds 1 und 2 (0,309 / 0,321). Ohne `+rv` lag kein
    vitmem-Lauf auf diesen beiden Stufen so tief (niedrigster 0,404).
  - Dazwischen: vitmem Seed 0 (0,45 / 0,42), sp4 Seed 0 (0,57 / 0,45), hier_s Seed 0 auf cue (0,71).
- Der Trainingswert zeigt dasselbe: sp4 Seed 0 endet mit `+rv` bei 0,69 (cue) und 0,67 (blind), die anderen
  sp4-Läufe bei 0,78–0,80. Er trennt sich zwischen Update 4000 und 8000.
- Bei two lösen mit `+rv` alle drei vitmem-Läufe (`near_a` 0,59–0,68), ohne nur Seed 0.
- Encoder-Streuung (`ref_curve`, Streuung der Ausgabe über 256 Vorlagen) bei Update 2000 / 4000: sp4 Seed 0
  startet mit `+rv` spät (cue 0,007 / 0,086, blind 0,010 / 0,103; die übrigen sp4-Läufe 0,02–0,94 / 0,59–1,55).
  Bei vitmem gibt es kein einheitliches Bild: blind mit `+rv` kleiner (0,016–0,026 bei 4000, ohne 0,049–0,090),
  cue Seed 2 mit `+rv` dagegen am größten von allen (1,23) und trotzdem auf Zufall.

**Vergleich mit der Vorhersage.** (1) Verfehlt: 3 von 8 innerhalb ±0,03 (blind layer_s, am4, hier_s); cue alle
vier darunter (−0,03 bis −0,11), blind sp4 −0,14. (2) Teilweise: attnmem getroffen (+0,02 / +0,03), vitmem klar
verfehlt (−0,17 / −0,30). (3) Teilweise: layer_s 0,00 und sp4 +0,030 im Bereich, am4 −0,09 und hier_s +0,05
außerhalb; das Mittel der vier liegt 0,002 tiefer, also praktisch gleich. (4) Teilweise: attnmem +0,05 getroffen,
vitmem +0,24 verfehlt. (5) Getroffen: Die Gitter-Netze liegen in allen drei Aufgaben im Mittel klar über attnmem
und vitmem. Bilanz: 1 getroffen, 3 teilweise, 1 verfehlt.

**Schluss.** (a) `+rv` ist nicht neutral. Mit nur einem Hinweis-Schritt (cue, blind) lernen mehr Läufe die
Adresse nicht: vitmem 4 von 6 auf Zufall (ohne 0 von 6), dazu sp4 Seed 0 auf beiden Stufen halb. Das gleicht dem
Muster der älteren Läufe mit `+ref` (vor `+refl`): Dort lagen auf cue sp4 Seeds 0 und 1 und vitmem Seeds 1 und 2
auf Zufall. (b) Bei zwei Hinweis-Schritten (two) ist es umgekehrt:
vitmem löst 3 von 3 (ohne 1 von 3), die Gitter-Netze bleiben im Mittel gleich. (c) Warum, ist ungeklärt. Was sich
zwischen den Stufen unterscheidet: Zahl der Hinweis-Schritte (1 gegen 2), Länge des Laufs (4 gegen 6) und bei cue
die Ansicht im Hinweis-Schritt. Eine Vermutung, ungeprüft: Ohne `+rv` lieferte `ref_enc(0)` in jedem Laufschritt
ein kleines Signal durch den Vorlagen-Weg, und dieses Signal half, den Weg früh in Gang zu bringen. Mit einem
einzigen Hinweis-Schritt fehlt dann fast jeder Gradient in den Encoder. Für sp4 Seed 0 passt der späte Start der Encoder-Streuung
dazu, für vitmem nicht (cue Seed 2). (d) Mit drei Seeds je Netz sind die
Unterschiede einzelner Bauarten unsicher. Für vitmem auf cue und blind (4 von 6 auf Zufall gegen 0 von 6) ist er
deutlich. (e) Der Beschluss „`+rv` ist Standard“ (Etappe 1, Schluss d) ist damit offen. Sauber ist die
Schnittstelle mit `+rv`; sie macht das Lernen aber auf den Stufen mit einem Hinweis-Schritt unzuverlässiger. Bevor
wir festlegen, sollte geprüft werden, ob das am Fehlen des Gradienten liegt (siehe Vermutung c).

**Belege.** `results/finds_loop.jsonl` (Zeilen `*+rv*` auf `robot_loop_cue_f32`, `robot_loop_blind_f32`,
`robot_loop_two_f32`, je 18), `results/loop_refcurve.jsonl` (54 neue Zeilen), `results/checkpoints/robot_loop_{cue,blind,two}_f32/`.

## 2026-11-21 — `+rv` mit einem Hinweis-Schritt, mehr Seeds: bei vitmem bestätigt (6 von 12 auf Zufall, ohne 0 von 12), bei sp4 nicht

**Frage.** Ist der Befund aus Etappe 2 echt: Lernen mit `+rv` auf cue und blind mehr Läufe die Adresse nicht?

**Gemacht.** Worker-Jobs `20261120-234122-rvseeds_blind` (102 min) und `20261120-234122-rvseeds_cue` (105 min),
je 12 Läufe mit 14 Prozessen, Commit 70b6c29. Danach lokal `finds_loop_eval.py`, 1500 Startszenen. Zusammen mit
Etappe 2 sind es je Netz, Aufgabe und Variante 6 Läufe (Seeds 0–4, 7). Vorhersage vor dem Lauf (wörtlich aus
„Laufend / offen“):

> - `+rv` mit einem Hinweis-Schritt, Nachmessung mit mehr Seeds (Auftrag Nutzer 2026-11-20): Ist der Befund aus
>   Etappe 2 echt (vitmem auf cue und blind mit `+rv` 4 von 6 Läufen auf Zufall, ohne 0 von 6; sp4 Seed 0 halb
>   eingebrochen)? vitmem `+refl+rez3` und `+refl+rv+rez3`, layer_s_sp4 `+cell+refl+rez3` und `+cell+refl+rv+rez3`,
>   auf `robot_loop_cue_f32` und `robot_loop_blind_f32`, Seeds 3, 4, 7, 12000 Updates: 24 Läufe, Worker mit 14
>   Prozessen. Maß wie in Etappe 2: `near` nach dem letzten Schritt. „Auf Zufall“ heißt `near` ≤ 0,35,
>   „eingebrochen“ bei sp4 heißt `near` < 0,75 (gelernte sp4-Läufe bisher 0,85–0,93).
>   **Vorhersage vor dem Lauf (2026-11-20):** (1) vitmem mit `+rv`: mindestens 3 der 6 neuen Läufe auf Zufall; ohne
>   `+rv`: höchstens 1 von 6. (2) Zusammen mit Seeds 0–2 (12 Läufe je Variante) ist der Unterschied bei vitmem im
>   exakten Test nach Fisher (einseitig) p < 0,05. (3) sp4 mit `+rv`: mindestens 1 der 6 neuen Läufe eingebrochen;
>   ohne `+rv`: keiner. (4) sp4-Läufe, die nicht eingebrochen sind, liegen mit und ohne `+rv` im Mittel höchstens
>   0,03 auseinander: `+rv` entscheidet über Lernen oder Nicht-Lernen, nicht über die Güte danach.

**Ergebnis.** `near` nach dem letzten Schritt, Seeds 0 / 1 / 2 / 3 / 4 / 7 (die ersten drei aus Etappe 2):

| Netz | Aufgabe | ohne `+rv` | mit `+rv` |
|---|---|---|---|
| vitmem | cue | 0,70 / 0,40 / 0,48 / 0,62 / 0,70 / 0,74 | 0,45 / 0,31 / 0,31 / 0,52 / 0,47 / 0,58 |
| vitmem | blind | 0,64 / 0,57 / 0,74 / 0,62 / 0,43 / 0,45 | 0,42 / 0,31 / 0,32 / 0,82 / 0,31 / 0,35 |
| sp4 | cue | 0,85 / 0,87 / 0,92 / 0,88 / 0,90 / 0,89 | 0,57 / 0,85 / 0,89 / 0,86 / 0,90 / 0,85 |
| sp4 | blind | 0,89 / 0,92 / 0,92 / 0,90 / 0,91 / 0,91 | 0,45 / 0,91 / 0,93 / 0,91 / 0,86 / 0,82 |

- vitmem auf Zufall (`near` ≤ 0,35): mit `+rv` 6 von 12 (cue 2, blind 4), ohne 0 von 12 (niedrigster 0,40).
  Exakter Test nach Fisher, einseitig: p = 0,007. Mittel aller 12 Läufe ohne → mit: 0,590 → 0,430.
- Die neuen Läufe auf Zufall sind blind Seed 4 (0,307) und Seed 7 (0,348). Bei cue liegen die neuen
  `+rv`-Läufe bei 0,47–0,58, also unter allen neuen Läufen ohne `+rv` (0,62–0,74), aber über Zufall.
- sp4 eingebrochen (`near` < 0,75): mit `+rv` 2 von 12 (beide Seed 0), ohne 0 von 12; p = 0,24. Die 6 neuen
  `+rv`-Läufe liegen alle bei 0,82–0,91.
- sp4, nicht eingebrochene Läufe im Mittel: ohne 0,896 (12 Läufe), mit 0,877 (10 Läufe), Abstand 0,019. Nur die
  neuen Seeds: 0,899 gegen 0,865, Abstand 0,034.

**Vergleich mit der Vorhersage.** (1) Teilweise: mit `+rv` 2 der 6 neuen Läufe auf Zufall (vorhergesagt mindestens
3), ohne 0 von 6 (getroffen). (2) Getroffen: p = 0,007. (3) Verfehlt: kein neuer sp4-Lauf mit `+rv` eingebrochen.
(4) Getroffen mit allen Läufen (0,019); nur mit den neuen Seeds knapp darüber (0,034). Bilanz: 2 getroffen, 1
teilweise, 1 verfehlt.

**Schluss.** (a) Für vitmem ist der Befund bestätigt: Mit einem einzigen Hinweis-Schritt macht `+rv` das Lernen
der Adresse deutlich unzuverlässiger (6 von 12 auf Zufall gegen 0 von 12), am stärksten bei blind, wo der
Hinweis-Schritt nur die Vorlage zeigt. (b) Für sp4 ist er nicht bestätigt. Die beiden Einbrüche kommen beide aus
Seed 0; mit den neuen Seeds sieht man keinen Unterschied der Lösequote. Die gelernten Läufe liegen mit `+rv` eher
etwas tiefer (0,02–0,03). (c) Zusammen mit Etappe 2 (two: vitmem mit `+rv` besser) hängt die Wirkung von `+rv`
also an der Bauart und an der Zahl der Hinweis-Schritte. Ein Standard, der vitmem auf einer Stufe hilft und auf
einer anderen schadet, ist keine reine Frage der Sauberkeit. (d) Die Ursache bleibt offen. Prüfbar ist die
Frage, ob die Netze ohne `+rv` vom festen Befehl `ref_enc(0)` als Zeichen für die Laufphase profitieren. Dafür
käme in Frage: Die Laufschritte senden ein eigenes, gelerntes Zeichen „keine Vorlage“, das nicht durch den
Vorlagen-Encoder geht. Hilft das vitmem so wie ohne `+rv`, liegt es am Zeichen, nicht am Gradienten in den
Encoder.

**Belege.** `results/finds_loop.jsonl` (24 neue Zeilen, Seeds 3, 4, 7 auf `robot_loop_cue_f32` und
`robot_loop_blind_f32`), `results/loop_refcurve.jsonl` (24 neue Zeilen), `results/checkpoints/robot_loop_{cue,blind}_f32/`.

## 2026-11-21 — Korrektur: Die Live-Tests liefen mit falscher Szenenfarbe

**Frage.** Beim Bau der Video-Aufzeichnung für den Live-Test (Auftrag Nutzer 2026-11-21) aufgefallen: Stimmt die
Farbe der Szenen im Live-Skript?

**Gemacht.** Code gelesen (`rdf_thalamus_sml/src/pc_cvnn/netresearch_live_loop.py`, `make_scene`;
`export_netresearch.py`, `_paint`). Danach korrigiert und mit dem neuen Video-Skript an drei Szenen angesehen.

**Ergebnis.** `make_scene` malt die drei Körper einer Szene in einer eigenen Zufallsfarbe. Die Farbe steht in
`geom_rgba` des Modells, nicht im gespeicherten Zustand `qpos`. Das Skript erzeugt zuerst alle 150 Szenen und
rechnet sie danach. Damit lief jede Szene in der Farbe der zuletzt erzeugten. Die Zeigebilder wurden dagegen beim
Erzeugen aufgenommen, also in der eigenen Farbe. In 149 von 150 Szenen hatten Zeigebild und Szene verschiedene
Farben; im Prüfstand (`gazeshapec`) haben sie dieselbe.

**Schluss.** (a) Betroffen sind alle Live-Zahlen: die Einträge „Erster Live-Test im Roboter-Simulator“, „Arm im
Bild: Ablenkung, nicht Verdecken“ und „Live-Test mit der Prüfstands-Regel“. Sie gelten nur unter Vorbehalt, bis
neu gemessen ist. (b) Weil `static` trotzdem nahe am Prüfstand lag (höchstens 0,04 Abstand), suchen die Netze
offenbar vor allem nach der Form, die Farbe des Zeigebilds spielt wenig Rolle. Das ist eine Deutung, keine Messung.
Die unerklärten leicht höheren `static`-Werte (Mittel +0,010) könnten hiermit zusammenhängen. (c) Korrigiert in
Robot-Commit 17c0b19: Die Szene trägt ihre Farbe, vor jeder Szene wird neu gemalt (`show_scene`), neue Zeilen tragen
`scene_colour: own`. Die Szenen selbst sind unverändert (die Farbe verbraucht keine Zufallszahlen). (d) Neu:
`netresearch_live_video.py` zeichnet einzelne Läufe als Video auf (gleiche Szenen und Regeln). Erster Test mit
layer_s_sp4, 24000 Updates, Seed 0, `live`, Szenen 0–2, Folgen A B C und A B A: 5 von 6 Läufen treffen alle drei
Ziele. Das ist ein Blick auf einzelne Läufe, keine Messung.

**Belege.** `rdf_thalamus_sml`, Commit 17c0b19; Wiki `befunde/netresearch-live-blickschleife.md` (Nachtrag
2026-11-21).

## 2026-11-21 — Live-Test mit eigener Szenenfarbe: die Befunde halten, sp4 war durch die falsche Farbe leicht benachteiligt

**Frage.** Ändern sich die Live-Befunde, wenn jede Szene in ihrer eigenen Farbe läuft (Korrektur vom selben Tag)?

**Gemacht.** `rdf_thalamus_sml/src/pc_cvnn/netresearch_live_loop.py` (Robot-Commit 17c0b19) gegen
`scripts/policy_server.py`, dieselben 12 Netze und 150 Szenen, Bedingungen `static`, `live` und `away`, lokal
(etwa 35 min). Orakel 1,00 in allen drei Bedingungen. Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Live-Test neu mit eigener Szenenfarbe (Auftrag Nutzer 2026-11-21, nach der Korrektur vom selben Tag):
>   dieselben 12 Netze (sp4 und layer_s 24000 Updates, vitmem und attnmem 12000, je Seeds 0–2), dieselben 150
>   Szenen (Saat 77000), Bedingungen `static`, `live` und `away` (vorher `away` nur für 5 Netze), Robot-Commit
>   17c0b19 -> `results/robot_live_loop_v3.jsonl`.
>   **Vorhersage vor dem Lauf (2026-11-21):** (1) Die Farbe spielt kaum eine Rolle: `static` je Netz höchstens 0,04
>   vom alten Wert. (2) Abstand `static` zum Prüfstand im Mittel der 12 Netze innerhalb ±0,02 (vorher +0,010).
>   (3) Der Arm kostet weiter: Gitter-Netze mit `static` ≥ 0,5 verlieren mit `live` 15–30 % (vorher 21–28 %).
>   (4) `away` gegen `live` je Netz mit `static` ≥ 0,2 im Verhältnis 0,9–1,2 (Ablenkung, nicht Verdecken, hält).
>   (5) Spearman Prüfstand–`live` mindestens 0,9.

**Ergebnis.** `near_all`, alter Wert (falsche Farbe) → neuer Wert:

| Netz | Seed | Prüfstand | `static` | `live` | Verlust | `away` | `away` / `live` |
|---|---|---|---|---|---|---|---|
| sp4, 24k | 0 | 0,714 | 0,716 → 0,759 | 0,552 → 0,581 | 23 % | 0,573 | 0,99 |
| sp4, 24k | 1 | 0,753 | 0,768 → 0,794 | 0,554 → 0,557 | 30 % | 0,558 | 1,00 |
| sp4, 24k | 2 | 0,732 | 0,761 → 0,780 | 0,561 → 0,586 | 25 % | 0,579 | 0,99 |
| layer_s, 24k | 0 | 0,721 | 0,757 → 0,758 | 0,597 → 0,582 | 23 % | 0,551 | 0,95 |
| layer_s, 24k | 1 | 0,210 | 0,217 → 0,221 | 0,201 → 0,206 | 7 % | 0,189 | 0,92 |
| layer_s, 24k | 2 | 0,637 | 0,632 → 0,637 | 0,494 → 0,493 | 23 % | 0,496 | 1,01 |
| vitmem | 0 | 0,448 | 0,432 → 0,441 | 0,377 → 0,372 | 16 % | 0,368 | 0,99 |
| vitmem | 1 | 0,071 | 0,073 → 0,080 | 0,070 → 0,067 | 17 % | 0,070 | 1,05 |
| vitmem | 2 | 0,315 | 0,309 → 0,321 | 0,261 → 0,267 | 17 % | 0,274 | 1,03 |
| attnmem | 0 | 0,068 | 0,077 → 0,073 | 0,070 → 0,067 | 8 % | 0,064 | 0,96 |
| attnmem | 1 | 0,319 | 0,342 → 0,328 | 0,279 → 0,272 | 17 % | 0,265 | 0,98 |
| attnmem | 2 | 0,370 | 0,393 → 0,396 | 0,322 → 0,318 | 20 % | 0,314 | 0,99 |

- `static` ändert sich bei 9 von 12 Netzen um höchstens 0,014. Die drei sp4-Läufe steigen: +0,019 bis +0,043.
- `static` liegt jetzt bei 11 von 12 Netzen über dem Prüfstand, im Mittel +0,019 (vorher +0,010).
- Spearman Prüfstand–`live` 0,951 (vorher 0,97), Prüfstand–`static` 0,993.

**Vergleich mit der Vorhersage.** (1) Teilweise: 11 von 12 innerhalb 0,04, sp4 Seed 0 mit +0,043 knapp darüber.
(2) Getroffen, knapp: +0,019 (Grenze ±0,02). (3) Getroffen: die fünf Gitter-Läufe mit `static` ≥ 0,5 verlieren
23–30 %. (4) Getroffen: `away` / `live` 0,92–1,05 bei allen 10 Netzen mit `static` ≥ 0,2. (5) Getroffen: 0,951.
Bilanz: 4 getroffen, 1 teilweise.

**Schluss.** (a) Die Befunde vom 19.11. halten: Der Prüfstand sagt die Rangfolge vorher (Spearman 0,95), der Arm
im Bild kostet die Gitter-Netze ein Viertel (23–30 %), und er stört durch Ablenkung, nicht durch Verdecken
(`away` gleich `live`, jetzt für alle 10 Netze über Zufall geprüft). Der Vorbehalt aus der Korrektur ist damit
aufgehoben; die neuen Zahlen ersetzen die alten. (b) Die falsche Farbe hat nur sp4 merklich geschadet (bis 0,04);
die anderen Bauarten suchen offenbar nur nach der Form. Warum gerade sp4 auf die Farbe des Zeigebilds achtet, ist
nicht geprüft. (c) Der leicht höhere Wert `static` gegenüber dem Prüfstand ist nicht die Farbe, er wird mit der
richtigen Farbe sogar größer (+0,019). Übrig bleiben die eigenen Szenen des Live-Skripts (eigene Saat, Schwerpunkt
aus dem Modell, Zeigebilder aus der Simulation). Für die Vorhersage der Rangfolge ist das unerheblich.

**Belege.** `results/robot_live_loop_v3.jsonl` (39 Zeilen, Feld `scene_colour: own`); Wiki
`befunde/netresearch-live-blickschleife.md`.

## 2026-11-21 — `+rvt` (gelerntes Zeichen „keine Vorlage“): bringt vitmem nicht zurück (4 von 12 auf Zufall, ohne `+rv` 0 von 12)

**Frage.** Fehlte vitmem mit `+rv` das feste Zeichen für die Laufphase (dann hilft `+rvt`) oder der Gradient, den
`ref_enc(0)` in jedem Laufschritt in den Vorlagen-Encoder gab (dann hilft `+rvt` nicht)?

**Gemacht.** Worker-Jobs `20261121-084252-rvt_cue` und `20261121-084253-rvt_blind` (je 105 min, 14 Prozesse,
Commit 7bdb562), je vitmem und sp4 × Seeds 0–4, 7, 12000 Updates. Danach lokal `finds_loop_eval.py`, 1500
Startszenen. Vergleich mit denselben Seeds ohne `+rv` und mit `+rv`. Vorhersage vor dem Lauf (wörtlich aus
„Laufend / offen“, Commit 7bdb562):

> - Gelerntes Zeichen „keine Vorlage“ (`+rvt`, Auftrag Nutzer 2026-11-21): Wie `+rv`, aber Laufschritte senden
>   statt nichts ein eigenes, gelerntes Zeichen (16 Werte, `model.no_ref`, Start bei 0), das wie ein gewöhnlicher
>   Befehl in den Port geht, nicht durch den Vorlagen-Encoder. Geprüft (`scripts/check_ref_valid.py`, Teil 6):
>   - gleiche Anfangsgewichte wie `+rv`, dazu das Zeichen bei 0;
>   - Hinweis-Schritte rechnen wie `+rv`, Laufschritte wie ein Befehl gleich dem Zeichen;
>   - kein Gradient in den Vorlagen-Encoder aus Laufschritten, aber in das Zeichen;
>   - Rauchtest 300 Updates (vitmem, sp4), das Zeichen lernt.
>   Frage: Fehlte vitmem mit `+rv` das feste Zeichen für die Laufphase (dann hilft `+rvt`) oder der Gradient, den
>   `ref_enc(0)` in jedem Laufschritt in den Encoder gab (dann hilft `+rvt` nicht)? vitmem und sp4 mit
>   `+refl+rvt+rez3` (sp4 mit `+cell`), `robot_loop_cue_f32` und `robot_loop_blind_f32`, Seeds 0–4, 7, 12000 Updates:
>   24 Läufe, Worker mit 14 Prozessen. Vergleich mit denselben Seeds ohne `+rv` (vitmem 0 von 12 auf Zufall) und mit
>   `+rv` (6 von 12). Maße und Schwellen wie in der Nachmessung (Zufall: `near` ≤ 0,35; sp4 eingebrochen: < 0,75).
>   **Vorhersage vor dem Lauf (2026-11-21):** (1) Das Zeichen hilft nicht: vitmem mit `+rvt` mindestens 4 von 12
>   auf Zufall. Begründung: Auch mit `+rv` ist die Laufphase am Bild erkennbar (im Hinweis-Schritt liegt ein Muster
>   auf dem Bild, in den Laufschritten nicht); was ohne `+rv` zusätzlich da war, ist der Gradient durch den
>   gemeinsamen Encoder-Weg. (2) Damit vitmem `+rvt` gegen ohne `+rv`: Fisher einseitig p < 0,05. (3) sp4 mit `+rvt`:
>   höchstens 2 von 12 eingebrochen. (4) sp4, nicht eingebrochene Läufe: Mittel innerhalb 0,03 um ohne `+rv`
>   (0,896).

**Ergebnis.** `near` nach dem letzten Schritt, Seeds 0 / 1 / 2 / 3 / 4 / 7:

| Netz | Aufgabe | ohne `+rv` | mit `+rv` | mit `+rvt` |
|---|---|---|---|---|
| vitmem | cue | 0,70 / 0,40 / 0,48 / 0,62 / 0,70 / 0,74 | 0,45 / 0,31 / 0,31 / 0,52 / 0,47 / 0,58 | 0,31 / 0,36 / 0,31 / 0,65 / 0,66 / 0,71 |
| vitmem | blind | 0,64 / 0,57 / 0,74 / 0,62 / 0,43 / 0,45 | 0,42 / 0,31 / 0,32 / 0,82 / 0,31 / 0,35 | 0,31 / 0,54 / 0,81 / 0,75 / 0,42 / 0,31 |
| sp4 | cue | 0,85 / 0,87 / 0,92 / 0,88 / 0,90 / 0,89 | 0,57 / 0,85 / 0,89 / 0,85 / 0,90 / 0,85 | 0,77 / 0,81 / 0,90 / 0,87 / 0,91 / 0,85 |
| sp4 | blind | 0,89 / 0,92 / 0,92 / 0,90 / 0,91 / 0,91 | 0,45 / 0,91 / 0,92 / 0,90 / 0,86 / 0,82 | 0,51 / 0,91 / 0,92 / 0,91 / 0,68 / 0,86 |

- vitmem auf Zufall (`near` ≤ 0,35): ohne 0 von 12, mit `+rv` 6 von 12, mit `+rvt` 4 von 12. Mittel aller 12
  Läufe: 0,590 / 0,430 / 0,512. Fisher einseitig `+rvt` gegen ohne: p = 0,047; `+rv` gegen `+rvt`: p = 0,34.
- Mit `+rvt` liegen andere vitmem-Seeds auf Zufall als mit `+rv`: cue 0 und 2, blind 0 und 7 (mit `+rv`: cue 1
  und 2, blind 1, 2, 4, 7). Seed 0 lag ohne `+rv` auf beiden Stufen hoch (0,70 / 0,64).
- Alle Läufe steuern am Ende einen Körper an (`near` + `other` 0,97–1,00); wer auf Zufall liegt, wählt den
  falschen.
- sp4 eingebrochen (`near` < 0,75): ohne 0 von 12, mit `+rv` 2 von 12, mit `+rvt` 2 von 12 (blind Seed 0 mit 0,51,
  blind Seed 4 mit 0,68; cue Seed 0 knapp darüber mit 0,77). Fisher gegen ohne: p = 0,24. Nicht eingebrochene
  Läufe im Mittel: ohne 0,896, mit `+rv` 0,877, mit `+rvt` 0,872.

**Vergleich mit der Vorhersage.** (1) Getroffen, genau an der Grenze: 4 von 12. (2) Getroffen, knapp: p = 0,047.
(3) Getroffen: 2 von 12. (4) Getroffen: 0,872, Abstand 0,024. Bilanz: 4 getroffen.

**Schluss.** (a) Das gelernte Zeichen bringt vitmem nicht auf den Stand ohne `+rv`: 4 von 12 Läufen lernen die
Adresse nicht, ohne `+rv` keiner. Das spricht gegen die Deutung „es fehlte nur ein Zeichen für die Laufphase“ und
passt zur Deutung „es fehlte der Gradient durch den gemeinsamen Encoder-Weg“. (b) Belegt ist diese Deutung damit
nicht. Geprüft ist nur das Gegenteil, und auch das knapp (p = 0,047 bei der vorher gesetzten Grenze). Zwischen
`+rv` und `+rvt` ist kein Unterschied messbar (6 gegen 4 von 12, p = 0,34). Dass das Zeichen ein wenig hilft, ist
also möglich, aber nicht gezeigt. (c) Welche Seeds scheitern, wechselt mit der Variante. Das Scheitern hängt also
am einzelnen Lauf, nicht an einem festen Seed; nur sp4 Seed 0 ist in beiden Varianten schwach. (d) Für sp4 bleibt
das Bild wie bei `+rv`: gelegentliche Einbrüche (2 von 12), sonst etwa 0,02 tiefer als ohne `+rv`. (e) Für die
offene Frage „`+rv` als Standard“ heißt das: Die Netze ohne `+rv` lernen die Adresse auf den Stufen mit einem
Hinweis-Schritt zuverlässiger, und ein Zeichen allein ersetzt das nicht.

**Belege.** `results/finds_loop.jsonl` (24 neue Zeilen `*+rvt*` auf `robot_loop_cue_f32` und
`robot_loop_blind_f32`), `results/loop_refcurve.jsonl` (24 neue Zeilen), `results/checkpoints/robot_loop_{cue,blind}_f32/`.

Nachtrag zum Eintrag „Live-Test mit eigener Szenenfarbe“ (selber Tag): Beim Einfügen hatte das Skript die damals
noch offene `+rvt`-Vorhersage mit in das Zitat jenes Eintrags gezogen. Sie ist dort entfernt und steht hier.

## 2026-11-21 — Phase C, erster Test: Das eingefrorene Können wird genutzt, aber Andocken lernt langsamer als Feintuning, und Mischen schlägt beides

**Frage.** Lernt ein neues Modul `match_shift`, wenn es ein eingefrorenes Netz mit dem Können `keep_shift`
seitlich lesen darf, und wie steht das gegen Feintuning, Mischen und eine Kontrolle ohne Können?

**Gemacht.** Worker-Job `20261121-131839-route_match` (45 Läufe, 14 Prozesse, Commit 85c08b4), layer_s, hier_s,
gru, Seeds 0–2. Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Phase C, erster Test: Einfrieren und Andocken auf der Vergleichs-Leiter (Auftrag Nutzer 2026-11-21: Port ohne
>   `+rv` schließen, mit Phase C beginnen; Anbindung seitlich + Gate, Prüfstand Vergleichs-Leiter).
>   Baustein `netresearch/models/route.py`, Lehrplan-Wort `freeze` in `netresearch/curriculum.py`:
>   - Das bis dahin gelernte Netz wird eingefroren (kein Gradient, Gewichte bleiben gleich).
>   - Ein neues Modul gleicher Bauart (100k, eigener Start) lernt weiter. Es bekommt die oberste Darstellung des
>     eingefrorenen Netzes (Eingang seines Kopfes) über eine gelernte Abbildung auf 16 Werte an seinem
>     Befehls-Port (`+cell` bei Gittern, `+cmd` bei gru).
>   - Ein Gate (ein Wert je Schritt, aus der obersten Darstellung des neuen Moduls, Start 0,5) mischt die
>     Ausgaben beider.
>   - Geprüft in `scripts/check_route.py`: eingefrorener Teil rechnet wie das Netz allein (auch mit Resets),
>     Gewichte bleiben gleich, kein Gradient dorthin, Gradient in neues Modul, Abbildung und Gate, seitliches
>     Signal wirkt.
>   Fünf Pläne, je 12000 Updates insgesamt (bei `freeze` + Kontrolle 9000 nach dem Einfrieren), layer_s, hier_s,
>   gru, Seeds 0–2, `--watch keep_shift match_shift`, Worker mit 14 Prozessen -> `results/route.jsonl`:
>   (P1) `match_shift:12000` von null an; (P2) `keep_shift:3000 match_shift:9000` Feintuning;
>   (P3) `keep_shift:3000 freeze match_shift:9000` Einfrieren und Andocken; (P4) `freeze match_shift:9000`
>   Kontrolle: eingefroren wird ein ungelerntes Netz (gleicher Aufbau, kein Können darin);
>   (P5) `keep_shift+match_shift:12000` beides gemischt.
>   Bekannt (Seeds 5, 6): von null an layer_s und hier_s 0,00, gru 0,43; nach 3000 Updates `keep_shift` lösen alle
>   drei `match_shift` (0,94–1,00). Nie gemessen: wie viel `keep_shift` beim Feintuning verloren geht.
>   Bewertung: `match_shift` gelöst = Wert ≥ 0,8.
>   **Vorhersage vor dem Lauf (2026-11-21):** (1) P1: layer_s und hier_s ≤ 0,1 in 6 von 6, gru 0,3–0,5.
>   (2) P2: `match_shift` gelöst in mindestens 7 von 9; `keep_shift` am Ende < 0,5 in mindestens 6 von 9 (das
>   Feintuning vergisst). (3) P3: `match_shift` gelöst in mindestens 6 von 9, bei den Gittern je Seed mindestens
>   0,5 über P4. (4) P4: layer_s und hier_s ≤ 0,1 in 6 von 6, gru 0,3–0,5. (5) P3 lernt langsamer als P2:
>   nach 3000 Updates der zweiten Stufe (Update 6000) liegt das Mittel von P3 unter dem von P2. (6) Das
>   eingefrorene Netz allein behält `keep_shift` genau (Prüfung, keine Vorhersage); der Verbund aus P3 löst
>   `keep_shift` dagegen nicht (< 0,5 in mindestens 6 von 9), weil das Gate nichts über die Aufgabe weiß.
>   (7) P5: die Gitter lösen `match_shift` in höchstens 3 von 6.

**Ergebnis.** `match_shift` am Ende, Seeds 0 / 1 / 2:

| Netz | P1 von null | P2 Feintuning | P3 Einfrieren + Andocken | P4 Kontrolle | P5 gemischt |
|---|---|---|---|---|---|
| layer_s | 0,00 / 0,00 / 0,00 | 1,00 / 1,00 / 0,99 | 0,52 / 0,74 / 0,32 | 0,00 / 0,00 / 0,00 | 0,81 / 0,96 / 0,73 |
| hier_s | 0,00 / 0,00 / 0,00 | 1,00 / 1,00 / 1,00 | 0,93 / 0,46 / 0,87 | 0,00 / 0,00 / 0,00 | 1,00 / 1,00 / 0,99 |
| gru | 0,44 / 0,43 / 0,42 | 0,99 / 0,99 / 0,99 | 0,97 / 0,97 / 0,97 | 0,00 / 0,00 / 0,00 | 0,95 / 0,97 / 0,92 |

`keep_shift` am Ende:

| Netz | P2 Feintuning | P3 Verbund | P3 eingefrorenes Netz allein | P5 gemischt |
|---|---|---|---|---|
| layer_s | 0,01 / 0,06 / 0,02 | 0,18 / 0,10 / 0,12 | 1,00 / 1,00 / 1,00 | 1,00 / 1,00 / 1,00 |
| hier_s | 0,00 / 0,00 / 0,00 | 0,05 / 0,11 / 0,02 | 1,00 / 1,00 / 1,00 | 1,00 / 1,00 / 1,00 |
| gru | 0,00 / 0,01 / 0,03 | 0,01 / 0,00 / 0,00 | 0,40 / 0,45 / 0,43 | 0,13 / 0,12 / 0,04 |

- Nach Stufe 1 (3000 Updates) können die Gitter `keep_shift` ganz (1,00), gru nur zu 0,37–0,42.
- Feintuning vergisst `keep_shift` sofort: 250 Updates nach dem Wechsel liegt es bei 0,00–0,07.
- `match_shift` nach 3000 Updates der zweiten Stufe (Update 6000), Mittel aller 9 Läufe: P2 0,90, P3 0,48. Bei den
  Gittern P2 0,74–0,95, P3 0,11–0,54; gru in P2 und P3 gleich (0,90–0,94).
- P3 bei layer_s steigt am Ende noch (Seed 0: 0,34 bei Update 9000, 0,52 bei 12000; Seed 1: 0,49 → 0,74), Seed 2
  bleibt bei 0,3. hier_s Seed 1 bleibt bei 0,39–0,46.
- Die Kontrolle P4 liegt in allen 9 Läufen bei 0,00, auch gru (von null an allein 0,43).

**Vergleich mit der Vorhersage.** (1) Getroffen. (2) Getroffen: 9 von 9 gelöst, `keep_shift` in 9 von 9 unter
0,5. (3) Verfehlt: 5 von 9 gelöst (vorhergesagt mindestens 6); bei den Gittern 4 von 6 Seeds mindestens 0,5 über
P4 (verfehlt sind layer_s Seed 2 und hier_s Seed 1). (4) Teilweise: Gitter getroffen, gru verfehlt (0,00 statt
0,3–0,5). (5) Getroffen: 0,48 gegen 0,90. (6) Getroffen: Das eingefrorene Netz allein hält `keep_shift` (Gitter
1,00 wie vor dem Einfrieren; gru 0,40–0,45, im Rahmen der Messstreuung um 0,37–0,42), der Verbund löst es in 9 von 9
nicht. (7) Verfehlt: Die Gitter lösen gemischt 5 von 6 (vorhergesagt höchstens 3). Bilanz: 4 getroffen, 1
teilweise, 2 verfehlt.

**Schluss.** (a) Das eingefrorene Können wird genutzt: Ohne Können (P4) lernt kein Lauf `match_shift`, mit Können
(P3) liegen alle Läufe bei 0,32–0,97. Sogar das gru, das `keep_shift` nur zu 0,4 gelernt hatte, macht
`match_shift` für das neue Modul lernbar (0,97). (b) Für die Gitter ist Andocken aber deutlich schwächer als
Feintuning: 2 von 6 gelöst gegen 6 von 6, und langsamer. Einige Läufe steigen am Ende noch; ob mehr Updates
reichen, ist nicht gemessen. Mögliche Gründe, ungeprüft: Das seitliche Signal ist nur die oberste Darstellung,
durch 16 Werte; ein frisches layer_s ignoriert am Anfang jeden Befehl (zweite Zellschicht startet bei null).
(c) Feintuning vergisst vollständig und sofort. (d) Mischen ist für die Gitter am besten: beide Aufgaben (keep
1,00, match 0,73–1,00) mit einem Netz und ohne Zusatz-Parameter. Wenn die Daten der alten Aufgabe verfügbar
sind, schlägt Mischen also das Einfrieren. Einfrieren lohnt nur, wo sie fehlen. (e) Der Verbund verliert
`keep_shift`: Das Gate sieht nur die Eingabe, nicht die Aufgabe. Das Können bleibt nur im eingefrorenen Eintrag
selbst erhalten. Für eine Bibliothek fehlt also die Auswahl nach Aufgabe. (f) Ungeklärt: Warum die Kontrolle
beim gru 0,00 ergibt, wo das gru allein 0,43 erreicht. Vermutlich stört die zufällige Ausgabe des ungelernten
Netzes, die das Gate am Anfang zur Hälfte beimischt; geprüft ist das nicht. (g) gru lernt `keep_shift` in keinem
Plan über 0,45; für gru ist die Leiter also kein sauberer Test des Erhalts.

**Belege.** `results/route.jsonl` (45 Zeilen, Feld `frozen_final` für das eingefrorene Netz allein, Lernkurven
alle 250 Updates für beide Aufgaben).

## 2026-11-21 — Phase C, Schwäche der Gitter: das seitliche Signal „nur oben“ ist der Engpass, nicht die Breite

**Frage.** Warum lernen die Gitter-Netze beim Einfrieren und Andocken `match_shift` schwächer als beim Feintuning
(erster Test: 2 von 6 gelöst gegen 6 von 6)? Geprüft werden die drei Vermutungen aus dem vorigen Eintrag: das
seitliche Signal geht nur durch 16 Werte (1a), es kommt nur aus der obersten Darstellung (1b), ein frisches
layer_s ignoriert anfangs den Befehl (2).

**Gemacht.** Job `20261121-153910-route_probe` (Commit 60e60cf), 60 Läufe auf dem Worker mit 14 Prozessen. Je eine
Änderung gegenüber `freeze` (`netresearch/models/route.py`, geprüft in `scripts/check_route.py` Teil 6). Stufe 1
ist in allen Varianten gleich: `frozen_final` stimmt je Netz und Seed in allen sechs Varianten überein. Vorhersage
vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Phase C, Ursachen der Schwäche bei den Gittern (Auftrag Nutzer 2026-11-21: „Prüfe die Vermutungen zur Schwäche
>   bei den Gittern“). Plan wie P3 (`keep_shift:3000 freeze… match_shift:9000`), je eine Änderung
>   (`netresearch/models/route.py`, geprüft in `scripts/check_route.py` Teil 6):
>   - `freeze` unverändert (Seeds 0–2 als Wiederholung, Stufe 1 ist bei gleichem Seed bitgleich, geprüft);
>   - Vermutung 1a „durch 16 Werte“: `freeze:p64` (64 Werte), `freeze:pfull` (die ganze oberste Darstellung);
>   - Vermutung 1b „nur oben“: `freeze:pcell` (jede neue Zelle liest die gleiche eingefrorene Zelle, 16 Werte
>     je Zelle; layer_s: Ausgabe der Zelle, hier_s: ORP-Ausgang des Moduls);
>   - Vermutung 2 „frisches layer_s ignoriert den Befehl“: `freeze:fc2` (zweite Zellschicht startet zufällig).
>     hier_s startet sie ohnehin zufällig; dort ist `fc2` nur ein neu gewürfelter Start und zeigt, wie stark
>     der Start allein streut;
>   - zusätzlich: `freeze:nogate` (keine Beimischung der alten Ausgabe).
>   layer_s und hier_s, Seeds 0–4, 60 Läufe, Worker mit 14 Prozessen -> `results/route.jsonl`. Vergleich je Seed
>   gegen `freeze`; Maß: `match_shift` am Ende, Mittel über 10 Läufe (5 Seeds × 2 Netze); gelöst = ≥ 0,8.
>   **Vorhersage vor dem Lauf (2026-11-21):** (0) `freeze` Seeds 0–2 wiederholt die alten Werte auf ±0,01.
>   (1) Breite ist nicht der Engpass: `p64` und `pfull` je im Mittel innerhalb ±0,10 von `freeze`. (2) „Nur
>   oben“ ist der Engpass: `pcell` im Mittel mindestens 0,15 über `freeze` und gelöst in mindestens 7 von 10.
>   (3) Der Null-Start ist es nicht: `fc2` bei layer_s im Mittel innerhalb ±0,10 von `freeze`; bei hier_s (nur
>   neu gewürfelt) ebenso. (4) `nogate` im Mittel innerhalb ±0,10 von `freeze`. (5) Keine Variante erreicht das
>   Tempo des Feintunings: bei Update 6000 liegt jede im Mittel unter 0,80 (Feintuning der Gitter: 0,85).

**Ergebnis.** `match_shift` am Ende, Seeds 0–4:

| Variante | layer_s | Mittel | hier_s | Mittel | alle 10: Mittel | Δ zu `freeze` (je Seed besser / schlechter) | gelöst | Update 6000 |
|---|---|---|---|---|---|---|---|---|
| `freeze` | 0,52 / 0,74 / 0,32 / 0,31 / 0,38 | 0,455 | 0,93 / 0,46 / 0,87 / 0,93 / 0,81 | 0,799 | 0,627 | — | 4/10 | 0,258 |
| `p64` | 0,56 / 0,49 / 0,41 / 0,36 / 0,43 | 0,451 | 0,84 / 0,81 / 0,55 / 0,90 / 0,57 | 0,734 | 0,592 | −0,034 (5 / 5) | 3/10 | 0,266 |
| `pfull` | 0,56 / 0,46 / 0,45 / 0,38 / 0,47 | 0,463 | 0,52 / 0,53 / 0,48 / 0,52 / 0,51 | 0,515 | 0,489 | −0,138 (5 / 5) | 0/10 | 0,220 |
| `pcell` | 0,97 / 0,94 / 0,76 / 0,87 / 0,92 | 0,891 | 0,88 / 0,91 / 0,87 / 0,97 / 0,93 | 0,912 | **0,901** | **+0,274 (8 / 1)** | **9/10** | 0,165 |
| `fc2` | 0,92 / 0,91 / 0,42 / 0,40 / 0,46 | 0,622 | 0,84 / 0,83 / 0,88 / 0,85 / 0,87 | 0,854 | 0,738 | +0,111 (7 / 2) | 7/10 | 0,266 |
| `nogate` | 0,89 / 0,61 / 0,41 / 0,28 / 0,44 | 0,526 | 0,94 / 0,84 / 0,85 / 0,92 / 0,72 | 0,852 | 0,689 | +0,062 (4 / 3) | 5/10 | 0,283 |

(„besser / schlechter“: Unterschied je Seed über 0,02.) Lernkurve, `match_shift` im Mittel über 5 Seeds, bei Update
4500 / 6000 / 7500 / 9000 / 10500 / 12000:

| | layer_s | hier_s |
|---|---|---|
| Feintuning (erster Test, Seeds 0–2) | 0,63 / 0,89 / 0,96 / 0,99 / 1,00 / 1,00 (beide Gitter zusammen) | (links) |
| `freeze` | 0,03 / 0,12 / 0,24 / 0,32 / 0,43 / 0,45 | 0,14 / 0,39 / 0,63 / 0,74 / 0,80 / 0,80 |
| `pcell` | 0,00 / 0,09 / 0,42 / 0,73 / 0,87 / 0,89 | 0,00 / 0,24 / 0,67 / 0,85 / 0,91 / 0,91 |
| `fc2` | 0,04 / 0,18 / 0,41 / 0,53 / 0,60 / 0,62 | 0,14 / 0,35 / 0,64 / 0,78 / 0,85 / 0,85 |

- `freeze` Seeds 0–2 wiederholt die Werte des ersten Tests exakt (alle Stellen gleich, auch `keep_shift` und das
  eingefrorene Netz allein). Die drei Wiederholungen sind deshalb beim Abholen nicht neu angehängt worden.
- `pcell` gegen `freeze`: gelöst 9 von 10 gegen 4 von 10 (Fisher einseitig p = 0,029), je Seed 8 besser, 1
  schlechter (Vorzeichentest einseitig p = 0,020). Einziger ungelöster Lauf: layer_s Seed 2 mit 0,76.
- `pcell` startet langsamer (Update 6000: 0,165 gegen 0,258), steigt dann steiler und liegt ab Update 7500 vorn.
- `fc2` bei layer_s zerfällt in zwei Gruppen: Seeds 0/1 lösen (0,92 / 0,91), Seeds 2–4 liegen wie `freeze` bei
  0,40–0,46. Bei hier_s (nur neu gewürfelt) +0,055.
- `pfull` bei hier_s: alle fünf Läufe enden bei 0,48–0,53, keiner löst.
- `keep_shift` im Verbund bleibt in allen 60 Läufen unter 0,6 (`nogate`: 0,00 in allen 10, `pfull`: 0,13–0,55).

**Vergleich mit der Vorhersage.** (0) Getroffen: Die Wiederholung ist exakt. (1) Teilweise: `p64` −0,034
(getroffen), `pfull` −0,138 (verfehlt, schlechter statt gleich). (2) Getroffen: +0,274 und 9 von 10 gelöst.
(3) Teilweise: bei layer_s +0,167 (verfehlt, der Null-Start erklärt einen Teil), bei hier_s +0,055 (getroffen).
(4) Getroffen: +0,062. (5) Getroffen: Bei Update 6000 liegt jede Variante bei höchstens 0,283. Bilanz: 4
getroffen, 2 teilweise.

**Schluss.** (a) Der Engpass ist, dass das neue Modul nur die oberste Darstellung sieht. Liest jede neue Zelle
ihre eingefrorene Zelle, lösen beide Gitter `match_shift` (9 von 10, Mittel 0,90). Damit liegt das Andocken am
Ende fast beim Feintuning (1,00), aber weiterhin langsamer: Es braucht bis Update 9000–10500, das Feintuning bis
6000. (b) Die Breite des Ports ist es nicht: 64 Werte ändern nichts. Die ganze oberste Darstellung als Befehl
schadet hier_s sogar: alle fünf Läufe enden bei rund 0,5, keiner löst. Der Grund ist nicht geprüft; dass alle
fünf gleich hoch enden, sieht nach einem festen Teilerfolg aus. (c) Der Null-Start der zweiten Zellschicht
erklärt bei layer_s einen Teil: 2 von 5 Seeds lösen mit zufälligem Start, 3 von 5 bleiben bei `freeze`. Neu
gewürfelt streut hier_s um etwa ±0,05, der Effekt bei layer_s ist größer. (d) Das Gate ist zum Lernen nicht
nötig: Ohne Beimischung lernt das neue Modul nicht schlechter (+0,06). Den Erhalt im Verbund leistet es ohnehin
nicht; `keep_shift` geht in allen Varianten verloren, mit `nogate` ganz. Die Auswahl nach Aufgabe fehlt weiter.
(e) Für die Bibliothek heißt das: Ein Eintrag sollte nicht nur seine oberste Darstellung veröffentlichen,
sondern was jede Zelle weitergibt. Das ist bei Gittern natürlich (gleiche Form, Zelle zu Zelle), für Netze anderer
Bauart aber nicht ohne Weiteres übertragbar. (f) Offen: ob `pcell` und ein zufälliger Start von fc2 zusammen
layer_s schneller machen, und ob `pcell` auch auf der Blickschleifen-Leiter trägt.

**Belege.** `results/route.jsonl` (99 Zeilen, davon 54 aus diesem Job; Feld `plan` mit der Variante, z. B.
`keep_shift:3000 freeze:pcell match_shift:9000`). Die Wiederholungen `freeze` Seeds 0–2 stehen nur im
Job-Ergebnis auf dem Share (`results/20261121-153910-route_probe/runs.jsonl`), sie gleichen den vorhandenen
Zeilen exakt.

## 2026-11-21 — Phase C, `pcell` mit zufälligem Start von fc2: layer_s lernt schneller und sicherer, bleibt aber hinter dem Feintuning

**Frage.** Lernt layer_s beim Andocken schneller, wenn jede neue Zelle ihre eingefrorene Zelle liest (`pcell`) UND
die zweite Zellschicht des neuen Moduls zufällig startet (`fc2`)?

**Gemacht.** Jobs `20261121-191851-pcell_fc2` und `20261121-191852-route_seeds59` (Commit 58a0b68), 25 Läufe auf dem
Worker. Damit liegen für layer_s alle vier Varianten (`freeze`, `fc2`, `pcell`, `pcell+fc2`) auf Seeds 0–9 vor.
Stufe 1 ist je Seed in allen vier Varianten gleich (`frozen_final` identisch). Vorhersage vor dem Lauf (wörtlich
aus „Laufend / offen“):

> - Phase C, `pcell` zusammen mit zufälligem Start von fc2 bei layer_s (Auftrag Nutzer 2026-11-21: „prüfe pcell
>   zusammen mit fc2 bei layer_s“). Frage: Lernt layer_s mit `freeze:pcell+fc2` schneller als mit `pcell` allein?
>   Begründung der Erwartung: Bei layer_s startet fc2 bei null, die Zelle reicht anfangs nur den Restpfad durch;
>   der Befehl je Zelle wirkt erst, wenn fc2 gewachsen ist. `pcell+fc2` unterscheidet sich von `pcell` nur in fc2
>   (geprüft in `scripts/check_route.py`), Stufe 1 ist gleich, also Vergleich je Seed.
>   Plan `keep_shift:3000 freeze:pcell+fc2 match_shift:9000`, layer_s, Seeds 0–9. Dazu `freeze`, `freeze:pcell`
>   und `freeze:fc2` für Seeds 5–9 (0–4 liegen vor), also alle vier Varianten auf 10 Seeds; 25 Läufe, Worker mit
>   14 Prozessen -> `results/route.jsonl`. Gelöst = `match_shift` ≥ 0,8.
>   **Vorhersage vor dem Lauf (2026-11-21):** (1) Schneller: bei Update 7500 liegt `pcell+fc2` im Mittel
>   mindestens 0,15 über `pcell` (dort 0,42 auf Seeds 0–4) und je Seed in mindestens 7 von 10 darüber.
>   (2) Am Ende kein Schaden: Mittel innerhalb ±0,05 von `pcell` oder darüber, gelöst in mindestens 8 von 10.
>   (3) Der Befund des vorigen Eintrags wiederholt sich auf Seeds 5–9: `pcell` löst mindestens 4 von 5,
>   `freeze` höchstens 2 von 5. (4) `fc2` allein löst auf Seeds 5–9 1 bis 3 von 5 (wie 2 von 5 auf Seeds 0–4).

**Ergebnis.** layer_s, `match_shift`, Seeds 0–9:

| Variante | am Ende je Seed 0–9 | Mittel | gelöst | Update 7500 (Mittel) | Update 9000 (Mittel) |
|---|---|---|---|---|---|
| `freeze` | 0,52 0,74 0,32 0,31 0,38 0,60 0,31 0,64 0,67 0,40 | 0,490 | 0/10 | 0,25 | 0,36 |
| `fc2` | 0,92 0,91 0,42 0,40 0,46 0,91 0,58 0,70 0,92 0,36 | 0,659 | 4/10 | 0,41 | 0,55 |
| `pcell` | 0,97 0,94 0,76 0,87 0,92 0,84 0,40 0,90 0,98 0,07 | 0,765 | 7/10 | 0,33 | 0,61 |
| `pcell+fc2` | 0,97 0,95 0,91 0,93 0,96 0,86 0,91 0,97 0,99 0,00 | **0,845** | **9/10** | **0,56** | **0,77** |

- `pcell+fc2` gegen `pcell` bei Update 7500, je Seed: −0,01 / +0,02 / +0,17 / +0,43 / +0,36 / +0,57 / +0,27 /
  +0,50 / −0,03 / 0,00; im Mittel +0,23. Darüber in 7 von 10 Seeds, um mehr als 0,02 in 6.
- Erstes Update mit `match_shift` ≥ 0,8: `pcell+fc2` 6750–9500 (Median 8750, Seed 9 nie), `pcell` 6500–10750
  (3 von 10 nie). Feintuning (erster Test, Seeds 0–2): Mittel 0,89 bei Update 6000.
- Am Ende `pcell+fc2` gegen `pcell` im Mittel +0,08; größter Gewinn Seed 6 (0,40 → 0,91), größter Verlust Seed 9
  (0,07 → 0,00). Gelöst 9 gegen 7 von 10 (Fisher einseitig p = 0,29, nicht gesichert).
- Seed 9 scheitert mit beiden `pcell`-Varianten (0,07 und 0,00, die ganze zweite Stufe flach), während `freeze`
  (0,40) und `fc2` (0,36) dort lernen. Das eingefrorene Netz von Seed 9 hat `keep_shift` wie alle mit 1,00 gelernt;
  auffällig ist nur, dass sein eigener `match_shift`-Wert mit −0,14 näher an null liegt als bei den anderen
  Seeds (−0,35 bis −0,75). Beim `pcell`-Lauf von Seed 9 behält der Verbund `keep_shift` 0,60, als ob das Gate auf
  der alten Ausgabe bliebe. Beides ist nicht geprüft.
- Auf den neuen Seeds 5–9 löst `pcell` 3 von 5 (Seeds 0–4: 4 von 5), `freeze` 0 von 5, `fc2` 2 von 5.

**Vergleich mit der Vorhersage.** (1) Getroffen: +0,23 im Mittel bei Update 7500, darüber in 7 von 10 Seeds
(knapp: Seed 1 nur +0,02). (2) Getroffen: Mittel +0,08 über `pcell`, gelöst 9 von 10. (3) Teilweise: `freeze`
0 von 5 getroffen, `pcell` nur 3 von 5 statt mindestens 4. (4) Getroffen: `fc2` 2 von 5. Bilanz: 3 getroffen,
1 teilweise.

**Schluss.** (a) Beide Ursachen wirken bei layer_s zusammen: Mit beiden Änderungen lernt layer_s schneller (bei
Update 7500 im Mittel 0,56 statt 0,33) und löst 9 von 10 Seeds. Ohne Änderung löst es keinen, mit je einer 4
bzw. 7. Ob die Kombination am Ende wirklich mehr Läufe löst als `pcell` allein, ist mit 10 Seeds nicht
gesichert (p = 0,29); der Gewinn im Tempo ist deutlicher. (b) Das Feintuning bleibt schneller: Es erreicht 0,8 im
Mittel vor Update 6000, `pcell+fc2` im Median bei 8750. (c) Auf zehn Seeds ist `pcell` allein bei layer_s
schwächer als es die Seeds 0–4 nahelegten (7 von 10 statt 4 von 5 gelöst; zusammen mit hier_s im vorigen Eintrag
9 von 10). Der Kern des vorigen Befunds hält: `freeze` löst bei layer_s keinen von 10. (d) Ein Seed (9) scheitert
gerade mit dem Signal je Zelle, ohne es nicht. Ein Einzelfall, aber er zeigt, dass `pcell` auch ganz versagen
kann; der Grund ist offen.

**Belege.** `results/route.jsonl` (124 Zeilen; Plan `keep_shift:3000 freeze:pcell+fc2 match_shift:9000` und die
drei anderen Varianten für Seeds 5–9).

## 2026-11-21 — Phase C, gru-Kontrolle: Das Gate verhinderte das Lernen; ohne Gate hilft sogar ein ungelerntes eingefrorenes gru

**Frage.** Warum ergibt die gru-Kontrolle des ersten Tests (ungelerntes Netz eingefroren, dann `match_shift`)
0,00, wo gru allein 0,43 erreicht?

**Gemacht.** Job `20261121-224747-gru_nogate` (Commit 568ed77), 6 Läufe auf dem Worker. Vorhersage vor dem Lauf
(wörtlich aus „Laufend / offen“):

> - Phase C, offener Punkt (f) des ersten Tests: Warum ergibt die gru-Kontrolle (`freeze match_shift:9000`,
>   ungelerntes Netz eingefroren) 0,00, wo gru allein 0,43 erreicht? Vermutung von damals: Die zufällige Ausgabe
>   des ungelernten Netzes stört, weil das Gate sie anfangs zur Hälfte beimischt. Prüfung: dieselbe Kontrolle ohne
>   Gate (`freeze:nogate match_shift:9000`), gru, Seeds 0–2; dazu `freeze:nogate` nach Stufe 1
>   (`keep_shift:3000 freeze:nogate match_shift:9000`), gru, Seeds 0–2. 6 Läufe auf dem Worker ->
>   `results/route.jsonl`. Wiederholt zum Vergleich: nichts (Kontrolle mit Gate liegt vor: 0,00 / 0,00 / 0,00).
>   **Vorhersage vor dem Lauf (2026-11-21):** (1) Kontrolle ohne Gate: gru 0,3–0,5 in 3 von 3 (wie von null an),
>   die Vermutung trifft also zu. (2) Nach Stufe 1 ohne Gate: gru ≥ 0,9 in 3 von 3 (mit Gate 0,97).

**Ergebnis.** gru, `match_shift` am Ende, Seeds 0 / 1 / 2:

| Plan | Ergebnis |
|---|---|
| von null an (`match_shift:12000`, erster Test) | 0,44 / 0,43 / 0,42 |
| Kontrolle mit Gate (`freeze match_shift:9000`, erster Test) | 0,00 / 0,00 / 0,00 |
| **Kontrolle ohne Gate** (`freeze:nogate match_shift:9000`) | **0,00 / 0,90 / 0,85** |
| nach Stufe 1, mit Gate (erster Test) | 0,97 / 0,97 / 0,97 |
| nach Stufe 1, ohne Gate (`keep_shift:3000 freeze:nogate match_shift:9000`) | 0,97 / 0,98 / 0,98 |

- gru von null an steht schon nach 1500 Updates bei 0,36–0,39 und bleibt bei etwa 0,4.
- Die Kontrolle mit Gate bleibt in allen 3 Läufen die ganze Zeit bei 0,00.
- Ohne Gate verlassen Seeds 1 und 2 die Null nach 3000 bzw. 4500 Updates und steigen bis 0,90 / 0,85.
  Seed 0 bleibt bei 0,00.

**Vergleich mit der Vorhersage.** (1) Verfehlt in den Zahlen: Nur 2 von 3 Läufen kommen von der Null weg, und
diese liegen mit 0,85–0,90 weit über 0,3–0,5. Die Richtung trifft: Ohne Gate lernt die Kontrolle in 2 von 3
Läufen, mit Gate in keinem. (2) Getroffen: 0,97–0,98. Bilanz: 1 getroffen, 1 verfehlt.

**Schluss.** (a) Das Gate war bei der gru-Kontrolle das Hindernis. Mit Gate bleibt keiner der drei Läufe über
null, ohne Gate lernen zwei. Wie genau das Gate das neue Modul festhält, ist nicht gemessen. (b) Ein ungelerntes
eingefrorenes gru hilft dem neuen gru sogar: 0,85–0,90 gegen 0,43 von null an, in 9000 statt 12000 Updates. Ein
zufälliges rekurrentes Netz wirkt offenbar als fester Speicher (wie ein Reservoir beim esn), den das neue Modul
lesen kann. Damit ist das ungelernte eingefrorene Netz beim gru keine saubere Kontrolle für „kein Können“; bei
den Gittern war es eine (0,00 in 6 von 6 mit Gate, ohne Gate nicht gemessen). (c) Der Verbund hat doppelt so
viele Parameter wie gru allein, und das neue Modul hat einen Befehls-Port (`gru+cmd`). Welcher der drei Gründe
(Reservoir, mehr Parameter, Port) den Unterschied zu „von null an“ macht, trennt dieser Versuch nicht.
(d) Nach Stufe 1 ändert das Gate beim gru nichts (0,97 mit und ohne).

**Belege.** `results/route.jsonl` (6 neue Zeilen, Pläne mit `freeze:nogate`, Modell gru).

## 2026-11-21 — Phase C, Seed 9 mit `pcell`: kein Versagen, sondern eine sehr lange Anlaufzeit, verursacht vom eingefrorenen Netz

**Frage.** Warum lernt layer_s Seed 9 `match_shift` weder mit `pcell` (0,07) noch mit `pcell+fc2` (0,00), während
`freeze` (0,40) und `fc2` (0,36) dort lernen und die anderen Seeds mit `pcell` meist lösen?

**Gemacht.** Lokal, Skripte in `scripts/route_seed9/`, Logs in `results/route_seed9/`. Stufe 1 (`keep_shift:3000`)
für Seeds 0–9 lokal nachgerechnet, wie im Lehrplan. Sie ist nicht bitgleich zum Worker, aber nahe:
`match_shift` des eingefrorenen Netzes von Seed 9 −0,138 lokal gegen −0,137. Dann ohne Vorhersage:
(1) Größe der Zellzustände und des `pcell`-Befehls je Seed; (2) zweite Stufe mit Blick ins Innere (Gate,
Befehl, Gradienten alle 250 Updates) für Seed 9 `pcell`, Seed 9 `freeze` und Seed 8 `pcell`; (3) Tausch:
eingefrorenes Netz von Seed 9 mit Start und Trainingsfolge anderer Seeds, und umgekehrt (6000 Updates);
(4) lineare Sonden auf das gemerkte Wort aus Bild 0 während der Kandidaten-Bilder 1–3. Zuletzt ein Versuch mit
Vorhersage (wörtlich aus „Laufend / offen“):

> - Phase C, warum Seed 9 von layer_s mit `pcell` scheitert (Auftrag Nutzer 2026-11-21: „Prüfe, warum Seed 9 mit
>   pcell scheitert“). Lokale Diagnose (Stufe 1 lokal nachgerechnet; nicht bitgleich zum Worker, Unterschiede klein),
>   ohne Vorhersage gemacht: Lauf mit Blick ins Innere, Tausch eingefrorenes Netz × Start des neuen Moduls, lineare
>   Sonden auf das gemerkte Wort. Danach ein Versuch mit Vorhersage: Seed 9, `freeze:pcell`, zweite Stufe 24000
>   statt 9000 Updates (lokal, gleiches Skript wie die Diagnose).
>   **Vorhersage vor dem Lauf (2026-11-21):** Seed 9 verlässt die Hochebene (Wert ≥ 0,1) zwischen Update 6000 und
>   14000 der zweiten Stufe und erreicht am Ende mindestens 0,8.

**Ergebnis.**
- (2) Wiederholung lokal: Seed 9 `pcell` 0,00 nach 9000 Updates, Seed 9 `freeze` 0,40, Seed 8 `pcell` 0,98, wie auf
  dem Worker. In allen drei Läufen fällt das Gate innerhalb von 250 Updates auf etwa 0 (Ausgabe fast nur vom
  neuen Modul). Alle starten auf derselben Hochebene (Verlust 0,636, Wert 0, Antwort immer „nein“). Seed 8
  `pcell` und Seed 9 `freeze` verlassen sie bei Update 2000–3000; Seed 9 `pcell` nicht, seine Gradienten bleiben
  3–5 Mal kleiner.
- (3) Tausch, `pcell`, Wert nach 6000 Updates:

  | eingefrorenes Netz | Start des neuen Moduls und Trainingsfolge | Wert |
  |---|---|---|
  | Seed 9 | Seed 9 / Seed 8 / Roll 21 / Roll 22 | 0,00 / 0,00 / 0,00 / 0,00 |
  | Seed 8 | Seed 9 | 0,96 |

- (1) Größe: Die Zellzustände von Seed 9 sind etwas größer als bei den meisten Seeds (Befehl rms 0,62 gegen
  0,36–0,51), gleichauf mit Seed 3 (0,67), der mit `pcell` löst.
- (4) Sonden: Das gemerkte Wort ist bei allen geprüften Seeds aus dem ganzen Zustand fast vollständig lesbar
  (alle Zellen zusammen; Seed 9: 1,00 / 0,98 / 0,90 bei Bild 1 / 2 / 3; Seed 8: 1,00 / 0,94 / 0,78). Aus einer einzelnen Zelle liest
  man bei Seed 9 0,61–0,80 der Bits, bei den anderen Seeds 0,58–0,79. Der Anteil des Worts an der Schwankung
  einer Zelle (R²) ist bei Seed 9 mit 0,09–0,19 mit am größten (alle Seeds 0,03–0,27). Aus den 16 Startwerten
  von `pcell` ist es bei Seed 9 nicht schlechter lesbar (0,60–0,65 gegen 0,56–0,67).
  Hinweis: Eine erste Fassung der Sonden las die Zeile über dem Wort, alle Ziel-Bits waren 0. Die Werte hier
  stammen aus der korrigierten Fassung.
- Langer Lauf: Seed 9 `pcell` mit 24000 Updates in der zweiten Stufe bleibt bis Update 8000 bei 0. Bei 9000 liegt
  er bei 0,10, bei 10000 bei 0,43, bei 14000 bei 0,85 und bei 23000 bei 0,96. Der Befehl wächst schon während
  der Hochebene langsam (rms 0,62 → 1,74 bis Update 8000).

**Vergleich mit der Vorhersage.** Getroffen: Die Hochebene endet bei etwa Update 9000 (vorhergesagt 6000–14000),
der Wert am Ende ist 0,96 (≥ 0,8). Bilanz: 1 von 1 getroffen. Die Diagnose davor hatte keine Vorhersage.

**Schluss.** (a) Seed 9 versagt mit `pcell` nicht grundsätzlich, er braucht nur sehr lange, um die Hochebene zu
verlassen: etwa 9000 Updates. Bei 9000 Updates in der zweiten Stufe und abfallender Lernrate reicht die Zeit
danach nicht mehr. (b) Die lange Anlaufzeit kommt vom eingefrorenen Netz, nicht vom Zufall des neuen Moduls oder
der Trainingsfolge (Tausch: 0 von 4 gegen 1 von 1). (c) Ausgeschlossen sind: das Gate, die Größe der Zellzustände,
fehlende oder schlecht lesbare Information über das gemerkte Wort. Was am eingefrorenen Netz von Seed 9 die
Anlaufzeit verlängert, ist offen. (d) Für die Auswertung heißt das: Die Lösequoten bei festem Budget messen bei
`pcell` zum Teil das Tempo. Ein Lauf auf der Hochebene ist nicht von einem unlösbaren zu unterscheiden, ohne ihn
länger laufen zu lassen. Das gilt für die ungelösten Läufe der vorigen Einträge ebenso (z. B. `pcell` Seed 6
mit 0,40).

**Belege.** `scripts/route_seed9/` (README mit Aufrufen), `results/route_seed9/` (stage1, stats, stage2, swap,
probe_cell, probe_var, long).

## 2026-11-22 — Phase C, lange zweite Stufe: Andocken ohne Signal je Zelle löst auch, nur langsamer; `pcell` ist vor allem schneller

**Frage.** Ist `pcell` beim Andocken von layer_s besser oder nur schneller? (Folge aus dem Seed-9-Eintrag:
Lösequoten bei 9000 Updates messen zum Teil das Tempo.)

**Gemacht.** Job `20261121-230321-route_long` (Commit 2e47e9c), 40 Läufe auf dem Worker mit 14 Prozessen.
Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Phase C, Andocken mit langer zweiter Stufe bei layer_s: Ist `pcell` besser oder nur schneller? (Folge aus dem
>   Seed-9-Eintrag: Lösequoten bei 9000 Updates messen zum Teil das Tempo.) Pläne
>   `keep_shift:3000 freeze[:fc2|:pcell|:pcell+fc2] match_shift:24000`, layer_s, Seeds 0–9, 40 Läufe auf dem
>   Worker -> `results/route.jsonl`. Hinweis: Mit mehr Updates wird auch der Kosinus-Plan der Lernrate gestreckt;
>   der Vergleich ist „mehr Zeit“, nicht „dieselbe Kurve weiter“. Gelöst = `match_shift` ≥ 0,8. Vergleich mit den
>   Läufen mit 9000 Updates (vorige Einträge).
>   **Vorhersage vor dem Lauf (2026-11-21):** (1) `pcell` und `pcell+fc2` lösen je mindestens 9 von 10.
>   (2) `freeze` bleibt deutlich zurück: gelöst höchstens 5 von 10, Mittel mindestens 0,15 unter `pcell`.
>   (3) `fc2` liegt dazwischen: gelöst 4 bis 8 von 10. (4) Jede Variante liegt im Mittel mindestens so hoch wie mit
>   9000 Updates (`freeze` 0,49, `fc2` 0,66, `pcell` 0,77, `pcell+fc2` 0,85).

Stufe 1 ist in allen 40 Läufen dieselbe wie in den Läufen mit 9000 Updates (eingefrorenes Netz gleich, je Seed
geprüft), der Vergleich ist also je Seed gepaart.

**Ergebnis.** layer_s, `match_shift` am Ende, 24000 Updates in der zweiten Stufe:

| Variante | am Ende je Seed 0–9 | Mittel | gelöst | mit 9000 Updates: Mittel / gelöst | erstes ≥ 0,8 (Median, Updates der 2. Stufe) |
|---|---|---|---|---|---|
| `freeze` | 0,99 0,99 0,98 0,98 0,93 1,00 0,68 0,97 1,00 0,59 | 0,911 | 8/10 | 0,490 / 0/10 | 9625 (2 nie) |
| `fc2` | 1,00 1,00 0,97 0,93 0,99 1,00 0,99 1,00 1,00 0,59 | 0,946 | 9/10 | 0,659 / 4/10 | 7375 (1 nie) |
| `pcell` | 1,00 1,00 0,99 1,00 1,00 0,97 0,98 0,99 1,00 0,97 | 0,989 | 10/10 | 0,765 / 7/10 | 7375 |
| `pcell+fc2` | 1,00 1,00 1,00 1,00 1,00 0,99 0,99 1,00 1,00 0,96 | **0,994** | **10/10** | 0,845 / 9/10 | **5875** |

Mittel im Verlauf (Updates der zweiten Stufe; gelöst in Klammern):

| Variante | 6000 | 9000 | 12000 | 18000 |
|---|---|---|---|---|
| `freeze` | 0,40 (0) | 0,69 (4) | 0,80 (7) | 0,89 (8) |
| `fc2` | 0,56 (3) | 0,77 (6) | 0,86 (8) | 0,94 (9) |
| `pcell` | 0,50 (2) | 0,84 (6) | 0,93 (10) | 0,98 (10) |
| `pcell+fc2` | 0,69 (5) | 0,83 (9) | 0,93 (9) | 0,99 (10) |

- `pcell` gegen `freeze` am Ende je Seed: höher in 9 von 10 Seeds, niedriger in einem (Seed 5: 0,97 gegen 1,00).
  Die großen Unterschiede liegen in den Seeds 9 (0,97 gegen 0,59), 6 (0,98 gegen 0,68) und 4 (1,00 gegen 0,93);
  in den übrigen sieben Seeds liegen beide bei 0,97–1,00. Gelöst 10 gegen 8 von 10 (Fisher einseitig p = 0,24,
  nicht gesichert).
- Seed 9 (das eingefrorene Netz mit der langen Anlaufzeit) ist mit `freeze` und `fc2` der schwächste Lauf
  (0,59 beide). Mit `pcell` kommt er auf 0,97, mit `pcell+fc2` auf 0,96, obwohl er bei `pcell+fc2` erst nach
  10000 Updates 0,1 erreicht. Bei `freeze` und `fc2` beginnt er früh (0,1 nach 4750 bzw. 5500), bleibt aber
  um 0,6.
- Erstes ≥ 0,1: `freeze` und `fc2` steigen früher an (Median 2750 bzw. 2125) als `pcell` (4500) und
  `pcell+fc2` (3750). Ohne Signal je Zelle beginnt das Lernen also früher, steigt aber langsamer.
- Die gestreckte Lernrate allein hilft: Bei Update 9000 der zweiten Stufe liegt `freeze` im langen Lauf bei
  0,69, im kurzen Lauf am Ende (auch Update 9000, Lernrate dort schon fast null) bei 0,49. Für die anderen
  Varianten ebenso (`fc2` 0,77 gegen 0,66, `pcell` 0,84 gegen 0,77, `pcell+fc2` 0,83 gegen 0,85).
- `keep_shift` des Verbunds am Ende: bei `pcell` und `pcell+fc2` 0,00–0,07, bei `freeze` und `fc2` 0,01–0,89
  (Seeds 0 und 5 von `fc2` und 5 und 8 von `freeze` behalten 0,64–0,89). Wie im ersten Test: Das Gate kennt die
  Aufgabe nicht, der Verbund verliert die alte Aufgabe; mit Signal je Zelle noch gründlicher.

**Vergleich mit der Vorhersage.** (1) Getroffen: `pcell` und `pcell+fc2` lösen je 10 von 10. (2) Verfehlt:
`freeze` löst 8 von 10 (vorhergesagt höchstens 5), Mittel 0,08 unter `pcell` (vorhergesagt mindestens 0,15).
(3) Verfehlt: `fc2` löst 9 von 10 (vorhergesagt 4 bis 8). (4) Getroffen: Alle Mittel liegen höher als mit 9000
Updates. Bilanz: 2 getroffen, 2 verfehlt.

**Schluss.** (a) Das seitliche Signal „nur oben“ ist kein Engpass, der das Lernen verhindert, sondern einer, der
es verlangsamt: Mit genug Zeit löst auch `freeze` 8 von 10 Seeds. Der Befund des Eintrags „Schwäche der
Gitter“ (`pcell` 9 von 10 gegen `freeze` 4 von 10) war zum großen Teil ein Befund über das Tempo. Ich hatte das
unterschätzt, wie die verfehlten Punkte (2) und (3) zeigen. (b) Es bleibt ein Vorteil von `pcell`, der über das
Tempo hinausgehen könnte: alle 10 Seeds gelöst, auch die zwei, die mit `freeze` bei 0,59 und 0,68 hängen bleiben
(Seeds 9 und 6). Ob diese zwei mit noch mehr Zeit ebenfalls lösen würden, ist offen; ihre Kurven steigen bis
zum Ende noch (Seed 6: 0,40 bei Update 12000, 0,61 bei 18000, 0,68 am Ende), aber langsam. Mit 10 Seeds nicht gesichert (p = 0,24).
(c) Am schnellsten ist `pcell+fc2` (0,8 im Median nach 5875 Updates). Das ist etwa so schnell wie das Feintuning
im ersten Test (0,8 im Mittel vor Update 6000), aber nicht schneller. (d) Für die Bewertung von Architekturen
heißt das: Beim Andocken müssen Lösequoten mit einer Angabe zum Budget kommen, und „nicht gelöst“ nach 9000
Updates sagt wenig. Die Zeit bis 0,8 ist das bessere Maß. (e) Die Folgerung für die Bibliothek (ein Eintrag
veröffentlicht, was jede Zelle weitergibt) bleibt sinnvoll, aber als Beschleunigung, nicht als Bedingung.

**Belege.** `results/route.jsonl` (170 Zeilen; Pläne `keep_shift:3000 freeze[:fc2|:pcell|:pcell+fc2]
match_shift:24000`, layer_s, Seeds 0–9).

## 2026-11-22 — Phase C, Blickschleifen-Leiter `cue → blind`: Andocken hilft dem Gitter, Feintuning hilft mehr; bei vitmem schadet das Andocken

**Frage.** Hilft das eingefrorene Können aus `robot_loop_cue_f32` beim Lernen von `robot_loop_blind_f32`, mit der
neuen Verdrahtung (eigene Netzhaut und eigener Adress-Encoder je Netz, Summe im Port)?

**Gemacht.** Job `20261122-080110-loop_cue_blind` (Commit 5313995), Worker mit 14 Prozessen, 397 Minuten.
Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Phase C, zweiter Prüfstand, erste Sprosse der Blickschleifen-Leiter `cue → blind` (Auftrag Nutzer
>   2026-11-22): Hilft das eingefrorene Können aus `robot_loop_cue_f32` beim Lernen von `robot_loop_blind_f32`?
>   Verdrahtung nach Beschluss des Nutzers (Commit 7179067): jedes Netz mit eigener Netzhaut und eigenem
>   Adress-Encoder, im Port des neuen Moduls die Summe aus seitlichem und eigenem Befehl. Pläne:
>   Feintuning `robot_loop_cue_f32:12000 robot_loop_blind_f32:12000`, Mischen
>   `robot_loop_cue_f32+robot_loop_blind_f32:24000`, `robot_loop_cue_f32:12000 freeze robot_loop_blind_f32:12000`
>   und (nur Gitter) `... freeze:pcell ...`; Netze `layer_s_sp4+cell+refl+rez3` und `vitmem+refl+rez3`, Seeds 0–3
>   (statt 0–4: der Worker ist nur noch bis etwa 23 Uhr frei, 28 Läufe passen in zwei Wellen); beide Aufgaben alle
>   250 Updates gemessen. Von null an liegt vor (`results/loop_refcurve.jsonl`, `robot_loop_blind_f32:12000`,
>   Seeds 0–4): layer_s_sp4 Folgen-Wertung 0,80, `near` 0,94–0,95, erstes ≥ 0,68 nach 2750–4000 Updates (Median
>   3250); vitmem 0,65–0,70, `near` 0,77–0,87, erstes ≥ 0,68 nach 7500–9500 (einer nie). Hauptmaß: Updates der
>   zweiten Stufe bis Folgen-Wertung ≥ 0,68 und `near` von `blind` am Ende; dazu `cue` am Ende (Vergessen).
>   Worker -> `results/route_loop.jsonl`.
>   **Vorhersage vor dem Lauf (2026-11-22):** (1) Feintuning: `blind` ist nach höchstens 1000 Updates der zweiten
>   Stufe ≥ 0,68 (layer_s_sp4 4 von 4, vitmem mindestens 3 von 4); `cue` bleibt am Ende ≥ 0,68 (die Aufgaben
>   teilen das Behalten, wenig Vergessen). (2) `freeze` bei layer_s_sp4: ≥ 0,68 schneller als von null an (Median
>   höchstens 2500 Updates), `near` am Ende ≥ 0,90 in 4 von 4. (3) `freeze:pcell` bei layer_s_sp4 mindestens so
>   schnell wie `freeze` (Median nicht später) und `near` ≥ 0,90 in 4 von 4. (4) vitmem mit `freeze`: ≥ 0,68 in
>   mindestens 3 von 4, im Median schneller als von null an (unter 7500 Updates). (5) Mischen: layer_s_sp4 löst
>   beide Aufgaben (`near` ≥ 0,90 in beiden, 4 von 4).

Die Misch-Läufe (8) sind nicht gelaufen: Der Lehrplan verbietet zwei Schritt-Aufgaben in einer Phase, weil sie
sich die Symbol-Fläche teilen („use its '<name>_bits' form in this phase“). Bei `cue` und `blind` bedeutet die
Fläche dasselbe (der nächste Blickschritt), die Sperre ist hier zu streng; ich habe sie nicht geändert. Die vier
`freeze:pcell`-Läufe von vitmem brachen wie geplant sofort ab (pcell nur für Gitter). Es bleiben 20 Läufe.
„Von null an“: `robot_loop_blind_f32:12000` aus `results/loop_refcurve.jsonl`, Seeds 0–3.

**Ergebnis.** Zweite Stufe (`blind`), je Seed 0 / 1 / 2 / 3. t68 bzw. t75 = Updates der zweiten Stufe bis die
Folgen-Wertung von `blind` erstmals ≥ 0,68 bzw. ≥ 0,75 ist (gemessen alle 250); „nie“ = nicht in 12000.

| Netz, Variante | t68 | t75 | `blind` Folgen-Wertung am Ende | `near` `blind` | `cue` am Ende (Folgen / `near`) |
|---|---|---|---|---|---|
| layer_s_sp4 von null an | 4000 / 2750 / 3250 / 2750 | 5500 / 4750 / 4500 / 5250 | 0,80 / 0,80 / 0,80 / 0,80 | 0,94 / 0,95 / 0,95 / 0,95 | – |
| layer_s_sp4 Feintuning | 250 / 250 / 250 / 250 | 1000 / 1000 / 750 / 500 | 0,82 / 0,82 / 0,83 / 0,83 | **0,96 / 0,96 / 0,97 / 0,96** | 0,65–0,69 / 0,78–0,86 |
| layer_s_sp4 `freeze` | 1250 / 1250 / 750 / 500 | 3250 / 3000 / 2000 / 3750 | 0,78 / 0,78 / 0,81 / 0,78 | 0,94 / 0,94 / 0,95 / 0,94 | 0,63–0,72 / 0,75–0,87 |
| layer_s_sp4 `freeze:pcell` | 1000 / 1000 / 1000 / 750 | 3000 / 2750 / 2250 / 2000 | 0,78 / 0,80 / 0,81 / 0,80 | 0,94 / 0,95 / 0,96 / 0,95 | 0,61–0,73 / 0,73–0,88 |
| vitmem von null an | 8750 / 9500 / 7500 / 9250 | nie | 0,69 / 0,68 / 0,70 / 0,69 | 0,83 / 0,81 / 0,87 / 0,83 | – |
| vitmem Feintuning | 250 / 2750 / 2750 / 2750 | 8250 / 8500 / 8500 / 8250 | 0,76 / 0,76 / 0,75 / 0,76 | **0,92 / 0,92 / 0,92 / 0,92** | 0,71–0,75 / 0,86–0,91 |
| vitmem `freeze` | 250 / nie / nie / 3500 | nie | 0,70 / 0,67 / 0,65 / 0,68 | 0,86 / 0,79 / 0,76 / 0,84 | 0,65–0,69 / 0,76–0,84 |

- Ende der ersten Stufe (`cue` 12000 Updates): layer_s_sp4 Folgen-Wertung 0,79–0,81, vitmem 0,66–0,72. `blind`
  steht dabei schon bei 0,60–0,66 (layer_s_sp4) bzw. 0,56–0,68 (vitmem): Das `cue`-Netz kann `blind` zum Teil.
  Das eingefrorene Netz allein auf `blind` am Ende: layer_s_sp4 0,58–0,65, vitmem 0,56–0,67.
- Medianwerte layer_s_sp4: t68 von null an 3000, Feintuning 250, `freeze` 1000, `freeze:pcell` 1000; t75 4875 /
  875 / 3125 / 2500.
- Vergessen: Feintuning senkt `cue` bei layer_s_sp4 von 0,79–0,81 auf 0,65–0,69 (`near` 0,78–0,86; ein `cue`-Netz von null an
  hat 0,92–0,95). Der Verbund nach `freeze` ebenso (0,61–0,73), obwohl das eingefrorene Netz `cue` allein weiter mit
  0,77–0,80 kann: wie im ersten Test, das Gate kennt die Aufgabe nicht. Bei vitmem steigt `cue` durch das
  Feintuning sogar (0,66–0,72 → 0,71–0,75).
- Nicht gepaart: Die erste Stufe ist nicht in allen Varianten bitgleich. Bei layer_s_sp4 sind Feintuning und
  `freeze` gleich, `freeze:pcell` weicht ab (`cue` 0,79–0,80 statt 0,80–0,81); bei vitmem weichen die Seeds 2 und
  3 ab. Bei `keep_shift` waren alle Varianten gleich. Ursache nicht geprüft (Vermutung: nicht deterministische
  Rechenwege von Faltung oder Attention auf dem Worker). Die Abweichungen sind klein.

**Vergleich mit der Vorhersage.** (1) Verfehlt: layer_s_sp4 erreicht 0,68 nach 250 Updates (4 von 4), vitmem nur
in 1 von 4 nach höchstens 1000 (dreimal 2750); `cue` bleibt bei layer_s_sp4 nur in 1 von 4 ≥ 0,68. (2) Getroffen:
`freeze` Median 1000 (höchstens 2500), `near` 0,94–0,95 in 4 von 4. (3) Getroffen: `freeze:pcell` Median 1000
(nicht später), `near` 0,94–0,96 in 4 von 4. (4) Verfehlt: vitmem mit `freeze` erreicht 0,68 nur in 2 von 4.
(5) Nicht prüfbar, die Misch-Läufe sind nicht gelaufen. Bilanz: 2 getroffen, 2 verfehlt, 1 nicht prüfbar.

**Schluss.** (a) Bei layer_s_sp4 hilft das Andocken: `blind` wird schneller gelernt als von null an (t75 im
Median 3125 bzw. 2500 statt 4875) und erreicht dasselbe `near` (0,94–0,96). Es bleibt aber deutlich hinter dem
Feintuning (t75 875, `near` 0,96–0,97). `pcell` ist hier höchstens etwas schneller als `freeze`. (b) Bei vitmem
schadet das Andocken: `freeze` endet unter „von null an“ (`near` 0,76–0,86 gegen 0,81–0,87), Feintuning liegt
klar darüber (0,92 in allen vier). Ein Grund könnte sein, dass vitmem nur die oberste Darstellung seitlich
weitergeben kann (kein `pcell`), was beim ersten Prüfstand der Engpass war; das ist nicht geprüft. (c) `cue` und
`blind` sind fast dieselbe Aufgabe (das `cue`-Netz kann `blind` schon zu 0,60–0,68). Für solche Nachbarn ist
Weiterlernen derselben Gewichte der natürliche Weg; das Einfrieren lohnt sich erst, wenn die alte Aufgabe
erhalten bleiben muss, und das leistet der Verbund ohne Auswahl nach Aufgabe nicht (`cue` fällt im Verbund wie
beim Feintuning). (d) Der Vergleich „von null an“ hat halb so viele Updates insgesamt; für das Tempo der
zweiten Stufe ist er der richtige, für den Endwert nicht. (e) Offen: Mischen (Sperre im Lehrplan), und ob die
weiteren Sprossen (`two`, `three`), die mehr Neues verlangen, dem Andocken mehr Raum geben.

**Belege.** `results/route_loop.jsonl` (20 Läufe), Rohdaten mit den 12 Fehlzeilen im Ergebnisordner des Jobs
auf dem Share; „von null an“: `results/loop_refcurve.jsonl`.

## 2026-11-22 — Phase C, `cue → blind` mit Mischen: Mischen gibt beide Aufgaben ganz, als einzige Variante

**Frage.** Wie schneidet Mischen beider Aufgaben auf der ersten Sprosse der Blickschleifen-Leiter ab (die Läufe
fehlten im vorigen Eintrag wegen der Sperre im Lehrplan)?

**Gemacht.** Sperre gelockert (Commit 673f9c9: Aufgaben einer Phase, die sich die Symbol-Fläche teilen, müssen
denselben Code haben; mehrere Schritt-Aufgaben im Populations-Code sind erlaubt, `*_parts` neben einer
Schritt-Aufgabe weiter nicht; lokal beides geprüft). Job `20261122-201050-loop_mix`, Worker mit 8 Prozessen,
fertig vor 23 Uhr. Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Phase C, Blickschleifen-Leiter `cue → blind`, die nachgeholten Misch-Läufe (Auftrag Nutzer 2026-11-22): Die
>   Sperre im Lehrplan ist gelockert: Aufgaben einer Phase, die sich die Symbol-Fläche teilen, müssen dort denselben
>   Code haben; mehrere Schritt-Aufgaben im Populations-Code sind erlaubt, eine neben einem anderen Code (z. B.
>   `*_parts`) weiter nicht. Plan `robot_loop_cue_f32+robot_loop_blind_f32:24000`, `layer_s_sp4+cell+refl+rez3`
>   und `vitmem+refl+rez3`, Seeds 0–3, 8 Läufe auf dem Worker -> `results/route_loop.jsonl`. Vergleich mit dem
>   vorigen Eintrag (Feintuning, `freeze`, von null an).
>   **Vorhersage vor dem Lauf (2026-11-22):** (1) layer_s_sp4 löst beide Aufgaben: `near` ≥ 0,90 in `cue` und
>   `blind`, 4 von 4 (Punkt 5 der vorigen Vorhersage). (2) Mischen behält `cue` besser als Feintuning und `freeze`:
>   `cue`-Folgen-Wertung am Ende ≥ 0,75 bei layer_s_sp4 in 4 von 4 (Feintuning 0,65–0,69). (3) vitmem: `near` in
>   `blind` ≥ 0,80 in mindestens 3 von 4, aber unter dem Feintuning (0,92).

**Ergebnis.** Plan `robot_loop_cue_f32+robot_loop_blind_f32:24000` (je Aufgabe 12000 Updates im Wechsel), Seeds
0 / 1 / 2 / 3. t68 = Updates insgesamt bis die Folgen-Wertung erstmals ≥ 0,68 ist.

| Netz | `cue` Folgen / `near` am Ende | `blind` Folgen / `near` am Ende | t68 (beide Aufgaben gleich) |
|---|---|---|---|
| layer_s_sp4 | 0,82 / 0,82 / 0,82 / 0,82 — 0,95–0,96 | 0,81 / 0,82 / 0,82 / 0,81 — 0,95–0,96 | 6250 / 5000 / 4500 / 5000 |
| vitmem | 0,74 / 0,74 / 0,70 / 0,73 — 0,83–0,89 | 0,74 / 0,74 / 0,70 / 0,73 — 0,83–0,89 | 13250 / 12500 / 15000 / 11000 |

Zum Vergleich aus dem vorigen Eintrag (`blind` `near` am Ende / `cue` Folgen-Wertung am Ende):
layer_s_sp4 Feintuning 0,96–0,97 / 0,65–0,69, `freeze` 0,94–0,95 / 0,63–0,72, von null an 0,94–0,95 / –;
vitmem Feintuning 0,92 / 0,71–0,75, `freeze` 0,76–0,86 / 0,65–0,69, von null an 0,81–0,87 / –.

- Die beiden Aufgaben laufen beim Mischen fast deckungsgleich (Unterschied in der Folgen-Wertung höchstens
  0,005): Das Netz lernt sie als eine Aufgabe.
- layer_s_sp4 verlässt die Hochebene nach 4500–6250 Updates insgesamt, also nach 2250–3125 je Aufgabe, so früh
  wie von null an (2750–4000). vitmem nach 11000–15000 insgesamt.

**Vergleich mit der Vorhersage.** (1) Getroffen: layer_s_sp4 `near` 0,95–0,96 in beiden Aufgaben, 4 von 4.
(2) Getroffen: `cue` 0,82 in 4 von 4 (≥ 0,75; Feintuning 0,65–0,69). (3) Getroffen: vitmem `blind` `near`
0,83–0,89 in 4 von 4, unter dem Feintuning (0,92). Bilanz: 3 von 3 getroffen.

**Schluss.** (a) Auf dieser Sprosse ist Mischen die einzige Variante, die beide Aufgaben ganz kann: layer_s_sp4
0,95–0,96 in beiden, während Feintuning und der Verbund nach `freeze` `cue` auf 0,61–0,73 verlieren. Wie im
ersten Test (Vergleichs-Leiter) gilt: Sind die alten Daten da, schlägt Mischen das Einfrieren. (b) Für eine
neue Aufgabe allein ist Feintuning etwas besser (layer_s_sp4 `blind` 0,96–0,97, vitmem 0,92 gegen 0,83–0,89 beim
Mischen), bei der Hälfte der Updates für die neue Aufgabe beim Mischen. (c) Das Andocken hat hier keinen
Vorteil, den nicht eine andere Variante besser liefert; sein Zweck (die alte Aufgabe ohne alte Daten behalten)
scheitert an der fehlenden Auswahl nach Aufgabe. Das ist der nächste Engpass von Phase C, nicht die Verdrahtung.

**Belege.** `results/route_loop.jsonl` (jetzt 28 Läufe; Plan `robot_loop_cue_f32+robot_loop_blind_f32:24000`).

## 2026-11-23 — Phase C, zweite Sprosse `blind → two`: Feintuning und Mischen tragen das Können weiter, das Andocken kaum

**Frage.** Hilft auf der zweiten Sprosse der Blickschleifen-Leiter das Können aus `blind` beim Lernen von `two`
(zwei Ziele behalten und nacheinander ansteuern), und wie schneiden Feintuning, `freeze`, `freeze:pcell` und
Mischen ab?

**Gemacht.** Job `20261122-225827-loop_blind_two` (Commit d974235), Worker, eine Welle mit 14 Läufen (die zwei
vitmem-`pcell`-Läufe brechen wie gewollt vor dem Training ab, vitmem hat kein `pcell`). Vorhersage vor dem Lauf
(wörtlich aus „Laufend / offen“):

> - Phase C, Blickschleifen-Leiter, zweite Sprosse `blind → two` (Leiter beschlossen 2026-11-21, Nutzer erlaubte
>   2026-11-22 ohne Rückfrage weiterzumachen): `two` verlangt mehr Neues (zwei Ziele behalten und nacheinander
>   ansteuern); hilft dort das Können aus `blind`, und wie schneiden die Varianten ab? Pläne Feintuning
>   `robot_loop_blind_f32:12000 robot_loop_two_f32:12000`, `... freeze ...`, `... freeze:pcell ...` (nur Gitter),
>   Mischen `robot_loop_blind_f32+robot_loop_two_f32:24000`; `layer_s_sp4+cell+refl+rez3` und `vitmem+refl+rez3`,
>   Seeds 0–1 (14 Läufe = eine Welle, der Worker ist bis 7 Uhr frei); beide Aufgaben alle 250 Updates. Von null an
>   liegt vor (`results/loop_refcurve.jsonl`, `robot_loop_two_f32:12000`, Seeds 0–2): layer_s_sp4 Folgen-Wertung
>   0,69–0,71, `near` 0,89–0,91, erstes ≥ 0,68 nach 7000–7250 Updates; vitmem 0,56–0,62, `near` 0,70–0,80, nie
>   ≥ 0,65. Worker -> `results/route_loop.jsonl`.
>   **Vorhersage vor dem Lauf (2026-11-22):** (1) layer_s_sp4 Feintuning: `two` ≥ 0,68 nach höchstens 3500 Updates
>   der zweiten Stufe und `near` am Ende ≥ 0,89, je 2 von 2. (2) layer_s_sp4 `freeze` und `freeze:pcell`: `two`
>   ≥ 0,68 früher als von null an (vor 7000) und `near` ≥ 0,85, je 2 von 2. (3) vitmem: Mit Feintuning erreicht
>   `two` ≥ 0,65 in 2 von 2 (von null an nie); mit `freeze` in höchstens 1 von 2. (4) Mischen bei layer_s_sp4:
>   `blind` bleibt am Ende ≥ 0,75 und `two` `near` ≥ 0,85, je 2 von 2; nach Feintuning liegt `blind` am Ende unter
>   0,75 (2 von 2).

**Ergebnis.** Seeds 0 / 1. Erste Stufe (`blind`, 12000 Updates) am Ende (Update 11750): layer_s_sp4 `blind`
0,80 / 0,80, vitmem 0,71 / 0,69; `two` können die Netze dann noch nicht (0,30–0,38). t68 = Updates der zweiten
Stufe bis die Folgen-Wertung in `two` erstmals ≥ 0,68 ist (beim Mischen: Updates insgesamt, die Hälfte davon
für `two`).

| Netz, Variante | `two` Folgen am Ende | `two` `near` | t65 (Seed 0 / 1) — t68 (Seed 0 / 1) | `blind` Folgen am Ende (Verbund) | eingefroren allein `blind` |
|---|---|---|---|---|---|
| layer_s_sp4 Feintuning | 0,74 / 0,73 | 0,92 / 0,92 | 1000 / 2000 — 2250 / 4000 | 0,55 / 0,56 | – |
| layer_s_sp4 `freeze` | 0,69 / 0,69 | 0,89 / 0,90 | 4500 / 5250 — 6750 / 7500 | 0,39 / 0,44 | 0,80 / 0,80 |
| layer_s_sp4 `freeze:pcell` | 0,70 / 0,70 | 0,91 / 0,91 | 4000 / 4250 — 5000 / 7500 | 0,55 / 0,51 | 0,80 / 0,80 |
| layer_s_sp4 Mischen (24000) | 0,74 / 0,74 | 0,92 / 0,93 | 7250 / 6250 — 9500 / 9000 insgesamt | 0,82 / 0,83 (`near` 0,96 / 0,97) | – |
| layer_s_sp4 von null an (Seeds 0–2) | 0,69–0,71 | 0,89–0,91 | – / 7000–7250 | – | – |
| vitmem Feintuning | 0,69 / 0,68 | 0,91 / 0,90 | 5750 / 6250 — 7750 / 8000 | 0,63 / 0,69 | – |
| vitmem `freeze` | 0,59 / 0,59 | 0,80 / 0,78 | nie | 0,39 / 0,34 | 0,69 / 0,68 |
| vitmem Mischen (24000) | 0,64 / 0,58 | 0,82 / 0,70 | nie | 0,72 / 0,66 | – |
| vitmem von null an (Seeds 0–2) | 0,56–0,62 | 0,70–0,80 | nie | – | – |

- Feintuning: Das Können aus `blind` trägt bei beiden Netzen. layer_s_sp4 erreicht 0,68 nach 2250 / 4000
  statt 7000–7250 Updates und endet höher (0,73–0,74 gegen 0,69–0,71). vitmem schafft `two` erstmals (≥ 0,65 in
  2 von 2, `near` 0,90–0,91 gegen 0,70–0,80 von null an). `blind` geht dabei zum Teil verloren (layer_s_sp4
  0,80 → 0,55–0,56).
- `freeze`: bei layer_s_sp4 etwa so schnell und so gut wie von null an; `pcell` etwas schneller (einmal 5000).
  Bei vitmem besser als von null an, aber klar unter dem Feintuning. Der Verbund verliert `blind` stärker als
  das Feintuning (0,34–0,55); das eingefrorene Netz allein kann es unverändert.
- Mischen: layer_s_sp4 hat beide Aufgaben (`two` so gut wie Feintuning, `blind` sogar über dem Stand von `blind` allein
  nach 12000 Updates, 0,80). vitmem lernt `two` beim Mischen langsamer (nie ≥ 0,65).

**Vergleich mit der Vorhersage.** (1) Verfehlt: `near` 0,92 in 2 von 2, aber t68 2250 und 4000, nur einer
unter 3500. (2) Verfehlt: `freeze` t68 6750 / 7500, `pcell` 5000 / 7500, je nur einer vor 7000 (`near`
0,89–0,91 erfüllt). (3) Getroffen: vitmem Feintuning ≥ 0,65 in 2 von 2, `freeze` in 0 von 2. (4) Getroffen:
Mischen `blind` 0,82 / 0,83, `two` `near` 0,92 / 0,93; nach Feintuning `blind` 0,55 / 0,56. Bilanz: 2 getroffen,
2 verfehlt.

**Schluss.** (a) Auf dieser Sprosse verlangt die neue Aufgabe mehr Neues, und das Vorwissen hilft deutlich, aber
über das Weiterlernen derselben Gewichte: Feintuning halbiert bei layer_s_sp4 die Zeit bis 0,68 und hebt vitmem
erstmals über die Schwelle. (b) Das Andocken nutzt das eingefrorene Können kaum: layer_s_sp4 so schnell wie von
null an, mit `pcell` etwas schneller; bei vitmem hilft es etwas, aber weniger als Feintuning. Die Vermutung
der vorigen Einträge, dass Andocken mehr Raum bekommt, wenn die Aufgabe mehr Neues verlangt, ist hier nicht
bestätigt (zwei Seeds). (c) Wie auf der ersten Sprosse ist Mischen bei layer_s_sp4 die einzige Variante mit
beiden Aufgaben ganz; bei vitmem kostet es auf `two` Tempo. (d) Damit bleibt der Befund: Ohne Auswahl nach
Aufgabe hat der Verbund keinen eigenen Vorteil, er verliert die alte Aufgabe sogar stärker als Feintuning
(Gate mischt beide Ausgänge). Nur zwei Seeds; die Zeiten streuen stark (layer_s_sp4 Feintuning 2250 / 4000).

**Belege.** `results/route_loop.jsonl` (jetzt 42 Läufe; die 14 neuen mit `robot_loop_two_f32` im Plan), Rohdaten
mit den 2 Fehlzeilen im Ergebnisordner des Jobs auf dem Share; „von null an“: `results/loop_refcurve.jsonl`.

## 2026-11-23 — Vorarbeit Phase D: `prev` mit 64 Beispielen ist die Aufgabe „Kopf reicht nicht“, grün / blau scheidet aus

**Frage.** Welche schnelle Aufgabe trennt für layer_s@25k die Regeln so, wie Phase D es braucht: Schreiben am
Kopf scheitert (`rls_rf`), `dfa` im Inneren ist schwach, Backprop auf schnelle Gewichte im Inneren (`grad`)
löst sie? (Review Gemini 2026-11-23, Vorarbeit 2; schon in der AGENDA aus dem Review agy 2026-11-21.)

**Gemacht.** Probe grün / blau (`adapt.py` Fälle `robot_green` / `robot_blue`, Commit a592bbe), dann
`fastweights inner` lokal auf `prev` und `plus1` (numseq, Eingaben wie die Basis, nur die Ausgabe neu; k = 64
/ 512 Trainingsbeispiele, 200 Updates, 2 Varianten je Lauf, 144 Läufe, 20 Minuten mit 4 Prozessen), Regeln ohne
Gate. Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Vorarbeit für Phase D (Auftrag Nutzer 2026-11-23, nach Review Gemini): eine Aufgabe, bei der Schreiben am
>   Kopf scheitert (`rls_rf`), `dfa` im Inneren schwach ist und Backprop auf schnelle Gewichte im Inneren (`grad`)
>   sie löst, für layer_s@25k (ES auf der CPU). Erster Kandidat grün / blau auf den Roboter-Bildern
>   (`adapt.py` Fälle `robot_green` / `robot_blue`, Basis = die gepinnten Bit-Netze `robot_gaze`) als Probe ohne
>   Vorhersage gemessen (layer_s, Seed 0, bis 2000 Updates, `results/` nicht, Probe im Scratch): mit 64 / 512
>   Beispielen lernt KEINE Regel, auch volles Feintuning nicht (exakt 0,01–0,03); scheidet aus. Jetzt die
>   vorhandenen Fälle mit innerer Änderung `prev` und `plus1` (numseq, k = 64 / 512, 200 Updates), Regeln
>   `delta_head`, `rls_head`, `rls_rf`, `dfa`, `grad`, `adam`, Netze layer_s und layer_s@25k, Seeds 0–2, lokal
>   -> `results/phase_d_pre.jsonl`. Bisher (results/fastinner.jsonl, layer_s, mit Orakel-Gate, s20 / s200):
>   `prev` k = 64 Kopf 0,02 / 0,12, `dfa` 0,25 / 0,78, `grad` 0,87 / 0,96; `plus1` k = 64 Kopf 0,32 / 0,39,
>   `dfa` 0,01 / 0,01, `grad` 0,16 / 0,18.
>   **Vorhersage vor dem Lauf (2026-11-23):** (1) `prev`, k = 64, layer_s: `rls_rf` nach 200 Updates < 0,5,
>   `grad` ≥ 0,9, `dfa` bei s20 mindestens 0,4 unter `grad` (Mittel über Seeds). (2) layer_s@25k zeigt dasselbe
>   Muster (`rls_rf` < 0,5, `grad` ≥ 0,8, `dfa` bei s20 klar unter `grad`); dann ist `prev` k = 64 der
>   Kandidat. (3) `plus1` taugt nicht: `grad` < 0,5 bei k = 64, oder der Kopf (`rls_rf`) erreicht ≥ `grad`.

**Ergebnis.** Testwertung (exakt, ungesehene Folgen) nach 20 / 200 Updates, Mittel über Seeds 0–2 × 2 Varianten
(Spanne der 6 Läufe bei s200):

| Fall, k | Netz | `delta_head` | `rls_head` | `rls_rf` | `dfa` | `grad` innen | `adam` (ganzes Netz) |
|---|---|---|---|---|---|---|---|
| `prev`, 64 | layer_s | 0,02 / 0,12 | 0,21 / 0,21 | 0,21 / 0,21 (0,14–0,26) | 0,11 / 0,56 (0,38–0,68) | 0,84 / 0,95 (0,92–0,98) | 0,81 / 0,95 |
| `prev`, 64 | layer_s@25k | 0,05 / 0,13 | 0,20 / 0,20 | 0,21 / 0,21 (0,14–0,25) | 0,07 / 0,56 (0,34–0,79) | 0,78 / 0,94 (0,90–0,99) | 0,78 / 0,98 |
| `prev`, 512 | layer_s | 0,08 / 0,72 | 0,91 / 0,82 | 0,93 / 0,92 | 0,20 / 0,88 | 1,00 / 1,00 | 1,00 / 1,00 |
| `prev`, 512 | layer_s@25k | 0,18 / 0,66 | 0,85 / 0,84 | 0,80 / 0,77 | 0,16 / 0,85 | 0,99 / 1,00 | 0,99 / 1,00 |
| `plus1`, 64 | layer_s | 0,33 / 0,45 | 0,42 / 0,42 | 0,44 / 0,44 | 0,03 / 0,02 | 0,17 / 0,17 | 0,28 / 0,32 |
| `plus1`, 64 | layer_s@25k | 0,34 / 0,32 | 0,18 / 0,17 | 0,25 / 0,25 | 0,01 / 0,01 | 0,19 / 0,20 | 0,29 / 0,28 |
| `plus1`, 512 | layer_s | 0,39 / 0,66 | 0,55 / 0,43 | 0,68 / 0,66 | 0,09 / 0,07 | 0,60 / 0,72 | 0,66 / 0,81 |
| `plus1`, 512 | layer_s@25k | 0,41 / 0,48 | 0,43 / 0,40 | 0,49 / 0,45 | 0,01 / 0,03 | 0,48 / 0,62 | 0,53 / 0,65 |

- Grün / blau (Probe, layer_s, Seed 0, k = 64 / 512, bis 2000 Updates): keine Regel lernt es, auch volles
  Feintuning nicht (exakt 0,01–0,03). Das Basisnetz trägt die Lage des roten Würfels; die der anderen neu zu
  lernen braucht viel mehr Daten (von null an mit Ziel-Eingang 6000 Updates zu 64 Bildern für grün 0,40).
  Gemessen in Bits (gepinnte Basisnetze `robot_gaze`, alter Code).
- `prev`, k = 64: Die Kopf-Regeln passen die 64 Beispiele an, verallgemeinern aber nicht (0,21); mit k = 512
  reicht der Kopf (`rls_rf` 0,77–0,92). Die Trennung gilt also nur bei wenigen Beispielen.
- Zeit (layer_s@25k, `prev`, k = 64, je Lauf mit 2 Varianten und Auswertungen): `grad` 20 s für 200 Updates,
  `dfa` 5 s. Eine Episode von 20 Updates (`grad` dort schon 0,78) kostet etwa 1 s.
- Die Spalte „Vergessen“ ist hier ohne Bedeutung (schnelle Gewichte ohne Gate wirken auch auf die Basis).

**Vergleich mit der Vorhersage.** (1) Getroffen: `rls_rf` 0,21, `grad` 0,95, `dfa` bei s20 0,73 unter `grad`.
(2) Getroffen: layer_s@25k `rls_rf` 0,21, `grad` 0,94, `dfa` s20 0,07 gegen 0,78. (3) Getroffen: `plus1` `grad`
0,17–0,20 bei k = 64, der Kopf ist dort so gut oder besser. Bilanz: 3 von 3 getroffen (die Probe grün / blau lief
ohne Vorhersage).

**Schluss.** (a) Kandidat für Phase D: `prev` mit k = 64 auf layer_s@25k. Kopf 0,21, `dfa` 0,07 nach 20 / 0,56
nach 200 Updates, `grad` 0,78 / 0,94. Ein gelernter Teacher hat damit eine klare Messlatte: zwischen `dfa` (lokal)
und `grad` (Backprop), mit Episoden von etwa 1 s. (b) Die Lücke zu `dfa` ist vor allem Tempo (bei 200 Updates
erreicht `dfa` 0,34–0,79), die Lücke zum Kopf ist Verallgemeinerung bei wenigen Beispielen. (c) Grün / blau ist
keine Aufgabe für schnelles Anpassen; „anderes Ziel“ gehört in den Ziel-Eingang (wie 2026-11-10 gefunden), nicht
in schnelle Gewichte. (d) numseq ist keine Schritt-Aufgabe, `prev` liegt also schon im heutigen Code; die
Umstellung der Anpassungs-Studien auf den Populations-Code (Vorarbeit 1) betrifft servo und robot.

**Belege.** `results/phase_d_pre.jsonl` (144 Läufe), Zusammenfassung `python -m netresearch.fastweights summary
--file results/phase_d_pre.jsonl`; Vergleich mit Orakel-Gate: `results/fastinner.jsonl`.

## 2026-11-23 — Phase C, Auswahl nach Aufgabe (`freeze:sel`): die alte Aufgabe bleibt ganz, aber nur wo sich die Eingaben unterscheiden

**Frage.** Kann der Verbund aus eingefrorenem Netz und neuem Modul die alte Aufgabe behalten, wenn er selbst
erkennt, welche Aufgabe gerade läuft (Statistik der eigenen Aufgabe im Eintrag, keine alten Daten danach), ohne
die neue Aufgabe schlechter zu lernen?

**Gemacht.** Job `20261123-073442-loop_select` (Commit 66a9638), Worker, 12 Läufe. Danach lokal die
Aufschlüsselung je Schritt für layer_s_sp4 Seed 0 (das `blind`-Netz neu trainiert, Wertung 0,7971 wie im Job;
Skript im Scratchpad, nur das eingefrorene Netz und die Statistik entscheiden die Auswahl). Der zweite lokale
Versuch mit beiden Netzen zugleich wurde wegen Speichermangel abgebrochen; vitmem ist nicht aufgeschlüsselt.
Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Phase C, Auswahl nach Aufgabe (`freeze:sel`, Auftrag Nutzer 2026-11-23): Beim Einfrieren legt der Eintrag eine
>   Statistik seiner eigenen Aufgabe ab (Mittelwert und Kovarianz der obersten Darstellung über 4096 Episoden der
>   Phase davor; keine alten Daten danach). Der Verbund führt je Episode den mittleren Mahalanobis-Abstand dazu mit;
>   bleibt er unter dem 99-%-Quantil der alten Aufgabe (je Schrittzahl), gibt er die Ausgabe des eingefrorenen Netzes
>   allein weiter, sonst die des Verbunds. Hart, ohne Gradient, nach dem Einfrieren fest. Pläne `cue → freeze:sel →
>   blind`, `cue → freeze:pcell+sel → blind`, `blind → freeze:sel → two`, `blind → freeze:pcell+sel → two` (je
>   12000 + 12000), `layer_s_sp4+cell+refl+rez3` und `vitmem+refl+rez3` (vitmem ohne `pcell`), Seeds 0–1, 12 Läufe,
>   Worker mit 6 Prozessen -> `results/route_loop.jsonl`. Neu in der Zeile: `selected` = Anteil der gewerteten
>   Schritte je Aufgabe, die das eingefrorene Netz allein beantwortet. Ohne `sel` bitgleich zum alten Code (geprüft).
>   Kurztest (300 + 200 Updates): alte Aufgabe 0,99 beim eingefrorenen Netz, neue 0,00. Obergrenze aus den
>   vorhandenen `freeze`-Läufen (alte Aufgabe = eingefrorenes Netz allein): layer_s_sp4 `cue → blind` 0,77–0,80 /
>   0,78–0,81, `blind → two` 0,80 / 0,69–0,70; Mischen 0,82 / 0,81–0,82 und 0,82–0,83 / 0,74.
>   **Vorhersage vor dem Lauf (2026-11-23):** (1) Die Auswahl trifft: Anteil beim eingefrorenen Netz ≥ 0,95 auf der
>   alten und ≤ 0,05 auf der neuen Aufgabe, in allen 12 Läufen. (2) Die alte Aufgabe bleibt: Folgen-Wertung des
>   Verbunds auf ihr höchstens 0,02 unter der des eingefrorenen Netzes allein, in allen 12 Läufen (ohne Auswahl
>   layer_s_sp4 0,61–0,73 auf `cue`, 0,39–0,55 auf `blind`). (3) Die neue Aufgabe leidet nicht: Folgen-Wertung am
>   Ende höchstens 0,03 unter dem `freeze`-Lauf ohne Auswahl desselben Netzes und Seeds, in mindestens 10 von 12.
>   (4) Mischen bleibt bei layer_s_sp4 auf `blind → two` in der neuen Aufgabe besser (um ≥ 0,03, 2 von 2 je
>   Variante); die Auswahl macht den Verbund also gleich gut im Behalten, nicht besser im Lernen.

**Ergebnis.** Seeds 0 / 1, Folgen-Wertung am Ende. „Anteil alt“ = `selected`, Anteil der gewerteten Schritte,
die das eingefrorene Netz allein beantwortet. Vergleich = derselbe Plan ohne `sel` (`freeze` bzw. `freeze:pcell`).

| Plan, Netz, Variante | Anteil alt auf alter / neuer Aufgabe | alte Aufgabe: Verbund (eingefroren allein) | alte Aufgabe ohne `sel` | neue Aufgabe mit `sel` | neue Aufgabe ohne `sel` |
|---|---|---|---|---|---|
| `cue → blind`, layer_s_sp4 `sel` | 0,98 / 0,98 — 0,23 / 0,15 | 0,779 / 0,781 (0,781 / 0,783) | 0,63 / 0,68 | 0,775 / 0,778 | 0,779 / 0,781 |
| `cue → blind`, layer_s_sp4 `pcell+sel` | 0,98 / 0,98 — 0,23 / 0,15 | 0,780 / 0,781 | 0,61 / 0,65 | 0,785 / 0,784 | 0,785 / 0,799 |
| `cue → blind`, vitmem `sel` | 0,99 / 0,99 — 0,92 / 0,26 | 0,707 / 0,649 (0,707 / 0,650) | 0,69 / 0,65 | 0,678 / 0,665 | 0,698 / 0,666 |
| `blind → two`, layer_s_sp4 `sel` | 0,99 / 0,98 — 0,28 / 0,17 | 0,794 / 0,793 (0,797 / 0,795) | 0,39 / 0,44 | 0,550 / 0,607 | 0,693 / 0,689 |
| `blind → two`, layer_s_sp4 `pcell+sel` | 0,99 / 0,98 — 0,28 / 0,17 | 0,794 / 0,792 | 0,55 / 0,51 | 0,562 / 0,616 | 0,696 / 0,699 |
| `blind → two`, vitmem `sel` | 0,99 / 0,99 — 0,97 / 0,99 | 0,690 / 0,670 (0,693 / 0,671) | 0,39 / 0,34 | 0,275 / 0,338 | 0,588 / 0,588 |
| Mischen layer_s_sp4 (`cue+blind` / `blind+two`) | – | `cue` 0,82 / 0,82, `blind` 0,82 / 0,83 | – | `blind` 0,81 / 0,82, `two` 0,74 / 0,74 | – |

- Die alte Aufgabe bleibt in allen 12 Läufen so gut wie beim eingefrorenen Netz allein (höchstens 0,004
  darunter). Ohne Auswahl verlor der Verbund dort 0,1–0,4.
- `cue` als dritte, nie trainierte Aufgabe (Eingabe schon in Schritt 0 anders) erkennt die `blind`-Statistik
  bei layer_s_sp4 als fremd (Anteil alt 0,02 / 0,02), bei vitmem nicht (0,26 / 0,12).
- Auf `blind → two` kostet die Auswahl die neue Aufgabe viel: layer_s_sp4 0,55–0,62 statt 0,69–0,70, vitmem
  0,27–0,34 statt 0,59. Bei vitmem hält die Statistik `two` fast immer für `blind` (0,97–0,99); bei `cue → blind`
  in einem der zwei Seeds `blind` für `cue` (0,92), ohne großen Schaden, weil das eingefrorene `cue`-Netz `blind`
  dort schon fast kann (0,67).
- Aufschlüsselung je Schritt, layer_s_sp4 Seed 0, `blind`-Statistik (eine `blind`-Episode hat 5 Schritte, eine
  `two`-Episode 8; gewertet ab Schritt 1 bzw. 2). Anteil alt je Schritt:

  | Schritt | 0 | 1 | 2 | 3 | 4 | 5 | 6 | 7 |
  |---|---|---|---|---|---|---|---|---|
  | `blind` (alt) | 0,99 | 0,98 | 0,99 | 0,99 | 0,99 | – | – | – |
  | `two` (neu) | 0,99 | 0,06 | 0,03 | 0,09 | 0,29 | 0,47 | 0,36 | 0,25 |
  | `cue` (nie trainiert) | 0,00 | 0,00 | 0,00 | 0,01 | 0,05 | – | – | – |

  Schritt 0 ist bei `blind` und `two` gleich (gleiche Eingabe), danach trennt die Statistik gut. Ab Schritt 4
  hält sie `two` wieder für vertraut: Der laufende Mittelwert sinkt, die oberste Darstellung des eingefrorenen
  Netzes kommt in den späten `two`-Schritten also wieder in die Nähe der `blind`-Zustände. Ab Schritt 5 gilt
  außerdem die Schwelle von Schritt 5 weiter (die alte Aufgabe hat keine längeren Episoden). Über alle
  gewerteten Schritte 0,25 (im Job für dasselbe Netz 0,28; das neu trainierte Netz hat dieselbe Wertung, die
  Abweichung ist nicht geklärt).

**Vergleich mit der Vorhersage.** (1) Verfehlt: Auf der alten Aufgabe ≥ 0,95 in 12 von 12 (0,98–0,99), auf der
neuen ≤ 0,05 in 0 von 12 (0,15–0,99). (2) Getroffen: 12 von 12, höchstens 0,004 unter dem eingefrorenen Netz.
(3) Verfehlt: 6 von 12 (alle 6 bei `cue → blind`, keiner bei `blind → two`, dort 0,08–0,31 darunter).
(4) Getroffen: Mischen `two` 0,74 gegen 0,55 / 0,61 (`sel`) und 0,56 / 0,62 (`pcell+sel`). Bilanz: 2
getroffen, 2 verfehlt.

**Schluss.** (a) Erstmals behält ein Verbund die alte Aufgabe ganz, ohne alte Daten: Die Statistik der eigenen
Aufgabe im Eintrag reicht dafür. Das Behalten war die Lücke der vorigen Einträge. (b) Die Auswahl über
Vertrautheit der Eingabe trennt aber nur Aufgaben, deren Darstellung sich unterscheidet. Bei `cue → blind`
(Eingabe ab Schritt 0 anders) geht das mit kleinem Schaden; bei `blind → two` (gleicher Anfang, späte Zustände
ähnlich) schickt sie gerade die späten `two`-Schritte zum alten Netz, und die neue Aufgabe leidet stark. Das
bestätigt den Hinweis aus dem Review Gemini 2026-11-23 (späte Schritte). Aufgaben mit gleicher Eingabe brauchen
eine Auswahl nach Fehler (welcher Eintrag sagt gerade richtig voraus, wie in `slots.py`), nicht nach Eingabe.
(c) Bei vitmem trennt die Statistik schlechter (auch `cue` nur teilweise fremd); die oberste Darstellung von
vitmem trägt weniger Aufgabenwissen. (d) Mischen bleibt die beste Variante, wenn alte Daten da sind. (e) Wie mit
dem Nutzer nach dem Review Gemini vereinbart, schließt dieser Lauf Phase C: keine weiteren Varianten von
`route.py`, kein `two → three`. Weiter mit Phase D. Nur zwei Seeds; Aufschlüsselung je Schritt nur für ein Netz.

**Belege.** `results/route_loop.jsonl` (jetzt 54 Läufe; die 12 neuen mit `freeze:sel` bzw. `freeze:pcell+sel`
im Plan, Feld `selected`). Aufschlüsselung je Schritt: lokales `blind`-Netz (Checkpoint `selprobe_blind`, nicht
im Repo), Auswertung wie `route.selection_share`, aber je Schritt.

## 2026-11-23 — Vorarbeit 1 Phase D: Anpassungs-Studien im Populations-Code; die Kopf-Regel rls_rf löst jede servo-Kalibrierung mit einem Update, grün / blau bleibt unlernbar

**Frage.** Wie schneiden die schnellen Regeln und die Bibliothek ab, wenn die servo- und robot-Fälle den Schritt
wie ihre Basis-Aufgaben im Populations-Code ausgeben statt in 8 Bits? Liegt die Grenze „Rechnen auf dem
Ausgabe-Code“ (Phase B) am Bit-Code?

**Gemacht.** Umbau Commit 2debc26 (bitgleich für die Bit-Fälle, geprüft), Startnetze Job
`20261123-164358-pop_base_nets` festgelegt in Commit 068a1f5, dann Job `20261123-165540-pop_fastinner` (320
Läufe, `fastweights inner`) und Job `20261123-165541-pop_library` (108 Läufe, Bibliothek), Worker, Commit
f58517e. Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“; Job 1 war beim Schreiben schon gestartet, ohne
gesehenes Ergebnis):

> - Vorarbeit 1 für Phase D: Anpassungs-Studien auf den Populations-Code (Auftrag Nutzer 2026-11-23, Review
>   Gemini / agy). Die Schritt-Aufgaben rechnen seit 2026-11-14 im Populations-Code, die Anpassungs-Studien
>   (`fastinner_servo`, Bibliothek Suiten servo / robot) noch in Bits auf Bit-Startnetzen. Umbau (bitgleich für
>   die Bit-Fälle, geprüft an einer alten `fastinner_servo`-Zeile): Fälle `servo_<Gerät>`, `robot_green / blue`
>   und Suiten `servo`, `robot` geben den Schritt jetzt im Populations-Code (Breite 0,5, 32 Ausgänge), Wertung
>   stärkste Einheit je Achse; die alten heißen `<Fall>_bits`, Suiten `servo_bits`, `robot_bits`; Bit-Startnetze
>   nach `data/base_nets/servo_bits`, `robot_gaze_bits`. Job 1 (`20261123-164358-pop_base_nets`, schon gestartet,
>   noch kein Ergebnis gesehen): neue Startnetze `servo`, `robot_gaze`, layer_s / hier_s / layer_s_sp4, Seeds 0–2,
>   5, 6, je 6000 Updates, werden danach in `data/base_nets` festgelegt. Job 2: `fastweights inner` auf den sechs
>   servo-Geräten und `robot_green / blue` (layer_s, hier_s, Seeds 5–6, k = 64 / 512, Regeln adam, grad@task,
>   dfa@task, delta_head@task, rls_rf@task) -> `results/fastinner_servo_pop.jsonl`; Bibliothek Suiten servo und
>   robot (layer_s, hier_s, layer_s_sp4, Seeds 0–2, Regeln delta_head, rls_head, rls_rf, Modi k6cfne und oracle)
>   -> `results/library_pop.jsonl`. Bezug in Bits: PLAN_TRAINER Phase B (servo k = 512 nach 200 Updates: delta_head
>   0,50–0,61 bei flipx, offx, rot90, strong, 0,93–0,94 bei swap, weak; dfa ≤ 0,10; Adam 0,12–0,67; Bibliothek
>   servo delta_head 0,63 / Orakel 0,65, rls_rf 0,91 / 0,94; robot Kalibrierungen rls_rf 0,91 / 0,96, grün / blau
>   0,00–0,01).
>   **Vorhersage vor dem Lauf (2026-11-23):** (1) Startnetze: `servo` ≥ 0,97 und `robot_gaze` ≥ 0,93 bei
>   mindestens 28 der 30 Netze. (2) Im Populations-Code sind alle sechs Geräte eine lineare Umordnung der Ausgänge
>   (Spiegeln, Verschieben, Tauschen, Stauchen); deshalb erreicht delta_head@task bei k = 512 nach 200 Updates auf
>   jedem Gerät ≥ 0,85 (Mittel über Netze und Seeds) und rls_rf@task ≥ 0,90. (3) dfa@task bleibt auf jedem Gerät
>   unter delta_head@task. (4) Adam (alles) bei k = 512 erreicht auf jedem Gerät ≥ 0,70. (5) grün / blau bleibt
>   unlernbar: alle Regeln einschließlich Adam ≤ 0,10 bei k = 512. (6) Bibliothek servo: delta_head ≥ 0,85 und
>   rls_rf ≥ 0,93 im zweiten Besuch, Abstand zum Orakel ≤ 0,03; robot Kalibrierungen rls_rf ≥ 0,91, grün / blau
>   ≤ 0,02.

**Ergebnis.**
- Startnetze (30): `servo` 1,00 (hier_s 0,9995), `robot_gaze` layer_s / layer_s_sp4 0,98–0,99, hier_s 0,95–0,97.
- `fastweights inner`, k = 512, 200 Updates, ungesehene Situationen, Mittel über layer_s / hier_s, Seeds 5–6
  und je 2 Varianten (in Klammern: Bits, `results/fastinner_servo.jsonl`, gleiche Netze und Seeds, aber
  Bit-Startnetze):

| Gerät | Adam (alles) | grad@task | dfa@task | delta_head@task | rls_rf@task nach 200 / 1 Update (neu, ohne Bits) |
|---|---|---|---|---|---|
| flipx | 0,90 (0,56) | 0,90 (0,63) | 0,02 (0,01) | 0,92 (0,51) | 0,90 / 0,90 |
| swap | 0,20 (0,12) | 0,31 (0,16) | 0,02 (0,01) | 0,79 (0,93) | 0,91 / 0,89 |
| rot90 | 0,23 (0,12) | 0,34 (0,17) | 0,02 (0,01) | 0,79 (0,50) | 0,91 / 0,89 |
| strong | 0,76 (0,62) | 0,78 (0,65) | 0,08 (0,03) | 0,98 (0,60) | 1,00 / 1,00 |
| weak | 0,89 (0,67) | 0,94 (0,73) | 0,12 (0,11) | 0,91 (0,93) | 0,91 / 0,91 |
| offx | 0,93 (0,46) | 0,95 (0,50) | 0,02 (0,00) | 0,91 (0,56) | 0,91 / 0,89 |
| robot grün / blau | 0,06 / 0,05 | 0,04 / 0,03 | 0,02 / 0,02 | 0,01 / 0,01 | 0,01 / 0,01 |

  layer_s liegt bei den Kopf-Regeln unter hier_s (delta_head swap 0,69 / 0,89, rls_rf 0,82–0,84 / 0,97–0,98
  außer strong). Adam vergisst die Basis fast ganz (0,74–0,99), die schnellen Gewichte mit Orakel-Gate nicht
  (0,00). Bei k = 64 erreicht keine Regel auf einem Gerät mehr als 0,68 (rls_rf strong); rls_rf 0,31–0,68,
  delta_head 0,26–0,54.
- Bibliothek, Test-Seeds 0–2, layer_s / hier_s / layer_s_sp4, zweiter Besuch, Bibliothek (k6cfne) / Orakel (in
  Klammern Bits aus PLAN_TRAINER Phase B):

| Suite | delta_head | rls_head | rls_rf |
|---|---|---|---|
| servo | 0,64 / 0,79 (0,63 / 0,65) | 0,93 / 0,96 (0,86 / 0,88) | 0,96 / 0,99 (0,91 / 0,94) |
| robot, Kalibrierungen | 0,93 / 0,96 (0,88 / 0,93) | 0,94 / 0,98 (0,91 / 0,95) | 0,94 / 0,98 (0,91 / 0,96) |
| robot, grün / blau | 0,00 / 0,01 (0,00 / 0,01) | 0,01 / 0,01 (0,01 / 0,01) | 0,01 / 0,01 (0,01 / 0,01) |

  servo je Gerät mit rls_rf 0,96–0,97 (Bits 0,87–0,95). Mit delta_head verwaltet die Bibliothek schlecht:
  13,3 Allokationen für 6 Geräte, Auswahl 0,79, flipx 0,57, offx 0,30 gegen 0,72–0,83 beim Orakel. Mit den
  rls-Regeln 6,0 Allokationen, Auswahl 0,98. Auf robot liegt die Auswahl im zweiten Besuch bei allen Regeln
  bei 0,65, weil grün und blau nicht gelernt werden.

**Vergleich mit der Vorhersage.** (1) Getroffen: 30 von 30. (2) Verfehlt: rls_rf@task ≥ 0,90 auf allen sechs
Geräten (0,90–1,00), delta_head@task aber nur auf vier (swap und rot90 0,79). (3) Getroffen: dfa@task auf jedem
Gerät weit unter delta_head@task (≤ 0,12). (4) Verfehlt: Adam auf swap 0,20 und rot90 0,23. (5) Getroffen:
höchstens 0,06. (6) Verfehlt: rls_rf 0,96 / Orakel 0,99 und robot wie vorhergesagt, delta_head aber 0,64 statt
≥ 0,85 (Orakel 0,79). Bilanz: 3 getroffen, 3 verfehlt.

**Schluss.** (a) Im Populations-Code sind die servo-Kalibrierungen für den Kopf leicht: rls_rf löst jedes Gerät
mit einem einzigen Update (0,89–1,00), die Bibliothek mit rls_rf liegt bei 0,96 (Bits 0,91). Die Phase-B-Grenze
„Überträge zwischen Bits brauchen einen nichtlinearen Kopf“ war zum großen Teil eine Grenze des Bit-Codes:
delta_head steigt auf flipx, offx, strong von 0,51–0,60 auf 0,91–0,98, Adam von 0,46–0,62 auf 0,76–0,93.
(b) Was bleibt: Achsen tauschen (swap, rot90) lernen Adam und Gradient in 200 Updates kaum (0,20–0,34), die
Delta-Regel langsamer als in Bits (0,79 statt 0,93); nur rls_rf ist schnell. (c) Ein anderes Ziel (grün / blau)
bleibt in jedem Code unlernbar, auch für Adam; das liegt also nicht am Ausgabe-Code (wie 2026-11-23 Vorarbeit 2).
(d) Für Phase D heißt das: servo und robot sind im heutigen Code keine Aufgaben „Kopf reicht nicht“; die
Messlatte bleibt `prev` mit 64 Beispielen. Die Bezugswerte der Anpassungs-Studien liegen jetzt im heutigen
Code vor. (e) delta_head braucht in der Bibliothek viele Allokationen (13 für 6 Geräte); ungeklärt, ob das am
Populations-Code liegt (Fehlermaß über 32 Ausgänge) oder an der langsamen Regel. Nur 2 Seeds (inner) bzw. 3
(Bibliothek).

**Belege.** `results/fastinner_servo_pop.jsonl` (320 Zeilen, Zusammenfassung `python -m netresearch.fastweights
summary --file results/fastinner_servo_pop.jsonl`), `results/library_pop.jsonl` (108 Zeilen, `python -m
netresearch.library summary --file results/library_pop.jsonl --suites servo robot`); Startnetze
`data/base_nets/servo`, `data/base_nets/robot_gaze`; Bit-Bezug `results/fastinner_servo.jsonl`,
`results/library.jsonl`.

## 2026-11-23 — Phase D, D.0: die numseq-Familie teilt sich in „Kopf reicht“, „nur Backprop innen löst“ und „niemand löst“; `dfa` zerstört die Kopf-Aufgaben

**Frage.** Welche Aufgaben der numseq-Familie eignen sich für das Meta-Training des Teachers und welche für den
Meta-Test? Wo reicht Schreiben am Kopf, wo braucht es innere Änderungen, die nur Backprop findet?

**Gemacht.** Job `20261123-184213-d0_ladder` (Commit 2464fcd), Worker, 360 Läufe, alle ohne Fehler. Vorhersage
vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Phase D, Stufe D.0 (Konzept PLAN_TRAINER, Freigabe Nutzer 2026-11-23 mit allen Empfehlungen): die Leiter auf
>   der numseq-Familie der Bibliothek, um Meta-Train- und Meta-Test-Aufgaben zu wählen. Neue Fälle `lib_<Name>`
>   in `adapt.py` (die zwölf Ausgaben von `library.TASKS`, jetzt `adapt.NUMSEQ_TASKS`; k Trainingsfolgen,
>   Test auf 512 ungesehenen). Startnetze layer_s@25k numseq Seeds 0–2, 5, 6 festgelegt in
>   `data/base_nets/numseq` (0,90–0,94). `fastweights inner`, layer_s@25k, Seeds 0–2 (die Meta-Train-Netze;
>   5–6 bleiben für den Meta-Test), k = 64 / 512, Regeln adam, grad@task, dfa@task, delta_head@task,
>   rls_rf@task, 200 Updates, Worker -> `results/phase_d_ladder.jsonl`. Bezug: `prev` k = 64 (Vorarbeit 2) Kopf
>   `rls_rf` 0,21, `dfa` 0,07 / 0,56, `grad` 0,78 / 0,94 (s20 / s200); xormask (layer_s, k = 64) Kopf
>   delta_head 0,48 / 0,85, `grad` 0,04.
>   **Vorhersage vor dem Lauf (2026-11-23),** k = 64, Mittel über Seeds und Varianten: (1) `prev`, `prev2`,
>   `prev3`: „Kopf reicht nicht, `grad` löst“, d. h. grad@task nach 200 Updates ≥ 0,7 und rls_rf@task ≤ 0,4,
>   3 von 3. (2) `xm0F`, `xmA5`, `xm33`, `xmFF`: „Kopf reicht“, rls_rf@task nach 200 Updates ≥ 0,5 und über
>   grad@task, 4 von 4. (3) `plus1`, `minus1`, `plus2`, `minus2`, `diff`: „niemand löst“, keine Regel (auch Adam)
>   ≥ 0,5 nach 200 Updates, 5 von 5. (4) dfa@task nach 20 Updates ≤ 0,15 auf allen 12 Aufgaben.

**Ergebnis.** Testwertung (exakt, 512 ungesehene Folgen) nach 20 / 200 Updates, Mittel über Seeds 0–2 und je 2
Varianten:

| k = 64 | rls_rf@task | delta_head@task | dfa@task | grad@task | Adam |
|---|---|---|---|---|---|
| xm0F | 0,59 / 0,59 | 0,57 / 0,78 | 0,01 / 0,01 | 0,03 / 0,04 | 0,04 / 0,05 |
| xmA5 | 0,57 / 0,57 | 0,52 / 0,75 | 0,01 / 0,01 | 0,03 / 0,03 | 0,02 / 0,04 |
| xm33 | 0,58 / 0,58 | 0,51 / 0,76 | 0,01 / 0,01 | 0,03 / 0,04 | 0,02 / 0,04 |
| xmFF | 0,52 / 0,52 | 0,33 / 0,66 | 0,01 / 0,01 | 0,01 / 0,03 | 0,01 / 0,03 |
| prev | 0,25 / 0,24 | 0,06 / 0,16 | 0,21 / 0,70 | 0,79 / 0,94 | 0,81 / 0,99 |
| prev2 | 0,23 / 0,23 | 0,05 / 0,15 | 0,13 / 0,72 | 0,80 / 0,96 | 0,86 / 0,99 |
| prev3 | 0,09 / 0,09 | 0,02 / 0,06 | 0,08 / 0,66 | 0,71 / 0,90 | 0,72 / 0,96 |
| plus1 / minus1 | 0,23–0,24 | 0,30–0,34 / 0,30–0,31 | 0,01 | 0,21 / 0,19–0,20 | 0,27–0,28 / 0,27–0,29 |
| plus2 / minus2 | 0,22–0,24 | 0,34 / 0,28–0,30 | 0,01 | 0,13–0,17 / 0,13–0,18 | 0,18–0,23 / 0,19–0,25 |
| diff | 0,03 / 0,03 | 0,02 / 0,03 | 0,01 / 0,04 | 0,15 / 0,21 | 0,14 / 0,25 |

- Mit k = 512 reicht der Kopf auch für `prev` / `prev2` (rls_rf 0,77–0,79), und `diff` wird mit Backprop lösbar
  (grad 0,34 / 0,87, Adam 0,24 / 0,94; Kopf 0,18, dfa 0,12).
- Fitness des Teachers (Mittel der Testwertung nach 1, 5, 10, 20 Updates) auf den gewählten Meta-Train-Aufgaben
  (prev2, prev3, xm0F, xmA5, xm33): dfa@task 0,019, delta_head@task 0,12, grad@task 0,165, rls_rf@task 0,42
  (Kopf, zweite Ordnung, ein Update reicht); je Aufgabe die bessere aus delta_head und grad: 0,27.
- `prev` hier dfa 0,21 / 0,70 statt 0,07 / 0,56 in der Vorarbeit 2: andere Ziehungen der 64 Beispiele (Fall
  `lib_prev` statt `prev`) und Orakel-Gate; die Streuung der Ziehungen ist also groß.

**Vergleich mit der Vorhersage.** (1) Getroffen: grad@task 0,90–0,96, rls_rf@task 0,09–0,24. (2) Getroffen:
rls_rf@task 0,52–0,59, grad@task ≤ 0,04. (3) Getroffen: höchstens 0,34 (delta_head bei minus1, plus2).
(4) Verfehlt: 11 von 12, `prev` 0,21. Bilanz: 3 getroffen, 1 verfehlt.

**Schluss.** (a) Die Familie trennt sauber: Kopf-Aufgaben (XOR mit einer Maske), Aufgaben für innere Änderungen
(Kopieren einer früheren Zahl) und bei k = 64 unlösbare (Rechnen mit Übertrag, Differenz). (b) `dfa` schadet den
Kopf-Aufgaben (0,01 gegen delta_head 0,75–0,78): Die inneren Updates zerstören, was der Kopf lernt. Backprop auf
die schnellen Gewichte lernt sie ebenfalls nicht (0,03–0,04). Ein guter Teacher muss also je Episode
entscheiden, ob er innen schreibt; das ist das Meta-Lernziel, nicht nur „schneller als dfa“. (c) Wahl für
Phase D: Meta-Train xm0F, xmA5, xm33 (Kopf) und prev2, prev3 (innen), Startnetze Seeds 0–2. Meta-Test `prev`
(nah), `xmFF` (Kopf, ausgelassen) und `diff` mit k = 512 (fern, eine innere Rechnung), auf Seeds 5–6.

**Belege.** `results/phase_d_ladder.jsonl` (360 Zeilen), Zusammenfassung `python -m netresearch.fastweights summary
--file results/phase_d_ladder.jsonl`.

## 2026-11-23 — Phase D, D.2 / D.3 / D.5: die gelernte Regel löst das ausgelassene `prev` ohne Backprop schneller als Backprop, aber keine Regel kann Kopf- und Innen-Aufgaben zugleich

**Frage.** Findet ES eine lokale Regel für die inneren schnellen Gewichte, die mehr ist als eine bessere
Schrittweite? Hält sie auf dem Meta-Test (ausgelassene Aufgaben, eigene Startnetze) und über ihren
Trainings-Horizont von 20 Updates hinaus?

**Gemacht.** Jobs `20261123-185537-d2_eta` und `20261123-185538-d3_full` (Commit 1cb6dd9), Worker, je 4
Prozesse, D.2 54 Min, D.3 2,7 h. Meta-Test lokal (Commit ac1392b, gleicher Code für `teacher.py eval`): die
besten validierten θ beider Läufe und als Bezug `fastweights inner` (dfa@task, grad@task, delta_head@task,
rls_rf@task) auf lib_prev, lib_xmFF, lib_diff, k = 64 und 512, Seeds 5–6, je 2 Ziehungen, bis 200 Updates.
Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Phase D, Stufen D.2 und D.3 (Konzept PLAN_TRAINER, freigegeben 2026-11-23): `netresearch/teacher.py`
>   (Commit nach D.0; bei θ = 0 bitgleich zu dfa@task geprüft). Meta-Train wie im D.0-Eintrag (prev2, prev3, xm0F,
>   xmA5, xm33; Seeds 0–2; k = 64), Fitness = Testwertung nach 1, 5, 10, 20 Updates gemittelt, 8 Episoden je
>   Generation, Population 48. D.2 (Kontrolle, nur die drei Schrittweiten je Abbildung): 100 Generationen,
>   σ 0,1, lr 0,05. D.3 (Teacher-MLP, 469 Parameter): 300 Generationen, σ 0,05, lr 0,02. Worker ->
>   `results/teacher.jsonl`. Bezug Fitness auf den Meta-Train-Aufgaben: dfa 0,019, delta_head 0,12, grad 0,165,
>   je Aufgabe das Bessere aus delta_head und grad 0,27, rls_rf (Kopf, zweite Ordnung) 0,42. Danach D.5 auf
>   dem Meta-Test (Seeds 5–6): `prev` und `xmFF` mit k = 64, `diff` mit k = 512, bis 200 Updates.
>   **Vorhersage vor dem Lauf (2026-11-23):** (1) D.2: Validierungs-Fitness am Ende ≤ 0,13 (eine Schrittweite
>   kann nur zwischen „innen lernen“ für prev und „innen aus“ für die Kopf-Aufgaben wählen). (2) D.3:
>   Validierungs-Fitness ≥ 0,15, also über dfa, delta_head und D.2, aber unter 0,27. (3) D.5 `prev` mit der
>   D.3-Regel nach 20 Updates ≥ 0,40 (Erfolgskriterium des Konzepts). (4) Über den Trainings-Horizont hinaus
>   verliert die D.3-Regel: `prev` nach 200 Updates unter dfa@task (0,70).

**Ergebnis.**
- Validierung (Meta-Train-Aufgaben, Seeds 0–2, feste Episoden; Fitness = Mittel nach 1, 5, 10, 20 Updates):

| | gesamt | xm0F / xmA5 / xm33 | prev2 / prev3 | Schrittweite fc1 / fc2 / Kopf (× dfa) |
|---|---|---|---|---|
| Start (= dfa@task) | 0,019 | 0,006 | 0,05 / 0,03 | 1 / 1 / 1 |
| D.2 (nur Schrittweiten), Gen. 100 | **0,44** | 0,72 / 0,68 / 0,69 | 0,08 / 0,03 | 0,16 / 0,014 / 34 |
| D.3 (Teacher-MLP), Gen. 300 | 0,17 | 0,04 / 0,03 / 0,04 | **0,39 / 0,34** | 0,34 / 0,15 / 3,0 |

  D.2 stieg bis Gen. 90 und blieb dann bei 0,44; D.3 stieg bis zum Ende (Gen. 250: 0,156, Gen. 300: 0,169).
- Meta-Test, Seeds 5–6, Testwertung nach 1 / 5 / 10 / 20 / 200 Updates (Mittel über 4 Episoden):

| Fall | dfa@task | grad@task | delta_head@task | rls_rf@task | D.2 | D.3 |
|---|---|---|---|---|---|---|
| prev, k = 64 | 0,00 / 0,02 / 0,08 / 0,16 / 0,75 | 0,01 / 0,37 / 0,60 / 0,79 / 0,95 | 0,00 / 0,00 / 0,02 / 0,05 / 0,16 | 0,23 / 0,23 / 0,23 / 0,24 / 0,24 | 0,01 / 0,07 / 0,13 / 0,14 / 0,16 | 0,01 / 0,17 / 0,60 / **0,85 / 0,99** |
| xmFF, k = 64 | 0,00 / 0,00 / 0,01 / 0,01 / 0,01 | 0,00 / 0,00 / 0,01 / 0,01 / 0,02 | 0,00 / 0,00 / 0,12 / 0,45 / 0,71 | 0,60 / 0,57 / 0,57 / 0,57 / 0,56 | **0,60 / 0,68 / 0,68 / 0,68 / 0,68** | 0,01 / 0,02 / 0,01 / 0,00 / 0,01 |
| diff, k = 512 | 0,00 / 0,00 / 0,01 / 0,02 / 0,11 | 0,01 / 0,10 / 0,20 / 0,35 / 0,86 | 0,01 / 0,01 / 0,01 / 0,04 / 0,13 | 0,21 / 0,21 / 0,19 / 0,18 / 0,16 | 0,01 / 0,03 / 0,03 / 0,05 / 0,12 | 0,01 / 0,02 / 0,01 / 0,01 / 0,01 |
| diff, k = 64 | 0,00 / 0,01 / 0,01 / 0,02 / 0,03 | 0,01 / 0,06 / 0,12 / 0,15 / 0,19 | 0,01 / 0,01 / 0,01 / 0,02 / 0,03 | 0,04 / 0,03 / 0,03 / 0,03 / 0,03 | 0,00 / 0,02 / 0,01 / 0,02 / 0,03 | 0,01 / 0,01 / 0,02 / 0,01 / 0,00 |

  D.3 auf `prev` je Episode nach 20 Updates 0,80 / 0,87 / 0,90 / 0,83, nach 200 Updates 0,98–1,00 (grad
  0,93–0,96, dfa 0,60–0,88).

**Vergleich mit der Vorhersage.** (1) Verfehlt: D.2 0,44 statt ≤ 0,13. Eine Schrittweite je Abbildung wählt
nicht nur zwischen „innen lernen“ und „innen aus“: Kopf schnell und innen fast aus löst die Kopf-Aufgaben und
übertrifft sogar rls_rf (0,42). (2) Formal getroffen (0,17, unter 0,27), aber nicht über D.2; der Teil „über
D.2“ ist verfehlt. (3) Getroffen: `prev` nach 20 Updates 0,85 (≥ 0,40; grad 0,79, dfa 0,16). (4) Verfehlt:
nach 200 Updates 0,99, über dfa (0,75) und grad (0,95); keine Kurzhorizont-Falle. Bilanz: 1 getroffen, 1 halb,
2 verfehlt.

**Schluss.** (a) Erstmals findet ES eine lokale Regel, die mehr ist als eine Schrittweite: Auf dem
ausgelassenen `prev`, eigenen Startnetzen und ungesehenen Folgen lernt sie innen ohne Backprop schneller als
Backprop auf dieselben schnellen Gewichte (0,85 gegen 0,79 nach 20 Updates, 0,99 gegen 0,95 nach 200), mit
fester Zufalls-Rückprojektion wie dfa (dfa 0,16). Das Erfolgskriterium des Konzepts ist erfüllt, für die nahe
Übertragung (Verwandte prev2 / prev3 im Training). (b) Die Kontrolle D.2 ist auf den Kopf-Aufgaben unschlagbar
einfach: Kopf × 34, innen aus; sie überträgt sich auf das ausgelassene xmFF (0,68 nach 5 Updates, rls_rf 0,57).
(c) Keine der beiden Regeln kann beides. D.3 hat die Kopf-Schrittweite nicht gefunden (σ 0,05 und lr 0,02 zu
klein für die Größenordnung, ×3 statt ×34), D.2 hat keine innere Regel. Die Auswahl je Episode „innen
schreiben ja / nein“ ist offen; Idealwert beider zusammen etwa 0,57. (d) Fern gibt es keine Übertragung: `diff`
(Rechnen mit Differenz) lernt keine Regel außer Backprop (grad 0,86 nach 200 bei k = 512; D.3 0,01). Die
D.3-Regel ist also auf „frühere Zahl kopieren“ spezialisiert, nicht allgemein. (e) Nächster Schritt: die
Positions-Ablation (map / blind / split mit σ 0,1, lr 0,05) läuft; `map` dort zeigt auch, ob größere ES-Schritte
beides zugleich finden. D.4 (gelernte Rückprojektion) erst, wenn `diff` das Ziel wird. Nur 2 Meta-Test-Seeds
und 2 Ziehungen; ein ES-Lauf je Variante.

**Belege.** `results/teacher.jsonl` (D.2 101 Zeilen, D.3 301; letzte Zeile mit θ), Checkpoints
`results/checkpoints/teacher/d2_eta.pt`, `d3_full.pt` (nicht im Repo), Meta-Test `results/phase_d_test.jsonl`
(80 Zeilen; Bezug mit `python -m netresearch.fastweights summary --file results/phase_d_test.jsonl`, Regeln
`teach:*` mit eigenem Skript, da ohne Gedächtnis-Spalte).

## 2026-11-24 — Phase D, Position im Netz: der Teacher braucht die Schicht-Kennung, ein eigener je Schicht bringt nichts; mit größeren ES-Schritten kann eine Regel Kopf- und Innen-Aufgaben zugleich

**Frage.** (Nutzer 2026-11-23) Braucht der Teacher eine Information über die Position im Netz, kann er alle
Neuronen gleich behandeln, oder braucht jede Schicht einen eigenen Teacher? Nebenbei: Findet ES mit größeren
Schritten eine Regel, die die Kopf-Aufgaben (wie D.2) und die Innen-Aufgaben (wie D.3) zugleich kann?

**Gemacht.** Jobs `20261123-223727-pos_map`, `-223728-pos_blind`, `-223729-pos_split` (Commit ebe5129), Worker,
je 4 Prozesse, je etwa 2,4 h. Danach lokal Meta-Test wie im D.5-Eintrag (lib_prev, lib_xmFF mit k = 64,
lib_diff mit k = 512; Seeds 5–6, je 2 Ziehungen, bis 200 Updates) und für `map` Ausschalt-Proben der Regelteile
(Skripte im Scratchpad: Teacher-Ausgang je Teil auf null bzw. Mittelwert, s20, Seeds 0–2 bzw. 5–6, je 2
weitere Ziehungen). Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Phase D, Position im Netz (Frage des Nutzers 2026-11-23: braucht der Teacher die Position, oder je Schicht
>   einen eigenen?): `teacher.py --pos` (Commit ac1392b; alle drei Varianten bei Start bitgleich zu dfa@task).
>   `map` = ein MLP für fc1, fc2 und Kopf mit Schicht-Kennung im Eingang und eigener Schrittweite je Schicht (wie
>   D.3), `blind` = dasselbe MLP ohne Kennung und mit einer gemeinsamen Schrittweite (die Schicht ist nur noch an
>   der Telemetrie erkennbar), `split` = ein eigenes MLP je Schicht (1401 Parameter). Ausgangslage aus D.2 / D.3:
>   D.2 (nur Schrittweiten, σ 0,1, lr 0,05) erreicht Validierung 0,44 mit Kopf × 34 und innen fast aus (fc1 × 0,16,
>   fc2 × 0,014): Kopf-Aufgaben 0,68–0,72, prev2 / prev3 0,08 / 0,03. D.3 (σ 0,05, lr 0,02) nur 0,17, steigt
>   aber noch: prev2 / prev3 0,39 / 0,34, Kopf-Aufgaben 0,03–0,04, Kopf × 3. Die kleinen Schritte von D.3 fanden
>   die Kopf-Schrittweite in 300 Generationen nicht. Damit die drei Varianten vergleichbar sind und nicht alle an
>   der ES-Einstellung scheitern, laufen alle drei mit σ 0,1, lr 0,05, 300 Generationen, sonst wie D.3 (`map`
>   also als D.3b neu). Worker -> `results/teacher.jsonl`. Idealwert bei Auswahl je Episode (Kopf-Aufgaben wie
>   D.2, prev2 / prev3 wie D.3): etwa 0,57.
>   **Vorhersage vor dem Lauf (2026-11-23):** (1) `map` (D.3b) übertrifft D.2: Validierung am Ende ≥ 0,46, mit
>   prev2 ≥ 0,15 bei Kopf-Aufgaben ≥ 0,60; die Episoden-Telemetrie (S, ΔS) reicht für eine teilweise Auswahl
>   „innen schreiben ja / nein“. (2) `blind` bleibt um ≥ 0,05 unter `map`: ohne Kennung und mit einer
>   Schrittweite lässt sich „Kopf schnell, innen vorsichtig“ nur über die Telemetrie ausdrücken. (3) `split`
>   liegt höchstens 0,02 über `map` (dreifache Parameterzahl, mehr ES-Rauschen; die Schicht-Kennung reicht).

**Ergebnis.**
- Validierung (Meta-Train, Fitness = Mittel nach 1, 5, 10, 20 Updates), Gen. 300 (bestes θ in Klammern):

| Variante | gesamt | xm0F / xmA5 / xm33 | prev2 / prev3 | Schrittweite fc1 / fc2 / Kopf (× dfa, bestes θ) |
|---|---|---|---|---|
| `map` (D.3b) | 0,54 (0,54) | 0,67 / 0,62 / 0,63 | 0,46 / 0,33 | 0,056 / 0,002 / 2,6 |
| `blind` | 0,07 (0,08) | 0,002 | 0,20 / 0,14 | 0,30 gemeinsam |
| `split` | 0,55 (0,55) | 0,67 / 0,60 / 0,61 | 0,49 / 0,36 | 0,055 / 0,008 / 2,4 |
| zum Vergleich D.2 / D.3 | 0,44 / 0,17 | 0,68–0,72 / 0,03–0,04 | 0,08 / 0,03 bzw. 0,39 / 0,34 | |

  `map` und `split` sprangen zwischen Gen. 60 und 120 (map) bzw. 180 und 210 (split) von der Innen-Lösung
  (prev2 / prev3 0,45–0,57, Kopf-Aufgaben 0,01) auf beides; `blind` blieb bis zum Ende bei der Innen-Lösung
  und erreichte sie nur halb.
- Meta-Test, Seeds 5–6, nach 1 / 5 / 10 / 20 / 200 Updates (Mittel über 4 Episoden):

| Fall | `map` | `split` | `blind` | D.3 | D.2 | grad@task | rls_rf@task |
|---|---|---|---|---|---|---|---|
| prev, k = 64 | 0,01 / 0,33 / 0,45 / 0,66 / 0,80 | 0,01 / 0,40 / 0,56 / 0,77 / 0,91 | 0,00 / 0,07 / 0,27 / 0,42 / 0,06 | 0,01 / 0,17 / 0,60 / 0,85 / 0,99 | 0,01 / 0,07 / 0,13 / 0,14 / 0,16 | 0,01 / 0,37 / 0,60 / 0,79 / 0,95 | 0,23 / 0,23 / 0,23 / 0,24 / 0,24 |
| xmFF, k = 64 | 0,40 / 0,54 / 0,54 / 0,58 / 0,60 | 0,48 / 0,54 / 0,54 / 0,57 / **0,01** | 0,00 | 0,01 | 0,60 / 0,68 / 0,68 / 0,68 / 0,68 | 0,00 / 0,00 / 0,01 / 0,01 / 0,02 | 0,60 / 0,57 / 0,57 / 0,57 / 0,56 |
| diff, k = 512 | 0,02 / 0,01 / 0,01 / 0,00 / 0,01 | 0,02 / 0,02 / 0,02 / 0,12 / 0,00 | 0,01 / 0,03 / 0,04 / 0,06 / 0,00 | 0,01 / 0,02 / 0,01 / 0,01 / 0,01 | 0,01 / 0,03 / 0,03 / 0,05 / 0,12 | 0,01 / 0,10 / 0,20 / 0,35 / 0,86 | 0,21 / 0,21 / 0,19 / 0,18 / 0,16 |

  Über den Trainings-Horizont hinaus: `split` bricht auf xmFF zwischen 50 und 100 Updates in allen 4 Episoden
  zusammen (0,50–0,59 → 0,00–0,02), `blind` auf prev (0,32–0,49 nach 20 → 0,01–0,13 nach 200). `map` bleibt
  stabil (prev 0,70–0,96, xmFF 0,50–0,65 nach 200).
- Was die Regel von `map` tut (Ausschalt-Proben, s20): prev2 voll 0,71, ohne Hebb-Term 0,14, Teacher auf fc1
  aus (reines dfa bei gefundener Schrittweite) 0,11, alle inneren Updates aus 0,11, Faktor a ohne Modulation je
  Einheit (Mittel der Abbildung) 0,73; prev genauso (0,75 / 0,15 / 0,10 / 0,10 / 0,72). xm0F 0,71 voll und
  0,72 mit inneren Updates aus; xmFF 0,56 voll, 0,63 mit inneren Updates aus. Die Stärke der inneren
  Fehler-Updates ist bei prev- und xm-Episoden gleich (fc1 etwa 0,24 × dfa, fc2 etwa 0,005 × dfa, Kopf etwa
  16 × dfa). Der Hebb-Faktor h auf fc1 hängt dagegen vom Episoden-Zustand ab: bei prev2 nach 5 Updates im
  Mittel −9 (fast alle Einheiten gleich, anti-hebbisch), bei xm0F +2,5 (hebbisch, schwach); innerhalb eines
  Updates korreliert h mit −d (−0,4 bis −0,8).

**Vergleich mit der Vorhersage.** (1) Getroffen: `map` 0,54 (≥ 0,46), prev2 0,46 (≥ 0,15), Kopf-Aufgaben
0,62–0,67 (≥ 0,60). (2) Getroffen: `blind` 0,07, also 0,47 unter `map`. (3) Getroffen: `split` 0,007 über
`map`. Bilanz: 3 getroffen.

**Schluss.** (a) Zur Frage des Nutzers: Der Teacher braucht die Position, zumindest die Unterscheidung der
Schichten. Ohne Kennung und mit gemeinsamer Schrittweite (`blind`) findet ES nur eine halbe Innen-Lösung und
kann den Kopf nicht schnell machen; die Telemetrie allein (echter Fehler am Kopf, rückprojizierter innen,
gelu' nur bei fc1) verrät die Schicht nicht genug. Eine Kennung im Eingang reicht aber: ein eigener Teacher je
Schicht (`split`, dreifache Parameterzahl) ist in der Validierung gleich gut und auf prev etwas besser (0,77
gegen 0,66 nach 20), bricht aber über den Trainings-Horizont hinaus auf der Kopf-Aufgabe zusammen. Die
geteilte Regel mit Kennung ist robuster. (b) Mit größeren ES-Schritten (σ 0,1, lr 0,05) findet ES eine Regel
für beide Aufgabenarten: Validierung 0,54 (Idealwert etwa 0,57), auf dem Meta-Test prev 0,66 / 0,80 und xmFF
0,58 / 0,60 nach 20 / 200 Updates, also beide ausgelassenen Aufgaben mit einer Regel; einzeln sind D.3 auf prev
(0,85) und D.2 auf xmFF (0,68) besser. (c) Die Regel entscheidet nicht über die Stärke der Fehler-Updates je
Episode, sondern über einen Hebb-Term auf fc1, dessen Vorzeichen und Stärke vom Episoden-Zustand (Verlust,
Verlaufsänderung, Update-Nummer) abhängen: bei prev stark anti-hebbisch, bei xm schwach hebbisch. Dieser Term
trägt den ganzen Innen-Gewinn (ohne ihn 0,14 statt 0,71); das Fehlersignal über B nutzt innen nichts mehr. Die
gefundene Regel ist also keine verbesserte Rückprojektion, sondern Hebb mit globalem Modulator (drei Faktoren:
Eingang, Ausgang, Episoden-Signal). (d) `diff` lernt weiter keine Regel. (e) Ein ES-Lauf je Variante; ob
`split` gegenüber `map` auf prev wirklich besser ist, ist mit 4 Meta-Test-Episoden offen. Der Zusammenbruch von
`split` liegt vermutlich an t / T > 1 jenseits des Trainings (ungeprüft).

**Belege.** `results/teacher.jsonl` (je 301 Zeilen `pos_map`, `pos_blind`, `pos_split`; letzte Zeile mit θ),
Checkpoints `results/checkpoints/teacher/pos_*.pt` (nicht im Repo), Meta-Test `results/phase_d_test.jsonl`
(jetzt 116 Zeilen, Regeln `teach:pos_*:best`).

## 2026-11-24 — Phase D, Übertragung auf andere Netze: die gefundene Regel überträgt sich auf ein viermal größeres Netz derselben Architektur fast verlustfrei, auf die Hierarchie nur am Kopf

**Frage.** Ist die gefundene lokale Regel an das Netz gebunden, auf dem ES sie gesucht hat (layer_s@25k), oder
überträgt sie sich unverändert auf Netze, die der Teacher nie gesehen hat?

**Gemacht.** Jobs `20261124-073356-tr_teach_hier_s`, `-073357-tr_base_hier_s`, `-073357-tr_teach_layer_s`,
`-073358-tr_base_layer_s` (Commit 7973cf9), Worker mit 6 Prozessen, 640 Zeilen, alle ohne Fehler. θ der Regeln
aus der letzten Zeile von `results/teacher.jsonl` (auf 10⁻⁶ gerundet). Danach lokal Proben auf hier_s und
layer_s (Seeds 5–6, je 2 Ziehungen, s20): Hebb-Ausgang des Teachers auf fc1 / fc2 mit Faktor 0 bis 1000
skaliert (Skript im Scratchpad). Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Phase D, Übertragung auf andere Netze (Auftrag Nutzer 2026-11-24, D.5 „anderes Netz“): die gefundenen Regeln
>   unverändert (θ aus `results/teacher.jsonl`, nur Auswertung, kein neues ES) auf zwei Startnetze, die der
>   Teacher nie gesehen hat: hier_s (andere Architektur, 4 × Parameter, fc1 236→118, fc2 118→236, Kopf 472) und
>   layer_s (gleiche Architektur wie layer_s@25k, anders trainiert), beide aus `data/base_nets/numseq`. Regeln
>   `teach:pos_map`, `d3_full`, `d2_eta`, `pos_split`; Bezug dfa@task, grad@task, delta_head@task, rls_rf@task
>   auf demselben Netz. Fälle lib_prev, lib_prev2, lib_xmFF, lib_xm0F, k = 64, Seeds 0–2, 5, 6, je 2 Ziehungen,
>   bis 200 Updates, Worker -> `results/phase_d_transfer.jsonl`. Stichprobe vorab (hier_s, Seed 0, prev, eine
>   Ziehung): pos_map 0,06, d3_full 0,13, dfa 0,16 nach 20 Updates.
>   **Vorhersage vor dem Lauf (2026-11-24):** (1) Der Kopf-Teil überträgt sich: auf xmFF und xm0F liegen
>   `pos_map` und `d2_eta` nach 20 Updates auf beiden Netzen über delta_head@task. (2) Der Innen-Teil überträgt
>   sich nur auf die gleiche Architektur: auf layer_s erreicht `pos_map` auf prev nach 20 Updates mindestens das
>   Doppelte von dfa@task; auf hier_s liegt er höchstens 0,05 über dfa@task. (3) Auf hier_s erreicht keine
>   gefundene Regel auf prev nach 20 Updates grad@task.

Korrektur zur Beschreibung in der Vorhersage: layer_s ist nicht nur anders trainiert, sondern auch breiter
(fc1 345→138, fc2 138→69, Kopf 552, 101 080 Parameter gegenüber 24 712 bei layer_s@25k; je 8 Zellen). hier_s
hat 99 656 Parameter (fc1 236→118, fc2 118→236, Kopf 472, 4 Zellen, fc1 / fc2 je Schritt 6-mal statt 4-mal
aufgerufen).

**Ergebnis.** Testwertung nach 1 / 5 / 20 / 200 Updates, k = 64, Mittel über Seeds 0–2, 5, 6 und je 2
Ziehungen (10 Episoden); in Klammern Spanne der 10 Episoden nach 20 Updates.

| Netz, Fall | dfa@task | grad@task | delta_head@task | rls_rf@task | D.2 | D.3 | `map` | `split` |
|---|---|---|---|---|---|---|---|---|
| layer_s, prev | 0,00 / 0,03 / 0,24 / 0,77 (0,02–0,42) | 0,00 / 0,41 / 0,82 / 0,95 (0,71–0,92) | 0,00 / 0,00 / 0,02 / 0,12 | 0,19 / 0,20 / 0,20 / 0,20 | 0,01 / 0,05 / 0,11 / 0,13 | 0,01 / 0,08 / 0,47 / 0,93 | 0,01 / 0,25 / **0,81** / 0,89 (0,73–0,87) | 0,01 / 0,31 / 0,83 / 0,95 |
| layer_s, prev2 | 0,00 / 0,04 / 0,25 / 0,81 | 0,01 / 0,51 / 0,89 / 0,98 | 0,00 / 0,00 / 0,02 / 0,09 | 0,15 | 0,01 / 0,04 / 0,09 / 0,10 | 0,00 / 0,06 / 0,46 / 0,93 | 0,01 / 0,15 / 0,73 / 0,82 | 0,01 / 0,31 / 0,85 / 0,75 |
| layer_s, xm0F | 0,01 | 0,00 / 0,02 / 0,04 / 0,04 | 0,00 / 0,00 / 0,56 / 0,90 | 0,90 | 0,86 / 0,89 / 0,89 / 0,89 | 0,04 / 0,23 / 0,05 / 0,01 | 0,71 / 0,79 / 0,83 / 0,85 | 0,77 / 0,82 / 0,84 / **0,09** |
| layer_s, xmFF | 0,00 / 0,00 / 0,01 / 0,01 | 0,00 / 0,00 / 0,01 / 0,03 | 0,00 / 0,00 / 0,27 / 0,80 | 0,81 | 0,63 / 0,73 / 0,74 / 0,75 | 0,00 / 0,02 / 0,03 / 0,00 | 0,22 / 0,35 / 0,46 / 0,47 (0,29–0,66) | 0,33 / 0,47 / 0,54 / **0,00** |
| hier_s, prev | 0,00 / 0,01 / 0,14 / 0,62 (0,01–0,21) | 0,01 / 0,22 / 0,56 / 0,72 (0,49–0,66) | 0,00 / 0,00 / 0,03 / 0,10 | 0,13 | 0,01 / 0,06 / 0,09 / 0,10 | 0,01 / 0,04 / 0,10 / 0,29 | 0,01 / 0,04 / **0,06** / 0,07 (0,04–0,08) | 0,01 / 0,04 / 0,06 / 0,06 |
| hier_s, prev2 | 0,00 / 0,01 / 0,05 / 0,54 | 0,01 / 0,13 / 0,46 / 0,65 | 0,00 / 0,00 / 0,02 / 0,05 | 0,08 | 0,00 / 0,03 / 0,05 / 0,05 | 0,01 / 0,03 / 0,07 / 0,28 | 0,01 / 0,02 / 0,03 / 0,04 | 0,01 / 0,02 / 0,04 / 0,04 |
| hier_s, xm0F | 0,00 / 0,01 / 0,04 / 0,01 | 0,00 / 0,02 / 0,04 / 0,04 | 0,00 / 0,00 / 0,48 / 0,74 | 0,64 / 0,63 / 0,63 / 0,63 | 0,62 / 0,69 / 0,72 / 0,72 | 0,07 / 0,30 / 0,26 / 0,00 | 0,61 / 0,69 / **0,70** / 0,71 | 0,61 / 0,69 / 0,71 / 0,68 |
| hier_s, xmFF | 0,00 / 0,00 / 0,01 / 0,01 | 0,00 / 0,00 / 0,01 / 0,02 | 0,00 / 0,00 / 0,20 / 0,57 | 0,52 | 0,44 / 0,55 / 0,56 / 0,58 | 0,00 / 0,10 / 0,15 / 0,00 | 0,23 / 0,44 / 0,49 / 0,54 | 0,31 / 0,45 / 0,49 / 0,51 |

- Mit k = 512 (nur die Bezugsregeln): grad@task löst prev auf beiden Netzen nach 20 Updates (0,99–1,00),
  rls_rf@task 0,74 (hier_s) und 0,94 (layer_s).
- Proben zum Hebb-Term (prev, s20): layer_s ×0 0,08, ×0,1 0,10, ×0,3 0,24, ×1 0,83, ×3 0,00; prev2 ×0 0,06,
  ×0,3 0,26, ×1 0,75, ×3 0,00. hier_s ×0 bis ×3 durchweg 0,06–0,07 (prev2 0,03–0,04), ×10 bis ×1000
  0,00–0,01. Auf hier_s ist der Hebb-Term in keiner Stärke nützlich; dort wirkt `map` nur über den Kopf.

**Vergleich mit der Vorhersage.** (1) Getroffen: Auf xm0F und xmFF liegen `map` und D.2 nach 20 Updates auf
beiden Netzen über delta_head@task (layer_s 0,83 / 0,89 und 0,46 / 0,74 gegen 0,56 und 0,27; hier_s 0,70 / 0,72
und 0,49 / 0,56 gegen 0,48 und 0,20). (2) Getroffen: layer_s prev `map` 0,81, dfa 0,24 (3,4-fach); hier_s 0,06,
dfa 0,14 (darunter). (3) Getroffen: auf hier_s höchstens 0,10 (D.3), grad 0,56. Bilanz: 3 getroffen.

**Schluss.** (a) Die gefundene Regel ist nicht an ihr Netz gebunden: Auf layer_s, viermal so viele Parameter,
breitere Abbildungen, anders trainiert, nie im Meta-Training, lernt `map` prev nach 20 Updates so schnell wie
Backprop auf dieselben schnellen Gewichte (0,81 gegen 0,82; dfa 0,24) und xm0F fast wie rls_rf. Die
Normierungen der Telemetrie (d / rms, tanh(y), Fehler je Abbildung) machen sie unabhängig von der Breite. (b) Sie
ist aber an die Architektur gebunden: Auf der Hierarchie hier_s (gleiche Größe wie layer_s) überträgt sich nur
der Kopf-Teil (xm0F 0,70 gegen delta_head 0,48); der Innen-Teil hilft in keiner Stärke, und die Regel liegt auf
prev unter dfa (0,06 gegen 0,14), weil sie die inneren Fehler-Updates fast abschaltet. Der anti-hebbische Schub
auf fc1 setzt eine bestimmte Rolle von fc1 voraus, die die Hierarchie nicht hat (fc2 weitet dort auf, fc1 / fc2
werden je Schritt 6-mal statt 4-mal aufgerufen; welcher Unterschied entscheidet, ist ungeprüft). (c) Nach der
Positions-Ablation passt das Bild zusammen: Der Teacher braucht die Rolle der Schicht, und diese Rolle ist eine
Eigenschaft der Architektur, nicht der Größe. Eine Regel für mehrere Architekturen braucht Meta-Training auf
mehreren Architekturen oder eine Kennung, die die Rolle beschreibt statt den Namen. (d) `split` bricht auch
auf layer_s auf den Kopf-Aufgaben nach mehr als 20 Updates zusammen (xm0F 0,84 → 0,09), `map` nicht: Der
geteilte Teacher bleibt die robustere Form. (e) D.2 bleibt auf den Kopf-Aufgaben vorn (layer_s xmFF 0,74
gegen `map` 0,46); D.3 überträgt sich auf layer_s schwächer als `map` (prev 0,47).

**Belege.** `results/phase_d_transfer.jsonl` (640 Zeilen; Bezugsregeln auch k = 512), Zusammenfassung wie im
Skript der Auswertung (Mittel über `runs` je Netz, Fall, k, Regel). Ausführliche Darstellung der ganzen
Phase D: `PHASE_D.md`.

## 2026-11-25 — Phase D, zweite ES-Saat und Meta-Training auf zwei Architekturen: „beides zugleich“ ist wiederholbar; mit hier_s im Training findet ES dort trotzdem keine Innen-Regel und verliert sie teilweise auf layer_s@25k; die Rollen-Kennung ist gleich gut lernbar, aber auf einer ausgelassenen Aufgabe instabil

**Frage.** (1) Hängt das Ergebnis „eine Regel für Kopf- und Innen-Aufgaben“ (`pos_map`) an der Saat der Suche?
(2) Lernt eine Regel, die auf layer_s@25k *und* hier_s meta-trainiert wird, auch auf hier_s im Inneren? (3) Ist
eine Kennung, die die Rolle der Schicht beschreibt statt ihren Namen, ebenso gut lernbar?

**Gemacht.** ES-Jobs `20261124-091813-pos_map_s1`, `-091814-arch_map`, `-091814-arch_role` (Commit 6b2161b),
Worker mit 6 Prozessen, nacheinander; Laufzeit 3,8 h (`pos_map_s1`) und je etwa 8 h für die beiden Läufe mit
hier_s (etwa 100 s je Generation, hier_s ist viermal so groß und ruft fc1 / fc2 6-mal je Update auf). Meta-Test
auf den Worker-Jobs `20261125-062731-ev_arch_layer_s25k`, `-062732-ev_arch_hier_s`, `-062733-ev_arch_layer_s`
(Fälle prev, prev2, xmFF, xm0F; Seeds 5–6, je 2 Ziehungen, k = 64), dazu für layer_s@25k die fehlenden
Bezugswerte auf prev2 / xm0F (`-062741-ev_base_l25k`, `-062742-ev_pm_l25k`). Ein erster Satz Eval-Jobs ist
an einem Fehler beim Abschicken gescheitert (Befehl `run` statt `eval`, Argumentfehler nach Sekunden) und
wurde unverändert neu abgeschickt. Danach eine lokale Ausschalt-Probe zu `arch_role` auf xmFF (Skript im
Scratchpad). Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Phase D, zweite ES-Saat und Meta-Training auf zwei Architekturen (Auftrag Nutzer 2026-11-24, `PHASE_D.md`
>   Abschnitt 8): `teacher.py run --seed`, `--models`, `--pos role` (Commit nach diesem Eintrag; Lauf mit einem
>   Netz bitgleich zum alten Code geprüft, alle Varianten bei Start = dfa@task). `role` ersetzt die
>   Schicht-Kennung durch eine Beschreibung der Rolle: [Kopf ja / nein, log2(n_out / n_in), log2(Aufrufe der
>   Abbildung je Update) / 2]; layer_s@25k fc1 / fc2 / Kopf [0, −1,32, 1] / [0, −1, 1] / [1, −1,70, 0], hier_s
>   [0, −1, 1,29] / [0, +1, 1,29] / [1, −2,88, 0]; die drei Schrittweiten bleiben je Name. Drei Läufe, je 300
>   Generationen, σ 0,1, lr 0,05, Meta-Train-Aufgaben und Seeds 0–2 wie bisher: (A) `pos_map_s1` = `pos_map` mit
>   ES-Saat 1, nur layer_s@25k; (B) `arch_map` Kennung wie `map`, Episoden aus layer_s@25k und hier_s; (C)
>   `arch_role` dasselbe mit Rollen-Kennung. Worker (6 Prozesse, nacheinander, je etwa 2 h) ->
>   `results/teacher.jsonl`; danach Meta-Test auf Seeds 5–6 (prev, xmFF, k = 64) auf layer_s@25k, hier_s und
>   layer_s (nie im Training). Bezug: `pos_map` Validierung 0,54; Meta-Test layer_s@25k prev / xmFF 0,66 / 0,58
>   nach 20 Updates; hier_s prev dfa 0,14, grad 0,56, `pos_map` 0,06.
>   Einschränkung vorab: Eine dritte Architektur mit anderer Rollen-Verteilung gibt es unter den festgelegten
>   numseq-Startnetzen nicht; ob `role` auf ungesehene Architekturen besser überträgt als `map`, lässt sich hier
>   nicht prüfen, nur ob die Rollen-Kennung ebenso gut lernbar ist.
>   **Vorhersage vor dem Lauf (2026-11-24):** (1) Die zweite Saat bestätigt „beides zugleich“: `pos_map_s1`
>   Validierung ≥ 0,45 und Meta-Test layer_s@25k prev ≥ 0,50 und xmFF ≥ 0,45 nach 20 Updates. (2) Mit hier_s im
>   Training lernt die Regel auch dort innen: `arch_map` Meta-Test hier_s prev ≥ 0,25 nach 20 Updates (über dfa
>   0,14) bei layer_s@25k prev ≥ 0,50. (3) Die Rollen-Kennung ist ebenso gut lernbar: `arch_role` und `arch_map`
>   liegen in der Validierung höchstens 0,03 auseinander.

**Ergebnis.** Validierung auf den Meta-Train-Aufgaben (Seeds 0–2, je 2 feste Ziehungen):

| Lauf | Netze im Training | Kennung | Validierung (Gen 300) | layer_s@25k | hier_s | prev2 | xm0F |
|---|---|---|---|---|---|---|---|
| `pos_map` | layer_s@25k | Name | 0,54 | – | – | 0,46 | 0,67 |
| `pos_map_s1` | layer_s@25k | Name | 0,53 | – | – | 0,36 | 0,71 |
| `arch_map` | layer_s@25k, hier_s | Name | 0,46 | 0,53 | 0,38 | 0,17 | 0,70 |
| `arch_role` | layer_s@25k, hier_s | Rolle | 0,46 | 0,54 | 0,39 | 0,18 | 0,70 |

Bei `arch_map` / `arch_role` steigt die Validierung auf hier_s schon bis Generation 50 auf 0,36 und bleibt dann
bei 0,38; der Anstieg auf layer_s@25k kommt erst ab Generation 70.

Meta-Test: Testwertung nach 20 Updates (in Klammern nach 200), Mittel über 4 Episoden (Seeds 5–6 × 2 Ziehungen):

| Netz, Fall | dfa@task | grad@task | delta_head@task | rls_rf@task | `pos_map` | `pos_map_s1` | `arch_map` | `arch_role` |
|---|---|---|---|---|---|---|---|---|
| layer_s@25k, prev | 0,16 (0,75) | 0,79 (0,95) | 0,05 (0,16) | 0,24 | **0,66** (0,80) | **0,60** (0,63) | 0,41 (0,43) | 0,45 (0,52) |
| layer_s@25k, prev2 | 0,20 (0,76) | 0,79 (0,97) | 0,04 (0,10) | 0,14 | 0,73 (0,90) | 0,65 (0,67) | 0,48 (0,50) | 0,53 (0,59) |
| layer_s@25k, xmFF | 0,01 | 0,01 | 0,45 (0,71) | 0,57 | 0,58 (0,60) | **0,68** (0,69) | 0,60 (0,62) | **0,01 (0,00)** |
| layer_s@25k, xm0F | 0,01 | 0,05 | 0,67 (0,83) | 0,62 | 0,77 (0,75) | 0,79 (0,78) | 0,79 (0,78) | 0,80 (**0,53**) |
| hier_s, prev | 0,10 (0,60) | 0,59 (0,75) | 0,03 (0,10) | 0,13 | 0,06 (0,07) | 0,07 (0,07) | **0,07 (0,07)** | 0,07 (0,08) |
| hier_s, prev2 | 0,06 (0,53) | 0,46 (0,66) | 0,02 (0,05) | 0,07 | 0,03 (0,04) | 0,04 (0,04) | 0,03 (0,04) | 0,03 (0,04) |
| hier_s, xmFF | 0,01 | 0,01 | 0,24 (0,63) | 0,57 | 0,55 (0,61) | 0,62 (0,64) | 0,61 (0,63) | 0,64 (0,65), nach 1 Update 0,00 |
| hier_s, xm0F | 0,07 | 0,04 | 0,51 (0,79) | 0,70 | 0,74 (0,76) | 0,76 (0,77) | 0,77 (0,77) | 0,77 (0,76) |
| layer_s, prev | 0,30 (0,78) | 0,81 (0,95) | 0,02 (0,10) | 0,18 | 0,83 (0,90) | 0,67 (0,72) | 0,54 (0,58) | 0,68 (0,72) |
| layer_s, prev2 | 0,25 (0,78) | 0,90 (0,99) | 0,01 (0,07) | 0,13 | 0,75 (0,83) | 0,72 (0,73) | 0,42 (0,44) | 0,76 (0,80) |
| layer_s, xmFF | 0,01 | 0,01 | 0,32 (0,82) | 0,79 | 0,52 (0,54) | 0,80 (0,83) | 0,67 (0,69) | 0,34 (**0,00**) |
| layer_s, xm0F | 0,01 | 0,04 | 0,60 (0,92) | 0,90 | 0,84 (0,87) | 0,91 (0,92) | 0,90 (0,90) | 0,90 (0,90) |

Probe zu `arch_role` auf xmFF (lokal, Seeds 5–6, je Ziehung 0, Testwertung nach 1 / 20 Updates): vollständig
layer_s@25k 0,00 / 0,00; Hebb-Term am Kopf auf null 0,00 / 0,00; Fehler-Faktor am Kopf auf null 0,01 / 0,27;
**Hebb-Term innen (fc1, fc2) auf null 0,00 / 0,67**. hier_s vollständig 0,00 / 0,64, Hebb innen auf null
0,00 / 0,65. Bei `arch_map` ändert keine dieser Ausschaltungen viel (layer_s@25k 0,45 / 0,63, Hebb innen auf
null 0,49 / 0,65). Auf xm0F (im Meta-Training) verhalten sich beide Regeln unauffällig (0,80 / 0,80).

**Vergleich mit der Vorhersage.** (1) Getroffen: `pos_map_s1` Validierung 0,53 (≥ 0,45), Meta-Test layer_s@25k
prev 0,60 (≥ 0,50), xmFF 0,68 (≥ 0,45). (2) Verfehlt: `arch_map` auf hier_s prev 0,07 (gefordert ≥ 0,25, dfa
0,10), und auf layer_s@25k prev 0,41 (gefordert ≥ 0,50). (3) Getroffen: Validierung `arch_role` 0,464,
`arch_map` 0,457 (Abstand 0,007). Bilanz: 2 getroffen, 1 verfehlt.

**Schluss.** (a) Das Ergebnis „beides zugleich“ ist wiederholbar: Eine zweite Suche landet bei derselben
Validierung (0,53 gegen 0,54) und löst wieder beide ausgelassenen Aufgaben. Die Gewichtung zwischen Kopf und
Innen ist aber eine Sache der Saat: `pos_map_s1` ist auf den Kopf-Aufgaben besser (layer_s@25k xmFF 0,68 gegen
0,58; layer_s xmFF 0,80 gegen 0,52, so gut wie rls_rf), im Inneren schwächer und bleibt dort nach 20 Updates
stehen (prev 0,60 → 0,63 nach 200, `pos_map` 0,66 → 0,80). (b) hier_s im Meta-Training hilft auf hier_s im
Inneren nicht: prev bleibt bei allen vier Regeln bei 0,07 (dfa 0,10, Backprop 0,59). ES gibt das Innere von
hier_s schon früh auf und zahlt dafür im Inneren von layer_s@25k (prev 0,66 / 0,60 → 0,41 / 0,45). Innerhalb
dieser Regel-Familie (lokale Telemetrie, Fehler-Faktor, Hebb-Term, Schrittweite je Abbildung) gibt es für beide
Architekturen offenbar keine gemeinsame Innen-Regel, oder ES findet sie in 300 Generationen nicht. Am Kopf
ändert das Training auf hier_s nichts Messbares: Die Gewinne auf hier_s xmFF / xm0F hat auch `pos_map_s1`, das
hier_s nie gesehen hat. (c) Die Rollen-Kennung ist auf den Meta-Train-Aufgaben gleich gut lernbar, auf dem
breiteren layer_s im Inneren etwas besser als `arch_map` (prev 0,68 gegen 0,54; 4 Episoden, `arch_map` mit großer
Spanne 0,17–0,72). Sie hat aber einen neuen Fehler, den die Validierung nicht zeigt: Auf der ausgelassenen
Aufgabe xmFF fällt sie auf layer_s@25k schon nach dem ersten Update auf 0,00 und bleibt dort; auf hier_s erholt
sie sich nach dem ersten Update. Die Probe verortet das im inneren Hebb-Term (auf null gesetzt: 0,00 → 0,67).
Vermutung, nicht geprüft: Die Rollen-Kennung ist stetig (Werte bis |2,88|), und das MLP interpoliert zwischen
den Rollen auf eine Weise, die auf einer neuen Telemetrie-Lage kippt; mit dem Namen als One-hot gibt es diese
Zwischenwerte nicht. (d) Damit ist die Antwort auf die Frage aus der Positions-Ablation vorläufig: Für ein
Netz derselben Architektur reicht ein geteilter Teacher mit Namen der Schicht. Für eine zweite Architektur
reicht weder mehr Meta-Training noch eine Rollen-Kennung; das Innere der Hierarchie bleibt für diese Regel-Familie
unerreicht. Die saubere nächste Frage ist, ob ES auf hier_s *allein* überhaupt eine Innen-Regel findet.

**Belege.** `results/teacher.jsonl` (Zeilen `pos_map_s1`, `arch_map`, `arch_role`; je Generation, Validierung je
Fall und je Netz, letzte Zeile mit θ und bestem θ), `results/phase_d_arch.jsonl` (184 Zeilen), Bezugswerte aus
`results/phase_d_test.jsonl` und `results/phase_d_transfer.jsonl` (Seeds 5–6). Ausführlich: `PHASE_D.md`
Abschnitt 5.6.

## 2026-11-25 — Phase D, ES auf hier_s allein: auch ohne Zielkonflikt findet ES für die Hierarchie keine Innen-Regel; am Kopf ist die Regel dort die beste bisher, überträgt sich aber nicht zurück auf layer_s

**Frage.** Gibt es für die Hierarchie hier_s in der bisherigen Regel-Familie überhaupt eine Innen-Regel, wenn ES
nur auf hier_s sucht (kein Zielkonflikt mit layer_s@25k wie in `arch_map`)?

**Gemacht.** ES-Job `20261125-075342-hier_map` (Commit d0357f2), Worker zuerst mit 6 Prozessen, ab 17:11 nach
Neustart mit 14 Prozessen; der Lauf setzte am Prüfpunkt Generation 180 fort (`resume hier_map at gen 180` im
Log; 301 Zeilen, jede Generation genau einmal). Rechenzeit 265 min nach dem Neustart, davor etwa 9 h (etwa
190 s je Generation mit 6 Prozessen). Meta-Test: `20261125-214404-ev_hier_hier_s`, `-214405-ev_hier_layer_s25k`,
`-214406-ev_hier_layer_s` (Fälle prev, prev2, xmFF, xm0F; Seeds 5–6, je 2 Ziehungen, k = 64). Vorhersage vor dem
Lauf (wörtlich aus „Laufend / offen“):

> - Phase D, ES auf hier_s allein (Auftrag Nutzer 2026-11-25, `PHASE_D.md` Abschnitt 8, Punkt 1): Gibt es für
>   die Hierarchie in dieser Regel-Familie überhaupt eine Innen-Regel? Lauf `hier_map`: `teacher.py run --pos map
>   --models hier_s`, 300 Generationen, σ 0,1, lr 0,05, ES-Saat 0, Meta-Train-Aufgaben und Seeds 0–2 wie
>   bisher, Episoden nur aus hier_s. Neu im Code (Commit nach diesem Eintrag): ein unterbrochener ES-Lauf setzt
>   nach einem Neustart des Workers am letzten Prüfpunkt (alle 10 Generationen) fort; geprüft bitgleich zu einem
>   ununterbrochenen Lauf (20 Generationen, Unterbrechung bei 10). Worker mit 6 Prozessen, etwa 150 s je
>   Generation, also etwa 13 h; nach einem Neustart mit 14 Prozessen schneller. Danach Meta-Test auf Seeds 5–6
>   (prev, prev2, xmFF, xm0F, k = 64) auf hier_s, layer_s@25k und layer_s. Bezug hier_s nach 20 Updates:
>   prev dfa 0,10, grad 0,59, rls_rf 0,13, `arch_map` 0,07; xmFF delta_head 0,24, rls_rf 0,57, `arch_map` 0,61;
>   xm0F delta_head 0,51, rls_rf 0,70, `arch_map` 0,77; Validierung `arch_map` auf hier_s 0,38.
>   **Vorhersage vor dem Lauf (2026-11-25):** (1) Auch allein auf hier_s findet ES keine Innen-Regel: Meta-Test
>   hier_s prev nach 20 Updates ≤ 0,15 (dfa 0,10, Backprop 0,59). (2) Die Kopf-Aufgaben lernt die Regel wie
>   bisher: hier_s xmFF ≥ 0,55 und xm0F ≥ 0,70 nach 20 Updates. (3) Validierung (nur hier_s) am Ende zwischen
>   0,35 und 0,45. Trifft (1) nicht zu, ist die Hierarchie für diese Familie erreichbar und das Problem in
>   `arch_map` war der Zielkonflikt zwischen den Architekturen; trifft (1) zu, fehlt dem Teacher eine Eingabe.

**Ergebnis.** Validierung (nur hier_s, Seeds 0–2): Generation 40 0,36, danach langsam auf 0,41 bei Generation
300 (prev2 durchweg 0,03–0,05, prev3 0,02–0,03; xm0F 0,62 → 0,69, xmA5 0,66, xm33 0,60). Meta-Test, Testwertung
nach 20 (200) Updates, 4 Episoden je Feld:

| Netz, Fall | dfa@task | grad@task | delta_head@task | rls_rf@task | `arch_map` | `hier_map` |
|---|---|---|---|---|---|---|
| hier_s, prev | 0,10 (0,60) | 0,59 (0,75) | 0,03 (0,10) | 0,13 | 0,07 (0,07) | **0,13 (0,14)** |
| hier_s, prev2 | 0,06 (0,53) | 0,46 (0,66) | 0,02 (0,05) | 0,07 | 0,03 (0,04) | 0,07 (0,08) |
| hier_s, xmFF | 0,01 | 0,01 | 0,24 (0,63) | 0,57 | 0,61 (0,63) | **0,71 (0,71)** |
| hier_s, xm0F | 0,07 | 0,04 | 0,51 (0,79) | 0,70 | 0,77 (0,77) | 0,78 (0,77) |
| layer_s@25k, prev | 0,16 (0,75) | 0,79 (0,95) | 0,05 (0,16) | 0,24 | 0,41 (0,43) | 0,13 (0,51) |
| layer_s@25k, prev2 | 0,20 (0,76) | 0,79 (0,97) | 0,04 (0,10) | 0,14 | 0,48 (0,50) | 0,03 (0,71) |
| layer_s@25k, xmFF | 0,01 | 0,01 | 0,45 (0,71) | 0,57 | 0,60 (0,62) | **0,00 (0,01)** |
| layer_s@25k, xm0F | 0,01 | 0,05 | 0,67 (0,83) | 0,62 | 0,79 (0,78) | 0,73 (**0,00**) |
| layer_s, prev | 0,30 (0,78) | 0,81 (0,95) | 0,02 (0,10) | 0,18 | 0,54 (0,58) | 0,07 (0,55) |
| layer_s, prev2 | 0,25 (0,78) | 0,90 (0,99) | 0,01 (0,07) | 0,13 | 0,42 (0,44) | 0,04 (0,57) |
| layer_s, xmFF | 0,01 | 0,01 | 0,32 (0,82) | 0,79 | 0,67 (0,69) | **0,01 (0,00)** |
| layer_s, xm0F | 0,01 | 0,04 | 0,60 (0,92) | 0,90 | 0,90 (0,90) | 0,93 (0,94) |

**Vergleich mit der Vorhersage.** (1) Getroffen: hier_s prev 0,13 nach 20 Updates (≤ 0,15; dfa 0,10, Backprop
0,59). (2) Getroffen: hier_s xmFF 0,71 (≥ 0,55), xm0F 0,78 (≥ 0,70). (3) Getroffen: Validierung 0,41 (zwischen
0,35 und 0,45). Bilanz: 3 getroffen.

**Schluss.** (a) Auch ohne Zielkonflikt findet ES für das Innere der Hierarchie keine Regel: prev 0,13 liegt
knapp über dfa (0,10), weit unter Backprop (0,59), und die Validierung auf prev2 / prev3 bewegt sich in 300
Generationen nicht. Der Unterschied zu `arch_map` (0,07) ist nur, dass die Regel das Innere nicht mehr unter
dfa drückt. Damit liegt es nicht am Meta-Training, sondern an der Regel-Familie: Dem Teacher fehlt für die
Hierarchie eine Eingabe oder eine Form des Updates. Kandidaten (ungeprüft): welcher der 6 Aufrufe je Update
gerade läuft (die Telemetrie mittelt bisher über die Aufrufe einer Abbildung), oder ein Fehler je Aufruf statt
je Abbildung. (b) Am Kopf ist `hier_map` auf hier_s die beste Regel bisher (xmFF 0,71 gegen rls_rf 0,57 und
`arch_map` 0,61). (c) Die Bindung an die Architektur gilt in beide Richtungen, und für `hier_map` sogar am
Kopf: Auf layer_s@25k und layer_s fällt xmFF auf 0,00 bis 0,01, und auf layer_s@25k kippt xm0F nach 20 Updates
(0,73 → 0,00 nach 200). `pos_map` (auf layer_s@25k gefunden) hatte seinen Kopf-Teil noch auf hier_s übertragen.
Warum die hier_s-Regel auf den layer-Netzen instabil ist, ist nicht geprüft. (d) Zusammen mit dem Eintrag
davor: Für eine Architektur findet ES eine Regel, die Kopf- und, bei layer_s, Innen-Aufgaben in 20 Updates
lernt; über die Grenze der Architektur trägt höchstens der Kopf-Teil und das nur in eine Richtung.

**Belege.** `results/teacher.jsonl` (Zeilen `hier_map`), `results/phase_d_arch.jsonl` (+48 Zeilen, jetzt 232),
Bezugswerte wie im Eintrag davor. Ausführlich: `PHASE_D.md` Abschnitt 5.7.

## 2026-11-26 — Phase D, Telemetrie je Aufruf auf hier_s: auch mit Index des Aufrufs und eigener Rückprojektion je Aufruf findet ES keine Innen-Regel für die Hierarchie; am Kopf etwas schwächer als `hier_map`

**Frage.** Fehlt dem Teacher für das Innere der Hierarchie die Unterscheidung der 6 Aufrufe von fc1 / fc2 je
Update? Bisher bekam jeder Aufruf einer Abbildung denselben rückprojizierten Fehler und keine Kennung des Aufrufs.

**Gemacht.** Neue Variante `--pos call` (Commit bf3355c): Index des Aufrufs als zehnte Eingabe des Teachers
(485 Parameter) und eigene feste Zufalls-Rückprojektion je Aufruf. ES-Job `20261125-220255-hier_call`
(200 Generationen, nur hier_s, sonst wie `hier_map`; Worker mit 14 Prozessen, 22:03 bis 05:22, etwa 2,2 min je
Generation). Meta-Test: `20261126-052317-ev_call_hier_s`, `-052318-ev_call_layer_s25k`, `-052319-ev_call_layer_s`
(Commit 23e4ec0; prev, prev2, xmFF, xm0F; Seeds 5–6, je 2 Ziehungen, k = 64). Lokal vor dem Lauf, nicht Teil der
Vorhersage: dfa mit Rückprojektion je Aufruf (θ = 0 der neuen Variante) auf hier_s prev, Seeds 5–6 × 2:
0,11 nach 20 Updates, 0,70 nach 200 (dfa wie bisher 0,10 / 0,60). Vorhersage vor dem Lauf (wörtlich aus
„Laufend / offen“):

> - Phase D, Telemetrie je Aufruf auf hier_s (Auftrag Nutzer 2026-11-25, `PHASE_D.md` Abschnitt 8, Punkt 1).
>   Befund vorab beim Bau: In beiden Netzen sind die Aufrufe einer Abbildung die Schritte der Rekurrenz
>   (layer_s@25k 4 × fc1 / fc2, hier_s 6 ×), und alle Aufrufe einer Abbildung bekamen bisher *denselben*
>   rückprojizierten Fehler d = e B (eine Zufallsmatrix je Abbildung, wie bei `dfa`); der Teacher konnte die
>   Aufrufe nur über Aktivität und Eingang unterscheiden. Neue Variante `--pos call` (Commit nach diesem Eintrag):
>   wie `map`, dazu (i) der Index des Aufrufs (0 … 1) als zehnte Eingabe des Teachers (485 statt 469 Parameter)
>   und (ii) eine eigene feste Zufalls-Rückprojektion je Aufruf. Bei θ = 0 ist das dfa mit Rückprojektion je
>   Aufruf, nicht mehr bitgleich zu dfa@task (alle alten Varianten weiter bitgleich, `check`). Beide Änderungen
>   zugleich, weil nur eine Nacht Rechenzeit da ist; trägt es, folgt die Trennung. Lauf `hier_call`: `--pos call
>   --models hier_s`, 200 Generationen (Worker mit 14 Prozessen bis 7 Uhr; `hier_map` stand bei Generation 200
>   auf Validierung 0,40, prev2 0,04), sonst wie `hier_map`. Danach Meta-Test wie bei `hier_map`. Bezug hier_s
>   nach 20 Updates: prev dfa 0,10, grad 0,59, `hier_map` 0,13; xmFF `hier_map` 0,71.
>   **Vorhersage vor dem Lauf (2026-11-25):** (1) Die Telemetrie je Aufruf erschließt das Innere von hier_s
>   nicht: Meta-Test prev nach 20 Updates ≤ 0,20 und Validierung prev2 ≤ 0,10 bei Generation 200. Begründung:
>   Die fehlende Unterscheidung der Aufrufe erklärt nicht, warum schon auf layer_s@25k (auch 4 gleiche Aufrufe)
>   eine Innen-Regel gefunden wurde. (2) Die Kopf-Aufgaben bleiben wie bei `hier_map`: xmFF ≥ 0,60, xm0F ≥ 0,70
>   nach 20 Updates. (3) ES nutzt den Index des Aufrufs: Die Gewichte der zehnten Eingabe in W1 sind am Ende im
>   Betrag größer als das Mittel der übrigen sechs Kennungs- und Rundfunk-Zeilen.

**Ergebnis.** Validierung (nur hier_s, Seeds 0–2) bei Generation 200: 0,405, prev2 0,049, prev3 0,035
(`hier_map` bei Generation 200: 0,399, prev2 0,041). Der Verlauf ist bis auf einen langsameren Start
(Generation 20: 0,08 gegen 0,16) gleich. Meta-Test, Testwertung nach 20 (200) Updates, 4 Episoden je Feld:

| Netz, Fall | dfa@task | grad@task | rls_rf@task | `hier_map` | `hier_call` |
|---|---|---|---|---|---|
| hier_s, prev | 0,10 (0,60) | 0,59 (0,75) | 0,13 | 0,13 (0,14) | 0,10 (0,12) |
| hier_s, prev2 | 0,06 (0,53) | 0,46 (0,66) | 0,07 | 0,07 (0,08) | 0,06 (0,08) |
| hier_s, xmFF | 0,01 | 0,01 | 0,57 | **0,71 (0,71)** | 0,58 (0,62) |
| hier_s, xm0F | 0,07 | 0,04 | 0,70 | 0,78 (0,77) | 0,78 (0,77) |
| layer_s@25k, prev | 0,16 (0,75) | 0,79 (0,95) | 0,24 | 0,13 (0,51) | 0,17 (0,41) |
| layer_s@25k, prev2 | 0,20 (0,76) | 0,79 (0,97) | 0,14 | 0,03 (0,71) | 0,14 (0,38) |
| layer_s@25k, xmFF | 0,01 | 0,01 | 0,57 | 0,00 (0,01) | 0,01 (0,00) |
| layer_s@25k, xm0F | 0,01 | 0,05 | 0,62 | 0,73 (0,00) | 0,33 (0,01) |
| layer_s, prev | 0,30 (0,78) | 0,81 (0,95) | 0,18 | 0,07 (0,55) | 0,21 (0,27) |
| layer_s, prev2 | 0,25 (0,78) | 0,90 (0,99) | 0,13 | 0,04 (0,57) | 0,14 (0,22) |
| layer_s, xmFF | 0,01 | 0,01 | 0,79 | 0,01 (0,00) | 0,01 (0,01) |
| layer_s, xm0F | 0,01 | 0,04 | 0,90 | 0,93 (0,94) | 0,90 (0,90) |

Gewichte der ersten Teacher-Schicht (bestes θ), mittlerer Betrag der Änderung gegenüber dem Start je
Eingabe-Zeile: Index des Aufrufs 0,63; Mittel der sechs Kennungs- und Rundfunk-Zeilen 0,53 (S 0,75, ΔS 0,51,
t 0,54, fc1 0,33, fc2 0,42, Kopf 0,61). Absolute Beträge: 0,64 gegen 0,58.

**Vergleich mit der Vorhersage.** (1) Getroffen: hier_s prev 0,10 nach 20 Updates (≤ 0,20), Validierung prev2
0,049 (≤ 0,10). (2) Nicht getroffen: xmFF 0,58 liegt unter 0,60 (xm0F 0,78 ≥ 0,70 getroffen). (3) Getroffen,
aber knapp: Die Zeile des Aufruf-Index ist größer als das Mittel der übrigen sechs (0,64 gegen 0,58; Änderung
0,63 gegen 0,53), aber nicht die größte (S 0,76). Bilanz: 2 von 3 getroffen.

**Schluss.** (a) Die fehlende Unterscheidung der Aufrufe ist nicht der Grund, warum ES für die Hierarchie keine
Innen-Regel findet: Mit Index und eigener Rückprojektion je Aufruf bleibt prev nach 20 Updates auf dfa-Niveau
(0,10), die Validierung auf prev2 bewegt sich in 200 Generationen nicht. Eine Trennung der beiden Änderungen
lohnt deshalb nicht. (b) Die Rückprojektion je Aufruf hilft dfa auf hier_s nur über lange Zeit (0,70 statt
0,60 nach 200 Updates, nach 20 gleich). Die gefundene Regel nutzt das nicht, sie hält das Innere still
(0,12 nach 200). ES sieht in der Fitness nur 20 Updates; ein Innen-Gewinn, der erst nach 100 und mehr Updates
entsteht, ist für ES unsichtbar. Für die Hierarchie wird damit der längere Trainings-Horizont (`PHASE_D.md`
Abschnitt 8, Punkt 2) zum nächsten Kandidaten. (c) Am Kopf kostet die neue Variante: xmFF 0,58 gegen 0,71 bei
`hier_map` (die 4 Episoden 0,52–0,62 gegen 0,67–0,74), xm0F gleich. Ob das an der Variante oder an nur 200
statt 300 Generationen liegt, ist offen; die Validierung auf xm0F / xmA5 / xm33 ist bei Generation 200 gleich.
(d) Auf den layer-Netzen bleibt die Regel wie `hier_map` ohne Kopf-Übertragung (xmFF 0,00–0,01).

**Belege.** `results/teacher.jsonl` (Zeilen `hier_call`, 201), `results/phase_d_arch.jsonl` (+48 Zeilen,
jetzt 280), Bezugswerte wie im Eintrag davor. Ausführlich: `PHASE_D.md` Abschnitt 5.8.

## 2026-11-26 — Phase D, längerer Trainings-Horizont auf hier_s: mit Horizont 100 lernt die Regel das Innere der Hierarchie zum ersten Mal über dfa hinaus (bis 50 Updates), bleibt dann aber bei 0,26–0,30 stehen; der Kopf wird dabei besser

**Frage.** Findet ES für das Innere von hier_s eine Regel, wenn die Fitness 100 statt 20 Updates sieht?

**Gemacht.** `teacher.py run --horizon / --init` (Commit df7ebce). ES-Job `20261126-064618-hier_h100`
(`--pos map --models hier_s --horizon 100 --init hier_map`, 60 Generationen; Worker mit 6 Prozessen, 06:46 bis
21:17, 871 min, etwa 14,5 min je Generation). Meta-Test `20261126-212646-ev_h100_hier_s` (Commit 6fea877;
prev, prev2, xmFF, xm0F; Seeds 5–6, je 2 Ziehungen, k = 64). Vorhersage vor dem Lauf (wörtlich aus
„Laufend / offen“):

> - Phase D, längerer Trainings-Horizont auf hier_s (Auftrag Nutzer 2026-11-26, `PHASE_D.md` Abschnitt 8,
>   Punkt 2). Auf hier_s lernt schon dfa das Innere erst spät (prev 0,10 / 0,22 / 0,47 / 0,60 nach 20 / 50 /
>   100 / 200 Updates; Backprop 0,59 / 0,69 / 0,72 / 0,75), die Fitness sah bisher nur 20 Updates. Neu im Code
>   (Commit nach diesem Eintrag): `teacher.py run --horizon H` (Updates je Fitness-Episode; der Zeit-Eingang
>   t / T des Teachers läuft über die H Updates von 0 bis 1; Fitness = Mittel der Testwertung nach H/10, H/5,
>   H/2 und H Updates) und `--init NAME` (Start vom besten θ eines früheren Laufs); `eval` nimmt den Horizont
>   der Regel mit. Voreinstellung unverändert (`check` weiter bitgleich). Lauf `hier_h100`: `--pos map --models
>   hier_s --horizon 100 --init hier_map`, 60 Generationen, sonst wie `hier_map` (σ 0,1, lr 0,05, Population 48,
>   8 Episoden). Warmstart, weil der Worker nur einen Tag mit 6 Prozessen läuft (lokal gemessen etwa 12 s je
>   Episode, also etwa 13 min je Generation); `hier_map` brauchte von null etwa 40 Generationen bis zum Kopf.
>   `hier_map` drückt die Schrittweite im Inneren (p fc1 −3,0, fc2 −4,2, Kopf +1,7); ES kann sie wieder heben.
>   Danach Meta-Test wie bisher (hier_s, Schritte bis 200).
>   **Vorhersage vor dem Lauf (2026-11-26):** (1) Mit Horizont 100 holt ES auf hier_s wenigstens das dfa-Innere
>   zurück: Meta-Test prev nach 100 Updates ≥ 0,40 (dfa 0,47, `hier_map` 0,13). (2) Eine schnelle Innen-Regel
>   entsteht nicht: prev nach 20 Updates ≤ 0,20 und nach 100 Updates ≤ 0,60 (Backprop 0,59 / 0,72). (3) Der Kopf
>   bleibt: xmFF ≥ 0,60 und xm0F ≥ 0,70 nach 20 Updates. Trifft (1) nicht zu, hält der Warmstart die Suche in
>   der Lösung „innen aus“ fest, oder dfa-artiges Lernen schadet in der Fitness dem Kopf mehr, als es innen bringt.

**Ergebnis.** Validierung (hier_s, Seeds 0–2, Horizont 100) steigt ohne Pause von 0,43 (Generation 0, θ von
`hier_map`) auf 0,49 bei Generation 60; prev2 0,085 → 0,195, prev3 0,055 → 0,192, xm0F 0,69 → 0,73. Schrittweite
im Inneren: p fc1 −3,03 → −1,76, fc2 −4,18 → −4,56, Kopf 1,74 → 1,25. Meta-Test, Testwertung nach 20 / 50 / 100 /
200 Updates, 4 Episoden je Feld:

| Fall | dfa@task | grad@task | `hier_map` | `hier_h100` |
|---|---|---|---|---|
| prev | 0,10 / 0,22 / 0,47 / 0,60 | 0,59 / 0,69 / 0,72 / 0,75 | 0,13 / 0,13 / 0,13 / 0,14 | **0,20 / 0,26 / 0,26 / 0,30** |
| prev2 | 0,06 / 0,18 / 0,37 / 0,53 | 0,46 / 0,61 / 0,64 / 0,66 | 0,07 / 0,07 / 0,07 / 0,08 | 0,05 / **0,26** / 0,28 / 0,31 |
| xmFF | 0,01 / 0,02 / 0,02 / 0,01 | 0,01 / 0,01 / 0,01 / 0,02 | 0,71 / 0,71 / 0,71 / 0,71 | **0,74 / 0,74 / 0,74 / 0,74** |
| xm0F | 0,07 / 0,02 / 0,02 / 0,01 | 0,04 / 0,04 / 0,05 / 0,05 | 0,78 / 0,78 / 0,77 / 0,77 | **0,84 / 0,84 / 0,83 / 0,83** |

prev nach 20 Updates je Episode 0,16 / 0,22 / 0,18 / 0,23 (Mittel 0,198), nach 100 Updates 0,34 / 0,27 / 0,21 /
0,24.

**Vergleich mit der Vorhersage.** (1) Nicht getroffen: prev nach 100 Updates 0,26, nicht ≥ 0,40 (dfa 0,47).
(2) Getroffen, knapp: prev nach 20 Updates 0,198 (≤ 0,20), nach 100 Updates 0,26 (≤ 0,60). (3) Getroffen:
xmFF 0,74, xm0F 0,84. Bilanz: 2 von 3 getroffen.

**Schluss.** (a) Der kurze Horizont war ein Teil des Problems: Zum ersten Mal lernt eine gefundene Regel das
Innere von hier_s über dfa hinaus, solange das Lernen kurz ist (prev 0,20 nach 20 Updates, dfa 0,10; prev2 0,26
nach 50, dfa 0,18). ES hat dafür die Schrittweite von fc1 um das 3,5-Fache geöffnet (p −3,0 → −1,8), nicht die
von fc2; wie auf layer_s sitzt der Innen-Teil in der ersten Abbildung. (b) Die Regel bleibt dann aber stehen:
von 50 bis 200 Updates nur 0,26 → 0,30, während dfa auf 0,60 weiterläuft. Es entsteht ein Plateau, keine
anhaltende Innen-Regel; jenseits von etwa 60 Updates ist dfa besser. Vorhersage (1) hatte angenommen, ES hole
zuerst das dfa-Verhalten zurück; stattdessen findet ES einen schnellen, früh gesättigten Innen-Teil. (c) Der Kopf
leidet nicht, er wird besser: xmFF 0,74 und xm0F 0,84 sind die besten Kopf-Werte auf hier_s bisher. (d) Die
Suche ist nicht fertig: Die Validierung steigt bis zur letzten Generation (prev2 / prev3 in 60 Generationen
etwa verdoppelt). Ob eine Fortsetzung das Plateau hebt oder nur früher erreicht, ist offen. Offen bleibt auch,
ob der Warmstart von `hier_map` die Suche einschränkt.

**Belege.** `results/teacher.jsonl` (Zeilen `hier_h100`, 61), `results/phase_d_arch.jsonl` (+16 Zeilen, jetzt
296). Ausführlich: `PHASE_D.md` Abschnitt 5.9.

## 2026-11-27 — Phase D, Fortsetzung von `hier_h100`: das Plateau im Inneren der Hierarchie steigt (prev 0,39 nach 100 Updates, dfa 0,47), der schnelle Teil nach 20 Updates geht dafür zurück; die Validierung ist für Innen-Aufgaben auf hier_s nicht genau reproduzierbar

**Frage.** Hebt eine längere Suche das Plateau des Innen-Teils auf hier_s, oder erreicht sie es nur früher?

**Gemacht.** ES-Job `20261126-220116-hier_h100b` (Commit 6a05511; `--pos map --models hier_s --horizon 100
--init hier_h100`, 60 Generationen; Worker mit 6 Prozessen, 22:01 bis 09:16, 675 min, etwa 11 min je
Generation; ohne Neustart durchgelaufen). Meta-Test `20261127-092510-ev_h100b_hier_s` (Commit 7c89e0c; prev,
prev2, xmFF, xm0F; Seeds 5–6, je 2 Ziehungen, k = 64). Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Phase D, Fortsetzung von `hier_h100` (Auftrag Nutzer 2026-11-26, `PHASE_D.md` Abschnitt 8, Punkt 2): Hebt
>   eine längere Suche das Plateau des Innen-Teils auf hier_s (prev 0,26 / 0,30 nach 100 / 200 Updates), oder
>   erreicht sie es nur früher? Lauf `hier_h100b`: `--pos map --models hier_s --horizon 100 --init hier_h100`,
>   60 Generationen, sonst wie `hier_h100` (Start vom besten θ, Adam-Momente neu bei null). Worker mit 6
>   Prozessen über Nacht, etwa 14,5 min je Generation; um 7 Uhr startet der Nutzer den Worker neu, der Lauf
>   setzt am letzten Prüfpunkt fort (etwa Generation 30–40). Danach Meta-Test auf hier_s wie bei `hier_h100`.
>   Bezug `hier_h100`: Validierung 0,49 (prev2 0,195, prev3 0,192); Meta-Test prev 0,20 / 0,26 / 0,26 / 0,30 nach
>   20 / 50 / 100 / 200 Updates, prev2 0,05 / 0,26 / 0,28 / 0,31, xmFF 0,74, xm0F 0,84; dfa prev 0,10 / 0,22 /
>   0,47 / 0,60.
>   **Vorhersage vor dem Lauf (2026-11-26):** (1) Die Validierung steigt weiter: am Ende ≥ 0,51. (2) Das Plateau
>   steigt, bleibt aber unter dfa auf lange Sicht: Meta-Test prev nach 100 Updates ≥ 0,32 und nach 200 Updates
>   ≤ 0,50. (3) Der Kopf bleibt: xmFF ≥ 0,70 und xm0F ≥ 0,80 nach 20 Updates.

**Ergebnis.** Validierung 0,476 (Generation 0) → 0,511 (Generation 50 und 60); prev2 0,186 → 0,247, prev3
0,140 → 0,223, xm0F 0,73, xmA5 0,70, xm33 0,66. Schrittweiten p fc1 −1,71 → −1,61, fc2 −4,61 → −4,81, Kopf
1,30 → 0,89. Meta-Test auf hier_s, Testwertung nach 20 / 50 / 100 / 200 Updates, 4 Episoden je Feld:

| Fall | dfa@task | grad@task | `hier_h100` | `hier_h100b` |
|---|---|---|---|---|
| prev | 0,10 / 0,22 / 0,47 / 0,60 | 0,59 / 0,69 / 0,72 / 0,75 | 0,20 / 0,26 / 0,26 / 0,30 | 0,13 / 0,28 / **0,39 / 0,42** |
| prev2 | 0,06 / 0,18 / 0,37 / 0,53 | 0,46 / 0,61 / 0,64 / 0,66 | 0,05 / 0,26 / 0,28 / 0,31 | 0,05 / **0,34 / 0,38** / 0,40 |
| xmFF | 0,01 / 0,02 / 0,02 / 0,01 | 0,01 / 0,01 / 0,01 / 0,02 | **0,74 / 0,74 / 0,74 / 0,74** | 0,68 / 0,70 / 0,72 / 0,72 |
| xm0F | 0,07 / 0,02 / 0,02 / 0,01 | 0,04 / 0,04 / 0,05 / 0,05 | 0,84 / 0,84 / 0,83 / 0,83 | 0,85 / 0,84 / 0,84 / 0,82 |

prev nach 100 Updates je Episode 0,33 / 0,35 / 0,28 / 0,59; nach 20 Updates 0,19 / 0,07 / 0,14 / 0,12.

Reproduzierbarkeit: Für dasselbe θ (bestes θ von `hier_h100`) gibt die Validierung 0,4879 (Worker, `hier_h100` Generation 60),
0,4757 (Worker, `hier_h100b` Generation 0) und 0,4854 (lokal). Die Kopf-Aufgaben stimmen dabei bitgleich überein,
nur die Innen-Aufgaben weichen ab (prev2 0,195 / 0,186 / 0,183, prev3 0,192 / 0,140 / 0,191). Ursache nicht
geprüft; vermutet: kleine Rechenunterschiede, die 100 Updates Innen-Lernen auf hier_s verstärken (geprüft nur,
dass eine Episode auf layer_s@25k mit 20 Updates im selben Prozess unabhängig von der Reihenfolge gleich ist).

**Vergleich mit der Vorhersage.** (1) Getroffen, aber nicht belastbar: Validierung 0,511 (≥ 0,51); der Abstand
liegt innerhalb der oben gemessenen Abweichung für dasselbe θ (0,012). (2) Getroffen: prev nach 100 Updates
0,39 (≥ 0,32), nach 200 Updates 0,42 (≤ 0,50). (3) Nicht getroffen: xmFF 0,68 nach 20 Updates (Vorhersage
≥ 0,70); xm0F 0,85 (≥ 0,80) getroffen. Bilanz: 2 von 3 getroffen.

**Schluss.** (a) Das Plateau steigt: prev nach 100 Updates 0,26 → 0,39, prev2 0,28 → 0,38 (dfa 0,47 / 0,37).
Auf prev2 ist die Regel jetzt nach 50 Updates fast doppelt so gut wie dfa (0,34 gegen 0,18) und nach 100
gleichauf. Nach 200 Updates bleibt sie unter dfa (prev 0,42 gegen 0,60) und weit unter Backprop. (b) Den
Gewinn bezahlt die Regel mit dem schnellen Teil (prev nach 20 Updates 0,20 → 0,13) und etwas Kopf (xmFF
0,74 → 0,68); ES verschiebt das Lernen innerhalb des Horizonts nach hinten, wie es die Fitness (Mittel nach
10, 20, 50, 100) erlaubt. (c) Die Validierung stieg in der zweiten Hälfte kaum noch (0,511 bei 50 und 60),
und ihre Messgenauigkeit für die Innen-Aufgaben liegt bei etwa ±0,01; mehr Generationen versprechen wenig.
(d) Für Vergleiche auf hier_s mit 100 Updates sind Unterschiede der Innen-Werte unter etwa 0,05 nicht sicher;
die Ursache der Abweichung ist offen. (e) Gesamtbild für die Hierarchie: Mit Horizont 100 findet ES eine
Innen-Regel, die bis 100 Updates mit dfa mithält oder es schlägt und dabei den Kopf gut lernt; eine schnelle
Innen-Regel wie auf layer_s (0,66 nach 20) gibt es für hier_s in dieser Familie nicht.

**Belege.** `results/teacher.jsonl` (Zeilen `hier_h100b`, 61), `results/phase_d_arch.jsonl` (+16 Zeilen, jetzt
312). Ausführlich: `PHASE_D.md` Abschnitt 5.9.

## 2026-11-27 — Phase D, Ursache der Messabweichung auf hier_s: gerundetes θ auf dem Worker und ein Innen-Lernen, das auf winzige Änderungen von θ stark reagiert; mit 12 Episoden trägt der Gewinn der Fortsetzung knapp

**Frage.** Warum gibt die Validierung für dasselbe θ auf hier_s verschiedene Werte, und trägt der Unterschied
zwischen `hier_h100` und `hier_h100b` trotzdem?

**Gemacht.** Lokale Prüfung (Skript außerhalb des Repos), Korrektur im Code (Commit 6079f25), Meta-Test beider
Regeln mit 6 Ziehungen: Job `20261127-101513-ev_noise_h100` (prev, prev2; Seeds 5–6; k = 64; 12 Episoden je
Feld, die 4 Episoden des bisherigen Meta-Tests eingeschlossen). Vorhersage und Vorab-Befund vor dem Lauf
(wörtlich aus „Laufend / offen“):

> - Phase D, Ursache der Messabweichung auf hier_s (Auftrag Nutzer 2026-11-27, `PHASE_D.md` 5.9). Vorab lokal
>   geklärt (Skript außerhalb des Repos, 12 Innen-Episoden der Validierung von `hier_h100`, Horizont 100):
>   (i) Mit demselben θ sind die Episoden lokal bitgleich, unabhängig von Reihenfolge, Prozess und Pool (frischer
>   Pool, umgekehrte Reihenfolge, nacheinander im Hauptprozess mit einem Thread). (ii) Der Worker legt für jeden
>   Job eigene Prüfpunkte an; `--init` und `eval` lesen θ dort deshalb aus `results/teacher.jsonl`, wo θ auf 10⁻⁶
>   gerundet war. Diese Rundung (höchstens 5·10⁻⁷) ändert einzelne Episoden um bis zu 0,09 (Streuung der
>   Differenz etwa 0,05), das Mittel von prev2 um 0,01. Das Innen-Lernen über 100 Updates auf hier_s ist also
>   empfindlich gegen winzige Änderungen von θ. (iii) Mit exakt demselben θ weicht der Worker vom lokalen PC noch
>   ab (0,4879 gegen 0,4854); vermutlich andere Rechenwege der CPU, nicht geprüft. Neu im Code (Commit nach diesem
>   Eintrag): θ in `results/teacher.jsonl` exakt (float32) statt gerundet. Prüfung, ob der Unterschied
>   `hier_h100` → `hier_h100b` trotz der Empfindlichkeit trägt: Meta-Test beider Regeln auf hier_s mit 6 statt 2
>   Ziehungen (prev, prev2; Seeds 5–6, also 12 Episoden je Feld), in `results/phase_d_noise.jsonl`.
>   **Vorhersage vor dem Lauf (2026-11-27):** (1) Der Unterschied trägt: prev nach 100 Updates bei `hier_h100b`
>   um mindestens 0,08 über `hier_h100` (mit 4 Episoden: 0,39 gegen 0,26). (2) Die Streuung je Episode nach 100
>   Updates (Standardabweichung über die 12 Episoden) ist bei beiden Regeln ≥ 0,05.

**Ergebnis.** Meta-Test auf hier_s, 12 Episoden je Feld (Mittel):

| Fall, Regel | nach 20 | nach 50 | nach 100 | nach 200 | Streuung je Episode nach 100 |
|---|---|---|---|---|---|
| prev, `hier_h100` | 0,15 | 0,27 | 0,30 | 0,31 | 0,08 |
| prev, `hier_h100b` | 0,10 | 0,32 | 0,38 | 0,40 | 0,14 |
| prev2, `hier_h100` | 0,08 | 0,26 | 0,27 | 0,28 | 0,08 |
| prev2, `hier_h100b` | 0,11 | 0,30 | 0,36 | 0,38 | 0,10 |

Gepaarter Unterschied `hier_h100b` − `hier_h100` (gleiche Startnetze und Ziehungen, 12 Paare): prev nach 20
Updates −0,05 ± 0,02 (4 von 12 positiv), nach 100 +0,08 ± 0,04 (8 von 12), nach 200 +0,09 ± 0,05 (7 von 12);
prev2 nach 100 +0,09 ± 0,04 (9 von 12), nach 200 +0,09 ± 0,05 (7 von 12) (± Standardfehler).

**Vergleich mit der Vorhersage.** (1) Getroffen, knapp: prev nach 100 Updates +0,08 (0,38 gegen 0,30; mit 4
Episoden waren es 0,39 gegen 0,26). (2) Getroffen: Streuung je Episode nach 100 Updates 0,08 und 0,14 (≥ 0,05).
Bilanz: 2 von 2 getroffen.

**Schluss.** (a) Ursache der Abweichung: Auf dem Worker hat jeder Job eigene Prüfpunkte, `--init` und `eval`
lasen θ deshalb aus `results/teacher.jsonl`, wo es auf 10⁻⁶ gerundet war. Das Innen-Lernen über 100 Updates
auf hier_s reagiert auf so kleine Änderungen von θ mit Änderungen einzelner Episoden um bis zu 0,09. Lokal ist
alles bitgleich (Reihenfolge, Prozess, Pool). Dazu kommt ein kleiner Unterschied zwischen Worker und lokalem
PC bei exakt gleichem θ (Ursache nicht geprüft). θ wird jetzt exakt gespeichert; ältere Zeilen bleiben
gerundet. (b) Die Empfindlichkeit ist eine Eigenschaft der Regel auf hier_s, nicht nur ein Rechenfehler: Wer
mit 4 Episoden misst, misst auf etwa ±0,04 genau. Für hier_s mit langen Episoden braucht der Meta-Test
mindestens 12 Episoden. (c) Der Gewinn der Fortsetzung im Inneren trägt, aber kleiner als mit 4 Episoden
gemessen: +0,08 bis +0,09 nach 100 Updates bei etwa 2 Standardfehlern; der Verlust nach 20 Updates (−0,05) ist
ebenso deutlich. (d) Die Aussagen von `PHASE_D.md` 5.9 bleiben in der Richtung gültig; die Zahlen dort mit 4
Episoden sind auf etwa ±0,04 genau.

**Belege.** `results/phase_d_noise.jsonl` (48 Zeilen). Ausführlich: `PHASE_D.md` Abschnitt 5.9.

## 2026-11-27 — Phase F, erster Versuch Wach- und Schlafphase: eine innen gelernte Fähigkeit wandert allein über Träume in ein zweites Modul und wird dabei besser; eine Kopf-Fähigkeit kann der Schlaf-Lerner (Adam) gar nicht aufnehmen

**Frage.** Lässt sich eine im Wachen schnell gelernte Fähigkeit im Schlaf allein aus Träumen, die das wache
Netz beschriftet, in ein zweites Modul S übertragen, sodass die schnellen Gewichte danach wegfallen können?

**Gemacht.** Job `20261127-105819-sleep_f1` (Commit e8d7b84; `sleep.py run --cases lib_prev lib_xmFF --seeds
5 6 --draws 3`, 2 min). Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Phase F, erster Versuch Wach- und Schlafphase (Auftrag Nutzer 2026-11-27, PLAN_TRAINER Phase F): Lässt sich
>   eine im Wachen schnell gelernte Fähigkeit (schnelle Gewichte F, Regel `pos_map`, 20 Updates, k = 64) im
>   Schlaf in ein zweites Modul S übertragen, nur aus Träumen, die das wache Netz beschriftet, sodass F danach
>   wegfallen kann? `netresearch/sleep.py` (Commit nach diesem Eintrag): layer_s@25k, Fälle lib_prev und lib_xmFF,
>   Seeds 5–6 × 3 Ziehungen (6 Episoden je Fall), Schlaf 200 Adam-Schritte zu je 64 Traum-Eingaben auf S
>   (Gate „task“ wie in Phase D), gemessen W + S auf ungesehenen Sequenzen. Quellen: replay (die 64
>   Trainings-Eingaben), dream_mem (Rollouts des Basis-Netzes aus den 64 Eingaben, 16 Schritte), dream_rand
>   (Rollouts aus Zufall), noise (Zufalls-Tripel), real (frische Basis-Sequenzen); je 1024 Eingaben außer
>   replay. Vorab gesehen: `check` (Basis-Netz sagt die nächste Zahl zu 0,94 richtig; Traum-Fenster echte
>   Basis-Sequenzen: dream_mem 0,75, dream_rand 0,43, noise 0,005) und eine Probe-Episode (lib_prev, Seed 5,
>   Ziehung 0): wach 0,67; nach dem Schlaf replay 0,93, dream_mem 0,76, dream_rand 0,74, noise 0,71, real 0,75.
>   Einschränkung: Weil S nur bei Gate „task“ wirkt, ist Vergessen der Basis-Aufgabe hier nicht messbar.
>   **Vorhersage vor dem Lauf (2026-11-27):** (1) Die Fähigkeit wandert ohne gespeicherte Daten in S: dream_rand
>   nach dem Schlaf im Mittel ≥ wach − 0,05, auf beiden Fällen. (2) replay ist auf prev die beste Quelle
>   (≥ 0,85; dort sind die Beschriftungen fast die wahren, und der Schlaf ist Backprop auf gespeicherten Daten).
>   (3) Das Weltmodell zählt: Auf mindestens einem Fall ist noise um ≥ 0,05 schlechter als dream_mem.

**Ergebnis.** layer_s@25k, 6 Episoden je Fall; vor dem Lernen 0,00. Testwertung von W + S (F weg) nach dem
Schlaf, Mittel; „Ende − wach“ gepaart je Episode, ± Standardfehler:

| Quelle | echte Sequenzen | prev nach 20 / 50 / 100 / 200 Schlaf-Schritten | prev Ende − wach | xmFF nach 20 / 50 / 100 / 200 | xmFF Ende − wach |
|---|---|---|---|---|---|
| (wach, W + F) | | 0,68 | | 0,58 | |
| replay | 1,00 | 0,76 / 0,90 / 0,93 / **0,95** | +0,27 ± 0,03 | 0,01 / 0,03 / 0,03 / 0,03 | −0,55 ± 0,03 |
| dream_mem | 0,73 | 0,81 / 0,82 / 0,81 / 0,78 | +0,10 ± 0,01 | 0,01 / 0,02 / 0,05 / 0,20 | −0,38 ± 0,02 |
| dream_rand | 0,44 | 0,79 / 0,83 / 0,80 / 0,77 | +0,09 ± 0,01 | 0,01 / 0,01 / 0,04 / 0,19 | −0,40 ± 0,02 |
| noise | 0,00 | 0,78 / 0,82 / 0,79 / 0,73 | +0,05 ± 0,01 | 0,01 / 0,01 / 0,01 / 0,09 | −0,50 ± 0,03 |
| real | 1,00 | 0,78 / 0,81 / 0,79 / 0,76 | +0,08 ± 0,01 | 0,01 / 0,01 / 0,06 / 0,20 | −0,38 ± 0,03 |

**Vergleich mit der Vorhersage.** (1) Nicht getroffen: Auf prev liegt dream_rand 0,09 *über* dem wachen Netz,
auf xmFF aber 0,40 darunter. (2) Getroffen: replay auf prev 0,95 (≥ 0,85), die beste Quelle. (3) Getroffen auf
xmFF: noise 0,09 gegen dream_mem 0,20 (auf prev nur 0,05 Abstand: 0,73 gegen 0,78, knapp unter der Schwelle).
Bilanz: 2 von 3 getroffen.

**Schluss.** (a) **Für die Innen-Aufgabe prev trägt die Idee:** Die Fähigkeit wandert ganz ohne gespeicherte
Daten in S (dream_rand: Startwerte aus Zufall), und S ist danach besser als das wache Netz, das die Träume
beschriftet hat (0,77–0,83 gegen 0,68; nach 200 Schritten bei den Rollouts in allen 6 Episoden darüber, +0,07 bis +0,15). Der Schüler übertrifft den Lehrer: Er lernt aus
vielen beschrifteten Eingaben eine glattere Abbildung, als die 20 schnellen Updates gefunden haben. Nach etwa
50 Schlaf-Schritten liegt das Maximum (0,82–0,83), danach nähert sich S den Fehlern des Lehrers (0,77 nach
200). (b) **Traum-Qualität zählt nur wenig:** Rollouts aus Erinnerung oder Zufall und frische echte Sequenzen
sind auf prev gleich (0,76–0,78); reine Zufalls-Eingaben etwas schlechter (0,73). Für die Aufgabe „vorletzte
Zahl kopieren“ hängt die Antwort kaum davon ab, ob die Eingabe eine echte Sequenz ist. (c) **replay ist kein
Traum:** Auf den 64 Trainings-Eingaben beschriftet das wache Netz fast richtig, der Schlaf ist dann Backprop auf
gespeicherten Daten (0,95, wie grad@task nach 200 Updates). (d) **Auf der Kopf-Aufgabe xmFF scheitert der
Schlaf-Lerner, nicht der Traum:** Adam auf den schnellen Gewichten lernt xmFF auch mit Daten kaum (grad@task
im Meta-Test 0,01; hier replay 0,03). Mit 1024 Traum-Eingaben kommt er nach 200 Schritten auf 0,20 und steigt
noch. Der Schlaf braucht also einen Lerner, der Kopf-Aufgaben aufnehmen kann (etwa rls_rf oder die Regel aus
Phase D selbst auf den Träumen). (e) Nicht gemessen: Vergessen (S wirkt nur bei Gate „task“).

**Belege.** `results/sleep.jsonl` (12 Zeilen; je Episode Kurven aller Quellen und Anteil echter Sequenzen).

## 2026-11-27 — Phase F, Schlaf-Lerner für Kopf-Aufgaben und Kreislauf: rls_rf nimmt Kopf-Fähigkeiten im Schlaf ohne Backprop auf; der Kreislauf aus Wachen und Schlafen verbessert sich aber nicht, weil die Wach-Regel ein Netz stört, das die Aufgabe schon kann

**Frage.** (A) Welcher Schlaf-Lerner nimmt Kopf-Aufgaben aus Träumen auf? (B) Fließt, was im Schlaf gelernt
wurde, im Kreislauf über mehrere Tage zurück ins Wachen, und entsteht daraus eine Verbesserung über
gewöhnliches Training hinaus?

**Gemacht.** Commit c15998c. Jobs `20261127-111256-sleep_f2` (A) und `20261127-111249-sleep_loop1` (B), je
2 min. Beim Holen fiel ein Fehler in `jobs fetch` auf: Der Abgleich gegen schon vorhandene Zeilen kannte die
Ziehung nicht und hätte Zeilen von (A), die sich nur darin von denen des ersten Versuchs unterscheiden,
verworfen (12 von 18). Behoben (Schlüssel jetzt mit Ziehung und Lerner; für andere Module unverändert, weil
dort diese Felder fehlen), (A) in eine eigene Datei geholt. Die Phase-D-Dateien sind nicht betroffen (dort
kamen keine Zeilen gleicher Regel, gleichen Falls und gleichen Startnetzes zweimal vor). Ein erster Auftrag
für (A) mit doppeltem `run` wurde vor dem Start aus der Warteschlange genommen. Vorhersage vor dem Lauf
(wörtlich aus „Laufend / offen“):

> - Phase F, Schlaf-Lerner für Kopf-Aufgaben und Kreislauf aus Wachen und Schlafen (Auftrag Nutzer 2026-11-27).
>   Neu in `sleep.py` (Commit nach diesem Eintrag; der erste Versuch rechnet bitgleich weiter): `--learners`
>   grad (Adam wie bisher), rls_rf (rekursive kleinste Quadrate am Kopf mit festen Zufalls-Merkmalen, ohne
>   Backprop) und rule (die Regel `pos_map` selbst auf den Träumen, ohne Backprop); `loop`: 4 Tage, jeder Tag
>   bringt 64 neue Trainings-Beispiele derselben Aufgabe; wach lernt F von null auf W + S (20 Updates), im
>   Schlaf lernt S weiter (nicht zurückgesetzt) auf Träumen aus den Beispielen des Tages (dream_mem, 1024
>   Eingaben, 100 Schritte), beschriftet von W + S + F; danach ist F leer. Was im Schlaf gelernt wurde, fließt so
>   am nächsten Tag zurück: Die Wach-Regel startet von W + S. Kontrollen mit denselben echten Daten:
>   `wake_only` (kein Schlaf, F lernt über alle Tage weiter) und `grad` (Adam auf den schnellen Gewichten, 20
>   Updates je Tag, also gewöhnliches Training). Läufe: (A) `run --cases lib_prev lib_xmFF lib_xm0F --sources
>   replay dream_mem dream_rand real --learners grad rls_rf rule`, (B) `loop --cases lib_prev lib_xmFF lib_xm0F
>   --learners grad rls_rf`; je Seeds 5–6 × 3 Ziehungen, layer_s@25k. Vorab gesehen (Probe lib_xmFF, Seed 5,
>   Ziehung 0): wach 0,60; Schlaf auf dream_mem nach 20 / 200 Schritten: grad 0,00 / 0,18, rls_rf 0,70 / 0,59,
>   rule 0,25 / 0,01. Kreislauf mit rls_rf: nach dem Wachen 0,60 / 0,23 / 0,71 / 0,00, nach dem Schlaf 0,64 /
>   0,41 / 0,54 / 0,33 (Tage 1–4); wake_only 0,60 / 0,72 / 0,69 / 0,70; grad 0,01–0,04.
>   **Vorhersage vor dem Lauf (2026-11-27):** (A1) rls_rf nimmt Kopf-Aufgaben im Schlaf auf: auf xmFF und xm0F
>   mit dream_mem nach 20 Schlaf-Schritten im Mittel ≥ wach − 0,05. (A2) Die Regel `pos_map` als Schlaf-Lerner
>   scheitert: auf xmFF und xm0F nach 200 Schritten ≤ 0,30. (A3) Auf prev (innen) ist rls_rf (nur Kopf) um
>   ≥ 0,10 schlechter als grad. (B1) Der Kreislauf verbessert sich nicht von Tag zu Tag: mit rls_rf auf xmFF ist
>   W + S nach Tag 4 nicht besser als nach Tag 1. Vermutete Ursache: Die Wach-Regel ist auf Lernen von null
>   geformt und stört ein Netz, das die Aufgabe schon kann (ihr Fehler-Eingang ist auf die Größe des Fehlers
>   normiert). (B2) Mit grad auf prev liegt W + S nach Tag 4 über `wake_only`, aber unter `grad`.

**Ergebnis (A).** layer_s@25k, 6 Episoden je Fall; Testwertung von W + S nach 20 / 200 Schlaf-Schritten:

| Fall (wach) | Lerner | replay | dream_mem | dream_rand | real |
|---|---|---|---|---|---|
| prev (0,68) | grad | 0,76 / 0,95 | **0,79 / 0,77** | 0,77 / 0,77 | 0,80 / 0,75 |
| | rls_rf | 0,24 / 0,24 | 0,72 / 0,59 | 0,69 / 0,55 | 0,71 / 0,58 |
| | rule | 0,36 / 0,46 | 0,54 / 0,47 | 0,66 / 0,67 | 0,65 / 0,48 |
| xmFF (0,58) | grad | 0,01 / 0,03 | 0,01 / 0,22 | 0,01 / 0,19 | 0,01 / 0,22 |
| | rls_rf | 0,54 / 0,54 | **0,63 / 0,50** | 0,62 / 0,49 | 0,65 / 0,52 |
| | rule | 0,47 / 0,48 | 0,28 / 0,00 | 0,19 / 0,00 | 0,24 / 0,00 |
| xm0F (0,76) | grad | 0,04 / 0,05 | 0,04 / 0,41 | 0,04 / 0,32 | 0,05 / 0,43 |
| | rls_rf | 0,62 / 0,62 | **0,76 / 0,64** | 0,73 / 0,60 | 0,77 / 0,67 |
| | rule | 0,69 / 0,69 | 0,20 / 0,00 | 0,19 / 0,00 | 0,16 / 0,00 |

Gepaart je Episode, rls_rf mit dream_mem nach 20 Schritten minus wach: xmFF +0,04 ± 0,01, xm0F −0,01 ± 0,00.

**Ergebnis (B).** Kreislauf über 4 Tage (je 64 neue Beispiele), Testwertung nach Tag 1 / 2 / 3 / 4, 6 Episoden
je Zeile; die Kontrollen sind je Fall dieselben:

| Fall, Schlaf-Lerner | nach dem Wachen (W + S + F) | nach dem Schlaf (W + S) | `wake_only` | `grad` |
|---|---|---|---|---|
| prev, grad | 0,68 / 0,95 / 0,98 / 0,99 | 0,80 / 0,97 / 0,99 / 1,00 | 0,68 / 0,92 / 0,97 / 0,98 | 0,81 / 0,95 / 0,99 / 1,00 |
| prev, rls_rf | 0,68 / 0,38 / 0,15 / 0,14 | 0,66 / 0,53 / 0,37 / 0,32 | | |
| xmFF, grad | 0,58 / 0,00 / 0,00 / 0,00 | 0,05 / 0,00 / 0,00 / 0,00 | 0,58 / 0,59 / 0,52 / 0,41 | 0,01 / 0,02 / 0,03 / 0,04 |
| xmFF, rls_rf | 0,58 / 0,49 / 0,43 / 0,10 | 0,57 / 0,51 / 0,49 / 0,38 | | |
| xm0F, grad | 0,76 / 0,01 / 0,00 / 0,00 | 0,25 / 0,01 / 0,00 / 0,00 | 0,76 / 0,66 / 0,49 / 0,44 | 0,04 / 0,05 / 0,06 / 0,07 |
| xm0F, rls_rf | 0,76 / 0,36 / 0,28 / 0,49 | 0,70 / 0,53 / 0,38 / 0,43 | | |

**Vergleich mit der Vorhersage.** (A1) Getroffen: rls_rf mit dream_mem nach 20 Schritten xmFF 0,63 (wach 0,58),
xm0F 0,76 (wach 0,76). (A2) Getroffen: die Regel als Schlaf-Lerner auf Träumen nach 200 Schritten 0,00 auf
xmFF und xm0F (auf replay dagegen 0,48 / 0,69). (A3) Getroffen am Ende des Schlafs (prev dream_mem: rls_rf 0,59
gegen grad 0,77), nach 20 Schritten nur 0,07 Abstand (0,72 gegen 0,79). (B1) Getroffen: rls_rf auf xmFF nach
Tag 4 0,38, nach Tag 1 0,57. (B2) Getroffen, aber an der Decke: prev mit grad nach Tag 4 1,00 gegen `wake_only`
0,98 (+0,015 ± 0,005) und `grad` 1,00 (−0,003). Bilanz: 5 von 5 getroffen; (A3) und (B2) nur knapp oder ohne
Aussagekraft.

**Schluss.** (a) **rls_rf ist ein Schlaf-Lerner für Kopf-Aufgaben, und zwar ohne Backprop:** Nach 20
Schlaf-Schritten trägt S die Kopf-Fähigkeit so gut wie das wache Netz (xmFF leicht darüber). Danach sinkt er
langsam (0,50 / 0,64 nach 200): Je länger er die Beschriftungen des Lehrers anpasst, desto mehr übernimmt er
dessen Fehler. Anders als grad auf prev übertrifft er seinen Lehrer nicht. (b) Traum-Quellen wie im ersten
Versuch nahezu gleichwertig; replay ist für rls_rf schlechter (64 Eingaben, ein Fit). (c) Die Regel aus Phase D
taugt nicht als Schlaf-Lerner auf Träumen: Auf Kopf-Aufgaben bricht sie nach 20 Schritten zusammen, nur auf
den 64 echten Eingaben hält sie. (d) **Der Kreislauf schließt sich noch nicht.** Was im Schlaf gelernt wurde,
fließt zwar zurück (die Wach-Regel startet von W + S), aber die Wach-Regel *zerstört* es: nach dem zweiten
Wachen fällt W + S + F unter W + S des Vortags (prev / rls_rf: nach Schlaf 1 0,66, nach Wachen 2 0,38; xm0F / grad: 0,25 → 0,01). Die Regel ist
auf Lernen von null geformt; ihr Fehler-Eingang ist auf die Größe des Fehlers normiert, sodass sie auch bei
kleinem Fehler volle Schritte macht. Dazu kommt, dass auch `wake_only` auf den Kopf-Aufgaben über die Tage
sinkt (xmFF 0,58 → 0,41, xm0F 0,76 → 0,44): Die Regel ist über ihren Horizont von 20 Updates hinaus nicht
stabil. (e) Auf prev mit grad steigt alles bis an die Decke (1,00); dort ist kein Vorteil des Kreislaufs
gegenüber gewöhnlichem Training messbar. (f) Folgerung für den Kreislauf: Die Wach-Regel muss *im Kreislauf*
geformt werden (ES-Episoden, die von W + S starten, also mit einer schon teilweise gelösten Aufgabe), oder
sie braucht einen Schalter „nur bei Überraschung lernen“ (PLAN_TRAINER Abschnitt 4, Baustein 5). Erst dann
kann sich zeigen, ob der Kreislauf über gewöhnliches Training hinausführt; dafür braucht es außerdem eine
Aufgabe, die nicht schon nach 3 Tagen an der Decke liegt.

**Belege.** `results/sleep_learners.jsonl` (18 Zeilen), `results/sleep_loop.jsonl` (36 Zeilen);
`netresearch/jobs.py` (Schlüssel beim Holen).

## 2026-11-27 — Phase F, Überraschungs-Schalter im Kreislauf: mit Schalter je Update und rls_rf als Schlaf-Lerner wird der Kreislauf auf den Kopf-Aufgaben zum ersten Mal von Tag zu Tag besser; auf den Innen-Aufgaben hilft kein Schalter

**Frage.** Hält ein Überraschungs-Schalter die Wach-Regel davon ab, im Kreislauf zu zerstören, was S schon
kann, sodass der Kreislauf von Tag zu Tag besser wird?

**Gemacht.** Commit bec11c8. Job `20261127-113322-sleep_gate1` (4 Fälle × 2 Schlaf-Lerner × 3 Schalter × 6
Episoden = 144 Kreisläufe, 4 min). Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Phase F, Überraschungs-Schalter für die Wachphase im Kreislauf (Auftrag Nutzer 2026-11-27, Weg 2 aus dem
>   Eintrag davor). Neu in `sleep.py loop --gates` (Commit nach diesem Eintrag; ohne Schalter unverändert):
>   `surprise` (je Update: die Regel läuft auf dem ganzen Tages-Batch, aber nur solange ≥ 10 % der 64 Beispiele
>   falsch sind; so bleibt ihr Arbeitsbereich „ganzer Batch“ erhalten) und `surprise_ex` (je Beispiel: die Regel
>   läuft nur auf den falschen Beispielen). Der Schalter wirkt im Kreislauf und in `wake_only`, nicht in `grad`.
>   Lauf: `loop --cases lib_prev lib_prev2 lib_xmFF lib_xm0F --learners grad rls_rf --gates none surprise
>   surprise_ex`, 4 Tage, Seeds 5–6 × 3 Ziehungen. Vorab gesehen (Proben, Seed 5, Ziehung 0, Lerner rls_rf):
>   surprise_ex auf xmFF: nach dem Wachen 0,07 / 0,03 / 0,01 / 0,01 (ohne Schalter 0,60 / 0,23 / 0,71 / 0,00);
>   surprise auf xmFF: nach dem Wachen 0,54 / 0,72 / 0,00 / 0,00, nach dem Schlaf 0,52 / 0,65 / 0,30 / 0,16;
>   surprise auf prev: nach dem Wachen 0,47 / 0,01 / 0,00 / 0,01, `wake_only` 0,47 / 0,75 / 0,94 / 0,94. Am Tag
>   2 lernt die Regel auf prev alle 20 Updates (mehr als 10 % falsch) und zerstört dabei W + S. Nebenbefund: In
>   `wake_only` läuft der Zeit-Eingang t / T der Regel über die Tage weiter (bis 4 statt bis 1); das trägt
>   vermutlich zum Absinken von `wake_only` im Eintrag davor bei. Lokal und auf dem Worker weichen die Werte
>   einzelner Episoden geringfügig ab (etwa 0,7051 gegen 0,7031), wie in Phase D.
>   **Vorhersage vor dem Lauf (2026-11-27):** (1) Keiner der beiden Schalter lässt den Kreislauf besser werden:
>   mit rls_rf auf xmFF und xm0F ist W + S nach Tag 4 bei beiden Schaltern nicht besser als nach Tag 1.
>   (2) surprise_ex schadet schon am ersten Tag: nach dem Wachen an Tag 1 auf xmFF um ≥ 0,20 unter dem Lauf ohne
>   Schalter. (3) Mit surprise bleibt der Einbruch an Tag 2 auf prev mit rls_rf: nach dem Wachen an Tag 2
>   ≤ 0,20. Vermutete Ursache: Die Regel antwortet auf einen schon niedrigen Fehler zu Beginn des Tages mit
>   zerstörenden Updates (ihr globaler Modulator hängt am Verlust S und an ΔS, und sie wurde nur auf Episoden
>   geformt, die bei hohem Verlust beginnen). Ein Schalter, der nur entscheidet, *ob* gelernt wird, behebt das
>   nicht; dafür muss die Regel im Kreislauf geformt werden (Weg 1).

**Ergebnis.** layer_s@25k, Testwertung nach Tag 1 / 2 / 3 / 4, Mittel über 6 Episoden (Zeilen „keiner“ wie im
Eintrag davor; `grad` als Kontrolle: prev 0,81 → 1,00, prev2 0,81 → 1,00, xmFF 0,01 → 0,04, xm0F 0,04 → 0,07):

| Fall, Lerner | Schalter | nach dem Wachen | nach dem Schlaf (W + S) | `wake_only` | Wach-Updates je Tag (von 20) |
|---|---|---|---|---|---|
| xmFF, rls_rf | keiner | 0,58 / 0,49 / 0,43 / 0,10 | 0,57 / 0,51 / 0,49 / 0,38 | 0,58 / 0,59 / 0,52 / 0,41 | 20 |
| | surprise | 0,51 / 0,67 / 0,57 / **0,71** | 0,49 / 0,60 / 0,61 / **0,66** | 0,51 / 0,52 / 0,45 / 0,45 | 5,5 / 2,8 / 5,5 / 2,8 |
| | surprise_ex | 0,06 / 0,05 / 0,03 / 0,04 | 0,05 / 0,04 / 0,03 / 0,03 | 0,06 / 0,01 / 0,01 / 0,00 | (Teil-Batches) |
| xm0F, rls_rf | keiner | 0,76 / 0,36 / 0,28 / 0,49 | 0,70 / 0,53 / 0,38 / 0,43 | 0,76 / 0,66 / 0,49 / 0,44 | 20 |
| | surprise | 0,71 / 0,74 / 0,70 / 0,69 | 0,66 / 0,71 / 0,75 / **0,77** | 0,71 / 0,74 / 0,78 / 0,54 | 1,7 / 1,7 / 2,5 / 2,3 |
| | surprise_ex | 0,06 / 0,03 / 0,02 / 0,03 | 0,06 / 0,04 / 0,03 / 0,03 | 0,06 / 0,01 / 0,01 / 0,00 | (Teil-Batches) |
| prev, grad | keiner | 0,68 / 0,95 / 0,98 / 0,99 | 0,80 / 0,97 / 0,99 / 1,00 | 0,68 / 0,92 / 0,97 / 0,98 | 20 |
| | surprise | 0,55 / 0,87 / 0,93 / 0,95 | 0,68 / 0,92 / 0,95 / 0,96 | 0,55 / 0,81 / 0,89 / 0,91 | 8,5 / 3,2 / 0,7 / 0 |
| prev, rls_rf | surprise | 0,55 / 0,30 / 0,19 / 0,15 | 0,51 / 0,42 / 0,34 / 0,29 | | 8,5 / 11 / 15 / 15 |
| prev2, grad | keiner | 0,74 / 0,96 / 0,99 / 1,00 | 0,83 / 0,98 / 0,99 / 1,00 | 0,74 / 0,94 / 0,97 / 0,98 | 20 |
| | surprise | 0,56 / 0,84 / 0,92 / 0,93 | 0,65 / 0,89 / 0,93 / 0,95 | 0,56 / 0,79 / 0,89 / 0,90 | 7,8 / 3,7 / 0,5 / 0 |
| prev2, rls_rf | surprise | 0,56 / 0,19 / 0,03 / 0,01 | 0,43 / 0,29 / 0,16 / 0,10 | | 7,8 / 13 / 20 / 20 |

Je Episode, surprise mit rls_rf: xmFF W + S nach dem Schlaf Tag 4 − Tag 1 +0,17 ± 0,05 (5 von 6 steigen; die
sechste fällt an Tag 3 ein und erholt sich teilweise), xm0F +0,11 ± 0,02 (6 von 6 steigen stetig). Tag 4 gegen
ein einmaliges Wachen ohne Schalter (0,58 / 0,76): xmFF +0,08 ± 0,05 (5 von 6), xm0F +0,01 ± 0,01 (4 von 6).
Gegen `wake_only` mit demselben Schalter an Tag 4: xmFF +0,21 ± 0,12 (4 von 6), xm0F +0,23 ± 0,17 (2 von 6;
der Mittelwert kommt von Einbrüchen in `wake_only`).

**Vergleich mit der Vorhersage.** (1) Nicht getroffen: Mit surprise und rls_rf wird W + S auf beiden
Kopf-Aufgaben besser (xmFF 0,49 → 0,66, xm0F 0,66 → 0,77); nur surprise_ex bleibt ohne Gewinn. (2) Getroffen:
surprise_ex nach dem Wachen an Tag 1 auf xmFF 0,06 gegen 0,58 ohne Schalter. (3) Nicht getroffen: prev mit
rls_rf nach dem Wachen an Tag 2 0,30, nicht ≤ 0,20 (aber weiter fallend: 0,19 / 0,15). Bilanz: 1 von 3
getroffen. Die Probe-Episode (Seed 5, Ziehung 0), auf die sich Vorhersage (1) stützte, war die eine von 6, die
einbricht.

**Schluss.** (a) **Der erste Kreislauf, der von Tag zu Tag besser wird:** Auf den Kopf-Aufgaben mit Schalter je
Update und rls_rf als Schlaf-Lerner steigt W + S über 4 Tage stetig (xm0F in allen 6 Episoden) und endet
über allem, was ein einzelnes Wachen oder gewöhnliches Training mit Adam erreicht (xmFF 0,66 gegen 0,58 und
0,04). (b) **Wie es dazu kommt:** Der Schalter lässt die Wach-Regel nur kurz laufen (am ersten Tag etwa 5 von
20 Updates, danach 2–3), also nur, solange sie in ihrem Arbeitsbereich ist. Den größten Teil der Arbeit macht
der Schlaf: S passt sich jede Nacht an neue Träume an, beschriftet von W + S + F, also fast von sich selbst plus
einer kleinen Korrektur des Tages. Wie viel die Wachphase an den Tagen 2–4 beiträgt und wie viel das
wiederholte Schlafen allein, ist nicht getrennt. (c) **Der Schalter je Beispiel taugt nicht:** Die Regel wurde
auf ganzen Batches geformt; auf Teil-Batches aus den falschen Beispielen bricht sie sofort ein. (d) **Innen kein
Gewinn:** prev und prev2 mit grad laufen ohnehin an die Decke, mit Schalter etwas langsamer; mit rls_rf (nur
Kopf) kann S die Innen-Fähigkeit nicht tragen, die Beschriftungen werden schlecht, der Kreislauf fällt.
(e) **Noch nicht gezeigt: „besser als reines Training“.** Die faire Kontrolle für Kopf-Aufgaben ist nicht Adam
(0,04), sondern rls_rf selbst, direkt auf den echten Beispielen aller 4 Tage (256 statt 64). Diese Kontrolle
fehlt, ebenso ein Kreislauf nur aus Schlaf (ohne Wachen an den Tagen 2–4). Erst damit lässt sich sagen, ob
der Kreislauf etwas bringt, was Training nicht bringt.

**Belege.** `results/sleep_gate.jsonl` (144 Zeilen).

## 2026-11-27 — Phase F, faire Kontrollen für den Kreislauf: der Kreislauf erreicht das Niveau von direktem Training mit der besten Kopf-Regel, übertrifft es aber nicht; Schlaf allein verbessert S ohne neue Beschriftungen

**Frage.** Führt der Kreislauf aus Wachen und Schlafen über reines Training hinaus, und was trägt das Wachen an
den späteren Tagen bei?

**Gemacht.** Commit 5c0f915. Job `20261127-114719-sleep_ctl1` (12 Prozesse, 3 min; xmFF und xm0F, rls_rf als
Schlaf-Lerner, Schalter je Update, 8 Tage, Seeds 5–6 × 6 Ziehungen = 12 Episoden je Fall). xm0F gehört zu den
Meta-Train-Aufgaben von `pos_map` (Startnetze 5–6 sind dafür ungesehen), xmFF nicht. Vorhersage vor dem Lauf
(wörtlich aus „Laufend / offen“):

> - Phase F, faire Kontrollen für den Kreislauf (Auftrag Nutzer 2026-11-27): Führt der Kreislauf über reines
>   Training hinaus, und was trägt das Wachen an den späteren Tagen bei? Neu in `sleep.py loop --controls`
>   (Commit nach diesem Eintrag; der Kreislauf selbst rechnet bitgleich weiter, geprüft an einer Episode):
>   `rls_direct` (rls_rf am Kopf direkt auf den echten Beispielen jedes Tages, 20 Updates je Tag, auf einem
>   eigenen Netz: gewöhnliches Training mit der besten Kopf-Regel) und `sleep_only` (Kreislauf mit Wachphase nur
>   an Tag 1, danach nur Schlaf auf Träumen aus den Beispielen des Tages, beschriftet von W + S). Lauf: `loop
>   --cases lib_xmFF lib_xm0F --learners rls_rf --gates surprise --controls --cycles 8 --seeds 5 6 --draws 6`
>   (12 Episoden je Fall, 8 Tage). Vorab gesehen (Probe xmFF, Seed 5, Ziehung 0, 4 Tage): Kreislauf nach dem
>   Schlaf 0,52 / 0,65 / 0,30 / 0,16, `sleep_only` 0,52 / 0,58 / 0,59 / 0,62, `rls_direct` 0,58 / 0,68 /
>   0,71 / 0,73.
>   **Vorhersage vor dem Lauf (2026-11-27):** (1) Reines Training mit rls_rf ist mindestens so gut wie der
>   Kreislauf: `rls_direct` an Tag 8 ≥ Kreislauf (W + S) an Tag 8 auf beiden Fällen. (2) Schlaf allein verbessert:
>   `sleep_only` Tag 8 − Tag 1 ≥ +0,05 auf beiden Fällen. (3) Das Wachen an den späteren Tagen trägt wenig bei:
>   |Kreislauf − `sleep_only`| an Tag 8 ≤ 0,05 im Mittel auf beiden Fällen.

**Ergebnis.** layer_s@25k, Testwertung nach Tag 1 … 8, Mittel über 12 Episoden:

| Fall | Verfahren | Tag 1 / 2 / 3 / 4 / 5 / 6 / 7 / 8 |
|---|---|---|
| xmFF | Kreislauf (W + S nach dem Schlaf) | 0,49 / 0,60 / 0,64 / 0,68 / 0,71 / 0,74 / 0,74 / **0,75** |
| | `sleep_only` | 0,49 / 0,51 / 0,53 / 0,54 / 0,56 / 0,58 / 0,59 / 0,59 |
| | `rls_direct` | 0,55 / 0,62 / 0,67 / 0,70 / 0,73 / 0,74 / 0,74 / 0,74 |
| | `wake_only` (mit Schalter) | 0,50 / 0,54 / 0,52 / 0,53 / 0,44 / 0,36 / 0,25 / 0,18 |
| | `grad` | 0,01 → 0,08 |
| xm0F | Kreislauf | 0,66 / 0,71 / 0,71 / 0,74 / 0,76 / 0,74 / 0,76 / **0,76** |
| | `sleep_only` | 0,66 / 0,68 / 0,70 / 0,72 / 0,73 / 0,74 / 0,75 / 0,76 |
| | `rls_direct` | 0,62 / 0,64 / 0,68 / 0,71 / 0,73 / 0,73 / 0,74 / 0,74 |
| | `wake_only` (mit Schalter) | 0,71 / 0,74 / 0,78 / 0,60 / 0,55 / 0,42 / 0,36 / 0,22 |
| | `grad` | 0,04 → 0,09 |

Gepaart je Episode (± Standardfehler): Tag 8, `rls_direct` − Kreislauf: xmFF −0,01 ± 0,01 (2 von 12 positiv),
xm0F −0,01 ± 0,05 (2 von 12). `sleep_only` Tag 8 − Tag 1: xmFF +0,11 ± 0,01, xm0F +0,10 ± 0,01 (je 12 von 12).
Kreislauf − `sleep_only` an Tag 8: xmFF +0,16 ± 0,03 (12 von 12), xm0F −0,00 ± 0,04. Wach-Updates je Tag im
Kreislauf: xmFF 2–6, xm0F 2–5 (von 20).

**Vergleich mit der Vorhersage.** (1) Nicht getroffen, knapp: `rls_direct` liegt an Tag 8 nicht über dem
Kreislauf, sondern gleichauf (0,74 gegen 0,75 und 0,74 gegen 0,76; Unterschied innerhalb eines
Standardfehlers). (2) Getroffen: Schlaf allein +0,11 und +0,10, in allen 24 Episoden. (3) Nicht getroffen: Auf
xmFF trägt das Wachen +0,16 bei (auf xm0F nichts). Bilanz: 1 von 3 getroffen.

**Schluss.** (a) **Der Kreislauf erreicht direktes Training, übertrifft es nicht.** Nach 8 Tagen liegen Kreislauf
und `rls_direct` gleich. Der Kreislauf nutzt die echten Beispiele dabei nur in 2–6 Wach-Updates je Tag und
speichert sie nicht; `rls_direct` passt 20 Updates je Tag direkt an die echten Beschriftungen an. Ein Vorteil
„über reines Training hinaus“ ist damit nicht gezeigt. (b) **Schlaf allein verbessert S ohne neue Information
über die Aufgabe:** Nach Tag 1 sieht `sleep_only` keine einzige neue Beschriftung, nur Traum-Eingaben aus den
Beispielen des Tages, beschriftet von sich selbst; trotzdem steigt S in allen 24 Episoden um etwa 0,10. Das ist
Selbst-Destillation: Das Netz glättet seine eigene Abbildung auf neuen, plausiblen Eingaben. Ob das an rls_rf
liegt (mehr Datenpunkte machen den Fit ruhiger) oder allgemein gilt, ist offen. (c) **Was das Wachen beiträgt,
hängt von der Aufgabe ab:** auf xmFF +0,16, auf xm0F nichts. (d) Ohne Schlaf zerfällt die Wach-Regel über die
Tage (`wake_only` 0,50 → 0,18); im Kreislauf bleibt das Wachen stabil, weil F jede Nacht geleert wird.
(e) Für einen echten Vorteil des Kreislaufs müsste das Wachen mehr leisten als „ein paar Updates mit einer auf
Lernen von null geformten Regel“: Die Wach-Regel müsste im Kreislauf selbst geformt werden (ES mit Fitness =
W + S nach mehreren Tagen), oder die Aufgabe müsste etwas verlangen, was direktes Training nicht kann.

**Belege.** `results/sleep_ctl.jsonl` (24 Zeilen).

## 2026-11-27 — Phase F, Stufe 1 auf den Roboter-Bildern: Träume im Latent-Space übertragen eine Blick-Kalibrierung fast verlustfrei, solange sie nahe an den Erinnerungen bleiben; Träume weit weg von ihnen verankern die Fehler des wachen Kopfes

**Frage.** Lässt sich eine im Wachen gelernte Kalibrierung des Blick-Kommandos im Schlaf allein aus Träumen im
Latent-Space in ein zweites Modul übertragen, und welche Art von Traum taugt dafür?

**Gemacht.** Commit 153cce2, lokal mit 2 Prozessen (3 min), 24 Episoden (6 Geräte × Seeds 5–6 × 2
Ziehungen). Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Phase F, Stufe 1 auf den Roboter-Bildern: Wachen und Schlafen mit Träumen im Latent-Space (Auftrag Nutzer
>   2026-11-27; Vorgabe: das Netz sagt keine Bilder vorher, Vorhersage und Träume finden im Latent-Space statt).
>   Neu (Commit nach diesem Eintrag): Fälle `robot_eye_<Gerät>` in `adapt.py` (Kalibrierungen des Blick-Kommandos
>   auf den MuJoCo-Bildern, wie Suite robot der Bibliothek, mit getrennten Test-Bildern) und
>   `netresearch/latent_sleep.py`. Beide Module sitzen am Kopf und lesen den Latent-Zustand h (Kopf-Eingang des
>   eingefrorenen Netzes): wach F (rls_rf, ein Update auf den 64 beschrifteten Bildern des Tages, unter dem
>   Überraschungs-Schalter), im Schlaf S (rls_rf, eigene Zufalls-Merkmale) nur auf Traum-Latenten, beschriftet
>   vom wachen Kopf; im Schlaf wird kein Bild gesehen. Traum-Quellen je Nacht (1024 Latente): replay (die 64
>   Latente des Tages), noise (Variationen h + 0,5 · sd · Rauschen), mix (Mischungen zweier Latente des Tages),
>   unlab (Latente von 1024 unbeschrifteten Bildern des Tages), gauss (Stichproben einer einmal auf die Latente
>   der Basis-Bilder angepassten Normalverteilung); Kontrollen unlab_true (dieselben Latente mit wahren
>   Beschriftungen) und rls_direct (rls_rf direkt auf den beschrifteten Bildern aller Tage). 4 Tage, layer_s
>   (robot_gaze, gepinnt), Seeds 5–6 × 2 Ziehungen, Geräte flipx, swap, rot90, strong, weak, offx (24
>   Episoden). Lokal, 2 Prozesse, etwa 4 min. Ein gelernter Latent-Prädiktor als Traum-Quelle braucht
>   Sequenzdaten und ist noch nicht gebaut. Vorab gesehen (Probe flipx, Seed 5, Ziehung 0; W + S an Tag 1 / 4):
>   replay 0,81 / 0,94, noise 0,64 / 0,95, mix 0,80 / 0,93, unlab 0,80 / 0,87, gauss 0,51 / 0,75, unlab_true
>   0,98 / 0,98, rls_direct 0,81 / 0,98.
>   **Vorhersage vor dem Lauf (2026-11-27):** (1) Latente Träume tragen die Kalibrierung: noise und mix an Tag 4
>   im Mittel ≥ rls_direct − 0,05. (2) Träume aus der angepassten Normalverteilung (nicht an Erinnerungen
>   gebunden) sind an Tag 4 um ≥ 0,10 schlechter als mix. (3) Echte unbeschriftete Latente helfen nicht mehr
>   als Mischungen: unlab an Tag 4 ≤ mix + 0,02 (die Beschriftung durch den wachen Kopf begrenzt, nicht die
>   Echtheit der Eingabe). (4) Kein Kreislauf übertrifft direktes Training: keine Quelle außer unlab_true liegt
>   an Tag 4 um mehr als 0,02 über rls_direct.

**Ergebnis.** layer_s (robot_gaze), W + S nach jeder Nacht, Mittel über 24 Episoden; ± Standardfehler gepaart:

| Quelle | Tag 1 | Tag 2 | Tag 3 | Tag 4 | Tag 4 − rls_direct (je Episode) |
|---|---|---|---|---|---|
| replay (Latente der 64 Bilder) | 0,65 | 0,88 | 0,94 | 0,94 | −0,02 ± 0,00 |
| noise (Variationen) | 0,69 | 0,87 | 0,92 | 0,94 | −0,02 ± 0,00 |
| mix (Mischungen) | 0,64 | 0,87 | 0,92 | 0,93 | −0,03 ± 0,00 |
| unlab (unbeschriftete Bilder des Tages) | 0,66 | 0,74 | 0,79 | 0,82 | −0,14 |
| gauss (angepasste Normalverteilung) | 0,48 | 0,57 | 0,63 | 0,67 | −0,29 |
| unlab_true (dieselben, wahre Beschriftung) | 0,99 | 0,99 | 0,99 | 0,99 | +0,03 |
| rls_direct (direktes Training) | 0,65 | 0,89 | 0,94 | 0,96 | |
| wach (W + S + F, Quelle mix) | 0,66 | 0,84 | 0,91 | 0,93 | |

Je Gerät an Tag 4 (replay / mix / unlab / gauss / rls_direct): flipx 0,96 / 0,95 / 0,91 / 0,69 / 0,98, offx
0,93 / 0,91 / 0,87 / 0,70 / 0,97, rot90 0,93 / 0,91 / 0,73 / 0,58 / 0,94, strong 0,95 / 0,95 / 0,84 / 0,75 / 0,97,
swap 0,91 / 0,91 / 0,73 / 0,60 / 0,93, weak 0,95 / 0,93 / 0,82 / 0,73 / 0,96. Die Wachphase lief an den Tagen
1–4 in 100 / 96 / 67 / 13 % der Episoden (Überraschungs-Schalter).

**Vergleich mit der Vorhersage.** (1) Getroffen: noise −0,02, mix −0,03 unter rls_direct (≥ −0,05).
(2) Getroffen: gauss 0,25 unter mix. (3) Getroffen, aber anders als begründet: unlab liegt nicht nur nicht über
mix, sondern 0,11 darunter. (4) Getroffen: keine Quelle außer unlab_true über rls_direct. Bilanz: 4 von 4.

**Schluss.** (a) **Träume im Latent-Space tragen die Fähigkeit:** Ohne ein einziges Bild im Schlaf erreicht S
nach 4 Tagen 0,93–0,94, 0,02–0,03 unter direktem Training auf allen beschrifteten Bildern. Das gilt für alle
sechs Kalibrierungen. Das Netz sagt dabei keine Bilder vorher; Variationen und Mischungen der erinnerten
Latente genügen. (b) **Entscheidend ist die Nähe zu den Erinnerungen, nicht die Echtheit:** Latente echter,
aber unbeschrifteter Bilder sind schlechter als erfundene Mischungen (0,82 gegen 0,93), obwohl dieselben
Latente mit wahren Beschriftungen 0,99 ergeben. Weit weg von den Erinnerungen liegt der wache Kopf oft falsch,
und der Schlaf verankert genau diese Fehler; nahe an ihnen ist er richtig. Die Normalverteilung über den
ganzen Latent-Raum ist das Extrem davon (0,67). Für die Traum-Idee heißt das: Träume sollen von Erinnerungen
ausgehen und in ihrer Nähe bleiben, oder der Schlaf braucht ein Maß, wie sicher der wache Kopf auf einem Traum
ist. (c) Wie bei den Zahlenfolgen führt der Kreislauf nicht über direktes Training hinaus. (d) Nächster
Baustein für echte Träume: ein gelernter Latent-Prädiktor (nächster Latent-Zustand aus dem jetzigen und dem
Blick-Schritt), aus dem sich Traum-Sequenzen von Erinnerungen aus erzeugen lassen; dafür liegen Sequenzdaten
der Blickschleife vor (`data/robot/gazeloop2_*`, noch nicht geprüft).

**Belege.** `results/latent_sleep.jsonl` (24 Zeilen).

## 2026-11-27 — Phase F, Latent-Prädiktor: er sagt den nächsten Latent-Zustand nach einem Blick-Schritt brauchbar vorher, aber seine Träume übertragen die Kalibrierung schlechter als einfache Mischungen von Erinnerungen

**Frage.** Lässt sich ein Prädiktor im Latent-Space (nächster Latent-Zustand aus dem jetzigen und dem
Blick-Schritt) aus den eigenen Augenbewegungen lernen, und taugen seine Träume für den Schlaf?

**Gemacht.** Commits 3f4aa31 (rdf_thalamus_sml, Export mit Kamerabildern der Würfel-Szenen) und der Commit vor
diesem Eintrag in NetResearch; Prädiktor lokal trainiert (3 min für beide Startnetze), Schlaf-Lauf lokal mit 2
Prozessen (1 min, 24 Episoden). Vorhersage und Bau vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Phase F, Latent-Prädiktor als Traum-Quelle (Auftrag Nutzer 2026-11-27). Gebaut (Commit nach diesem
>   Eintrag): `netresearch/latent_pred.py`. Daten: Im Roboter-Projekt speichert `export_netresearch.py --tasks
>   gazemulti --images` jetzt auch das Kamerabild und die Pixelorte der drei Würfel (ohne den Schalter
>   unverändert; geprüft: dieselben Szenen wie `gazemulti_test.npz`, die Fovea aus dem Kamerabild bitgleich zu den
>   exportierten Bildern, die Würfel-Schritte aus den Pixelorten gleich `cells`); exportiert 4000 / 1000 Szenen
>   (`data/robot/gazemulti_{train,test}_img.npz`, nicht im Repo). Auf jeder Szene Läufe aus 4 zufälligen
>   Blick-Schritten (|dx|, |dy| ≤ 5), die Fovea neu abgetastet und vom eingefrorenen robot_gaze-Netz (layer_s)
>   kodiert; P: MLP (h, Schritt) → h + Δh, 40 Epochen, 64 000 Übergänge, ohne Aufgabe und ohne Beschriftung.
>   Ein erster Versuch auf den Suchszenen der Form-Aufgaben scheiterte: Das robot_gaze-Netz sieht deren Körper
>   nicht (sein Kopf trifft dort 0,03). Ergebnis auf ungesehenen Szenen, Startnetze 5 / 6 (`results/latent_pred.jsonl`):
>   Fehler relativ zur Varianz nach 1 / 2 / 3 / 4 Schritten 0,39 / 0,53 / 0,67 / 0,80 und 0,38 / 0,50 / 0,63 /
>   0,71 (unbewegt 1,78–1,93); der Kopf des Grundnetzes liest den Schritt zum roten Würfel aus dem vorhergesagten
>   Latent zu 0,56 / 0,38 / 0,24 / 0,19 und 0,58 / 0,41 / 0,30 / 0,22 richtig (aus dem echten 0,73–0,63 und
>   0,76–0,66, aus dem unbewegten 0,02–0,03). In `latent_sleep.py` zwei neue Traum-Quellen: pred_near (von
>   einer Erinnerung ein Blick-Schritt mit |dx|, |dy| ≤ 2) und pred_far (zwei Schritte mit ≤ 5); die alten Quellen
>   rechnen bitgleich weiter. Lauf: dieselben 24 Episoden wie in Stufe 1, nur die neuen Quellen, nach
>   `results/latent_sleep_pred.jsonl`. Vorab gesehen (Probe flipx, Seed 5, Ziehung 0; W + S an Tag 1 / 4):
>   pred_near 0,58 / 0,79, pred_far 0,55 / 0,82 (mix 0,80 / 0,93, unlab 0,80 / 0,87).
>   **Vorhersage vor dem Lauf (2026-11-27):** (1) Träume des Prädiktors sind schlechter als Mischungen: pred_near
>   und pred_far an Tag 4 um ≥ 0,05 unter mix. (2) Vorhergesagte Latente wirken wie echte andere Blicke: pred_far
>   an Tag 4 innerhalb ± 0,05 von unlab. (3) Sie sind besser als Stichproben ohne Bezug zur Erinnerung: pred_near
>   an Tag 4 ≥ gauss + 0,05.

**Ergebnis.** W + S nach jeder Nacht, Mittel über dieselben 24 Episoden wie in Stufe 1:

| Quelle | Tag 1 | Tag 2 | Tag 3 | Tag 4 |
|---|---|---|---|---|
| pred_near (1 Schritt, ≤ 2) | 0,51 | 0,60 | 0,67 | 0,71 |
| pred_far (2 Schritte, ≤ 5) | 0,52 | 0,63 | 0,69 | 0,73 |
| *mix (Stufe 1)* | 0,64 | 0,87 | 0,92 | 0,93 |
| *unlab (Stufe 1)* | 0,66 | 0,74 | 0,79 | 0,82 |
| *gauss (Stufe 1)* | 0,48 | 0,57 | 0,63 | 0,67 |
| *rls_direct (Stufe 1)* | 0,65 | 0,89 | 0,94 | 0,96 |

Gepaart an Tag 4 (± Standardfehler): pred_near − mix −0,22 ± 0,02, pred_far − mix −0,19 ± 0,02 (je 0 von 24
positiv), pred_far − unlab −0,08 ± 0,01, pred_near − gauss +0,03 ± 0,01 (17 von 24). Je Gerät pred_far an Tag 4:
flipx 0,79, offx 0,72, rot90 0,63, strong 0,87, swap 0,62, weak 0,76.

**Vergleich mit der Vorhersage.** (1) Getroffen: beide um 0,19–0,22 unter mix. (2) Nicht getroffen: pred_far
liegt 0,08 unter unlab, nicht innerhalb ± 0,05. (3) Nicht getroffen: pred_near nur 0,03 über gauss. Bilanz:
1 von 3 getroffen.

**Schluss.** (a) **Der Prädiktor funktioniert als Weltmodell, aber noch nicht genau genug für Träume:** Einen
Schritt voraus trägt der vorhergesagte Latent die Lage des Würfels für den Kopf des Grundnetzes zu 0,56–0,58
(echter Latent 0,73–0,76), über mehrere Schritte weniger. Als Traum-Quelle liegt er unter echten
unbeschrifteten Blicken (0,73 gegen 0,82) und weit unter Mischungen von Erinnerungen (0,93). (b) Zwei Verluste
kommen zusammen: Vorhergesagte Latente zeigen andere Blicke, auf denen der wache Kopf häufiger falsch liegt
(wie bei unlab), und sie liegen zusätzlich neben den echten Latenten (Fehler des Prädiktors). (c) Gegen die
Erwartung sind kleine Schritte nicht besser als große (0,71 gegen 0,73): Der kleine Abstand zur Erinnerung hilft
nicht, wenn der Traum-Latent selbst ungenau ist. (d) **Was ein Prädiktor-Traum dem Mischen voraus hätte, ist
hier ungenutzt:** Er weiß, *wohin* der Blick gegangen ist. Die Beschriftung einer Erinnerung lässt sich
deshalb mit dem Schritt mitführen (Würfel vorher bei c, nach dem Schritt s bei etwa c − s), statt den
Traum vom wachen Kopf beschriften zu lassen. Das wäre ein Traum als vorgestellte Erfahrung mit bekannter Folge.
Nächste Schritte: diese mitgeführte Beschriftung prüfen; den Prädiktor verbessern (mehr Daten, Verlust über
mehrere Schritte).

**Belege.** `results/latent_pred.jsonl` (2 Zeilen), `results/latent_sleep_pred.jsonl` (24 Zeilen).

## 2026-11-27 — Phase F, mitgeführte Beschriftung: Prädiktor-Träume mit bekannter Folge des Blick-Schritts erreichen die Mischungen, und nach der ersten Nacht liegen sie deutlich über direktem Training auf den echten Beispielen

**Frage.** Taugen Prädiktor-Träume, wenn die Beschriftung der Erinnerung mit dem vorgestellten Blick-Schritt
mitgeführt wird, statt den Traum vom wachen Kopf beschriften zu lassen?

**Gemacht.** Commit vor diesem Eintrag; lokal mit 2 Prozessen (1 min, dieselben 24 Episoden). Behalten wurden
je Nacht im Mittel 974 (carry1) und 947 (carry2) von 1024 Träumen. Vorhersage vor dem Lauf (wörtlich aus
„Laufend / offen“):

> - Phase F, mitgeführte Beschriftung für Prädiktor-Träume (Auftrag Nutzer 2026-11-27). Neu (Commit nach diesem
>   Eintrag): Traum-Quellen carry1 / carry2 in `latent_sleep.py`: von einer Erinnerung 1 oder 2 Blick-Schritte
>   (|dx|, |dy| ≤ 5) durch den Prädiktor; die Beschriftung kommt nicht vom wachen Kopf, sondern wird mitgeführt:
>   Der rote Würfel der Erinnerung liegt in Zelle c (für die beschrifteten Bilder bekannt; `adapt.py` gibt sie
>   jetzt mit), nach den Schritten dort, wo ihn die Fovea-Geometrie vom neuen Blick aus sieht; Beschriftung =
>   Kalibrierung dieses Schritts; Träume, in denen der Würfel das Blickfeld verlässt, fallen weg (etwa 5–8 %).
>   Geprüft an 1000 Test-Szenen mit Kamerabild: die mitgeführte Zelle stimmt mit der wahren nach 1 / 2 Schritten
>   zu 0,98 / 0,98 überein. Die alten Quellen rechnen bitgleich weiter. Lauf: dieselben 24 Episoden, Quellen
>   carry1, carry2, nach `results/latent_sleep_carry.jsonl`. Vorab gesehen (Probe flipx, Seed 5, Ziehung 0; W + S
>   an Tag 1 / 4): carry1 0,78 / 0,93, carry2 0,63 / 0,72 (pred_far 0,55 / 0,82, mix 0,80 / 0,93).
>   **Vorhersage vor dem Lauf (2026-11-27):** (1) Die mitgeführte Beschriftung behebt das Problem der
>   Beschriftung: carry1 an Tag 4 ≥ pred_far + 0,10. (2) Mit einem Schritt erreichen Prädiktor-Träume die
>   Mischungen: carry1 an Tag 4 innerhalb ± 0,03 von mix. (3) Der Fehler des Prädiktors wächst mit den Schritten:
>   carry2 an Tag 4 um ≥ 0,10 unter carry1.

**Ergebnis.** W + S nach jeder Nacht, Mittel über 24 Episoden:

| Quelle | Tag 1 | Tag 2 | Tag 3 | Tag 4 |
|---|---|---|---|---|
| **carry1** (1 Schritt, Beschriftung mitgeführt) | **0,81** | 0,88 | 0,91 | 0,92 |
| carry2 (2 Schritte, mitgeführt) | 0,61 | 0,72 | 0,76 | 0,78 |
| *pred_far (Beschriftung vom wachen Kopf)* | 0,52 | 0,63 | 0,69 | 0,73 |
| *mix (Stufe 1)* | 0,64 | 0,87 | 0,92 | 0,93 |
| *rls_direct (Stufe 1)* | 0,65 | 0,89 | 0,94 | 0,96 |

Gepaart (± Standardfehler, Anteil positiv): carry1 − pred_far an Tag 4 +0,19 ± 0,02 (24 von 24); carry1 − mix
an Tag 4 −0,01 ± 0,01 (14 von 24), an Tag 1 +0,17 ± 0,02 (21 von 24); carry1 − rls_direct an Tag 4 −0,04 ± 0,01
(3 von 24), an Tag 1 **+0,16 ± 0,02 (21 von 24)**; carry2 − carry1 an Tag 4 −0,14 ± 0,01. Je Gerät carry1 an
Tag 4: flipx 0,92, offx 0,91, rot90 0,91, strong 0,95, swap 0,90, weak 0,94.

**Vergleich mit der Vorhersage.** (1) Getroffen: +0,19. (2) Getroffen: −0,01 (± 0,03). (3) Getroffen: −0,14.
Bilanz: 3 von 3 getroffen.

**Schluss.** (a) **Die Beschriftung war das Problem, nicht der Prädiktor allein:** Mit mitgeführter Beschriftung
steigen Prädiktor-Träume von 0,73 auf 0,92 und erreichen die Mischungen. (b) **Zum ersten Mal führt der Schlaf
über direktes Training hinaus, und zwar am Anfang:** Nach der ersten Nacht trägt S die Kalibrierung zu 0,81,
direktes Training auf den 64 echten Beispielen nur zu 0,65, ebenso das wache Modul und Mischungen. Der Traum
erzeugt aus 64 Erfahrungen etwa 1000 vorgestellte Erfahrungen mit bekannter Folge: wie sähe der Würfel aus,
wenn ich den Blick um s bewege, und wo läge er dann. Ab Tag 3 holt direktes Training mit mehr echten Beispielen
auf und liegt an Tag 4 knapp vorn (0,96 gegen 0,92). (c) Mit zwei vorgestellten Schritten wird es schlechter
(0,78): Der Fehler des Prädiktors wächst mit jedem Schritt; Träume sollen hier kurz bleiben. (d) **Einschränkung:**
Die Folge des Blick-Schritts für die Beschriftung kommt aus der bekannten Geometrie der Fovea (wo der Würfel nach
dem Schritt liegt), nicht aus einem gelernten Modell. Der Roboter kennt diese Geometrie seines eigenen Auges, in
der Biologie entspräche das einer Efferenzkopie; gelernt ist nur der Latent-Prädiktor. Die Zelle c des Würfels
ist nur für die beschrifteten Erinnerungen bekannt, nicht für beliebige Träume. (e) Für die Traum-Idee heißt
das: Ein Weltmodell im Latent-Space lohnt sich vor allem dann, wenn der Traum eine *Handlung mit bekannter
Folge* vorstellt; dann entsteht neue, richtig beschriftete Erfahrung. Ein Traum, der nur Eingaben erfindet und
den wachen Kopf fragt, übernimmt dessen Fehler.

**Belege.** `results/latent_sleep_carry.jsonl` (24 Zeilen).

## 2026-11-27 — Phase F, Prädiktor über mehrere Schritte: mit Rollout-Verlust und mehr Daten tragen auch Träume aus zwei vorgestellten Blick-Schritten; nach der ersten Nacht liegt S 0,18 über direktem Training

**Frage.** Lässt sich der Latent-Prädiktor so verbessern, dass auch längere Träume (mehrere vorgestellte
Blick-Schritte) die Kalibrierung tragen?

**Gemacht.** Commit vor diesem Eintrag; Prädiktor-Varianten lokal (je 2–4 min), Schlaf-Lauf lokal mit 2
Prozessen (2 min, dieselben 24 Episoden). Behalten je Nacht: 974 / 947 / 911 von 1024 Träumen (1 / 2 / 3
Schritte). Vorhersage und Entwicklung vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Phase F, Prädiktor über mehrere Schritte (Auftrag Nutzer 2026-11-27). Neu (Commit nach diesem Eintrag):
>   `latent_pred.py --loss roll` (der Prädiktor wird mit seinen eigenen Vorhersagen weitergefüttert wie im Traum,
>   Verlust über alle 4 Schritte, Gradient durch den ganzen Lauf), `--runs` (Läufe je Szene), `--tag`
>   (Varianten); `latent_sleep.py --pred-tag` und Quelle carry3. Entwicklung auf Startnetz 5 (Kopf liest den Würfel
>   aus dem vorhergesagten Latent nach 1 / 2 / 3 / 4 Schritten; `results/latent_pred.jsonl`): Ein-Schritt-Verlust
>   0,56 / 0,38 / 0,24 / 0,19; Rollout-Verlust 0,53 / 0,45 / 0,36 / 0,32; Rollout-Verlust mit doppelt so vielen
>   Läufen (8 je Szene, 128 000 Übergänge) 0,58 / 0,47 / 0,43 / 0,39 (echte Latente 0,73 / 0,73 / 0,69 / 0,63).
>   Gewählt: die letzte Variante (`_roll8`); Startnetz 6: 0,59 / 0,51 / 0,42 / 0,38 (alt 0,58 / 0,41 / 0,30 /
>   0,22). Lauf: dieselben 24 Episoden, Quellen carry1, carry2, carry3 mit `--pred-tag _roll8`, nach
>   `results/latent_sleep_carry8.jsonl`. Bezug alter Prädiktor: carry1 0,81 / 0,92, carry2 0,61 / 0,78 (Tag 1 / 4).
>   **Vorhersage vor dem Lauf (2026-11-27):** (1) Zwei vorgestellte Schritte tragen jetzt: carry2 an Tag 4 ≥ 0,86
>   (alt 0,78). (2) Ein Schritt bleibt gleich: carry1 an Tag 4 innerhalb ± 0,02 von 0,92. (3) Der Fehler wächst
>   weiter mit den Schritten: carry3 an Tag 4 um ≥ 0,03 unter carry2.

**Ergebnis.** W + S nach jeder Nacht, Mittel über 24 Episoden (alt: Prädiktor mit Ein-Schritt-Verlust, neu:
`_roll8`):

| Quelle | Prädiktor | Tag 1 | Tag 2 | Tag 3 | Tag 4 |
|---|---|---|---|---|---|
| carry1 (1 Schritt) | alt | 0,81 | 0,88 | 0,91 | 0,92 |
| | **neu** | **0,84** | 0,89 | 0,91 | 0,93 |
| carry2 (2 Schritte) | alt | 0,61 | 0,72 | 0,76 | 0,78 |
| | **neu** | 0,74 | 0,83 | 0,86 | **0,88** |
| carry3 (3 Schritte) | neu | 0,64 | 0,75 | 0,80 | 0,83 |
| *mix* | | 0,64 | 0,87 | 0,92 | 0,93 |
| *rls_direct* | | 0,65 | 0,89 | 0,94 | 0,96 |

Gepaart (± Standardfehler, Anteil positiv): carry2 neu − alt an Tag 4 +0,11 ± 0,01 (24 von 24); carry1 neu − alt
+0,01 ± 0,00; carry3 − carry2 −0,05 ± 0,01; carry1 neu − rls_direct an Tag 1 **+0,18 ± 0,02 (22 von 24)**, an
Tag 4 −0,03 ± 0,01; carry2 neu − rls_direct an Tag 1 +0,08 ± 0,03 (19 von 24).

**Vergleich mit der Vorhersage.** (1) Getroffen: carry2 0,88 (≥ 0,86). (2) Getroffen: carry1 0,93 (0,92 ± 0,02).
(3) Getroffen: carry3 0,05 unter carry2. Bilanz: 3 von 3 getroffen.

**Schluss.** (a) **Ein Prädiktor, der auf seinen eigenen Vorhersagen trainiert wird, trägt längere Träume:**
Der Rollout-Verlust (Fehler über den ganzen Lauf, der Prädiktor sieht seine eigenen Fehler) und doppelt so
viele Lauf-Daten heben die Lesbarkeit nach 4 Schritten von 0,19 auf 0,39 und Träume aus zwei Schritten von 0,78
auf 0,88. (b) Ein Schritt bleibt am besten und liegt nach der ersten Nacht 0,18 über direktem Training (0,84
gegen 0,65). (c) Der Fehler wächst weiter mit jedem Schritt (0,93 / 0,88 / 0,83 nach 1 / 2 / 3 Schritten);
nach 4 Schritten liest der Kopf den Würfel aus dem vorhergesagten Latent zu 0,39, aus dem echten zu 0,63. Die
Lücke zum echten Latent ist nach einem Schritt 0,15, nach vier 0,24. (d) Weitere Hebel (ungeprüft): mehr
Szenen (bisher 4000), ein Prädiktor, der nur den für den Kopf wichtigen Teil des Latents genau vorhersagt, oder
Träume, die nach jedem Schritt durch Mischung mit nahen Erinnerungen „geerdet“ werden.

**Belege.** `results/latent_pred.jsonl` (5 Zeilen: Ein-Schritt-Verlust Startnetze 5 / 6, Rollout-Verlust
Startnetz 5 mit 4 und 8 Läufen, Rollout-Verlust Startnetz 6 mit 8 Läufen), `results/latent_sleep_carry8.jsonl`
(24 Zeilen).

## 2026-11-27 — Korrektur: die „mitgeführte Beschriftung“ der beiden Einträge davor war eine Orakel-Beschriftung; der Vorteil über direktes Training ist nicht belegt

**Was falsch war.** In den Quellen carry1 / carry2 / carry3 (`latent_sleep.py`, Einträge „mitgeführte
Beschriftung“ und „Prädiktor über mehrere Schritte“) wurde die Zelle des Würfels nach dem vorgestellten
Blick-Schritt aus der Fovea-Geometrie berechnet, und darauf dann die *wahre* Kalibrier-Funktion der Aufgabe
angewendet (`DEVICES[device]`). Die Beschriftung eines Traums kam damit aus der Aufgabe selbst, die das
System erst lernen soll. Der Roboter kennt diese Funktion nicht; er kennt nur die Beschriftungen seiner 64
Erinnerungen des Tages. Bemerkt beim Entwurf des nächsten Versuchs (Folge der Handlung lernen), nicht durch
eine Kontrolle.

**Was davon gilt.** Gültig bleiben: der Bau und die Messung des Latent-Prädiktors (`results/latent_pred.jsonl`;
keine Beschriftung beteiligt), die Verbesserung durch den Rollout-Verlust, und die Aussage, dass Prädiktor-Latente
als Eingaben für S taugen, *wenn* ihre Beschriftung stimmt (carry1 0,93 an Tag 4, mit Orakel-Beschriftung). Nicht
gültig ist die Deutung „der Schlaf führt über direktes Training hinaus“ (0,84 gegen 0,65 nach der ersten Nacht):
S hatte dort etwa 1000 Beispiele mit Beschriftungen aus der wahren Aufgabe, direktes Training nur 64. Das ist
eine Obergrenze für Träume mit perfekter Beschriftung, kein Gewinn des Schlafs. Die Quellen bleiben im Code, als
Orakel-Kontrolle gekennzeichnet.

**Folge.** Legitim beschriftete Prädiktor-Träume brauchen drei Dinge, die das System selbst hat oder lernt:
(i) wo der Würfel in der Erinnerung liegt (der Kopf des Grundnetzes liest ihn), (ii) wohin er nach dem Schritt
wandert (Geometrie des eigenen Auges, oder aus Augenbewegungen gelernt), (iii) welche Beschriftung zu einer
Würfel-Lage gehört (aus den 64 beschrifteten Erinnerungen des Tages gelernt). Das prüft der nächste Versuch.

## 2026-11-27 — Phase F, Folge der Handlung gelernt: das gelernte Folge-Modell ist so gut wie die Geometrie des Auges; legitim beschriftete Träume liegen nach der ersten Nacht über direktem Training, aber echte unbeschriftete Bilder mit derselben Beschriftung sind besser, und der Vorteil kommt aus einer affinen Annahme, die bei einer Kalibrierung bricht

**Frage.** Lässt sich die Folge eines Blick-Schritts aus den eigenen Augenbewegungen lernen, und tragen
Prädiktor-Träume, deren Beschriftung das System selbst herleitet (ohne die wahre Kalibrier-Funktion)?

**Gemacht.** Commit vor diesem Eintrag; lokal mit 2 Prozessen (2 min, dieselben 24 Episoden). Vorhersage und
Entwicklung vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Phase F, Folge der Handlung lernen und legitim beschriftete Träume (Auftrag Nutzer 2026-11-27, nach der
>   Korrektur). Neu (Commit nach diesem Eintrag): `latent_pred.py conseq`: ein Folge-Modell (Zelle des roten
>   Würfels vorher, Blick-Schritt) → Zelle nachher, gelernt nur aus dem, was der Kopf des Grundnetzes vor und
>   nach den eigenen Augenbewegungen *liest* (keine Beschriftung, keine Geometrie); `latent_sleep.py` Quellen
>   learn1_lin (Prädiktor-Traum, ein Schritt; Beschriftung aus (i) gelesener Zelle der Erinnerung, (ii) gelernter
>   Folge, (iii) aus den 64 Erinnerungen des Tages gelernter Abbildung Zelle → Beschriftung, affin mit getrimmten
>   kleinsten Quadraten), geo1_lin (wie learn1_lin, (ii) aus der Geometrie des eigenen Auges) und unlab_lin
>   (Kontrolle ohne Vorstellung: unbeschriftete echte Bilder des Tages, beschriftet über (i) + (iii)).
>   Entwicklung (Startnetz 5, `results/latent_pred.jsonl`; Treffer der Zelle nach dem Schritt, wo der Würfel vor
>   und nach dem Schritt im Blickfeld liegt; Kopf liest den Würfel dort zu 0,80, im Zentrum ±4 zu 0,98, außen zu
>   0,74): Folge-Modell mit Zahlen-Eingaben, nur zentrale Lesungen: Zentrum 0,67 (Geometrie 0,91; c − s 0,57);
>   viermal mehr Daten 0,69; One-hot-Eingaben (Versatz jeder zweiten Hex-Zeile) 0,84; One-hot auf dem ganzen
>   Blickfeld (gewählt, `_all`) Zentrum 0,82, ganzes Feld aus gelesener Zelle 0,60 (Geometrie 0,73). Die affine
>   Abbildung brauchte Trimmen (ohne: 0,17 Treffer auf den eigenen Erinnerungen, weil Schritte bei −8 / 7
>   umwickeln); nächste Erinnerung statt affin (knn) war in Proben schlecht (0,14–0,38) und ist nicht im Lauf;
>   Träume nur im Zentrum ±5 halbierten die Abdeckung (Proben 0,13–0,57). Startnetz 6 entsprechend (Zentrum 0,85,
>   ganzes Feld 0,61). Lauf: 24 Episoden, Quellen learn1_lin, geo1_lin, unlab_lin, Prädiktor `_roll8`, nach
>   `results/latent_sleep_legit.jsonl`. Vorab gesehen (Probe Seed 5, Ziehung 0; W + S an Tag 1 / 4): flipx
>   learn1_lin 0,76 / 0,93, geo1_lin 0,79 / 0,91, unlab_lin 0,96 / 0,96; strong 0,87 / 0,96, 0,93 / 0,95, 0,99 / 0,96.
>   **Vorhersage vor dem Lauf (2026-11-27):** (1) Legitim beschriftete Prädiktor-Träume liegen nach der ersten
>   Nacht über direktem Training: learn1_lin an Tag 1 ≥ rls_direct an Tag 1 + 0,05 (0,65). (2) Gelernte Folge
>   und Geometrie sind gleichwertig: |learn1_lin − geo1_lin| an Tag 4 ≤ 0,03. (3) Ohne Vorstellung geht es
>   mindestens so gut: unlab_lin an Tag 4 ≥ learn1_lin an Tag 4; der Gewinn kommt dann aus der Zerlegung
>   (Wahrnehmung der Würfel-Lage + kleine gelernte Abbildung), nicht aus dem Träumen.

**Ergebnis.** W + S nach jeder Nacht, Mittel über 24 Episoden (letzte Spalte: ohne die 4 Episoden von weak):

| Quelle | Tag 1 | Tag 2 | Tag 3 | Tag 4 | Tag 1 / 4 ohne weak |
|---|---|---|---|---|---|
| learn1_lin (Prädiktor-Traum, gelernte Folge) | 0,72 | 0,77 | 0,80 | 0,81 | 0,83 / 0,92 |
| geo1_lin (Prädiktor-Traum, Geometrie) | 0,71 | 0,76 | 0,78 | 0,79 | 0,81 / 0,91 |
| unlab_lin (echte unbeschriftete Bilder, ohne Vorstellung) | 0,84 | 0,84 | 0,85 | 0,85 | 0,96 / 0,97 |
| *rls_direct (direktes Training)* | 0,65 | 0,89 | 0,94 | 0,96 | 0,65 / 0,96 |
| *mix (Stufe 1)* | 0,64 | 0,87 | 0,92 | 0,93 | 0,64 / 0,93 |
| *Orakel carry1 (Korrektur-Eintrag)* | 0,84 | 0,89 | 0,91 | 0,93 | |

Je Gerät Tag 1 / Tag 4 für learn1_lin: flipx 0,82 / 0,91, offx 0,83 / 0,93, rot90 0,81 / 0,91, strong 0,86 / 0,94,
swap 0,82 / 0,92, **weak 0,20 / 0,23** (geo1_lin und unlab_lin dort ebenso 0,19–0,23). Gepaart (± Standardfehler,
Anteil positiv): learn1_lin − rls_direct an Tag 1 +0,07 ± 0,05 (19 von 24), an Tag 4 −0,15 ± 0,06; learn1_lin −
geo1_lin an Tag 4 +0,01 ± 0,00 (17 von 24); unlab_lin − learn1_lin an Tag 1 +0,11 ± 0,01 (23 von 24), an Tag 4
+0,04 ± 0,01 (22 von 24).

**Vergleich mit der Vorhersage.** (1) Getroffen, knapp: learn1_lin an Tag 1 0,72 (≥ 0,70). (2) Getroffen: 0,01
Abstand zur Geometrie. (3) Getroffen: unlab_lin an Tag 4 0,04 über learn1_lin. Bilanz: 3 von 3 getroffen. Nicht
vorhergesagt: das Versagen auf weak.

**Schluss.** (a) **Die Folge der Handlung lässt sich lernen:** Das Folge-Modell, gelernt nur aus den eigenen
Lesungen vor und nach den Augenbewegungen, ist als Grundlage der Traum-Beschriftung so gut wie die bekannte
Geometrie (0,81 gegen 0,79), obwohl es für sich genommen weniger oft die genaue Zelle trifft (0,60 gegen 0,73
auf dem ganzen Feld). (b) **Legitim beschriftete Träume schlagen direktes Training nur am Anfang:** nach der
ersten Nacht 0,72 gegen 0,65 (ohne weak 0,83 gegen 0,65), an Tag 4 deutlich darunter (0,81 gegen 0,96; ohne weak
0,92 gegen 0,96). (c) **Der Gewinn am Anfang kommt nicht aus dem Träumen:** Dieselbe Beschriftung auf echten
unbeschrifteten Bildern des Tages ist besser (0,84 gegen 0,72; ohne weak 0,96 nach der ersten Nacht). Er kommt
aus der Zerlegung: Der Kopf des Grundnetzes liest die Lage des Würfels, und die Aufgabe wird als kleine Abbildung
Lage → Kommando aus den 64 Erinnerungen gelernt. (d) **Diese Abbildung ist hier affin, und das ist eine
Annahme:** Bei weak (doppelte Schrittweite, an den Rändern abgeschnitten) sind die meisten Erinnerungen
gesättigt, die affine Abbildung passt nicht, und alle drei Quellen fallen auf 0,20–0,23. Eine Abbildung über
die nächste Erinnerung (ohne Annahme) war in Proben schlecht. Die Zerlegung trägt also nur, wo die Annahme über
die Form der Aufgabe stimmt. (e) Gesamtbild zur Traum-Idee bis hier: Ein gelerntes Weltmodell im Latent-Space
und eine gelernte Folge der Handlung funktionieren; Träume daraus tragen eine Fähigkeit, wenn ihre Beschriftung
stimmt. Ein Vorteil des Träumens über echte unbeschriftete Erfahrung oder über direktes Training auf Dauer ist
auf dieser Aufgabe nicht gezeigt. Wo Träume nötig wären: wenn echte Erfahrung fehlt (Lagen, die der Roboter
noch nie gesehen hat) – das prüft dieser Aufbau nicht, weil die unbeschrifteten Bilder dieselbe Verteilung haben
wie der Test.

**Belege.** `results/latent_pred.jsonl` (Folge-Modelle: 2 Zeilen nur zentral, 2 Zeilen ganzes Feld),
`results/latent_sleep_legit.jsonl` (24 Zeilen).

## 2026-11-27 — Phase F, zurückgehaltene Lagen: Träume ersetzen fehlende Erfahrung – in der nie gesehenen Hälfte des Blickfelds 0,52 statt 0,03, wenn das Weltwissen aufgabenfrei über das ganze Feld gelernt ist und die Beschriftung sich übertragen lässt

**Frage.** Können Träume Erfahrung ersetzen, die fehlt: Lagen des Würfels, in denen der Roboter der Aufgabe nie
begegnet ist?

**Gemacht.** Commit vor diesem Eintrag; lokal mit 2 Prozessen (4 min, 24 Episoden). Vorhersage vor dem Lauf
(wörtlich aus „Laufend / offen“):

> - Phase F, Test mit zurückgehaltenen Lagen (Auftrag Nutzer 2026-11-27): Können Träume Erfahrung ersetzen, die
>   fehlt? Neu (Commit nach diesem Eintrag): `latent_sleep.py --holdout`: Der Roboter begegnet der Aufgabe nur mit
>   dem roten Würfel in der rechten Hälfte der Fovea (dx ≥ 0); die 64 beschrifteten und die unbeschrifteten Bilder
>   jedes Tages stammen von dort. Der Test wird geteilt in die gesehene Hälfte und die zurückgehaltene linke
>   (dx < 0). Das vorher und ohne Aufgabe gelernte Weltwissen (Encoder, Latent-Prädiktor `_roll8`, Folge-Modell
>   `_all`, aus Augenbewegungen über das ganze Feld) ist nicht beschränkt. Quellen: rls_direct, mix, unlab_lin
>   (ohne Vorstellung), learn1_lin und geo1_lin (Prädiktor-Träume, legitim beschriftet; ein vorgestellter
>   Blick-Schritt kann den Würfel in die linke Hälfte tragen), pred1 (Prädiktor-Träume, ein Schritt ≤ 5,
>   beschriftet vom wachen Kopf) und als Obergrenze unlab_all_lin (unbeschriftete echte Bilder aus dem ganzen Feld,
>   also echte Erfahrung der zurückgehaltenen Lagen). Ohne `--holdout` rechnen alle Quellen bitgleich weiter
>   (geprüft). Lauf: 24 Episoden, nach `results/latent_sleep_holdout.jsonl`. Vorab gesehen (Probe Seed 5, Ziehung
>   0, flipx / swap; zurückgehaltene Hälfte an Tag 4): rls_direct 0,04 / 0,04, mix 0,03 / 0,04, unlab_lin 0,01 /
>   0,02, learn1_lin 0,72 / 0,69, geo1_lin 0,71 / 0,69, pred1 0,00 / 0,02; gesehene Hälfte 0,90–0,99.
>   **Vorhersage vor dem Lauf (2026-11-27):** (1) Träume ersetzen fehlende Erfahrung: in der zurückgehaltenen Hälfte
>   an Tag 4 learn1_lin im Mittel ≥ 0,50, rls_direct, mix und unlab_lin je ≤ 0,10. (2) Vom wachen Kopf beschriftete
>   Träume helfen dort nicht: pred1 ≤ 0,10. (3) In der gesehenen Hälfte kostet es wenig: learn1_lin an Tag 4
>   höchstens 0,05 unter rls_direct. (4) Die Obergrenze aus echter Erfahrung liegt über den Träumen: unlab_all_lin
>   in der zurückgehaltenen Hälfte ≥ learn1_lin + 0,10. Bei weak versagen alle Quellen mit affiner Abbildung weiter.

**Ergebnis.** W + S, Mittel über 24 Episoden (rechts ohne die 4 Episoden von weak):

| Quelle | zurückgehalten Tag 1 / 4 | gesehen Tag 1 / 4 | zurückgehalten Tag 4 ohne weak | gesehen Tag 4 ohne weak |
|---|---|---|---|---|
| rls_direct (direktes Training) | 0,03 / 0,03 | 0,85 / 0,97 | 0,04 | 0,97 |
| mix | 0,03 / 0,03 | 0,83 / 0,95 | 0,03 | 0,95 |
| unlab_lin (ohne Vorstellung) | 0,05 / 0,03 | 0,85 / 0,86 | 0,03 | 0,98 |
| **learn1_lin** (Traum, gelernte Folge) | **0,42 / 0,52** | 0,73 / 0,81 | **0,62** | 0,93 |
| geo1_lin (Traum, Geometrie) | 0,44 / 0,53 | 0,72 / 0,79 | 0,64 | 0,91 |
| pred1 (Traum, vom wachen Kopf beschriftet) | 0,01 / 0,02 | 0,69 / 0,87 | 0,01 | 0,87 |
| *unlab_all_lin (Obergrenze: echte Erfahrung der Lagen)* | 0,74 / 0,74 | 0,85 / 0,85 | 0,87 | 0,98 |

Gepaart an Tag 4 (± Standardfehler, Anteil positiv): learn1_lin − rls_direct zurückgehalten +0,49 ± 0,05 (23 von
24), gesehen −0,16 ± 0,06 (0 von 24); unlab_all_lin − learn1_lin zurückgehalten +0,21 ± 0,03; learn1_lin −
geo1_lin −0,01 ± 0,00. Zurückgehalten an Tag 4 je Gerät (learn1_lin / Obergrenze unlab_all_lin): flipx 0,66 /
0,93, offx 0,61 / 0,99, rot90 0,64 / 0,91, strong 0,52 / 0,53, swap 0,67 / 0,99, weak 0,04 / 0,09.

**Vergleich mit der Vorhersage.** (1) Getroffen: learn1_lin 0,52 (≥ 0,50); rls_direct 0,03, mix 0,03, unlab_lin
0,03 (≤ 0,10). (2) Getroffen: pred1 0,02. (3) Nicht getroffen: gesehen 0,16 unter rls_direct (ohne weak 0,04).
(4) Getroffen: die Obergrenze liegt 0,21 darüber. Bilanz: 3 von 4 getroffen.

**Schluss.** (a) **Zum ersten Mal leisten Träume etwas, was weder direktes Training noch echte unbeschriftete
Erfahrung leistet:** In der Hälfte des Blickfelds, in der der Roboter der Aufgabe nie begegnet ist, kommen alle
Verfahren ohne Vorstellung auf 0,03; Träume, die den Würfel mit einem vorgestellten Blick-Schritt dorthin tragen,
auf 0,52 (ohne weak 0,62), etwa 70 % dessen, was echte unbeschriftete Erfahrung dieser Lagen bringen würde.
(b) **Was dafür nötig ist:** ein Weltwissen, das vorher und ohne Aufgabe über das ganze Feld gelernt wurde
(Latent-Prädiktor und Folge-Modell aus Augenbewegungen), und eine Beschriftung, die sich auf neue Lagen
übertragen lässt. Hier ist das die affine Abbildung Lage → Kommando; sie ist eine Annahme über die Form der
Aufgabe und versagt bei weak (0,04, auch die Obergrenze nur 0,09) und teilweise bei strong (0,52, Obergrenze
0,53). (c) **Vom wachen Kopf beschriftete Träume helfen nicht:** Er hat die zurückgehaltenen Lagen nie gelernt
und beschriftet sie falsch (0,02). Die Beschriftung muss aus Struktur kommen (Wahrnehmung der Lage + Folge der
Handlung + übertragbare Abbildung), nicht aus dem, was das wache Modul schon kann. (d) Der Preis in der
gesehenen Hälfte ist klein ohne weak (0,93 gegen 0,97), mit weak groß. (e) Gelernte Folge und Geometrie sind
wieder gleichwertig. (f) Für die Traum-Idee: Der Nutzen des Träumens liegt im Übertragen auf Situationen, die
noch nicht erlebt wurden; dort ist er hier deutlich. Offen: eine übertragbare Abbildung ohne die affine Annahme
(etwa gelernt über viele Aufgaben), und ob das live im Roboter trägt.

**Belege.** `results/latent_sleep_holdout.jsonl` (24 Zeilen).

## 2026-11-27 — Phase F, übertragbare Abbildung ohne affine Annahme: eine Hypothesen-Suche über eine Familie von Kalibrierungen hebt die Träume in der nie gesehenen Hälfte auf 0,71 (weak 0,86); ein über viele Aufgaben gelernter Ergänzer ist dafür noch zu schwach

**Frage.** Lässt sich die Abbildung Lage → Kommando ohne die affine Annahme so lernen, dass sie auf nie gesehene
Lagen überträgt, und was bringt das den Träumen?

**Gemacht.** Commit vor diesem Eintrag; Ergänzer lokal 45 min trainiert, Schlaf-Lauf lokal mit 2 Prozessen
(2 min, 24 Episoden). Vorhersage und Entwicklung vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Phase F, übertragbare Abbildung ohne affine Annahme (Auftrag Nutzer 2026-11-27). Neu (Commit nach diesem
>   Eintrag): `netresearch/label_map.py` mit zwei Wegen zur Abbildung Lage → Kommando aus den 64 Erinnerungen
>   (alle in der rechten Hälfte): (a) gelernt über viele Aufgaben: ein Tabellen-Ergänzer (Mengen-Encoder der
>   bekannten Zellen → Aufgaben-Kennung, Decoder Zelle + Kennung → Kommando), trainiert auf zufälligen
>   Kalibrierungen einer Familie (je Achse linear mit Versatz, Rundung, Begrenzung, Schritte umgewickelt;
>   Erinnerungen nur rechts, Verlust auf allen Zellen); die sechs Test-Geräte sind als Tabellen vom Training
>   ausgeschlossen; 4000 Schritte zu 256 frischen Aufgaben, lokal 45 min, Verlust noch fallend (1,10). Eine Variante
>   mit One-hot-Eingaben lernte in 600 Schritten langsamer (verworfen). (b) Hypothesen-Suche: je Achse die
>   Kalibrierung dieser Familie (36 860 verschiedene Tabellen), die zu den Erinnerungen passt (wenigste
>   Fehler, dann die einfachste); die Test-Geräte sind Mitglieder der Familie, die Suche kennt also die *Art* der
>   Aufgabe. Trefferquote der Tabelle in der zurückgehaltenen Hälfte bei richtig gelesenen Lagen (20 Ziehungen
>   der Erinnerungen; Ergänzer / Suche / affin): flipx 0,36 / 0,88 / 0,88, swap 0,37 / 1,00 / 1,00, rot90 0,34 /
>   0,88 / 0,88, strong 0,33 / 1,00 / 0,58, weak 0,41 / 1,00 / 0,03, offx 0,42 / 1,00 / 1,00 (flipx und rot90:
>   bei −8 wickelt der Schritt um, das kennt die Familie nicht). Quellen learn1_meta, learn1_fam, unlab_all_fam in
>   `latent_sleep.py`. Lauf: `--holdout`, 24 Episoden, Quellen learn1_fam, learn1_meta, unlab_all_fam, nach
>   `results/latent_sleep_holdout2.jsonl`; Bezug learn1_lin (zurückgehalten 0,52, weak 0,04). Vorab gesehen
>   (Probe Seed 5, Ziehung 0; zurückgehalten / gesehen an Tag 4): weak learn1_lin 0,00 / 0,16, learn1_fam 0,83 /
>   0,97, learn1_meta 0,39 / 0,58; flipx 0,72 / 0,93, 0,72 / 0,93, 0,35 / 0,46.
>   **Vorhersage vor dem Lauf (2026-11-27):** (1) Die Hypothesen-Suche behebt weak und strong: learn1_fam in der
>   zurückgehaltenen Hälfte an Tag 4 ≥ learn1_lin + 0,10 im Mittel, auf weak ≥ 0,60. (2) Der gelernte Ergänzer
>   ist noch zu schwach: learn1_meta zurückgehalten unter learn1_lin, aber über 0,10. (3) Auch in der gesehenen
>   Hälfte kostet der Ergänzer: learn1_meta gesehen ≤ 0,70.

**Ergebnis.** W + S mit zurückgehaltener linker Hälfte, Mittel über 24 Episoden:

| Quelle (Abbildung) | zurückgehalten Tag 1 / 4 | gesehen Tag 1 / 4 |
|---|---|---|
| *rls_direct (Bezug)* | 0,03 / 0,03 | 0,85 / 0,97 |
| learn1_lin (affin, Bezug) | 0,42 / 0,52 | 0,73 / 0,81 |
| **learn1_fam** (Hypothesen-Suche) | 0,57 / **0,71** | 0,85 / 0,94 |
| learn1_meta (gelernter Ergänzer) | 0,24 / 0,29 | 0,49 / 0,61 |
| *unlab_all_lin (Obergrenze, affin)* | 0,74 / 0,74 | 0,85 / 0,85 |
| *unlab_all_fam (Obergrenze, Suche)* | 0,96 / 0,97 | 0,98 / 0,98 |

Zurückgehalten an Tag 4 je Gerät (learn1_lin / learn1_fam / learn1_meta): flipx 0,66 / 0,66 / 0,28, offx 0,61 /
0,61 / 0,28, rot90 0,64 / 0,64 / 0,25, strong 0,52 / 0,84 / 0,28, swap 0,67 / 0,67 / 0,27, weak 0,04 / 0,86 / 0,38.
Gepaart (± Standardfehler): learn1_fam − learn1_lin zurückgehalten +0,19 ± 0,06 (gewonnen nur auf strong und
weak, sonst gleich); learn1_meta − learn1_lin −0,24 ± 0,06; learn1_fam − rls_direct gesehen −0,04 ± 0,01.

**Vergleich mit der Vorhersage.** (1) Getroffen: +0,19, weak 0,86. (2) Getroffen: learn1_meta 0,29 (unter
learn1_lin, über 0,10). (3) Getroffen: learn1_meta gesehen 0,61. Bilanz: 3 von 3 getroffen.

**Schluss.** (a) **Mit der Hypothesen-Suche tragen Träume die Kalibrierung in die nie gesehene Hälfte auf
allen sechs Geräten** (0,61–0,86, im Mittel 0,71; ohne Vorstellung 0,03); in der gesehenen Hälfte kostet es
0,04 gegenüber direktem Training. (b) **Aber die Suche kennt die Art der Aufgabe:** Die Familie (linear mit
Versatz, Rundung, Begrenzung) enthält die Test-Geräte. Das ist Vorwissen über Kalibrierungen, kein gelerntes
Wissen. (c) **Der über viele Aufgaben gelernte Ergänzer** (dieselbe Familie, Test-Geräte ausgeschlossen) ist
der eigentlich gesuchte Weg, aber nach 45 min Training noch schwach (Tabelle zurückgehalten 0,33–0,42; Träume
0,29). Er ist der einzige ohne affine Annahme, der auf weak etwas überträgt, wo die affine Abbildung versagt
(0,38 gegen 0,04). Ob er mit mehr Training die Suche erreicht, ist offen; der Verlust fiel bis zuletzt.
(d) Die Lücke zur Obergrenze bleibt der Prädiktor: Mit echten unbeschrifteten Bildern der zurückgehaltenen
Lagen und derselben Suche kämen 0,97 heraus, mit Prädiktor-Träumen 0,71. (e) Gesamtbild: Träume übertragen eine
Fähigkeit auf nie erlebte Lagen, wenn drei Dinge zusammenkommen: ein aufgabenfrei gelerntes Weltmodell (Latent
und Folge der Handlung), eine Wahrnehmung der aufgabenrelevanten Größe, und eine Abbildung, die sich
überträgt – letztere hier noch aus Vorwissen über die Art der Aufgabe.

**Belege.** `results/label_map.jsonl` (1 Zeile: Ergänzer nach 4000 Schritten mit Tabellen-Treffern je Gerät),
`results/latent_sleep_holdout2.jsonl` (24 Zeilen).

## 2026-11-27 — Phase F, genauerer Latent-Prädiktor: breiteres Netz und Kopf-Konsistenz heben die Träume in der nie gesehenen Hälfte von 0,71 auf 0,78; in der gesehenen Hälfte liegen sie jetzt fast bei direktem Training

**Frage.** Wie viel der Lücke zwischen Prädiktor-Träumen (0,71) und echter Erfahrung der zurückgehaltenen Lagen
(0,97) lässt sich durch einen genaueren Prädiktor schließen?

**Gemacht.** Commit vor diesem Eintrag; Prädiktor-Varianten lokal (je 6–15 min), Schlaf-Lauf lokal mit 2
Prozessen (1 min, 24 Episoden). Vorhersage und Entwicklung vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Phase F, genauerer Latent-Prädiktor (Auftrag Nutzer 2026-11-27). Neu (Commit nach diesem Eintrag):
>   `latent_pred.py --hid` (Breite), `--head-w` (Kopf-Konsistenz: der eingefrorene Kopf soll aus dem vorhergesagten
>   Latent dasselbe lesen wie aus dem echten, zusätzlicher Verlust auf seinen Ausgaben), `--scenes` (Training auf den
>   ersten n Szenen; Voreinstellung 4000, wie bisher); 12 000 Würfel-Szenen mit Kamerabild exportiert (dieselben
>   wie `gazemulti_train.npz`). Entwicklung auf Startnetz 5 (Kopf liest den Würfel aus dem vorhergesagten Latent
>   nach 1 / 2 / 3 / 4 Schritten; Bezug `_roll8` 0,58 / 0,47 / 0,43 / 0,39; `results/latent_pred.jsonl`): Breite 512
>   0,63 / 0,52 / 0,42 / 0,38; Kopf-Konsistenz 0,59 / 0,52 / 0,42 / 0,36; beides (`_h512hw1`, gewählt) 0,64 / 0,54 /
>   0,47 / 0,44; beides auf 12 000 Szenen mit 4 Läufen je Szene 0,61 / 0,52 / 0,42 / 0,38 (mehr Szenen helfen nicht).
>   Startnetz 6 mit `_h512hw1`: 0,60 / 0,48 / 0,45 / 0,41 (`_roll8` 0,59 / 0,51 / 0,42 / 0,38). Lauf: `--holdout`,
>   24 Episoden, Quelle learn1_fam mit `--pred-tag _h512hw1`, nach `results/latent_sleep_holdout3.jsonl`; Bezug
>   learn1_fam mit `_roll8`: zurückgehalten 0,71, gesehen 0,94. Vorab gesehen (Probe Seed 5, Ziehung 0,
>   zurückgehalten an Tag 4): flipx 0,79 (`_roll8` 0,72), weak 0,93 (0,83).
>   **Vorhersage vor dem Lauf (2026-11-27):** (1) Der genauere Prädiktor hebt die Träume in der zurückgehaltenen
>   Hälfte: learn1_fam an Tag 4 ≥ 0,74 (Bezug 0,71). (2) Der Gewinn liegt vor allem auf Startnetz 5 (dort ist der
>   Prädiktor deutlich besser geworden, auf 6 kaum): Gewinn auf 5 ≥ Gewinn auf 6 + 0,03. (3) Die gesehene Hälfte
>   bleibt: innerhalb ± 0,02 von 0,94.

**Ergebnis.** Quelle learn1_fam (Hypothesen-Suche als Abbildung), W + S, Mittel über 24 Episoden:

| Prädiktor | zurückgehalten Tag 1 / 2 / 3 / 4 | gesehen Tag 1 / 4 |
|---|---|---|
| `_roll8` (Bezug) | 0,57 / 0,66 / 0,68 / 0,71 | 0,85 / 0,94 |
| **`_h512hw1`** | **0,69 / 0,75 / 0,77 / 0,78** | **0,92 / 0,96** |
| *rls_direct (Bezug)* | 0,03 / 0,03 / 0,03 / 0,03 | 0,85 / 0,97 |
| *Obergrenze unlab_all_fam* | 0,96 / … / 0,97 | 0,98 / 0,98 |

Gewinn zurückgehalten an Tag 4 gepaart +0,07 ± 0,01 (23 von 24), Startnetz 5 +0,09, Startnetz 6 +0,04. Je Gerät
(`_roll8` → `_h512hw1`): flipx 0,66 → 0,75, offx 0,61 → 0,69, rot90 0,64 → 0,72, strong 0,84 → 0,87, swap 0,67 →
0,74, weak 0,86 → 0,90.

**Vergleich mit der Vorhersage.** (1) Getroffen: 0,78 (≥ 0,74). (2) Getroffen: Gewinn auf 5 um 0,04 größer als
auf 6. (3) Nicht getroffen: Die gesehene Hälfte bleibt nicht gleich, sie steigt (0,94 → 0,96). Bilanz: 2 von 3
getroffen.

**Schluss.** (a) Ein Viertel der Lücke zur echten Erfahrung ist geschlossen (0,71 → 0,78 von 0,97), auf allen sechs
Geräten. (b) Der genauere Prädiktor hilft auch dort, wo echte Erfahrung vorliegt: In der gesehenen Hälfte liegen
die Träume jetzt bei 0,96, direktes Training bei 0,97; nach der ersten Nacht 0,92 gegen 0,85. (c) Was half:
Breite und der Kopf-Konsistenz-Verlust zusammen; mehr Szenen halfen nicht. Die Lesbarkeit des vorhergesagten
Latents einen Schritt voraus (0,64 / 0,60) liegt noch klar unter der des echten (0,73 / 0,76): Der Prädiktor bleibt
der Engpass. (d) Weiterhin mit der Hypothesen-Suche, die die Art der Aufgabe kennt.

**Belege.** `results/latent_pred.jsonl` (+4 Zeilen: `_h512`, `_hw1`, `_h512hw1` auf Startnetz 5, `_h512hw1_12k`
auf 12 000 Szenen, `_h512hw1` Startnetz 6), `results/latent_sleep_holdout3.jsonl` (24 Zeilen).

## 2026-11-29 — Phase F, Wach-Regel per ES im Kreislauf geformt: Validierung 0,55 → 0,78; im Meta-Test auf xm0F klar über allem (0,85 gegen direktes Training 0,74), auf xmFF schlechter am Anfang und gleichauf an Tag 8; der Gewinn steckt vor allem in einer Wach-Regel, die nicht mehr zerfällt

**Frage.** Formt ES über den ganzen Wach-Schlaf-Kreislauf (Fitness = W + S nach 4 Nächten) eine Wach-Regel, mit der
der Kreislauf auf neuen Kopf-Aufgaben besser wird als mit der Phase-D-Regel `pos_map` und als direktes Training?

**Gemacht.** Commit vor dem Eintrag in „Laufend“; Job `20261127-121148-loop_w1` (Worker, 14 Prozesse, 600
Generationen, 51 h); Meta-Test Job `20261129-151222-loop_w1_meta` (12 Prozesse, 3 min, 24 Episoden: xmFF und xm0F,
Startnetze 5–6, je 6 Ziehungen). Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Phase F, Wach-Regel per ES im Kreislauf geformt (Auftrag Nutzer 2026-11-27, Weg 1). Neu (Commit nach
>   diesem Eintrag): `teacher.py run --fitness loop`; eine Fitness-Episode ist ein Kreislauf über 4 Tage
>   (`sleep.loop_fitness`: θ ist die Wach-Regel unter dem Überraschungs-Schalter je Update, rls_rf lernt im
>   Schlaf auf Träumen aus Erinnerungen, je Tag 64 neue Beispiele), Fitness = Mittel von W + S nach jeder der 4
>   Nächte. `loop_fitness` rechnet für `pos_map` dieselben Werte wie `sleep.py loop` (geprüft an einer Episode im
>   selben Prozess; zwischen einem und mehreren Threads weichen einzelne Episoden ab, wie in Phase D). Lauf
>   `loop_w1`: `--fitness loop --pos map --init pos_map --cases lib_xmA5 lib_xm33 --seeds 0 1 2`, layer_s@25k,
>   600 Generationen, σ 0,1, lr 0,05, Population 48, 8 Episoden, Worker mit 14 Prozessen (lokal 5,7 s je
>   Episode, also etwa 3 min je Generation, etwa 30 h). Nur Kopf-Aufgaben im Meta-Training, weil rls_rf im
>   Schlaf nur den Kopf tragen kann; ausgelassen für den Meta-Test: xmFF und xm0F (Aufgaben) und Startnetze 5–6.
>   Meta-Test danach: `sleep.py loop --rule loop_w1 --cases lib_xmFF lib_xm0F --learners rls_rf --gates surprise
>   --controls --cycles 8 --seeds 5 6 --draws 6`, verglichen mit demselben Lauf für `pos_map` (`results/sleep_ctl.jsonl`:
>   Kreislauf nach Tag 1 / 4 / 8 xmFF 0,49 / 0,68 / 0,75, xm0F 0,66 / 0,74 / 0,76; `rls_direct` 0,55 / 0,70 / 0,74
>   und 0,62 / 0,71 / 0,74; Wach-Updates je Tag 2–6).
>   **Vorhersage vor dem Lauf (2026-11-27):** (1) Die Validierung (Fitness auf xmA5 / xm33, Startnetze 0–2)
>   steigt um ≥ 0,05 gegenüber Generation 0. (2) ES macht den Kreislauf schneller, nicht höher: auf xmFF und xm0F
>   liegt das Mittel von W + S über die Tage 1–4 um ≥ 0,05 über `pos_map`, an Tag 8 aber höchstens 0,03 über
>   `rls_direct`. (3) Die neue Regel wacht mehr: Wach-Updates an den Tagen 2–4 im Mittel mindestens doppelt so
>   viele wie bei `pos_map`.

**Ergebnis.** ES: Validierung (xmA5 / xm33, Startnetze 0–2) Generation 0 0,55, 60 0,73, 120 0,75, 300 0,78, 600
0,78 (beste 0,79); ab etwa Generation 300 flach. Meta-Test, Mittel über je 12 Episoden (W + S ist der Wert nach der
Nacht; „nur wach“ = Wach-Regel ohne Schalter und ohne Schlaf):

| Aufgabe, Regel | W + S Tag 1 / 2 / 4 / 8 | Mittel Tag 1–4 | nur wach (ohne Schalter) Tag 8 | Wach-Updates Tag 2–4 |
|---|---|---|---|---|
| xmFF, `pos_map` | 0,49 / 0,60 / 0,68 / 0,75 | 0,60 | 0,18 | 3,1 |
| xmFF, **`loop_w1`** | 0,30 / 0,35 / 0,52 / 0,74 | 0,40 | 0,54 | 3,6 |
| xmFF, *rls_direct* | 0,55 / 0,62 / 0,70 / 0,74 | 0,64 | | |
| xm0F, `pos_map` | 0,66 / 0,71 / 0,74 / 0,76 | 0,71 | 0,22 | 2,6 |
| xm0F, **`loop_w1`** | **0,76 / 0,79 / 0,82 / 0,85** | **0,80** | **0,88** | 3,7 |
| xm0F, *rls_direct* | 0,62 / 0,64 / 0,71 / 0,74 | 0,66 | | |

Gepaart `loop_w1` − `pos_map` (Anteil positiv): xm0F Mittel Tag 1–4 +0,09 (12 von 12), Tag 8 +0,09 (12 von 12);
xmFF Mittel Tag 1–4 −0,20 (5 von 12; Startnetz 5 −0,28, 6 −0,12), Tag 8 −0,02 (5 von 12). `loop_w1` Tag 8 −
rls_direct: xm0F +0,11 ± 0,01 (12 von 12), xmFF −0,01 ± 0,03. Der wache Kopf an Tag 1 (vor der ersten Nacht): xm0F
0,84 (pos_map 0,72), xmFF 0,32 (pos_map 0,50); auf xmFF fordert der Schalter an Tag 1 im Mittel 13 Updates statt 6.
Nur wach an Tag 8 − rls_direct: xm0F +0,13 ± 0,01 (12 von 12).

**Vergleich mit der Vorhersage.** (1) Getroffen: +0,23. (2) Nicht getroffen, in beide Richtungen: auf xm0F ist der
Kreislauf schneller UND höher (Tag 8 0,11 über rls_direct), auf xmFF langsamer (−0,20). (3) Nicht getroffen:
Wach-Updates an den Tagen 2–4 3,6 / 3,7 gegen 3,1 / 2,6, nicht doppelt. Bilanz: 1 von 3 getroffen.

**Schluss.** (a) **ES im Kreislauf formt eine Regel, die nicht mehr zerfällt:** Ohne Schalter und Schlaf brach
`pos_map` über 8 Tage zusammen (0,18 / 0,22), `loop_w1` nicht (0,54 / 0,88). Auf xm0F schlägt diese Wach-Regel
allein direktes Training (0,88 gegen 0,74), besser als der Kreislauf mit ihr (0,85). Der Gewinn auf xm0F ist also
vor allem eine bessere Wach-Regel, nicht ein besserer Kreislauf; der Schalter kostet dort sogar 0,03. (b) **Auf
xmFF überträgt die Regel nicht:** Der wache Kopf beginnt schlechter (0,32 gegen 0,50), und S holt erst an Tag 8 auf.
Meta-Training war nur auf xmA5 / xm33; die Regel ist auf diese Art Aufgabe zugeschnitten, xm0F liegt ihr offenbar
näher als xmFF. (c) **Ein Vorteil des Kreislaufs über direktes Training ist damit nicht gezeigt**: Wo die Regel
überträgt, trägt sie es schon allein; wo nicht, ist der Kreislauf gleichauf. (d) Nächstes, wenn weiter: Meta-Training
auf mehr Kopf-Aufgaben (gegen die Spezialisierung) und die Kontrolle „nur wach mit Schalter, ohne Schlaf“, um den
Anteil des Schlafs zu messen.

**Belege.** `results/teacher.jsonl` (+601 Zeilen `loop_w1`), `results/sleep_loop_w1.jsonl` (24 Zeilen), Bezug
`results/sleep_ctl.jsonl`.

## 2026-11-29 — Phase F, gelernter Tabellen-Ergänzer länger trainiert: auf den nie gesehenen Test-Geräten 0,87 in der zurückgehaltenen Hälfte (vorher 0,33–0,42, Hypothesen-Suche 0,96); Träume damit 0,71, im Regelkreis gleichauf mit der Suche

**Frage.** Erreicht der über viele zufällige Kalibrierungen gelernte Ergänzer (ohne Wissen über die Test-Geräte) mit
längerem Training die Hypothesen-Suche, die die Art der Aufgabe kennt?

**Gemacht.** Commit 206af96; Job `20261129-160830-lm_long` (Worker, 8 Threads, 48 000 Schritte, 5,0 h). Träume damit
im Lauf von Stufe 2a (Eintrag unten, gleicher Tag). Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Phase F, gelernter Tabellen-Ergänzer länger trainiert (Auftrag Nutzer 2026-11-29). Neu (Commit nach diesem
>   Eintrag): `label_map.py train --tag --eval-every` (eigener Checkpoint `label_map<tag>.pt`, Lernkurve als Zeilen
>   `label_map_curve`), `--workers` = Torch-Threads; `latent_sleep.py` wählt den Ergänzer über die Umgebungsvariable
>   `NETRESEARCH_LABEL_MAP_TAG`. Lauf `lm_long`: dieselbe Architektur und Familie wie bisher (Test-Geräte
>   ausgeschlossen), 48 000 statt 4000 Schritte (Kosinus über die ganze Länge), Lernkurve alle 6000 Schritte, Worker
>   über Nacht. Danach lokal: Schlaf-Lauf `--holdout` mit learn1_meta und Prädiktor `_h512hw1`, verglichen mit
>   learn1_fam (0,78) und dem bisherigen Ergänzer. Bezug nach 4000 Schritten: Familien-Validierung zurückgehalten
>   0,26 / gesehen 0,47; Test-Geräte zurückgehalten 0,33–0,42; Träume learn1_meta zurückgehalten 0,29 (mit `_roll8`).
>   **Vorhersage vor dem Lauf (2026-11-29):** (1) Die Familien-Validierung der zurückgehaltenen Hälfte steigt auf
>   ≥ 0,50 und ist bei Schritt 48 000 noch nicht flach (letzter Abschnitt der Lernkurve + ≥ 0,02). (2) Auf den sechs
>   Test-Geräten erreicht der Ergänzer zurückgehalten im Mittel ≥ 0,55, bleibt aber unter der Hypothesen-Suche
>   (≥ 0,15 Abstand). (3) Träume mit dem neuen Ergänzer erreichen in der nie gesehenen Hälfte an Tag 4 ≥ 0,45, unter
>   learn1_fam (0,78).

**Ergebnis.** Lernkurve (Familien-Validierung zurückgehalten / gesehen): Schritt 6000 0,35 / 0,60, 12 000 0,42 /
0,68, 18 000 0,48 / 0,75, 24 000 0,52 / 0,79, 30 000 0,55 / 0,82, 36 000 0,56 / 0,83, 42 000 0,57 / 0,84, 48 000 0,57
/ 0,84. Test-Geräte, zurückgehalten (Ergänzer / Hypothesen-Suche / affin; 64 Erinnerungen in der rechten Hälfte):
flipx 0,85 / 0,88 / 0,88, swap 0,96 / 1,00 / 1,00, rot90 0,86 / 0,88 / 0,88, strong 0,73 / 1,00 / 0,58, weak 0,85 /
1,00 / 0,03, offx 0,96 / 1,00 / 1,00; Mittel 0,87 / 0,96 / 0,73 (nach 4000 Schritten 0,37). Gesehen 0,97. Träume
(`--holdout`, Prädiktor `_h512hw1`, 24 Episoden): learn1_meta zurückgehalten Tag 1 / 4 0,60 / 0,71, gesehen Tag 4
0,91; learn1_fam 0,69 / 0,78 und 0,96; gepaart learn1_meta − learn1_fam an Tag 4 −0,06 ± 0,02.

**Vergleich mit der Vorhersage.** (1) Nicht getroffen: ≥ 0,50 erreicht (0,57), aber zuletzt flach (+0,005 statt
≥ 0,02). (2) Nicht getroffen: ≥ 0,55 weit übertroffen (0,87), der Abstand zur Suche ist kleiner als vorhergesagt
(0,09 statt ≥ 0,15). (3) Getroffen: 0,71. Bilanz: 1 von 3 getroffen; ich habe den Ergänzer unterschätzt.

**Schluss.** (a) **Der allgemeine Weg trägt:** Ein über viele zufällige Kalibrierungen gelernter Ergänzer, der die
sechs Test-Geräte nie gesehen hat, ergänzt deren nie gesehene Hälfte zu 0,87, auf weak (0,85) dort, wo die affine
Abbildung versagt (0,03). (b) Die Test-Geräte sind leichter als die Familie im Mittel (0,87 gegen 0,57): Sie sind
einfache Mitglieder (eine Eingabe je Achse, wenig Versatz). (c) Die Lernkurve flacht ab; mehr Training allein bringt
wenig. (d) In den Träumen kostet er gegenüber der Suche 0,06 offline, im geschlossenen Regelkreis fast nichts
(0,95 gegen 0,96, Eintrag 2a). Damit ist die Einschränkung „die Suche kennt die Art der Aufgabe“ weitgehend
aufgehoben.

**Belege.** `results/label_map.jsonl` (+8 Zeilen: 7 `label_map_curve`, 1 `label_map` mit Tag `_long`),
`results/checkpoints/label_map_long.pt`, `results/latent_loop.jsonl` (learn1_meta). Nebenbei: `jobs fetch` ließ die
Abschlusszeile zuerst fallen (Duplikat-Schlüssel ohne `what`, `tag`, `steps`); Schlüssel erweitert, nachgeholt.

## 2026-11-29 — Phase F, Stufe 2a, geschlossener Blick-Regelkreis: Träume tragen den Blick in der nie gesehenen Hälfte nach 3 Schritten zu 0,96 an den Würfel (direktes Training 0,60, ohne Anpassung 0,34); der Regelkreis verzeiht Größen-Fehler, nicht Richtungs-Fehler, und das ändert, was der Einzelschritt vorhersagt

**Frage.** Trägt das, was Träume in die nie gesehene Hälfte bringen, auch im geschlossenen Regelkreis (der Blick
bewegt sich durch das Gerät, die Fovea wird neu abgetastet), und sagt die Einzelschritt-Genauigkeit offline das
Ergebnis voraus?

**Gemacht.** Commit f589108; lokal mit 2 Prozessen (24 Episoden, je 400 Testbilder, etwa 9 min). Vorhersage vor dem
Lauf (wörtlich aus „Laufend / offen“):

> - Phase F, Stufe 2a: geschlossener Blick-Regelkreis auf gespeicherten Kamerabildern (Auftrag Nutzer 2026-11-29,
>   Plan PLAN_TRAINER). Neu (Commit nach diesem Eintrag): `netresearch/latent_loop.py` (Gerät als Strecke: ein
>   Kommando bewegt den Blick um das kleinste d mit Gerät(d) = Kommando, sonst um das kleinste d mit dem nächsten
>   Gerät(d); 3 Schritte, Fovea je Schritt neu aus dem Kamerabild, nahe = höchstens eine Zelle vom roten Würfel,
>   Blick aus dem Bild beendet den Lauf), `latent_sleep.py --loop N` (nach dem letzten Tag steuert W + S bzw.
>   rls_direct den Blick auf N Testbildern; dazu Grundnetz ohne Anpassung und Orakel). Lauf: `--holdout --pred-tag
>   _h512hw1 --loop 400`, Quellen rls_direct, learn1_fam, learn1_meta (Ergänzer `_long`, über
>   `NETRESEARCH_LABEL_MAP_TAG`), unlab_all_fam; 6 Geräte, Startnetze 5–6, je 2 Ziehungen (24 Episoden), lokal.
>   Vorher gesehen (offengelegt): das Orakel (1,00 nach 3 Schritten, weak 0,95, strong 1,00; nach einem Schritt weak
>   0,50, strong 0,73) und eine Probe-Episode flipx / Startnetz 5 / Ziehung 0: learn1_fam zurückgehalten nach 1 / 2 /
>   3 Schritten 0,82 / 0,94 / 0,97 (Einzelschritt offline 0,79), rls_direct 0,05 / 0,13 / 0,30, Grundnetz ebenso
>   0,05 / 0,14 / 0,30; außerdem die Lernkurve des Ergänzers bis Schritt 42 000 (zurückgehalten 0,57).
>   **Vorhersage vor dem Lauf (2026-11-29):** (1) Der Regelkreis verstärkt: learn1_fam zurückgehalten nach 3
>   Schritten im Mittel ≥ 0,88 (Einzelschritt offline 0,78); rls_direct dort ≤ 0,35. (2) Die Einzelschritt-Genauigkeit
>   offline (zurückgehalten, Tag 4) sagt die Reihenfolge der vier Quellen im Regelkreis (zurückgehalten, nach 3
>   Schritten) richtig voraus. (3) In der gesehenen Hälfte erreichen alle vier Quellen nach 3 Schritten ≥ 0,95.
>   (4) Auf weak bleibt learn1_fam zurückgehalten nach 3 Schritten zwischen 0,80 und dem Orakel.

**Ergebnis.** Anteil nahe am roten Würfel nach 1 / 2 / 3 Schritten, Mittel über 24 Episoden (offline: Einzelschritt
an Tag 4):

| Quelle | zurückgehalten, Regelkreis | gesehen, Regelkreis | zurückgehalten offline | aus dem Bild |
|---|---|---|---|---|
| Grundnetz ohne Anpassung | 0,19 / 0,26 / 0,34 | 0,22 / 0,31 / 0,35 | | |
| rls_direct | 0,26 / 0,46 / 0,60 | 0,86 / 0,96 / 0,98 | 0,03 | 0,060 |
| **learn1_fam** (Traum, Hypothesen-Suche) | **0,76 / 0,92 / 0,96** | 0,86 / 0,96 / 0,98 | 0,78 | 0,002 |
| **learn1_meta** (Traum, gelernter Ergänzer) | **0,74 / 0,92 / 0,95** | 0,84 / 0,96 / 0,98 | 0,71 | 0,003 |
| *unlab_all_fam (Obergrenze)* | 0,85 / 0,98 / 0,99 | 0,87 / 0,97 / 0,99 | 0,97 | 0,000 |
| *Orakel* | 0,87 / 0,98 / 0,99 | 0,88 / 0,97 / 0,99 | | |

Zurückgehalten nach 3 Schritten je Gerät (Grundnetz / rls_direct / learn1_fam / learn1_meta; in Klammern
rls_direct offline): flipx 0,30 / 0,35 (0,06) / 0,95 / 0,94, swap 0,06 / 0,30 (0,05) / 0,97 / 0,95, rot90 0,00 /
0,24 (0,00) / 0,97 / 0,97, strong 0,17 / **0,97 (0,00)** / 0,97 / 0,96, weak 0,48 / 0,71 (0,01) / 0,93 / 0,94, offx
**1,00** / 1,00 (0,07) / 0,97 / 0,96. Gepaart learn1_fam Regelkreis − offline +0,18 (24 von 24); learn1_meta −
learn1_fam im Regelkreis −0,007 ± 0,003. Korrelation offline (zurückgehalten) mit Regelkreis über Quellen und
Episoden: nach 1 Schritt 0,76, nach 3 Schritten 0,69.

**Vergleich mit der Vorhersage.** (1) Nicht getroffen: learn1_fam 0,96 (≥ 0,88), aber rls_direct 0,60 statt
≤ 0,35. (2) Getroffen: Reihenfolge Obergrenze > Suche > Ergänzer > rls_direct in beiden Maßen. (3) Getroffen:
0,98 / 0,98 / 0,98 / 0,99. (4) Getroffen: weak 0,93. Bilanz: 3 von 4 getroffen. Die Probe-Episode (flipx) hatte
rls_direct 0,30 gezeigt; dass strong und offx im Regelkreis ohne Träume fast fehlerfrei werden, war nicht bekannt.

**Schluss.** (a) **Im Regelkreis tragen Träume in die nie gesehene Hälfte fast so weit wie echte Erfahrung**
(0,96 gegen Obergrenze 0,99 und Orakel 0,99); ohne Träume 0,60. Mit dem gelernten Ergänzer genauso (0,95). (b)
**Der Regelkreis verzeiht Größen-Fehler, nicht Richtungs-Fehler:** Bei strong und offx liegt rls_direct offline in
der zurückgehaltenen Hälfte bei 0,00 / 0,07, im Regelkreis bei 0,97 / 1,00 – ein zu kurzer oder um eine Zelle
versetzter Schritt wird vom nächsten korrigiert; offx braucht nicht einmal eine Anpassung (Grundnetz 1,00). Bei
flipx, swap, rot90 zeigt der falsche Schritt in die falsche Richtung, und nur die Träume helfen (0,95–0,97 gegen
0,24–0,35). (c) **Für die Vorhersage-Pipeline:** Die Einzelschritt-Genauigkeit sagt die Reihenfolge richtig, aber
die Größe des Vorteils falsch voraus; der echte Nutzen der Träume liegt auf den Geräten mit Richtungs-Fehlern.
Ein offline-Maß „Schritt verkleinert den Abstand“ wäre näher am Regelkreis. (d) Die Bedingung für 2b aus dem Plan
(2a zurückgehalten deutlich über rls_direct) ist erfüllt.

**Belege.** `results/latent_loop.jsonl` (24 Zeilen, je Quelle `loop` mit nahe nach 1–3 Schritten, dazu
`loop_base` und `loop_oracle`).

## 2026-11-29 — Phase F, Stufe 2b, live in MuJoCo: die im Schlaf aus Träumen gelernten Blick-Kalibrierungen bringen den Blick in frischen, live gerenderten Szenen in der nie erlebten Hälfte zu 0,93 an den Würfel (direktes Training 0,57); die Prüfung auf gespeicherten Bildern sagt das Live-Ergebnis fast genau voraus (Korrelation 0,997)

**Frage.** Tragen die Köpfe aus dem Wach-Schlaf-Kreislauf (Träume im Latent-Space, Aufgabe nur in der rechten Hälfte
erlebt) auch live im Simulator, mit frischen Szenen und einer Hand, die ins Bild fährt, und sagt Stufe 2a das voraus?

**Gemacht.** Commits aca1ac3 (NetResearch) und 7781800 (rdf_thalamus_sml); lokal, Policy-Server und Simulator je ein
Prozess, etwa 8 min. 300 frische Szenen (149 mit dem roten Würfel zu Beginn in der zurückgehaltenen Hälfte), Fovea
in allen 300 bitgleich zu `tasks/fovea.py`. Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Phase F, Stufe 2b: die Köpfe aus dem Wach-Schlaf-Kreislauf live in MuJoCo (Plan PLAN_TRAINER; Bedingung aus 2a
>   erfüllt). Neu (Commits nach diesem Eintrag): NetResearch `scripts/policy_server.py` Operationen `load_sleep`
>   (rechnet die Episode von `latent_sleep.py` für Gerät, Startnetz, Ziehung und Quelle nach und behält W + S nach der
>   letzten Nacht; `base` = Grundnetz, `oracle` = Gerät auf den wahren Schritt; dazu 2a für dasselbe Netz) und
>   `eye_step` (Kommando und Blickbewegung durch das Gerät als Strecke); `latent_sleep.episode(keep_nets=...)`.
>   rdf_thalamus_sml `src/pc_cvnn/netresearch_live_eye.py`: frische gazemulti-Szenen (eigene Saat 88000), live
>   gerendert, Fovea je Schritt neu (bitgleich zu `tasks/fovea.py`, im Lauf geprüft), 3 Schritte, Bedingungen
>   `static` (Arm steht), `away` (nach Schritt 1 Hand 5 cm über einer freien Stelle im Blickfeld), `near` (nach
>   Schritt 1 Hand 5 cm über dem dem roten nächsten Würfel). Lauf: 300 Szenen, 6 Geräte, Startnetze 5–6, Ziehung 0,
>   Quellen oracle, base, rls_direct, learn1_fam, learn1_meta (`_long`), Prädiktor `_h512hw1`, `--holdout`.
>   Vorher gesehen (offengelegt): Probe mit 10 Szenen, flipx, Startnetz 5: Orakel 1,00; learn1_fam zurückgehalten
>   nach 3 Schritten static 1,00, near 0,80 (2a desselben Netzes 0,96); Grundnetz 0,40; Fovea 10 von 10 bitgleich.
>   **Vorhersage vor dem Lauf (2026-11-29):** (1) `static`: learn1_fam zurückgehalten nach 3 Schritten im Mittel
>   ≥ 0,90 und höchstens 0,05 von 2a derselben Netze entfernt; rls_direct ≤ 0,70. (2) `away` kostet learn1_fam
>   zurückgehalten nach 3 Schritten höchstens 0,05 gegenüber `static`. (3) `near` kostet mehr: ≥ 0,05 gegenüber
>   `static`, bleibt aber über rls_direct unter `static`. (4) Die Reihenfolge der Quellen (zurückgehalten nach 3
>   Schritten) ist in 2a und live `static` dieselbe.

**Ergebnis.** Nahe am roten Würfel nach 1 / 2 / 3 Schritten, Mittel über 12 Netze (6 Geräte × Startnetze 5–6; Orakel
6), dazu 2a derselben Netze:

| Quelle | static zurückgehalten | static gesehen | 2a zurückgehalten | away zurückgehalten / gesehen nach 3 | near zurückgehalten / gesehen nach 3 |
|---|---|---|---|---|---|
| Grundnetz | 0,19 / 0,26 / 0,33 | 0,23 / 0,32 / 0,36 | 0,19 / 0,26 / 0,34 | 0,32 / 0,33 | 0,29 / 0,32 |
| rls_direct | 0,26 / 0,46 / 0,57 | 0,85 / 0,96 / 0,98 | 0,25 / 0,45 / 0,59 | 0,57 / 0,88 | 0,49 / 0,87 |
| **learn1_fam** | **0,75 / 0,90 / 0,93** | 0,85 / 0,96 / 0,98 | 0,76 / 0,92 / 0,95 | 0,92 / 0,90 | 0,81 / 0,88 |
| **learn1_meta** | **0,72 / 0,88 / 0,92** | 0,81 / 0,95 / 0,98 | 0,74 / 0,90 / 0,94 | 0,91 / 0,89 | 0,80 / 0,87 |
| *Orakel* | 0,87 / 0,98 / 0,99 | 0,87 / 0,96 / 0,98 | | 0,99 / 0,98 | 0,99 / 0,98 |

Zurückgehalten nach 3 Schritten, static, je Gerät (Grundnetz / rls_direct / learn1_fam / learn1_meta): flipx 0,29 /
0,24 / 0,94 / 0,92, swap 0,05 / 0,24 / 0,92 / 0,89, rot90 0,00 / 0,31 / 0,94 / 0,94, strong 0,19 / 0,98 / 0,95 /
0,94, weak 0,44 / 0,68 / 0,89 / 0,89, offx 1,00 / 1,00 / 0,93 / 0,94. Live − 2a (zurückgehalten nach 3, static):
learn1_fam −0,019 ± 0,004 (größte Abweichung 0,04), learn1_meta −0,020, rls_direct −0,014, Grundnetz −0,009;
Korrelation über 48 Netze 0,997. Gegenüber static (zurückgehalten / gesehen nach 3): away learn1_fam −0,01 / −0,09,
rls_direct −0,01 / −0,10; near learn1_fam −0,12 / −0,10, rls_direct −0,08 / −0,11.

**Vergleich mit der Vorhersage.** (1) Getroffen: 0,93, 0,02 unter 2a; rls_direct 0,57. (2) Getroffen: away −0,01.
(3) Getroffen: near −0,12, mit 0,81 über rls_direct static (0,57). (4) Getroffen: Grundnetz < rls_direct <
learn1_meta < learn1_fam in beiden. Bilanz: 4 von 4 getroffen.

**Schluss.** (a) **Die Traum-Kalibrierung trägt live:** In frischen, live gerenderten Szenen bringen die im Schlaf
gelernten Köpfe den Blick aus der nie erlebten Hälfte zu 0,93 / 0,92 an den Würfel (Orakel 0,99), direktes Training
zu 0,57, ohne Anpassung 0,33. Der Vorteil liegt wie in 2a auf den Geräten mit Richtungs-Fehlern (flipx, swap,
rot90: 0,89–0,94 gegen 0,24–0,31). (b) **Für die Vorhersage-Pipeline:** Der geschlossene Regelkreis auf
gespeicherten Bildern (2a) sagt das Live-Ergebnis bis auf 0,02 voraus; die frischen Szenen kosten fast nichts. Der
Einzelschritt offline sagte nur die Reihenfolge voraus (Eintrag 2a). (c) **Eine Hand im Bild stört alle Netze
gleich, nicht die Träume besonders:** Neben dem Ziel kostet sie 0,08–0,12, auch rls_direct; das ist eine Grenze
der eingefrorenen Wahrnehmung, nicht des Schlafs. Ungeklärt: Eine Hand an freier Stelle kostet die gesehene Hälfte
0,09, die zurückgehaltene kaum (bei allen Netzen, beim Orakel nicht). (d) Stufe 2c (Tage live) würde nach (b) wenig
Neues bringen: Die Erinnerungen wären wieder Bilder desselben Simulators, und 2a sagt live genau voraus.

**Belege.** `results/robot_live_eye.jsonl` (162 Zeilen: je Netz und Bedingung, mit `loop2a` derselben Netze und
Einzelschritt offline).

## 2026-11-29 — Vorhersage-Pipeline, Blick-Regelkreis: „Schritt verkleinert den Abstand“ sagt den Regelkreis nach 3 Schritten besser voraus als der exakte Einzelschritt (Korrelation 0,87 gegen 0,69), aber nicht genau; was fehlt, ist das Zusammenspiel der Schritte

**Frage.** Gibt es ein Maß auf einzelnen Bildern, das den geschlossenen Regelkreis (und damit nach 2b auch live)
vorhersagt, ohne ihn zu rechnen?

**Gemacht.** Commit vor dem Lauf (in „Laufend“); lokal mit 2 Prozessen, derselbe Lauf wie 2a (24 Episoden, 9 min;
der Regelkreis kommt bitgleich wieder heraus). Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Phase F, Vorhersage-Pipeline: ein offline-Maß näher am Regelkreis (aus Eintrag 2a, Schluss c). Neu (Commit nach
>   diesem Eintrag): `latent_sleep.step_metrics` auf den einzelnen Testbildern der Episode: das Kommando bewegt den
>   Blick durch das Gerät als Strecke, die Zelle des Würfels danach aus der Fovea-Geometrie; `near1` = danach
>   höchstens eine Zelle entfernt, `closer` = near1 oder der größte Zellen-Abstand schrumpft. Mit `--loop` für alle
>   Quellen und das Grundnetz. Lauf: derselbe wie 2a (24 Episoden, Quellen rls_direct, learn1_fam, learn1_meta,
>   unlab_all_fam, `--loop 400`), Ausgabe `results/latent_loop2.jsonl`.
>   Vorher gesehen (offengelegt): Probe strong / Startnetz 5 / rls_direct: zurückgehalten near1 0,14, closer 0,43,
>   exakter Einzelschritt 0,00, Regelkreis nach 1 / 2 / 3 Schritten 0,10 / 0,77 / 0,92 – der erste Schritt bringt den
>   Würfel offenbar oft in die gesehene Hälfte, wo der Kopf ihn kann.
>   **Vorhersage vor dem Lauf (2026-11-29):** (1) near1 (zurückgehalten) sagt den Regelkreis nach 1 Schritt voraus:
>   Korrelation über Quellen und Episoden ≥ 0,95. (2) closer sagt den Regelkreis nach 3 Schritten besser voraus als
>   der exakte Einzelschritt (dort 0,69), aber nicht gut: Korrelation zwischen 0,69 und 0,90. (3) Auf strong und weak
>   liegt rls_direct im Regelkreis nach 3 Schritten deutlich über closer (≥ 0,20), weil der erste Schritt den Würfel
>   in die gesehene Hälfte bringt.

**Ergebnis.** Zurückgehaltene Hälfte, Mittel über 24 Episoden:

| Quelle | exakter Einzelschritt | near1 | closer | Regelkreis nach 1 / 3 Schritten |
|---|---|---|---|---|
| Grundnetz | | 0,19 | 0,50 | 0,19 / 0,34 |
| rls_direct | 0,03 | 0,25 | 0,55 | 0,26 / 0,60 |
| learn1_fam | 0,78 | 0,75 | 0,95 | 0,76 / 0,96 |
| learn1_meta | 0,71 | 0,73 | 0,94 | 0,74 / 0,95 |
| unlab_all_fam | 0,97 | 0,84 | 1,00 | 0,85 / 0,99 |

Korrelation über Quellen und Episoden (ohne Grundnetz, 96 Punkte; mit Grundnetz 120): exakter Einzelschritt mit
Regelkreis nach 1 Schritt 0,76, nach 3 Schritten 0,69; near1 nach 1 Schritt 0,997 (mit Grundnetz), nach 3
Schritten 0,77; closer nach 3 Schritten 0,87 (mit Grundnetz 0,88, mittlere Abweichung 0,085). rls_direct je Gerät,
closer / Regelkreis nach 3: flipx 0,29 / 0,35, swap 0,49 / 0,30, rot90 0,09 / 0,24, strong 0,49 / 0,97, weak 0,93 /
0,71, offx 1,00 / 1,00.

**Vergleich mit der Vorhersage.** (1) Getroffen: 0,997. (2) Getroffen: 0,87 bzw. 0,88. (3) Nicht getroffen: auf
strong liegt der Regelkreis 0,48 über closer, auf weak aber 0,22 darunter. Bilanz: 2 von 3 getroffen.

**Schluss.** (a) Ein Schritt auf einem gespeicherten Bild, durch das Gerät als Strecke bewegt, sagt den ersten
Schritt im Regelkreis genau voraus (near1, 0,997): Das Offline-Maß war nicht falsch, es maß nur das Falsche (exakte
Zelle statt Wirkung). (b) Für mehrere Schritte reicht kein Einzelbild-Maß: closer überschätzt weak (Schritte, die
den Abstand verkleinern, aber nach dem Sättigen nicht weiterkommen) und unterschätzt strong (ein erster Schritt,
der den Würfel in die gesehene Hälfte trägt, wo der Kopf ihn kann). (c) Für die Pipeline heißt das: Der Regelkreis
auf gespeicherten Bildern (2a, Minuten) ist das richtige Prüfmaß, weil er live bis auf 0,02 trifft; Einzelbild-Maße
taugen als Vorsieb (near1 für den ersten Schritt, closer für die grobe Reihenfolge).

**Belege.** `results/latent_loop2.jsonl` (24 Zeilen, mit `near1_*`, `closer_*` je Quelle und `base_*`).

## 2026-11-29 — KORREKTUR zum Eintrag „Wach-Regel per ES im Kreislauf geformt“ (gleicher Tag): die Kontrolle `wake_only` lernt MIT Überraschungs-Schalter; der Schlaf trägt auf xmFF +0,20, auf xm0F kostet er 0,03

**Was falsch war.** Im Eintrag zu `loop_w1` habe ich `wake_only` als „Wach-Regel ohne Schalter und ohne Schlaf“
beschrieben, daraus geschlossen, „der Schalter kostet dort sogar 0,03“, und als offen notiert: „die Kontrolle ‚nur
wach mit Schalter, ohne Schlaf‘“. Laut `sleep.py` (`loop_episode`, `wake_step`) lernt `wake_only` aber mit
demselben Schalter wie der Kreislauf (`--gates surprise`); es hat keinen Schlaf, und F bleibt über alle Tage
erhalten statt nachts gelöscht zu werden. Die Zahl der Wach-Updates von `wake_only` (meist alle 20 je Tag) kommt
daher, dass mehr als 10 % der Beispiele falsch bleiben, nicht von einem fehlenden Schalter. Bemerkt beim Lesen des
Codes für die nächste Kontrolle.

**Richtig gelesen** (Zahlen unverändert, `results/sleep_loop_w1.jsonl`, Tag 8): `wake_only` IST die Kontrolle „wach
mit Schalter, ohne Schlaf“. xm0F: Kreislauf 0,85, `wake_only` 0,88 – der Schlaf kostet 0,03, der ganze Gewinn liegt
in der Wach-Regel. xmFF: Kreislauf 0,74, `wake_only` 0,54 – der Schlaf trägt +0,20. Mit `pos_map` zerfiel
`wake_only` auch mit Schalter (0,18 / 0,22), mit `loop_w1` nicht. Die Schlüsse (a) „die neue Regel zerfällt nicht
mehr“ und (c) „ein Vorteil des Kreislaufs über direktes Training ist nicht gezeigt“ bleiben; (a) ist zu lesen als
„zerfällt auch ohne Schlaf nicht mehr“. Die offene Kontrolle ist erledigt; offen bleibt das Meta-Training auf mehr
Kopf-Aufgaben.

## 2026-11-29 — Capture-Go mit Cursor, erste Leiter-Messung: die Netze verlieren selten, aber bleiben mit dem Cursor hängen (22–81 % der Partien enden durch Zeitüberschreitung); die Leiter ist dadurch umgedreht

**Frage.** Lernen die Netze 5 × 5 Capture-Go mit Cursor-Zügen per DAgger, und ist die Leiter nach Gegnerstärke
gestuft?

**Gemacht.** Commit 155125a; Job `20261129-215800-cg_ladder` (Worker, 12 Prozesse, 32 min). Danach lokal eine
Diagnose der Checkpoints (64 Partien je Netz, Seed 999 wie die Auswertung). Vorhersage vor dem Lauf (wörtlich aus
„Laufend / offen“):

> - Capture-Go, erste Leiter-Messung (Auftrag Nutzer 2026-11-29). Neu (Commit nach diesem Eintrag):
>   `netresearch/tasks/games/capturego.py`, 5 × 5, erster Fang gewinnt, Selbstmord verboten, ohne legalen Zug
>   verloren, volles Brett unentschieden; Züge über einen Cursor (links / rechts / hoch / runter, fire setzt; keine
>   Änderung am Rahmenwerk); Experte Alpha-Beta Tiefe 3 auf Bitbrettern (Fang an jedem Knoten geprüft), läuft den
>   Cursor zum Ziel. Drei Sprossen nach Gegner: `capturego_rand` (zufällig, nimmt Fänge), `capturego` (Tiefe 1, 20 %
>   zufällig), `capturego_hard` (Tiefe 2, 5 % zufällig). Grundlinien (32 Partien, Rendite): zufällig −0,50 / −1,00 /
>   −0,88, Experte 1,00 / 1,00 / 0,50 (in 100 Partien: Experte gewinnt 100 % / 99 % / 67 %). Lauf (Worker): mlp,
>   cnn, gru, vit, layer_s, hier_s auf den drei Sprossen, Startnetze 0–1, 1500 Updates (Standard der Spiele), DAgger.
>   Vorher gesehen (offengelegt): cnn auf `capturego_rand` nach 200 Updates Score 0,35.
>   **Vorhersage vor dem Lauf (2026-11-29):** (1) Die Leiter ist gestuft: das beste Netz erreicht auf
>   `capturego_rand` ≥ 0,70 (Score, 0 = zufällig, 1 = Experte), auf `capturego` mindestens 0,20 weniger, auf
>   `capturego_hard` ≤ 0,40. (2) cnn liegt auf allen drei Sprossen über mlp (räumliche Muster: Gruppen, Freiheiten).
>   (3) Kein Netz erreicht auf `capturego` den Experten (alle ≤ 0,80).

**Ergebnis.** Score (0 = zufällig, 1 = Experte), Mittel über Startnetze 0–1:

| Netz | `capturego_rand` | `capturego` | `capturego_hard` |
|---|---|---|---|
| mlp | 0,41 | 0,72 | 0,81 |
| cnn | 0,60 | 0,81 | 0,91 |
| gru | 0,49 | 0,66 | 0,77 |
| vit | 0,57 | 0,71 | 0,82 |
| layer_s | 0,65 | 0,87 | 0,84 |
| hier_s | 0,61 | 0,78 | 0,88 |

Diagnose (Startnetz 0; Sieg / Niederlage / Zeitüberschreitung, ungültige Setz-Versuche, Übereinstimmung mit dem
Experten je Schritt): `capturego_rand` cnn 0,52 / 0,06 / 0,42, 0 %, 0,50; layer_s 0,50 / 0,11 / 0,39, 41 %, 0,44; mlp
0,14 / 0,05 / 0,81, 86 %, 0,47. `capturego` cnn 0,66 / 0,08 / 0,27; layer_s 0,77 / 0,02 / 0,22; mlp 0,36 / 0,05 /
0,59. `capturego_hard` cnn 0,56 / 0,36 / 0,08; layer_s 0,48 / 0,34 / 0,17; mlp 0,44 / 0,38 / 0,19. Mittlere
Partielänge (Schritte) auf `capturego_rand` 167–327, auf `capturego_hard` 48–88.

**Vergleich mit der Vorhersage.** (1) Nicht getroffen: Die Leiter ist umgedreht (bestes Netz 0,65 / 0,87 / 0,91).
(2) Getroffen: cnn über mlp auf allen drei. (3) Nicht getroffen: layer_s 0,87 und cnn 0,81 auf `capturego`.
Bilanz: 1 von 3 getroffen.

**Schluss.** (a) **Die Netze spielen nicht schlecht, sie bleiben mit dem Cursor hängen:** Niederlagen sind selten
(2–11 % gegen die schwachen Gegner), aber bis zu 81 % der Partien laufen in die Zeitgrenze, weil der Cursor
pendelt oder auf besetzte Felder gesetzt wird; die Übereinstimmung mit dem Experten je Schritt liegt nur bei 0,44–0,68.
(b) **Daraus folgt die umgedrehte Leiter:** Gegen einen schwachen Gegner dauern Partien lange, und jede Runde ist
eine neue Gelegenheit zum Hängenbleiben; der starke Gegner beendet Partien schnell. Der Score misst hier vor allem
die Cursor-Führung, nicht das Spiel. (c) Für Phase F taugt diese Form so nicht als Prüfstand: Ein gelerntes
Bewertungs-Netz soll Spielzüge bewerten, nicht Cursor-Wege. Nächster Schritt (Vorschlag Nutzer): die Stellen
nummerieren und die Stelle direkt ausgeben, als eigene Sprosse neben dem Cursor; der Unterschied zeigt, was der
Cursor kostet. Die Cursor-Form bleibt als Verbindung zum Roboter (Hand-Auge-Führung) in der Leiter.

**Belege.** `results/capturego.jsonl` (36 Zeilen); Diagnose mit den Checkpoints des Jobs (Freigabe).

## 2026-11-29 — Capture-Go mit nummerierten Stellen: die Netze spielen fast wie der Experte (Score 0,88 / 0,96 / 0,95 gegen 0,56 / 0,76 / 0,84 mit Cursor), Hängenbleiben verschwindet; gegen den mittleren Gegner sind die Partien aber kurz und gleichförmig

**Frage.** Was kostet der Cursor? Lernen die Netze das Spiel, wenn sie die Stelle direkt nennen?

**Gemacht.** Commit 3c0cc80; Job `20261129-223357-cg_num` (Worker, 12 Prozesse, 35 min); Diagnose wie beim Cursor
(64 Partien je Netz, Startnetz 0). Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Capture-Go mit nummerierten Stellen (Vorschlag Nutzer 2026-11-29). Neu (Commit nach diesem Eintrag):
>   `CaptureGoNum*` in `capturego.py`: ein Zug je Schritt, die Stelle direkt als eine von 25 Aktionen in den
>   Symbol-Slots 26–50 (Softmax), kein Cursor im Bild, gleiche Regeln, Gegner und Suche; Partie höchstens 100
>   Schritte. Rahmenwerk: `_game_task(role="symbol")`, `ControlLearner.label_map` über alle 64 Slots (für die
>   bisherigen Spiele bitgleich). Sprossen `capturego_num_rand`, `capturego_num`, `capturego_num_hard`; Grundlinien
>   zufällig −0,69 / −1,00 / −1,00, Experte 1,00 / 1,00 / 0,50. Lauf (Worker): dieselben 6 Netze, Startnetze 0–1,
>   1500 Updates, danach dieselbe Diagnose (Sieg / Niederlage / Zeitüberschreitung) für cnn, layer_s, mlp.
>   Vorher gesehen (offengelegt): cnn auf `capturego_num_rand` nach 200 Updates Score 0,63 (mit Cursor 0,35).
>   **Vorhersage vor dem Lauf (2026-11-29):** (1) Die Stellen-Nummer schlägt den Cursor: im Mittel über die 6 Netze
>   auf jeder Sprosse höher, auf der Zufalls-Sprosse um ≥ 0,20. (2) Hängenbleiben verschwindet fast: Zeitüberschreitungen
>   in der Diagnose ≤ 5 % bei cnn und layer_s. (3) Jetzt ist die Leiter gestuft: Die Rendite des besten Netzes fällt von
>   `capturego_num_rand` über `capturego_num` zu `capturego_num_hard`.

**Ergebnis.** Score, Mittel über Startnetze 0–1 (in Klammern derselbe Gegner mit Cursor):

| Netz | `_num_rand` | `_num` | `_num_hard` |
|---|---|---|---|
| mlp | 0,82 (0,41) | 0,95 (0,72) | 0,94 (0,81) |
| cnn | 0,87 (0,60) | 0,97 (0,81) | 0,96 (0,91) |
| gru | 0,82 (0,49) | 0,95 (0,66) | 0,94 (0,77) |
| vit | 0,84 (0,57) | 0,94 (0,71) | 0,95 (0,82) |
| layer_s | 0,93 (0,65) | 0,98 (0,87) | 0,96 (0,84) |
| hier_s | 0,96 (0,61) | 0,97 (0,78) | 0,96 (0,88) |
| Mittel | 0,88 (0,56) | 0,96 (0,76) | 0,95 (0,84) |

Rendite des besten Netzes 0,94 / 0,97 / 0,44 (Experte 1,00 / 1,00 / 0,50). Diagnose (Sieg / Niederlage /
Zeitüberschreitung, ungültige Züge, Übereinstimmung mit dem Experten, Partielänge in eigenen Zügen):
`_num_rand` cnn 0,89 / 0,09 / 0,02, 21 %, 0,68, 7; layer_s 0,92 / 0,06 / 0,02, 21 %, 0,67, 7; mlp 0,84 / 0,09 / 0,06,
52 %, 0,38, 11. `_num` cnn 0,97 / 0,03 / 0, 0 %, 0,97, 8; layer_s 0,98 / 0,02; mlp 0,98 / 0,02. `_num_hard` cnn 0,61 /
0,39, layer_s 0,64 / 0,36, mlp 0,62 / 0,38 (Experte 0,67 / 0,33), je 0 % ungültig, Übereinstimmung 0,98–0,99.

**Vergleich mit der Vorhersage.** (1) Getroffen: höher auf jeder Sprosse, auf der Zufalls-Sprosse um 0,32. (2)
Getroffen: 2 % / 0 % / 0 %. (3) Nicht getroffen: Die Rendite fällt nicht von der Zufalls- zur mittleren Sprosse
(0,94 / 0,97 / 0,44). Bilanz: 2 von 3 getroffen.

**Schluss.** (a) **Der Cursor kostete den größten Teil:** Mit direkt genannter Stelle spielen alle sechs Netze nach
1500 Updates fast wie der Experte. (b) **Gegen die Suchgegner ist das Spiel für die Netze fast gelöst, weil es
gleichförmig ist:** Partien dauern 6–8 eigene Züge, die Übereinstimmung mit dem Experten liegt bei 0,97–0,99 – die
deterministischen Gegner führen immer wieder in dieselben Stellungen. Gegen den zufälligen Gegner sind die
Stellungen vielfältig, und dort bleiben 21 % ungültige Züge und 0,68 Übereinstimmung: Das ist die Sprosse, auf der
noch etwas zu lernen ist. (c) **Für den Plan G0–G4:** Die Leitfrage braucht Vielfalt und Lücken; also die
Zufalls-Sprosse und Gegner mit mehr Zufall (oder zufällige Eröffnungszüge) als Hauptprüfstand, die Suchgegner als
Bezug. Ein natürliches Gegenstück zu den zurückgehaltenen Lagen: Training gegen einen deterministischen Gegner
(gleichförmige Stellungen), Test gegen einen zufälligeren (nie gesehene Stellungen).

**Belege.** `results/capturego.jsonl` (+36 Zeilen `capturego_num*`).

## 2026-11-30 — G0 Capture-Go: das Brett ist aus dem eingefrorenen Latent linear lesbar (layer_s / hier_s 0,99–1,00, auch gegen einen anderen Gegner); Taktik (Fang, Freiheiten) nur teilweise und kaum mehr als ohne Training, die Freiheiten brechen beim Gegnerwechsel ein

**Frage.** Trägt das Latent eines eingefrorenen Capture-Go-Netzes die Stellung, auf der Weltmodell (G1) und
Bewertungs-Netz (G2) aufbauen sollen?

**Gemacht.** Commit ffc98a6 (`netresearch/cg_latent.py`), lokal, 6 Prozesse, ~10 min. 8468 Trainings-Stellungen
(1500 Partien), Test 2840 Stellungen gegen den Zufallsgegner (500 Partien), 3865 gegen den Tiefe-1-Gegner (500
Partien). Nachträglich (nach dem ersten Lauf, Grund unten): dieselben Leser zusätzlich mit AUC für Fang / Drohung,
`results/cg_latent_auc.jsonl` (sonst bitgleich). Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - G0, Capture-Go: Brett im Latent lesbar? (Auftrag Nutzer 2026-11-30). Neu: `netresearch/cg_latent.py`. Eingefroren
>   die 12 Netze aus Job `20261129-223357-cg_num` auf `capturego_num_rand` (6 Netze × Startnetz 0–1); Latent = Eingang
>   der letzten Ausgabe-Schicht. Stellungen aus eigenen Partien (Experte Tiefe 3, mit Wahrscheinlichkeit 0,4 ein
>   zufälliger legaler Zug) gegen den Zufallsgegner (1500 Trainings-, 500 Testpartien, Trennung nach Partie) und gegen
>   den Tiefe-1-Gegner (500 Partien, nur Test). Lineare Leser (Ridge, λ auf einem Fünftel der Trainingspartien):
>   Brett (25 Stellen × leer / eigen / fremd), Freiheiten der schwächsten eigenen / fremden Gruppe (1 / 2 / 3 / ≥ 4 /
>   keine Steine), Fang jetzt möglich, Gegner droht zu fangen; Kontrollen: Pixel und untrainiertes Netz.
>   Vorher gesehen (offengelegt): nur Klassenhäufigkeiten (60 Partien: Fang möglich 21 %, Drohung 4 %, ~5,6 Stellungen
>   je Partie) und die Latent-Größen (mlp 106, cnn 92, gru 71, vit 60, layer_s 552, hier_s 472), keine Leser-Ergebnisse.
>   **Vorhersage vor dem Lauf (2026-11-30):** (1) Das Brett ist lesbar: bestes trainiertes Netz ≥ 0,95 mittlere
>   Genauigkeit je Stelle (Testpartien, Zufallsgegner), Mittel der trainierten Netze ≥ 0,90; Pixel ~1,00. (2) „Fang
>   jetzt möglich“ ist aus dem trainierten Latent deutlich besser lesbar als aus Pixeln und untrainiertem Netz
>   (bestes Netz ≥ 0,90 balanciert, mindestens 0,10 über Pixeln); die Freiheiten der schwächsten fremden Gruppe
>   ebenso ≥ 0,10 über Pixeln. (3) Die Drohung (selten, 4 %) ist schlechter lesbar als der Fang (bestes Netz um
>   ≥ 0,05 darunter). (4) Gegen den Tiefe-1-Gegner (nie gesehene Stellungs-Verteilung) fällt das Brett um ≤ 0,05.

**Ergebnis.** Lineare Leser, Test Zufallsgegner / Tiefe-1-Gegner (Startnetz 0; Startnetz 1 jeweils ±0,02):

| Quelle | Brett | Freih. eigen | Freih. fremd | Fang (bal.) | Fang AUC | Drohung AUC |
|---|---|---|---|---|---|---|
| Pixel | 1,00 / 1,00 | 0,63 / 0,56 | 0,61 / 0,31 | 0,78 / 0,79 | 0,90 / 0,85 | 0,83 / 0,86 |
| mlp | 0,97 / 0,92 | 0,64 / 0,48 | 0,67 / 0,27 | 0,79 / 0,77 | 0,89 / 0,83 | 0,78 / 0,82 |
| cnn | 0,94 / 0,87 | 0,66 / 0,52 | 0,70 / 0,34 | 0,84 / 0,83 | 0,93 / 0,89 | 0,81 / 0,81 |
| gru | 0,94 / 0,88 | 0,62 / 0,50 | 0,64 / 0,26 | 0,79 / 0,77 | 0,88 / 0,82 | 0,79 / 0,84 |
| vit | 0,85 / 0,77 | 0,62 / 0,50 | 0,64 / 0,27 | 0,79 / 0,74 | 0,89 / 0,80 | 0,81 / 0,77 |
| layer_s | 1,00 / 0,99 | 0,76 / 0,64 | 0,77 / 0,44 | 0,90 / 0,84 | 0,96 / 0,92 | 0,84 / 0,83 |
| hier_s | 1,00 / 0,99 | 0,73 / 0,64 | 0,72 / 0,36 | 0,86 / 0,79 | 0,93 / 0,87 | 0,83 / 0,82 |
| layer_s untrainiert | 1,00 / 1,00 | 0,73 / 0,60 | 0,72 / 0,41 | 0,79 / 0,79 | 0,90 / 0,85 | 0,84 / 0,81 |
| Mehrheit | 0,77 | 0,32 / 0,17 | 0,33 / 0,14 | 0,50 | 0,50 | 0,50 |

Untrainierte Netze lesen das Brett mit 0,93–1,00 (vit 0,93, sonst 1,00). Mittel der 12 trainierten Netze: Brett
0,948 / 0,903, Freiheiten fremd 0,69 / 0,32, Fang 0,83 / 0,79. Die Drohung (4 % der Stellungen) liest der
argmax-Leser bei allen Quellen mit 0,50–0,57 balanciert: Er sagt die seltene Klasse praktisch nie voraus; darum
nachträglich die AUC.

**Vergleich mit der Vorhersage.** (1) Getroffen: bestes Netz 0,996 (hier_s), Mittel 0,948, Pixel 1,00. (2)
Getroffen, knapp: Fang bestes Netz 0,900 (layer_s, an der Schwelle), +0,12 über Pixeln; Freiheiten fremd 0,77, +0,16
über Pixeln. Der Abstand zum untrainierten Netz derselben Bauart ist aber klein (+0,05 Freiheiten, +0,11 Fang).
(3) Formal getroffen (0,50 gegen 0,90), aber nicht wertbar: Die 0,50 sind eine Schwäche des Lesers. Mit der
nachträglichen AUC liegt die Drohung tatsächlich unter dem Fang (layer_s 0,84 gegen 0,96). (4) Im Mittel getroffen
(−0,045), für layer_s / hier_s klar (−0,01); für cnn / gru / vit nicht (−0,06 bis −0,08). Bilanz: 3 von 4 formal,
davon (3) nicht wertbar, also 2 von 3 wertbaren.

**Schluss.** (a) **Die Stellung trägt:** Für layer_s und hier_s ist das Brett fast fehlerfrei linear lesbar, auch
in Stellungen eines anderen Gegners. Ein Brett-Leser als Prüfwerkzeug für G1 funktioniert also. (b) **Training
verdichtet:** Untrainierte Netze (zufällige Merkmale der Pixel) halten das Brett vollständig. Die kleinen
trainierten Netze (vit, cnn, gru) verlieren einen Teil davon, sie behalten eher, was die Zugwahl braucht. (c)
**Taktik liegt kaum linear im Latent:** Fang und Freiheiten sind auch im besten Netz nur teilweise linear lesbar.
Das Training fügt wenig hinzu, und die Freiheiten der fremden Gruppe brechen in den Stellungen des anderen Gegners
ein (0,77 → 0,44). Für G2 heißt das: Das Bewertungs-Netz muss Taktik selbst nichtlinear aus dem Latent bilden (MLP,
kein linearer Kopf). Der Gegnerwechsel ist dabei eine echte Lücke, so wie im Plan für G4 gedacht. (d) **Grundnetz
für G1–G4:** layer_s, Startnetz 0 (Brett 0,995 / 0,985, bester Fang, Score 0,93 auf `capturego_num_rand`).

**Belege.** `results/cg_latent.jsonl` (19 Zeilen), `results/cg_latent_auc.jsonl` (19 Zeilen, zusätzlich AUC).

## 2026-11-30 — G1 Capture-Go: ein Weltmodell im Latent sagt das Brett über 4 Runden fast fehlerfrei voraus (0,98 mit Abrollen im Training, veränderte Stellen 0,96; ohne Modell 0,68), auch gegen einen anderen Gegner; das Latent selbst nur zur Hälfte

**Frage.** Lässt sich aus den Übergängen echter Partien ein Prädiktor im Latent lernen, dessen Vorhersagen mehrere
Runden weit dieselbe Stellung tragen wie das echte Latent?

**Gemacht.** Commit cac89f5 (`netresearch/cg_world.py`), lokal, 4 Prozesse, ~15 min; 34 000 Übergänge.
Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - G1, Capture-Go: Weltmodell im Latent (2026-11-30). Neu: `netresearch/cg_world.py`. Grundnetz layer_s Startnetz 0
>   (G0), eingefroren. Das Netz sieht das Brett nur am eigenen Zug, also ist ein Übergang eine ganze Runde: h_t →
>   eigener Zug a → Gegnerzug b → h_t+1. Prädiktor P(h, a, b) → h' (MLP, 2 × 1024, residual, auf standardisiertem
>   Latent), nur aus Übergängen echter Partien (6000 Partien gegen den Zufallsgegner, gemischte eigene Politik wie G0;
>   kein Ergebnis, kein Experte), 4000 Schritte. Varianten `one` (Verlust nur auf h_t+1) und `unroll` (3 Runden,
>   P mit eigener Vorhersage gefüttert, wie im Traum); Seeds 0–1. Prüfung: der eingefrorene lineare Brett-Leser aus
>   G0 (auf echten Latents) liest die Vorhersage nach k = 1–4 Runden (echte Züge); Genauigkeit über alle Stellen und
>   über die seit h_t veränderten Stellen; Bezug `copy` (Leser auf h_t: Brett bleibt wie es ist) und `true` (Leser
>   auf dem echten h_t+k). Test: 1000 Partien gegen den Zufallsgegner, 1000 gegen den Tiefe-1-Gegner.
>   Vorher gesehen (offengelegt): ein Rauchtest mit 120 Partien und 50 Schritten (Vorhersage schlechter als `copy`,
>   k = 1: 0,87 gegen 0,89; veränderte Stellen 0,11; `true` 0,94 / 0,87).
>   **Vorhersage vor dem Lauf (2026-11-30):** (1) Nach einer Runde liest der Leser aus der Vorhersage (Zufallsgegner,
>   Mittel der Seeds) mindestens 0,04 mehr als `copy` über alle Stellen, und auf den veränderten Stellen ≥ 0,70.
>   (2) Nach 4 Runden ist `unroll` über alle Stellen um ≥ 0,02 besser als `one`, mit ≥ 0,50 auf den veränderten
>   Stellen. (3) Gegen den Tiefe-1-Gegner ist der Abstand zwischen Vorhersage und `true` bei k = 1 höchstens 0,03
>   größer als gegen den Zufallsgegner.

**Ergebnis.** Leser-Genauigkeit über alle Stellen / auf den veränderten Stellen, Mittel der Seeds 0–1 (die Seeds
unterscheiden sich um ≤ 0,002):

| Test | k | `one` | `unroll` | `copy` | `true` |
|---|---|---|---|---|---|
| Zufallsgegner | 1 | 0,991 / 0,97 | 0,994 / 0,99 | 0,917 / 0,00 | 0,995 / 0,98 |
| | 2 | 0,981 / 0,94 | 0,990 / 0,98 | 0,838 / 0,00 | 0,994 / 0,98 |
| | 4 | 0,953 / 0,89 | 0,979 / 0,96 | 0,679 / 0,00 | 0,990 / 0,98 |
| Tiefe-1-Gegner | 1 | 0,978 / 0,93 | 0,982 / 0,97 | 0,912 / 0,00 | 0,988 / 0,97 |
| | 4 | 0,910 / 0,82 | 0,952 / 0,92 | 0,678 / 0,00 | 0,980 / 0,97 |

Normierter Fehler des vorhergesagten Latents (1 − R²): k = 1 0,43–0,44, k = 4 0,55 (`unroll`) / 0,66 (`one`);
gegen den Tiefe-1-Gegner 0,50 / 0,63.

**Vergleich mit der Vorhersage.** (1) Getroffen: k = 1 0,991 gegen `copy` 0,917 (+0,074), veränderte Stellen 0,97.
(2) Getroffen: k = 4 `unroll` 0,979 gegen `one` 0,953 (+0,026), veränderte Stellen 0,96. (3) Getroffen: Abstand
zu `true` bei k = 1 gegen den Tiefe-1-Gegner 0,010 / 0,006, gegen den Zufallsgegner 0,004 / 0,001. Bilanz: 3 von 3
getroffen.

**Schluss.** (a) **Das Weltmodell trägt die Stellung:** Aus 34 000 echten Runden, ohne Ergebnis und ohne Experte,
sagt P das Brett nach 4 Runden mit 0,98 voraus, die veränderten Stellen mit 0,96; ohne Modell wären es 0,68 / 0. (b)
**Abrollen im Training hilft genau dort, wo Träume hinwollen:** Der Vorteil von `unroll` wächst mit k
(+0,003 → +0,026; gegen den Tiefe-1-Gegner +0,04) – wie bei den Blick-Prädiktoren. (c) **Das Latent wird nur zur
Hälfte vorhergesagt** (1 − R² ≈ 0,43–0,55), das Brett aber fast ganz: Der Rest ist entweder Zustand des
rekurrenten Netzes, der nicht im Brett steht, oder genau die schwer lesbare Taktik aus G0. Für G2 ist das die
offene Stelle: Ein Bewertungs-Netz, das auf echten Latents gelernt ist, liest vorhergesagte Latents; ob es dort
noch dasselbe sagt, ist die nächste Prüfung (V auf P(h, a, b) gegen V auf dem echten h'). (d) Der Gegnerwechsel
kostet wenig (≤ 0,03 bei k = 4 mit `unroll`). Für G2–G4 also P = `unroll`.

**Belege.** `results/cg_world.jsonl` (4 Zeilen).

## 2026-11-30 — G2 Capture-Go: das Bewertungs-Netz aus Partie-Ergebnissen trägt nicht (AUC Sieg 0,55, Vorausschau-Spieler Rendite ~0 gegen 0,90 des wachen Netzes); Ursache: Auswendiglernen und verrauschte Ziele, nicht das Weltmodell

**Frage.** Lernt ein Bewertungs-Netz V(h) nur aus Ergebnissen echter Partien eine brauchbare Bewertung, und trägt
eine Runde Vorausschau im Latent damit als Spieler?

**Gemacht.** Commit 53c5bcb (`netresearch/cg_value.py`), lokal, 2 Prozesse, ~30 min; 6000 Trainingspartien,
Test 1000 gegen den Zufallsgegner, 1000 gegen den Tiefe-1-Gegner. Danach eine Diagnose der Teilmodelle (3000
Trainingspartien, Seed 0, Skript im Notizbereich, nicht im Repo). Vorhersage vor dem Lauf (wörtlich aus „Laufend /
offen“):

> - G2, Capture-Go: Bewertungs-Netz nur aus Ergebnissen (Auftrag Nutzer 2026-11-30). Neu: `netresearch/cg_value.py`.
>   Grundnetz layer_s Startnetz 0, eingefroren. Aus 6000 echten Partien (gemischte eigene Politik wie G0, Zufallsgegner;
>   Siege ~0,8) lernt das System im Latent, nur aus Beobachtetem: V(h) → Ergebnis der Partie (Monte Carlo), P (G1,
>   abgerollt), C(h, a) → eigener Zug fängt, O(h, a) → Antwort des Gegners, E(h, a, b) → Antwort fängt. Keine
>   Experten-Beschriftung, keine Suche in den Modellen. Prüfungen auf zurückgehaltenen Partien: (i) V gegen das
>   Ergebnis (AUC Sieg) und gegen den Wert der Alpha-Beta-Suche Tiefe 3 (Spearman, 1500 Stellungen); (ii) V auf dem
>   VORHERGESAGTEN Latent P(h, a, b) gegen V auf dem echten nächsten Latent (Pearson); (iii) Spieler, je 300 Partien
>   gegen Zufalls- und Tiefe-1-Gegner: `wake` (eingefrorenes Netz, argmax über legale Stellen), `look` (eine Runde
>   Vorausschau im Latent: Q(a) = C + (1 − C) Σ_b O(b) [−E + (1 − E) V(P(h, a, b))]), `look_true` (dasselbe mit V auf
>   dem echten nächsten Latent), dazu zufällig und Experte. Seeds 0–1.
>   Vorher gesehen (offengelegt): ein Rauchtest mit 120 Partien, 30 Lernschritten, 4 Partien je Spieler (alle Werte
>   um den Zufall, nicht aussagekräftig).
>   **Vorhersage vor dem Lauf (2026-11-30):** (1) V trägt: AUC Sieg ≥ 0,80 und Spearman mit dem Suchwert ≥ 0,5
>   (Zufallsgegner, Mittel der Seeds). (2) V liest vorhergesagte Latents fast wie echte: Pearson ≥ 0,9, AUC Sieg auf
>   dem vorhergesagten Latent höchstens 0,03 unter dem auf dem echten. (3) Als Spieler gegen den Zufallsgegner
>   erreicht `look` eine mittlere Rendite ≥ 0,6, aber unter `wake`; `look_true` ist höchstens 0,10 besser als `look`.
>   (4) Gegen den Tiefe-1-Gegner fällt `look` um ≥ 0,2 hinter `wake` zurück (V kennt nur Partien gegen den
>   Zufallsgegner).

**Ergebnis.** Mittel der Seeds 0–1 (Seeds um ≤ 0,02 verschieden):

| | Zufallsgegner | Tiefe-1-Gegner |
|---|---|---|
| V: AUC Sieg | 0,55 | 0,56 |
| V: Spearman mit dem Suchwert | 0,44 | 0,13 |
| Suchwert: AUC Sieg (Bezug) | 0,60 | 0,74 |
| V(vorhergesagt) gegen V(echt): Pearson | 0,45 | 0,48 |
| AUC Sieg auf vorhergesagtem / echtem Latent | 0,57 / 0,56 | 0,56 / 0,56 |

Spieler, mittlere Rendite (Sieg / Niederlage):

| | Zufallsgegner | Tiefe-1-Gegner |
|---|---|---|
| zufällig | −0,72 | −0,96 |
| `wake` | 0,90 (0,95 / 0,05) | −0,02 (0,49 / 0,51) |
| `look` | −0,02 (0,49 / 0,51) | −0,80 |
| `look_true` | −0,06 | −0,80 |
| Experte | 1,00 | 0,99 |

Diagnose der Teilmodelle (Testpartien): V AUC Sieg 0,96 auf den Trainings-, 0,56 auf den Testpositionen; C (eigener
Zug fängt) AUC 0,94 (Training 1,00), wählt aber in Stellungen mit möglichem Fang nur in 58 % der Fälle einen
fangenden Punkt; E (Antwort fängt) AUC 0,85; O trifft die Antwort des Zufallsgegners zu 0,06 (≈ gleichverteilt,
wie der Gegner).

**Vergleich mit der Vorhersage.** (1) Nicht getroffen: AUC 0,55, Spearman 0,44. (2) Nicht getroffen: Pearson
0,45; der Teil „AUC auf vorhergesagtem höchstens 0,03 unter echtem“ trifft nur, weil beide nahe 0,5 liegen. (3)
Nicht getroffen: `look` −0,02 (unter `wake` ja, aber weit unter 0,6); `look_true` nicht besser. (4) Getroffen:
−0,80 gegen −0,02. Bilanz: 1 von 4 getroffen.

**Schluss.** (a) **Das Weltmodell ist nicht der Engpass:** `look_true` (V auf dem echten nächsten Latent) spielt
so schlecht wie `look`. (b) **V lernt die Trainingspartien auswendig:** 17 000 Stellungen, ein MLP mit 2 × 512 und
45 Durchgänge ergeben 0,96 auf dem Training und 0,56 im Test. (c) **Die Ziele sind verrauscht:** Mit 40 %
Zufallszügen der eigenen Politik entscheidet der weitere Verlauf, nicht die Stellung; selbst der Suchwert sagt den
Sieg nur mit AUC 0,60 voraus. Monte-Carlo-Ziele einer so zufälligen Politik haben eine niedrige Obergrenze. (d)
**Die Teilmodelle sehen kaum Gegenbeispiele:** C lernt nur an gespielten Zügen; es erkennt Stellungen mit
möglichem Fang (AUC 0,94), aber nicht zuverlässig den fangenden Zug (58 %). Dadurch verpasst `look` Fänge, die das
wache Netz nimmt. (e) Nächster Schritt G2b, als eigene Messung mit Vorhersage: mehr Partien, Abbruch nach
Validierung und Gewichtsabfall gegen das Auswendiglernen; eine weniger zufällige Politik für die Ergebnis-Ziele;
und als Bezug, wie weit Vorausschau mit idealem C / E trägt.

**Belege.** `results/cg_value.jsonl` (2 Zeilen).

## 2026-11-30 — G2b Capture-Go: gegen das Auswendiglernen erreicht V die Obergrenze der Ziele (AUC Sieg 0,59, Suchwert 0,61) und liest vorhergesagte Latents fast wie echte (0,78); mit regelgenauer Taktik spielt die Vorausschau wie das wache Netz (0,89–0,94), mit gelernter nur 0,17–0,45: der Engpass sind die Taktik-Modelle

**Frage.** Behebt Regularisierung das Auswendiglernen von G2, helfen weniger verrauschte Ziele, und wo liegt der
Engpass des Vorausschau-Spielers?

**Gemacht.** Commits fbe67ec und Nachtrag zum Speicher (P aus den ersten 8000 Partien), lokal, 2 Prozesse,
~70 min. Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - G2b, Capture-Go: Bewertungs-Netz gegen Auswendiglernen und verrauschte Ziele (2026-11-30, Folge von G2). Neu in
>   `cg_value.py`: `--eps` (Zufallsanteil der eigenen Politik), `--val` (Anteil Validierungspartien; Modelle beim
>   besten Validierungs-Verlust, alle 250 Schritte geprüft; AdamW-Gewichtsabfall 0,01), Spieler `look_rules` (C, E, O
>   nach den Regeln, O = Regel des Zufallsgegners; V und P gelernt). Lauf: 30 000 Partien (10 % Validierung), 6000
>   Schritte, eps 0,4 und 0,15, Seeds 0–1; Spieler `wake`, `look`, `look_rules`, je 300 Partien gegen Zufalls- und
>   Tiefe-1-Gegner. Vorher gesehen (offengelegt): ein Rauchtest mit 120 Partien (eps 0,15: Siege im Training 0,97;
>   sonst nicht aussagekräftig). Erster Start mit Speicherfehler abgebrochen (Abroll-Fenster für P aus 30 000
>   Partien); P lernt daher aus den ersten 8000 Partien (wie G1). Aus dem abgebrochenen Start gesehen: nur der beste
>   Validierungs-Schritt (750) und die Rendite des Experten (0,98) einer Zeile; die Zeile ist verworfen.
>   **Vorhersage vor dem Lauf (2026-11-30):** (1) Das Auswendiglernen ist behoben: bei eps 0,4 AUC Sieg im Test
>   höchstens 0,05 unter der des Suchwerts, Spearman mit dem Suchwert ≥ 0,5. (2) Bei eps 0,15 ist der Spearman mit
>   dem Suchwert um ≥ 0,1 höher als bei eps 0,4 (weniger verrauschte Ziele). (3) `look` erreicht gegen den
>   Zufallsgegner in der besseren Variante eine Rendite ≥ 0,5, bleibt aber unter `wake`. (4) `look_rules` erreicht
>   in der besseren Variante ≥ 0,85: Mit regelgenauer Taktik trägt die eine Runde Vorausschau fast ganz.

**Ergebnis.** Mittel der Seeds 0–1 (V-Werte je Seed ±0,03), Test gegen den Zufallsgegner:

| | eps 0,4 | eps 0,15 | G2 (eps 0,4, ohne Regularisierung) |
|---|---|---|---|
| Siege der Trainingspartien | 0,77 | 0,93 | 0,77 |
| bester Validierungs-Schritt | 750 | 500 | – |
| V: AUC Sieg (Suchwert als Bezug) | 0,59 (0,61) | 0,58 (0,66) | 0,55 (0,60) |
| V: Spearman mit dem Suchwert | 0,52 | 0,39 | 0,44 |
| V(vorhergesagt) gegen V(echt): Pearson | 0,79 | 0,78 | 0,45 |
| `look` Rendite | 0,35 | 0,24 | −0,02 |
| `look_rules` Rendite | 0,89 | 0,94 | – |
| `wake` / Experte | 0,90 / 1,00 | 0,90 / 1,00 | 0,90 / 1,00 |

Gegen den Tiefe-1-Gegner: `wake` −0,02, `look` −0,70 / −0,64, `look_rules` −0,37 / −0,30 (eps 0,4 / 0,15),
Spearman mit dem Suchwert 0,38 / 0,20.

**Vergleich mit der Vorhersage.** (1) Getroffen: AUC 0,59 gegen 0,61 des Suchwerts, Spearman 0,52. (2) Nicht
getroffen: Bei eps 0,15 ist der Spearman niedriger (0,39 gegen 0,52). (3) Nicht getroffen: `look` 0,35 (unter `wake`
ja, aber unter 0,5). (4) Getroffen: `look_rules` 0,94 (eps 0,15) bzw. 0,89. Bilanz: 2 von 4 getroffen.

**Schluss.** (a) **Regularisierung behebt das Auswendiglernen:** Mit Validierungs-Abbruch (nach 500–750 von 6000
Schritten) und fünfmal mehr Partien sagt V den Sieg so gut voraus, wie es diese Ziele überhaupt zulassen. V liest
vorhergesagte Latents jetzt fast wie echte (0,79 statt 0,45). (b) **Weniger Zufall in der eigenen Politik hilft
nicht:** Bei 93 % Siegen tragen die Ziele kaum noch Unterschiede. Die vielfältigere Politik ist das bessere
Lehrmaterial, obwohl ihre Ziele verrauschter sind. (c) **Der Engpass ist die Taktik, nicht V oder P:** Mit
regelgenauen C / E / O spielt dieselbe Vorausschau mit dem gelernten V und P wie das wache Netz (0,89–0,94 gegen
0,90). Mit den gelernten Taktik-Modellen sind es 0,24–0,35. Die gelernten Modelle sehen den Fang nur an
tatsächlich gespielten Zügen (G2: fangender Zug nur in 58 % gewählt). (d) **Gegen den Tiefe-1-Gegner trägt nichts
davon:** Auch mit Regel-Taktik liegt die Vorausschau unter dem wachen Netz. V und O kennen nur den Zufallsgegner;
das ist die erwartete Lücke für G4. (e) Für G3 heißt das: Träume, die nur V weiterlernen, setzen nicht am Engpass
an. Zuerst müssen die Taktik-Modelle (eigener Fang, Fang durch den Gegner) aus echten Partien lernbar werden;
mögliche Wege sind Gegenbeispiele aus der eigenen Erkundung, ausgeglichene Klassen, oder ein Fang-Erkenner auf dem
vorhergesagten Latent statt auf (h, a).

**Belege.** `results/cg_value_b.jsonl` (4 Zeilen).

## 2026-11-30 — G2c Capture-Go: der Karten-Kopf lernt den Fang (eigener Fang 0,92 statt 0,76, Fang durch den Gegner 0,64 statt 0,19), aber der Vorausschau-Spieler wird nicht besser (0,28 gegen 0,37); Gewichtung der Klassen schadet dem Spieler (0,08)

**Frage.** Werden die Taktik-Modelle (eigener Fang C, Fang durch den Gegner E) mit ausgeglichenen Klassen oder einem
Karten-Kopf lernbar, und bringt das den Vorausschau-Spieler an die Regel-Taktik heran?

**Gemacht.** Commit dcac91f, lokal, 2 Prozesse, ~100 min. Je Seed dieselben Daten und dasselbe P für alle vier
Varianten. Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - G2c, Capture-Go: Taktik-Modelle lernbar machen (Auftrag Nutzer 2026-11-30). Neu in `cg_value.py`: `--tactics`,
>   mehrere Varianten der Taktik-Modelle auf denselben Daten und demselben P: `pair` (wie G2b: C(h, a), E(h, a, b)),
>   `bal` (seltene positive Klasse im Verlust hochgewichtet, Negative / Positive), `map` (Karten-Kopf: C(h) → 25
>   Logits, eine je Stelle, trainiert nur an der gespielten; E(h, a) → 25 Logits über die Antworten), `map_bal`.
>   Neue Prüfung: wählt C in Stellungen mit möglichem Fang einen fangenden Punkt (`c_pick`), wählt E nach dem
>   gespielten Zug eine fangende Antwort, wo es eine gibt (`e_pick`). Lauf wie G2b (30 000 Partien, eps 0,4, 10 %
>   Validierung, 6000 Schritte), Seeds 0–1; Spieler `look` je Variante, dazu `wake` und `look_rules`, je 300 Partien
>   gegen Zufalls- und Tiefe-1-Gegner. Vorher gesehen (offengelegt): ein Rauchtest mit 150 Partien und 300
>   Schritten (`c_pick` `pair` 0,32, `map_bal` 0,74 bei 38 Stellungen; `e_pick` bei 6 Stellungen).
>   **Vorhersage vor dem Lauf (2026-11-30):** (1) Der Karten-Kopf löst den eigenen Fang: `c_pick` von `map` ≥ 0,85
>   (Zufallsgegner, Mittel der Seeds), von `pair` ≤ 0,70. (2) Gewichtung allein hilft weniger als der Karten-Kopf:
>   `c_pick` von `bal` unter dem von `map`. (3) Die beste Variante bringt `look` gegen den Zufallsgegner auf ≥ 0,7
>   (G2b 0,35; `look_rules` 0,89). (4) Die Antwort des Gegners bleibt schwerer: `e_pick` liegt in jeder Variante
>   unter `c_pick`.

**Ergebnis.** Mittel der Seeds 0–1 (je Seed ±0,03 bei `c_pick` / `e_pick`, ±0,1 bei den Spielern); Test gegen den
Zufallsgegner (6094 Stellungen mit möglichem Fang, 1131 mit fangender Antwort), in Klammern gegen den
Tiefe-1-Gegner:

| Variante | `c_pick` | `e_pick` | `look` | `look_rules` |
|---|---|---|---|---|
| `pair` | 0,76 (0,58) | 0,19 (0,18) | 0,37 (−0,69) | 0,89 (−0,37) |
| `bal` | 0,79 (0,60) | 0,27 (0,24) | 0,23 (−0,73) | 0,86 (−0,30) |
| `map` | 0,92 (0,74) | 0,64 (0,50) | 0,28 (−0,57) | 0,86 (−0,36) |
| `map_bal` | 0,91 (0,72) | 0,59 (0,46) | 0,08 (−0,74) | 0,83 (−0,32) |

`wake` 0,90 (−0,02). V unverändert gegenüber G2b (AUC Sieg 0,58–0,59, Spearman 0,49–0,54); bester
Validierungs-Schritt 750 (einmal 1000).

**Vergleich mit der Vorhersage.** (1) Halb getroffen, als nicht getroffen gezählt: `map` 0,92 ≥ 0,85, aber `pair`
0,76 statt ≤ 0,70. (2) Getroffen: `bal` 0,79 unter `map` 0,92. (3) Nicht getroffen: beste Variante `look` 0,37
(`pair`). (4) Getroffen: `e_pick` in allen Varianten unter `c_pick`. Bilanz: 2 von 4 getroffen.

**Schluss.** (a) **Der Karten-Kopf ist die richtige Form für Zug-Modelle:** Eine Ausgabe je Stelle, gelernt nur an
der gespielten, erkennt den fangenden Zug zu 0,92 und die fangende Antwort zu 0,64 (`pair` 0,76 / 0,19). Die
Gewichtung der Klassen bringt dagegen fast nichts. (b) **Bessere Auswahl macht den Spieler nicht besser:** `look`
mit `map` 0,28, mit `pair` 0,37. `c_pick` / `e_pick` messen nur, welcher Zug oben liegt. Die Vorausschau rechnet
aber mit den Wahrscheinlichkeiten selbst. (c) **Gewichtung verzerrt die Wahrscheinlichkeiten und schadet dem
Spieler:** `bal` 0,23, `map_bal` 0,08 – erwartungsgemäß, denn mit pos_weight sind C und E keine Wahrscheinlichkeiten
mehr, und Q überschätzt Fang-Gefahren überall. (d) **Verdacht für den Rest der Lücke: das Gegner-Modell O.** In
`look_rules` sind C, E UND O regelgenau. Der Zufallsgegner nimmt jeden möglichen Fang, das gelernte O verteilt die
Masse aber fast gleich (G2: trifft die Antwort zu 0,06). Dann zählt selbst ein richtiges E kaum, weil O der
fangenden Antwort zu wenig Gewicht gibt. Nächster Schritt G2d: im Spieler einzeln je ein gelerntes Modell durch das
Regel-Modell ersetzen (C, E, O), um den Engpass zu finden; dazu die Masse, die O auf fangende Antworten legt.

**Belege.** `results/cg_value_c.jsonl` (8 Zeilen).

## 2026-11-30 — R0 Arm: die Richtung zum Würfel lernen alle Netze (0,86–0,94), und im eingefrorenen Latent liegt die Hand linear lesbar (höchstens eine Zelle daneben 0,84, aus Pixeln 0,55); anders als bei Capture-Go fügt das Training hier viel hinzu

**Frage.** Trägt das Latent eines Netzes, das nur die Richtung zum Würfel lernt, die Lage der Hand, auf der ein
Weltmodell für Arm-Schritte aufbauen kann?

**Gemacht.** Commit c19e2bd; Job `20261130-211643-r0_reachdir` (Worker, 10 Prozesse, 3 min); danach lokal die Leser
auf layer_s Startnetz 0 (180 000 Trainings-, 36 000 Testbilder). Beim ersten Leser-Start ein Klammerfehler im
Abstands-Leser (Absturz vor jedem Ergebnis), behoben. Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - R0, Phase F am Arm: waches Netz und Latent (Auftrag Nutzer 2026-11-30, Plan in PLAN_TRAINER). Neu: Export-Aufgabe
>   `reachseq` im Roboter-Projekt (Commit ff3c04b dort; 20 000 / 4000 Folgen à 8 Schritte), Aufgabe
>   `robot_reachdir` (jedes Bild → Experten-Richtung des nächsten Schritts, 9 Klassen), `netresearch/arm_latent.py`
>   (Leser wie G0, Weltmodell wie G1). Lauf: Worker, `robot_reachdir` mit layer_s, hier_s, cnn, vit, mlp, Startnetze
>   0–1, 6000 Updates; danach lineare Leser auf dem eingefrorenen layer_s (Startnetz 0): Zelle der Hand, Hand über
>   dem Würfel (< 1,5 cm), Richtung, Abstand; Kontrollen Pixel und untrainiertes Netz.
>   Vorher gesehen (offengelegt): 50 Probe-Folgen (Hand in 96 % der Bilder im Blickfeld, am Ende 38 % unter 1,5 cm,
>   ein Schritt bewegt die Hand um 0–3 Zellen; der Würfel liegt immer in Zelle 7 / 7).
>   **Vorhersage vor dem Lauf (2026-11-30):** (1) Die Richtung ist lernbar: layer_s und cnn ≥ 0,80 Genauigkeit im Test
>   (Zufall 0,11), mlp darunter. (2) Die Zelle der Hand ist aus dem layer_s-Latent linear lesbar: höchstens eine Zelle
>   daneben in ≥ 0,80 der Bilder, mindestens 0,10 besser als aus den Pixeln. (3) „Hand über dem Würfel“ ist linear
>   lesbar mit ≥ 0,90.

**Ergebnis.** `robot_reachdir`, Genauigkeit im Test (Startnetze 0 / 1): cnn 0,94 / 0,93, layer_s 0,90 / 0,91, vit
0,91 / 0,91, hier_s 0,90 / 0,90, mlp 0,86 / 0,86.

Lineare Leser (Test, layer_s Startnetz 0):

| Quelle | Hand-Zelle exakt | höchstens 1 Zelle daneben | Hand über dem Würfel | Richtung | Abstand R² |
|---|---|---|---|---|---|
| trainiertes Latent | 0,39 | 0,84 | 0,98 | 0,90 | 0,85 |
| untrainiertes Netz | 0,24 | 0,59 | 0,95 | 0,76 | 0,65 |
| Pixel | 0,22 | 0,55 | 0,94 | 0,74 | 0,62 |
| Mehrheit | – | – | 0,86 | 0,13 | – |

**Vergleich mit der Vorhersage.** (1) Getroffen: layer_s 0,90–0,91, cnn 0,93–0,94, mlp 0,86 darunter. (2) Getroffen:
0,84, +0,29 über Pixeln. (3) Getroffen: 0,98 (Mehrheit 0,86). Bilanz: 3 von 3 getroffen.

**Schluss.** (a) **Das wache Netz für den Arm steht:** Die Richtung des nächsten Schritts lernen alle Bauarten,
cnn am besten. (b) **Die Hand liegt im Latent:** Ihre Zelle ist auf eine Zelle genau linear lesbar, ebenso der
Abstand (R² 0,85) und „Hand über dem Würfel“. (c) **Anders als bei Capture-Go fügt das Training viel hinzu**
(Zelle ±1: 0,84 gegen 0,59 untrainiert): Die Aufgabe verlangt genau die Größe, die das Weltmodell tragen soll. (d)
Grundlage für R1: layer_s Startnetz 0, mit den Lesern dieses Eintrags als Prüfwerkzeug.

**Belege.** `results/robot_reachdir.jsonl` (10 Zeilen), `results/arm_latent.jsonl` (3 Zeilen).

## 2026-11-30 — R1 Arm: ein Weltmodell im Latent sagt die Lage der Hand über 4 Arm-Schritte voraus (höchstens eine Zelle daneben 0,79 mit Abrollen, echtes Latent 0,88, ohne Modell 0,22); „Hand über dem Würfel“ bleibt bei 0,95 lesbar

**Frage.** Lässt sich aus den Arm-Folgen ohne Beschriftung ein Prädiktor P(h, a) lernen, dessen Vorhersagen die Lage
der Hand mehrere Schritte weit tragen?

**Gemacht.** Commit a59c7b4, lokal, ~20 min (alle vier Läufe nacheinander). Vorhersage vor dem Lauf (wörtlich aus
„Laufend / offen“):

> - R1, Phase F am Arm: Weltmodell im Latent (2026-11-30). `arm_latent.py r1`: P(h, a) → h' (MLP 2 × 1024, residual,
>   standardisiertes Latent von layer_s Startnetz 0 aus R0), nur aus den Übergängen der 20 000 Trainingsfolgen;
>   Varianten `one` und `unroll` (3 Schritte), Seeds 0–1, 4000 Schritte. Prüfung: die eingefrorenen R0-Leser auf der
>   Vorhersage nach k = 1–4 Schritten (echte Aktionen), Bezug `copy` und `true`. Vorher gesehen: nichts aus R1.
>   **Vorhersage vor dem Lauf (2026-11-30):** (1) Nach einem Schritt liest der Leser die Hand aus der Vorhersage fast
>   wie aus dem echten Latent (höchstens eine Zelle daneben: höchstens 0,05 unter `true`) und mindestens 0,10 besser
>   als `copy`. (2) Nach 4 Schritten ist `unroll` um ≥ 0,03 besser als `one` (Zelle ±1). (3) „Hand über dem Würfel“
>   liest der Leser nach 4 Schritten aus der Vorhersage mit ≥ 0,93.

**Ergebnis.** R0-Leser auf dem vorhergesagten Latent, Test, Mittel der Seeds (Seeds um ≤ 0,01 verschieden):

| k | `one`: Hand ±1 / über dem Würfel | `unroll` | `copy` | `true` |
|---|---|---|---|---|
| 1 | 0,81 / 0,97 | 0,80 / 0,97 | 0,50 / 0,89 | 0,86 / 0,98 |
| 2 | 0,79 / 0,97 | 0,80 / 0,97 | 0,38 / 0,85 | 0,87 / 0,97 |
| 4 | 0,75 / 0,94 | 0,79 / 0,95 | 0,22 / 0,77 | 0,88 / 0,97 |

Abstand (R²) auf der Vorhersage: 0,85 bei k = 1, 0,82 (`unroll`) / 0,80 (`one`) bei k = 4.

**Vergleich mit der Vorhersage.** (1) Getroffen, knapp: k = 1 0,81 / 0,80 gegen `true` 0,86 (−0,05; `unroll` mit
−0,052 eine Spur darüber), +0,30 über `copy`. (2) Getroffen: k = 4 `unroll` 0,79 gegen `one` 0,75 (+0,05). (3)
Getroffen: 0,94 / 0,95. Bilanz: 3 von 3 getroffen.

**Schluss.** (a) **Das Weltmodell für den Arm trägt:** Aus 160 000 unbeschrifteten Übergängen sagt P die Lage der
Hand 4 Schritte weit fast so gut voraus, wie der Leser sie aus dem echten Latent liest. (b) **Abrollen im Training
hält die Vorhersage stabil** (`unroll` verliert über 4 Schritte nur 0,01, `one` 0,06), wie bei Capture-Go und beim
Blick. (c) Der Abstand zum echten Latent (0,05–0,09) liegt eher an der Grenze der Leser als an P: exakt liest
schon das echte Latent nur 0,40. (d) Nächster Schritt R2: Bewertung und Vorausschau im Latent, geprüft im
geschlossenen Regelkreis live in MuJoCo.

**Belege.** `results/arm_world.jsonl` (4 Zeilen).

## 2026-11-30 — R2 Arm, live in MuJoCo: Vorausschau im Latent führt die Hand zum Würfel (drei Schritte Vorausschau 0,975, einer 0,90; das wache Netz 0,995, Experte 0,995, zufällig 0,015); mehr Vorausschau hilft; die Offline-Prüfung ordnet die Spieler wie live

**Frage.** Steuert eine Vorausschau im Latent (Weltmodell P, Erfolgs- und Wert-Kopf nur aus eigener Erfahrung) den
Arm live zum Würfel, und wie weit liegt sie vom wachen Netz?

**Gemacht.** Commit 551c195; Lernen lokal (~10 min; S / V bester Validierungs-Schritt 3000); Offline-Prüfung
(6000 Testbilder); live: Policy-Server und `netresearch_live_arm.py` (200 frische Szenen, 10 Schritte, ~6 min).
Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - R2, Phase F am Arm: Bewertung und Vorausschau im Latent, live in MuJoCo (2026-11-30). Neu: `netresearch/arm_plan.py`
>   (auf den Latenten von layer_s Startnetz 0: P wie R1 mit Abrollen; S(h) = Hand über dem Würfel, das
>   Erfolgssignal; V(h) = diskontierter Erfolg im Rest der Folge, Monte Carlo, γ = 0,8; S und V mit
>   Validierungs-Abbruch; Spieler `look<d>` = Suche über alle Aktionsfolgen der Länge d im Latent mit
>   Σ γ^(j−1) S + γ^d V, erste Aktion ausführen), Policy-Server-Befehle `load_arm` / `arm_act`, im Roboter-Projekt
>   `src/pc_cvnn/netresearch_live_arm.py` (Startlagen wie `reachseq`, eigene Saat 77000, 200 Szenen, 10 Schritte,
>   Fovea je Schritt neu abgetastet). Offline-Prüfung vorab (`arm_plan.py check`, 6000 Testbilder, wahrer Versatz
>   und nominaler Schritt): `closer` (ferne Bilder: Abstand sinkt um > 0,5 cm), `hold` (nahe Bilder: bleibt
>   < 1,5 cm). Spieler random, expert, wake, look1–3. Vorher gesehen: nur der beste Validierungs-Schritt beim Lernen.
>   **Vorhersage vor dem Lauf (2026-11-30):** (1) Offline: `wake` `closer` ≥ 0,85, random ≤ 0,45; `look2` / `look3`
>   ≥ 0,80. (2) Live: Experte am Ende über dem Würfel ≥ 0,95, `wake` ≥ 0,80. (3) Live liegt `look3` höchstens 0,10
>   unter `wake`, und `look3` ist besser als `look1` (mehr Vorausschau hilft, weil S allein fern vom Würfel flach ist).
>   (4) Die Offline-Prüfung ordnet die sechs Spieler wie live (Spearman `closer` gegen Erfolg am Ende ≥ 0,8).

**Ergebnis.**

| Spieler | offline `closer` / `hold` | wie Experte | live am Ende über dem Würfel | je erreicht | Abstand am Ende | Schritte bis erreicht |
|---|---|---|---|---|---|---|
| random | 0,28 / 0,49 | 0,10 | 0,015 | 0,04 | 7,9 cm | 10,8 |
| `look1` | 0,91 / 0,97 | 0,54 | 0,90 | 0,905 | 1,5 cm | 5,5 |
| `look2` | 0,96 / 0,98 | 0,62 | 0,95 | 0,965 | 1,0 cm | 5,1 |
| `look3` | 0,975 / 0,98 | 0,63 | 0,975 | 0,98 | 0,9 cm | 5,0 |
| `wake` | 0,996 / 1,00 | 0,92 | 0,995 | 1,00 | 0,5 cm | 4,75 |
| Experte | 1,00 / 1,00 | 1,00 | 0,995 | 1,00 | 0,5 cm | 4,74 |

**Vergleich mit der Vorhersage.** (1) Getroffen: `wake` 0,996, random 0,28, `look2` / `look3` 0,96 / 0,975. (2)
Getroffen: Experte und `wake` je 0,995. (3) Getroffen: `look3` 0,02 unter `wake`, über `look1` (0,90). (4) Getroffen:
Reihenfolge offline und live gleich (Spearman ≈ 0,99; `wake` und Experte live gleichauf). Bilanz: 4 von 4.

**Schluss.** (a) **Planen im Latent steuert den Arm:** Ohne jede Beschriftung der Richtung, nur mit einem Weltmodell
aus eigenen Bewegungen und einem Erfolgs- und Wert-Kopf aus eigenen Erfolgen, erreicht die Vorausschau den Würfel
live in 97,5 % der Szenen. (b) **Mehr Vorausschau hilft** (0,90 → 0,95 → 0,975): Der Erfolgs-Kopf ist fern vom
Würfel flach, der Wert-Kopf und längere Folgen gleichen das aus. Die Vorausschau wählt andere Wege als der Experte
(Übereinstimmung 0,63), kommt aber fast gleich schnell an. (c) **Die Offline-Prüfung sagt das Live-Ergebnis
vorher**, wie beim Blick. (d) **Die Aufgabe ist für das wache Netz zu leicht** (0,995): Hier zeigt sich noch kein
Vorteil der Vorausschau. Der eigentliche Test ist R3: Erfahrung nur von einer Seite des Würfels, Test von der
anderen, wo das wache Netz nichts gelernt hat.

**Belege.** `results/arm_plan.jsonl` (1 Zeile), `results/robot_live_arm.jsonl` (6 Zeilen); Live-Skript
`rdf_thalamus_sml/src/pc_cvnn/netresearch_live_arm.py`.

## 2026-11-30 — R3 Arm, Erfahrung nur von einer Seite: auf der nie erlebten Seite scheitern alle gelernten Spieler etwa zur Hälfte (live wach 0,43, Vorausschau 0,50–0,52), die Vorausschau trägt nicht dorthin; schon das Latent des einseitig trainierten Netzes trägt die Hand dort schlechter

**Frage.** Trägt die Vorausschau im Latent (Weltmodell, Erfolgs- und Wert-Kopf) dorthin, wo das wache Netz keine
Erfahrung hat: Hand startet links vom Würfel, gelernt nur mit der Hand rechts davon?

**Gemacht.** Commit d91604b; Job `20261130-222308-r3_reachdir_side` (Worker, 3 min); P, S, V lokal (S / V bester
Validierungs-Schritt 500 von 6000); Offline-Prüfung; live 100 + 100 Szenen. Danach, nachträglich (nach dem Ergebnis):
lineare Leser auf beiden Seiten gelernt, auf dem Latent des einseitigen und des vollen Netzes (Skript im
Notizbereich). Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - R3, Phase F am Arm: Erfahrung nur von einer Seite (Auftrag Nutzer 2026-11-30). Training nur auf den Folgen, in
>   denen die Hand nie mehr als 1,5 cm links vom Würfel ist (Welt-x; 10 300 von 20 000 Folgen; die Richtungen nach
>   rechts kommen dort fast nur als Zufallszüge vor: in einer Stichprobe 57 von 4096 Bildern). Neu: Aufgabe
>   `robot_reachdir_side` (Training gefiltert, Test alle), `arm_plan.py --side right` (P, S, V nur aus den gefilterten
>   Folgen; Prüfung getrennt nach Startseite: `seen` = Hand startet rechts, `held` = links), Live-Skript mit
>   `--side-balance` (je 100 Szenen pro Startseite, Saat 77000). Lauf: Worker `robot_reachdir_side` (layer_s, cnn,
>   vit, Startnetze 0–1, 6000 Updates); dann P, S, V auf layer_s Startnetz 0; Offline-Prüfung; live random, expert,
>   wake, look1–3. Vorher gesehen: Klassenhäufigkeiten der gefilterten Daten (oben), sonst nichts.
>   **Vorhersage vor dem Lauf (2026-11-30):** (1) Offline: Das wache Netz bringt die Hand auf der zurückgehaltenen
>   Seite in ≤ 0,50 der fernen Bilder näher, auf der gesehenen in ≥ 0,95. (2) Offline: `look3` liegt auf der
>   zurückgehaltenen Seite um ≥ 0,20 über dem wachen Netz (P kennt die Wirkung der Schritte nach rechts aus den
>   Zufallszügen). (3) Live, zurückgehaltene Seite: wach ≤ 0,50 am Ende über dem Würfel, `look3` ≥ wach + 0,20.
>   (4) Live, gesehene Seite: wach und `look3` je ≥ 0,90.

**Ergebnis.** `robot_reachdir_side` (Test beide Seiten gemischt): layer_s 0,70, cnn 0,74, vit 0,68–0,70 (voll
trainiert 0,90–0,94).

| Spieler | offline `closer` gesehen / zurückgehalten | live am Ende über dem Würfel gesehen / zurückgehalten | Abstand am Ende (zurückgehalten) |
|---|---|---|---|
| random | 0,29 / 0,28 | 0,01 / 0,02 | 7,7 cm |
| wach | 0,997 / 0,68 | 0,99 / 0,43 | 5,8 cm |
| `look1` | 0,92 / 0,65 | 0,87 / 0,52 | 4,1 cm |
| `look2` | 0,96 / 0,67 | 0,95 / 0,52 | 4,2 cm |
| `look3` | 0,98 / 0,67 | 0,90 / 0,50 | 4,4 cm |
| Experte | 1,00 / 1,00 | 0,99 / 1,00 | 0,5 cm |

Nachträglich, lineare Leser auf Bildern beider Seiten gelernt, Test auf Bildern mit der Hand links vom Würfel:
einseitiges Netz Zelle ±1 0,60, Richtung 0,81, Abstand R² 0,65; voll trainiertes Netz 0,78 / 0,92 / 0,77 (auf der
rechten Seite beide 0,87–0,88 / 0,88 / 0,86).

**Vergleich mit der Vorhersage.** (1) Nicht getroffen: wach offline zurückgehalten 0,68 statt ≤ 0,50 (gesehen 0,997
trifft). (2) Nicht getroffen: `look3` 0,67, nicht über wach. (3) Halb, als nicht getroffen gezählt: wach live 0,43
≤ 0,50 trifft, `look3` aber nur +0,07 statt +0,20. (4) Getroffen: wach 0,99, `look3` 0,90. Bilanz: 1 von 4.

**Schluss.** (a) **Auf der nie erlebten Seite trägt die Vorausschau nicht weiter als das wache Netz:** Live etwa die
Hälfte erreicht, mit einem kleinen, bei 100 Szenen nicht gesicherten Vorsprung der Vorausschau (0,50–0,52 gegen
0,43). (b) **Ein Teil liegt schon in der Wahrnehmung:** Das einseitig trainierte Netz trägt die Hand links vom Würfel
deutlich schlechter im Latent als das voll trainierte (Zelle ±1 0,60 gegen 0,78). P, S und V lernen dort zudem
nichts. (c) **Unterschied zur Blick-Studie:** Dort war die Wahrnehmung breit gelernt und nur die Kalibrierung
zurückgehalten; Träume trugen die Kalibrierung dann in die nie gesehene Hälfte. Hier fehlt beides zugleich. (d)
Nächster Schritt R3b, um das zu trennen: Wahrnehmung breit (Latent des voll trainierten Netzes eingefroren), aber
Handlungs-Erfahrung (wacher Kopf, P, S, V) nur von einer Seite.

**Belege.** `results/robot_reachdir.jsonl` (+6 Zeilen `robot_reachdir_side`), `results/arm_plan.jsonl` (+1 Zeile),
`results/robot_live_arm.jsonl` (6 Zeilen, Tag `r3_side`).

## 2026-11-30 — R3b Arm: breite Wahrnehmung allein hilft nicht; mit einseitiger Handlungs-Erfahrung (wacher Kopf, Weltmodell, Erfolg und Wert nur rechts) kommen auf der nie erlebten Seite live nur 0,15–0,27 an

**Frage.** Trägt die Vorausschau die Handlungs-Erfahrung auf die andere Seite, wenn die Wahrnehmung (wo ist die Hand)
auf beiden Seiten gelernt ist?

**Gemacht.** Commit 7a2a193, lokal (Wahrnehmung 6000 Updates, dann W, P, S, V; S / V bester Validierungs-Schritt
1000), Offline-Prüfung, live 100 + 100 Szenen (Tag `r3b_broad`). Vorhersage vor dem Lauf (wörtlich aus „Laufend /
offen“):

> - R3b, Phase F am Arm: breite Wahrnehmung, einseitige Handlungs-Erfahrung (Auftrag Nutzer 2026-11-30). Wahrnehmung:
>   layer_s (100k) lernt auf allen Bildern beider Seiten nur, WO die Hand ist (Zelle, Spalte und Zeile je 17
>   Klassen; `arm_plan.py encoder`, 6000 Updates, Adam), ohne Richtungs- oder Handlungs-Etikett; eingefroren.
>   (Verworfen vor jedem Lauf: das voll auf die Richtung trainierte Netz als Wahrnehmung, denn sein Latent enthielte
>   die Fähigkeit für beide Seiten schon.) Handlungs-Erfahrung nur rechts (Filter wie R3): ein neuer wacher Kopf
>   W(h) → Richtung (MLP, Validierungs-Abbruch) sowie P, S, V (`arm_plan.py fit --side right --encoder full`).
>   Prüfung wie R3: offline getrennt nach Startseite, live 100 + 100 Szenen (Saat 77000) mit random, expert, wake (= W),
>   look1–3. Vorher gesehen: nichts aus R3b.
>   **Vorhersage vor dem Lauf (2026-11-30):** (1) Die Wahrnehmung trägt: Zelle der Hand höchstens eine Zelle daneben
>   ≥ 0,85 im Test (beide Seiten). (2) Offline, zurückgehaltene Seite: W bringt die Hand in ≤ 0,60 der fernen Bilder
>   näher, `look3` um ≥ 0,15 mehr. (3) Live, zurückgehaltene Seite: W ≤ 0,50 am Ende über dem Würfel, `look3` ≥ 0,70
>   und ≥ W + 0,20. (4) Live, gesehene Seite: W und `look3` je ≥ 0,90.

**Ergebnis.** Wahrnehmung: Zelle der Hand höchstens eine Zelle daneben 0,93 (Spalte 0,79, Zeile 0,81 exakt).

| Spieler | offline `closer` gesehen / zurückgehalten | live gesehen / zurückgehalten | Abstand am Ende (zurückgehalten) |
|---|---|---|---|
| random | 0,29 / 0,28 | 0,01 / 0,02 | 7,7 cm |
| W (einseitig) | 0,997 / 0,68 | 0,98 / 0,27 | 9,3 cm |
| `look1` | 0,91 / 0,59 | 0,85 / 0,15 | 6,7 cm |
| `look2` | 0,96 / 0,63 | 0,91 / 0,24 | 6,2 cm |
| `look3` | 0,98 / 0,64 | 0,98 / 0,23 | 6,3 cm |
| Experte | 1,00 / 1,00 | 0,99 / 1,00 | 0,5 cm |

**Vergleich mit der Vorhersage.** (1) Getroffen: 0,93. (2) Nicht getroffen: W 0,68 statt ≤ 0,60, `look3` 0,64 darunter.
(3) Nicht getroffen: W 0,27 ≤ 0,50 trifft, `look3` 0,23 statt ≥ 0,70. (4) Getroffen: 0,98 / 0,98. Bilanz: 2 von 4.

**Schluss.** (a) **Breite Wahrnehmung allein trägt die Handlung nicht hinüber:** Auf der nie erlebten Seite schneiden
alle Spieler noch schlechter ab als mit dem einseitigen Netz aus R3 (0,15–0,27 gegen 0,43–0,52). Das einseitige
Richtungs-Netz hatte offenbar etwas Übertragbares gelernt, was ein einseitiger Kopf auf dem Hand-Latent nicht lernt.
(b) **Was der Blick-Studie entspricht, war hier noch nicht gegeben:** Dort war nicht nur die Wahrnehmung breit,
sondern auch die Folge der Handlung (Weltmodell aus eigenen Augenbewegungen überall) gelernt; nur das Ziel der
Aufgabe fehlte in einer Hälfte. In R3b lernten Weltmodell und Wert nur rechts. (c) Nächster Schritt R3c (gleiche
Nacht): Weltmodell aus Bewegungen auf beiden Seiten ohne Aufgaben-Signal, Erfolg und wacher Kopf nur rechts, und der
Wert wird im Schlaf auf Träumen gelernt (Wert-Iteration über P).

**Belege.** `results/arm_plan.jsonl` (+1 Zeile), `results/robot_live_arm.jsonl` (6 Zeilen, Tag `r3b_broad`),
Wahrnehmung `results/checkpoints/robot_handcell/layer_s_s0.pt` (nicht im Repo).

## 2026-11-30 — R3c Arm: Weltmodell aus Bewegungen beider Seiten und Wert aus Träumen bringen die Hand auf der nie erlebten Seite nahe heran (offline 0,80 Schritte näher, Abstand am Ende 3,3 statt 6,3 cm), aber nur 0,40 kommen an: der nur rechts gelernte Erfolgs-Kopf erkennt das Ziel von links nicht

**Frage.** Trägt die Vorausschau auf die nie erlebte Seite, wenn das Weltmodell aus Bewegungen beider Seiten (ohne
Aufgaben-Signal) und der Wert im Schlaf aus Träumen gelernt ist?

**Gemacht.** Commit 6c5ff58, lokal (~15 min), Offline-Prüfung, live 100 + 100 Szenen (Tag `r3c_babble`). Danach,
nachträglich (nach dem Ergebnis): derselbe Live-Lauf mit 20 statt 10 Schritten für W und `look3` (Tag
`r3c_babble_t20`). Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - R3c, Phase F am Arm: Bewegung überall, Erfolg nur rechts, Wert im Schlaf (2026-11-30, Fortsetzung von R3b nach
>   Zustimmung des Nutzers zur Arm-Linie). `arm_plan.py fit --side right --encoder full --babble`: Wahrnehmung wie R3b
>   (Hand-Zelle, beide Seiten); P aus den Übergängen ALLER Trainingsfolgen (beide Seiten; nur Aktion und nächstes
>   Latent, kein Erfolgs- oder Richtungs-Signal; die Bewegungen stammen aus der Daten-Politik, halb zufällig, halb zum
>   Würfel); S und der wache Kopf W nur aus den Folgen rechts; V im Schlaf: Wert-Iteration auf Ein-Schritt-Träumen
>   durch P, V(z) ← max_a [s' + γ (1 − s') V_alt(z')], aus den Latenten aller Bilder, 30 Runden. Prüfung wie R3b
>   (offline nach Startseite, live 100 + 100 Szenen, Tag `r3c_babble`). Vorher gesehen: nichts aus R3c.
>   **Vorhersage vor dem Lauf (2026-11-30):** (1) Offline, zurückgehaltene Seite: `look3` bringt die Hand in ≥ 0,80
>   der fernen Bilder näher (R3b 0,64), W bleibt bei ≤ 0,70. (2) Live, zurückgehaltene Seite: `look3` ≥ 0,60 am Ende
>   über dem Würfel (R3b 0,23), W ≤ 0,35. (3) Mehr Vorausschau hilft dort: `look3` ≥ `look1`. (4) Live, gesehene Seite:
>   `look3` ≥ 0,90.

**Ergebnis.**

| Spieler | offline `closer` gesehen / zurückgehalten | live gesehen / zurückgehalten | Abstand am Ende (zurückgehalten) |
|---|---|---|---|
| W (einseitig) | 0,997 / 0,68 | 0,98 / 0,27 | 9,3 cm |
| `look1` | 0,99 / 0,81 | 0,96 / 0,35 | 3,6 cm |
| `look2` | 0,99 / 0,80 | 0,96 / 0,36 | 3,5 cm |
| `look3` | 0,99 / 0,80 | 0,95 / 0,40 | 3,3 cm |
| R3b `look3` (Bezug) | 0,98 / 0,64 | 0,98 / 0,23 | 6,3 cm |
| Experte / random | 1,00 / 1,00 und 0,29 / 0,28 | 0,99 / 1,00 und 0,01 / 0,02 | 0,5 / 7,7 cm |

Nachträglich mit 20 Schritten: `look3` zurückgehalten 0,41 (Abstand 3,3 cm), W 0,28; gesehen 0,94 / 0,98.

**Vergleich mit der Vorhersage.** (1) Getroffen: `look3` 0,80 (knapp an der Schwelle), W 0,68. (2) Nicht getroffen:
`look3` live 0,40 statt ≥ 0,60 (W 0,27 ≤ 0,35 trifft). (3) Getroffen: 0,40 ≥ 0,35. (4) Getroffen: 0,95. Bilanz: 3 von 4.

**Schluss.** (a) **Weltmodell überall plus Wert aus Träumen trägt den Weg:** Auf der nie erlebten Seite wählt die
Vorausschau jetzt in 0,80 der Bilder einen Schritt zum Würfel (R3b 0,64, W 0,68), und die Hand endet im Mittel 3,3
statt 6,3 cm davor. (b) **Der letzte Schritt scheitert:** Auch mit doppelt so vielen Schritten kommen nur 0,41 an;
die Hand bleibt in der Nähe stehen. Der Erfolgs-Kopf S hat „Hand über dem Würfel“ nur von rechts gesehen und erkennt
die Lage von links nicht. Damit fehlt dem Wert dort das Ziel. (c) Nächster Schritt R3d (gleiche Nacht): Der Erfolg
ist ein Wahrnehmungs-Ereignis, das der Arm beim Bewegen auf jeder Seite erlebt. S lernt daher wie P aus beiden Seiten;
einseitig bleibt nur der wache Kopf, also die eingeübte Fertigkeit. Das ist das genaue Gegenstück zur Blick-Studie.

**Belege.** `results/arm_plan.jsonl` (+1 Zeile), `results/robot_live_arm.jsonl` (6 + 2 Zeilen, Tags `r3c_babble`,
`r3c_babble_t20`).

## 2026-12-01 — R3d Arm: ist nur die eingeübte Fertigkeit einseitig, während Bewegung und Erfolg überall erlebt wurden, führt die Vorausschau mit dem im Schlaf aus Träumen gelernten Wert die Hand live auch auf der nie geübten Seite zum Würfel (0,98–1,00; das wache Netz 0,27)

**Frage.** Trägt die Vorausschau auf die nie geübte Seite, wenn Weltmodell und Erfolgs-Kopf aus Erfahrung beider
Seiten stammen, der Wert im Schlaf aus Träumen gelernt ist und nur der wache Kopf einseitig bleibt?

**Gemacht.** Commit 83eab11 (Lauf am 2026-11-30 spät begonnen), lokal (~15 min; S bester Validierungs-Schritt 2250),
Offline-Prüfung, live 100 + 100 Szenen (Tag `r3d_babble_s`). Vorhersage vor dem Lauf (wörtlich aus „Laufend /
offen“):

> - R3d, Phase F am Arm: Erfolg und Bewegung überall erlebt, Fertigkeit nur rechts (2026-11-30). Wie R3c, aber auch
>   S (Hand über dem Würfel) aus den Folgen beider Seiten (`--babble-success`); einseitig bleibt nur der wache Kopf W.
>   V wie R3c im Schlaf (Wert-Iteration auf Träumen). Prüfung wie R3c (offline, live 100 + 100 Szenen, 10 Schritte,
>   Tag `r3d_babble_s`). Vorher gesehen: nichts aus R3d.
>   **Vorhersage vor dem Lauf (2026-11-30):** (1) Live, zurückgehaltene Seite: `look3` ≥ 0,80 am Ende über dem Würfel
>   (R3c 0,40), W unverändert ≤ 0,35. (2) Offline, zurückgehaltene Seite: `look3` ≥ 0,85. (3) Live, gesehene Seite:
>   `look3` ≥ 0,90.

**Ergebnis.**

| Spieler | offline `closer` gesehen / zurückgehalten | live gesehen / zurückgehalten | Abstand am Ende (zurückgehalten) | Schritte bis erreicht (zurückgehalten) |
|---|---|---|---|---|
| W (einseitig) | 0,997 / 0,68 | 0,98 / 0,27 | 9,3 cm | 9,3 |
| `look1` | – | 0,99 / 1,00 | 0,8 cm | 4,8 |
| `look2` | – | 0,97 / 1,00 | 0,7 cm | 4,8 |
| `look3` | 0,99 / 0,99 | 0,99 / 0,98 | 0,9 cm | 4,8 |
| Experte | 1,00 / 1,00 | 0,99 / 1,00 | 0,5 cm | 4,7 |
| random | 0,29 / 0,28 | 0,01 / 0,02 | 7,7 cm | 10,7 |

(Offline-Werte für `look1` / `look2` stehen in `results/arm_plan.jsonl`; hier nur `look3` gezeigt.)

**Vergleich mit der Vorhersage.** (1) Getroffen: `look3` 0,98, W 0,27. (2) Getroffen: 0,99. (3) Getroffen: 0,99.
Bilanz: 3 von 3 getroffen.

**Schluss.** (a) **Planen im Latent ersetzt fehlende Übung:** Hat das System Bewegung und Erfolg auf beiden Seiten
erlebt, aber die Fertigkeit nur auf einer Seite eingeübt, kommt die Vorausschau auf der nie geübten Seite so gut an
wie der Experte (0,98–1,00, 4,8 Schritte), während das eingeübte wache Netz dort scheitert (0,27). Das ist das
Gegenstück zur Blick-Studie am Arm. (b) **Die Reihe R3–R3d zeigt, was wo gebraucht wird:** einseitiges Netz für
alles 0,50; breite Wahrnehmung allein 0,23; dazu Weltmodell aus beiden Seiten und Wert aus Träumen 0,40 (der Weg
stimmt, das Ziel wird von links nicht erkannt); dazu der Erfolg auf beiden Seiten 0,98. (c) **Einschränkungen:** Die
Bewegungen der Daten stammen aus einer halb zielgerichteten Politik, auch links; P und S sehen davon nur Aktion,
nächstes Bild und das Erfolgs-Ereignis, keine Richtung. Ein Seed, eine Wahrnehmung. Offen: ob der Wert aus Träumen
nötig ist oder ein Monte-Carlo-Wert aus beiden Seiten dasselbe leistet (Kontrolle), und dasselbe mit reinem
Zufalls-Bewegen. (d) Für den Roboter heißt das: Aufgabenfreies Bewegen mit Erfolgs-Ereignissen plus Planen im Latent
deckt Lagen ab, in denen die eingeübte Fertigkeit fehlt.

**Belege.** `results/arm_plan.jsonl` (+1 Zeile), `results/robot_live_arm.jsonl` (6 Zeilen, Tag `r3d_babble_s`).

## 2026-12-01 — R3e Arm, Kontrollen zu R3d: ein zweiter Seed bestätigt R3d (nie geübte Seite 0,99–1,00, wach 0,32); ein Wert aus echten Folgen trägt mit drei Schritten Vorausschau genauso (0,99), mit einem Schritt aber schlechter als der Wert aus Träumen (0,83 gegen 1,00)

**Frage.** Ist R3d stabil über Seeds, und braucht es dafür den Wert aus Träumen, oder leistet ein Monte-Carlo-Wert
aus den echten Folgen beider Seiten dasselbe?

**Gemacht.** Commit 560b373, lokal (~1 h für beide, Lernen, Offline-Prüfung, live je 100 + 100 Szenen). Vorhersage
vor dem Lauf (wörtlich aus „Laufend / offen“):

> - R3e, Kontrollen zu R3d (2026-12-01): (A) Wert aus echten Folgen statt aus Träumen: wie R3d, aber V = Monte-Carlo-Wert
>   der realen Folgen beider Seiten (`--v-source mc`); (B) R3d mit Seed 1 (P, S, W, Träume; dieselbe Wahrnehmung).
>   Offline und live wie R3d (Tags `r3e_mcv`, `r3d_babble_s_seed1`). Vorher gesehen: nichts aus R3e.
>   **Vorhersage vor dem Lauf (2026-12-01):** (1) Der Monte-Carlo-Wert trägt auch: Die Daten-Politik geht auf beiden
>   Seiten oft zum Würfel, also kennt er links den Weg; `look3` live auf der nie geübten Seite ≥ 0,90, aber höchstens so
>   gut wie mit Träumen (R3d 0,98). (2) Seed 1 bestätigt R3d: `look3` live zurückgehalten ≥ 0,90, W ≤ 0,40.

**Ergebnis.** Live, nie geübte Seite / gesehene Seite, am Ende über dem Würfel:

| Spieler | R3d Seed 0 (Träume) | R3d Seed 1 (Träume) | R3e (Monte-Carlo-Wert) |
|---|---|---|---|
| W (einseitig) | 0,27 / 0,98 | 0,32 / 0,99 | 0,27 / 0,98 |
| `look1` | 1,00 / 0,99 | 0,99 / 0,99 | 0,83 / 0,84 |
| `look2` | 1,00 / 0,97 | 1,00 / 0,98 | 0,96 / 0,91 |
| `look3` | 0,98 / 0,99 | 0,99 / 0,99 | 0,99 / 0,94 |

Offline `closer` auf der nie geübten Seite: `look3` Seed 1 0,99, Monte-Carlo-Wert 0,98 (W 0,68–0,71).

**Vergleich mit der Vorhersage.** (1) Formal nicht getroffen: Der Monte-Carlo-Wert trägt (0,99 ≥ 0,90), liegt aber
nicht unter den Träumen, sondern gleichauf (0,99 gegen 0,98, innerhalb der Streuung). (2) Getroffen: Seed 1 0,99,
W 0,32. Bilanz: 1 von 2 getroffen.

**Schluss.** (a) **R3d ist stabil:** Zwei Seeds, beide 0,98–1,00 auf der nie geübten Seite. (b) **Für das Ankommen
mit drei Schritten Vorausschau sind die Träume nicht nötig:** Ein Wert aus den echten Folgen beider Seiten leistet
dasselbe. Der Schlüssel in R3d ist also, dass Bewegung und Erfolg auf beiden Seiten erlebt wurden. (c) **Die Träume
machen den Wert aber besser:** Mit nur einem Schritt Vorausschau kommt der Träume-Wert zu 1,00 an, der
Monte-Carlo-Wert zu 0,83, auf der gesehenen Seite ebenso (0,99 gegen 0,84). Der Monte-Carlo-Wert ist der Wert der
halb zufälligen Daten-Politik (Lehre aus G2); die Wert-Iteration in Träumen liefert den Wert des besten Handelns.
Ein guter Wert spart also Vorausschau. (d) Noch offen: Bewegen ganz ohne Zielrichtung (reines Zufalls-Bewegen); dann
gibt es auf der nie geübten Seite weniger Erfolge, und dort sollte der Träume-Wert seinen Vorteil voll ausspielen.

**Belege.** `results/arm_plan.jsonl` (+2 Zeilen), `results/robot_live_arm.jsonl` (12 Zeilen, Tags `r3e_mcv`,
`r3d_babble_s_seed1`).

## 2026-12-01 — R4 Arm: auch aus reinem Zufalls-Bewegen (nur 2,7 % der Folgen treffen den Würfel) führt die Vorausschau mit dem Wert aus Träumen die Hand live auf der nie geübten Seite zum Würfel (0,93 / 0,97, wach 0,27–0,32); der Monte-Carlo-Wert der Zufalls-Politik trägt dort kaum (`look1` 0,36, `look3` 0,81)

**Frage.** Trägt R3d auch, wenn Bewegung und Erfolg nur aus reinem Zufalls-Bewegen stammen, also auf der nie geübten
Seite kaum Erfolge erlebt werden? Und braucht es dann den Wert aus Träumen?

**Gemacht.** Commit d25f8e4 (Roboter-Projekt e54d5fc, Export 20 000 Folgen `reachrand`, lokal 34 min, ein Prozess).
Im vollen Satz kommen 2,6 % (Start rechts) bzw. 2,85 % (Start links) der Folgen je an den Würfel, je rund 500
Erfolgs-Bilder pro Seite; die Probe vor der Vorhersage hatte für links 1,0 % gezeigt (200 Folgen, zu wenig).
Lernen und Offline-Prüfung auf dem Worker, Jobs `20261201-085242-r4_rand_s0` (Träume und Monte-Carlo-Wert, 24 min)
und `20261201-085242-r4_rand_s1` (16 min), je 6 Kerne; S / V bester Validierungs-Schritt 3750 (Seed 0) bzw. 1250
(Seed 1). Live lokal 100 + 100 Szenen, 10 Schritte. Beim ersten Live-Start liefen nur die Szenen des ersten Planers;
der Policy-Server bedient je Start nur einen Client, die beiden anderen wurden mit eigenem Server wiederholt.
`jobs fetch` übernimmt die Arm-Zeilen nicht (es gleicht nach Bench-Schlüsseln ab); sie wurden direkt angehängt.
Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - R4, Phase F am Arm: reines Zufalls-Bewegen (Auftrag Nutzer 2026-12-01). Neu: Export `reachrand` im Roboter-Projekt
>   (Commit e54d5fc dort; dieselben Startlagen wie `reachseq`, aber jede Aktion zufällig; 20 000 Trainingsfolgen).
>   Wie R3d (`arm_plan.py fit --side right --encoder full --babble --babble-success`), aber P, S und V lernen nur aus
>   `reachrand` (`--babble-data rand`, Suffix `_rand`); einseitig bleibt nur der wache Kopf W (Experten-Richtungen,
>   rechte Seite). V im Schlaf aus Träumen (Seeds 0 und 1) und als Kontrolle der Monte-Carlo-Wert der echten
>   Zufalls-Folgen (Seed 0). Lernen und Offline-Prüfung auf dem Worker (`--module arm_plan`, 6 Kerne), live lokal 100 +
>   100 Szenen, 10 Schritte (Tags `r4_rand`, `r4_rand_s1`, `r4_rand_mcv`).
>   Vorher gesehen (offengelegt): 200 Probe-Folgen `reachrand`: nur 2,9 % (Start rechts) bzw. 1,0 % (Start links) der
>   Folgen kommen je an den Würfel (< 1,5 cm), 0,6 % bzw. 0,1 % der Bilder (`reachseq`: 48 % bzw. 14,5 %); ein
>   Rauchtest des Ablaufs auf diesen 200 Folgen mit verkürztem Lernen (250 Updates; Zahlen ohne Aussage, `look3`
>   offline zurückgehalten 0,38 näher).
>   **Vorhersage vor dem Lauf (2026-12-01):** (1) Live, zurückgehaltene Seite, Wert aus Träumen Seed 0: `look3` ≥ 0,80
>   am Ende über dem Würfel, W ≤ 0,35. (2) Dort auch `look1` ≥ 0,80 (der Träume-Wert trägt die Ferne). (3) Der
>   Monte-Carlo-Wert der Zufalls-Politik trägt schlechter: live zurückgehalten `look1` ≤ 0,60 und mindestens 0,20 unter
>   dem Träume-Wert. (4) Seed 1 (Träume): `look3` zurückgehalten ≥ 0,80. (5) Live, gesehene Seite, Seed 0: `look3`
>   ≥ 0,90.

**Ergebnis.** Live, am Ende über dem Würfel, gesehene / nie geübte Seite (Abstand am Ende auf der nie geübten Seite):

| Spieler | Träume Seed 0 | Träume Seed 1 | Monte-Carlo-Wert Seed 0 | R3d Seed 0 (Bezug, 48 % Erfolge) |
|---|---|---|---|---|
| W (einseitig) | 0,98 / 0,27 (9,3 cm) | 0,99 / 0,32 (8,7 cm) | 0,98 / 0,27 | 0,98 / 0,27 |
| `look1` | 0,98 / 0,87 (1,0 cm) | 0,99 / 0,96 (0,8 cm) | 0,54 / 0,36 (4,9 cm) | 0,99 / 1,00 |
| `look2` | 0,98 / 0,91 (0,9 cm) | 0,99 / 0,99 (0,7 cm) | 0,79 / 0,66 (3,0 cm) | 0,97 / 1,00 |
| `look3` | 0,99 / 0,93 (0,8 cm) | 0,98 / 0,97 (0,7 cm) | 0,91 / 0,81 (2,0 cm) | 0,99 / 0,98 |
| Experte / random | 0,99 / 1,00 und 0,01 / 0,02 | | | |

Offline `closer` auf der nie geübten Seite: Träume `look1` 0,98, `look3` 0,99 (beide Seeds); Monte-Carlo `look1`
0,70, `look3` 0,92; W 0,68–0,71. Schritte bis erreicht (nie geübt, `look3`): Träume 5,1 / 4,9, Experte 4,7.

**Vergleich mit der Vorhersage.** (1) Getroffen: `look3` 0,93, W 0,27. (2) Getroffen: `look1` 0,87. (3) Getroffen:
Monte-Carlo `look1` 0,36, 0,51 unter dem Träume-Wert. (4) Getroffen: 0,97. (5) Getroffen: 0,99. Bilanz: 5 von 5.

**Schluss.** (a) **Aufgabenfreies Zufalls-Bewegen reicht:** Mit 2,7 % Erfolgen statt 48 % kommt die Vorausschau auf
der nie geübten Seite zu 0,93–0,97 an (R3d 0,98–1,00), fast so schnell wie der Experte. Die Einschränkung aus R3d
(halb zielgerichtete Daten) ist damit ausgeräumt: P, S und V sehen nur zufällige Bewegungen und das Erfolgs-Ereignis.
(b) **Hier entscheidet der Wert aus Träumen:** Der Monte-Carlo-Wert ist der Wert der Zufalls-Politik; er ist fast
überall nahe 0 und gibt die Richtung kaum an (`look1` 0,36 live). Mit mehr Vorausschau wird es besser (0,81), weil
die Suche den Erfolg selbst findet, sobald er nah genug ist. Die Wert-Iteration auf Träumen macht aus denselben
seltenen Erfolgen den Wert des besten Handelns (`look1` 0,87–0,96). R3e hatte das nur angedeutet (0,83 gegen 1,00),
weil die halb zielgerichteten Daten schon einen brauchbaren Monte-Carlo-Wert lieferten. (c) Etwas schwächer als R3d
und mit mehr Streuung zwischen den Seeds (0,87 / 0,96 bei `look1`): Die Erfolgs-Beispiele sind dünn. (d) Für den
Roboter: Ein Arm, der ohne Aufgabe herumfährt und dabei gelegentlich das Ziel-Ereignis sieht, lernt im Schlaf einen
Wert, mit dem er auch in Lagen ankommt, die er nie geübt hat. Nächster Schritt: den Planer im Schlaf in einen
schnellen Kopf destillieren (keine Suche zur Laufzeit).

**Belege.** `results/arm_plan.jsonl` (+3 Zeilen), `results/robot_live_arm.jsonl` (18 Zeilen, Tags `r4_rand`,
`r4_rand_s1`, `r4_rand_mcv`), Checkpoints `results/checkpoints/arm_plan_side_full_babble_succ_rand*_s*.pt` (nicht im
Repo), Daten `data/robot/reachrand_train.npz` (nicht im Repo, auch im Share).

## 2026-12-01 — R5 Arm: im Schlaf vom Planer gelernt, findet ein schneller Kopf ohne Suche die Hand live auch auf der nie geübten Seite zum Würfel (0,84 / 0,95, Planer 0,93 / 0,97, einseitig geübtes Netz 0,27 / 0,32); im Latent geträumte Zustände taugen dafür so gut wie wiederabgespielte echte (0,84 / 0,94)

**Frage.** Lässt sich der Planer `look3` im Schlaf in einen wachen Kopf übertragen? Die Vorausschau durchsucht je
Schritt 9³ = 729 Aktionsfolgen im Latent, der Kopf soll ohne Suche handeln. Reichen dafür im Latent geträumte
Zustände, oder braucht es wiederabgespielte echte?

**Gemacht.** Commit f0c87ea (`arm_plan.py distill`, `run --distills`). Worker-Job `20261201-105148-r5_distill`
(6 Kerne, vier Läufe parallel): Seeds 0 und 1, je `real` und `dream`, auf den R4-Checkpoints (Wert aus Träumen).
Der Planer beschriftete je 30 000 Zustände. Bei `real` sind die Etiketten über die acht Richtungen gleich verteilt.
Bei `dream` liegen sie zu 75 % auf den Richtungen 3–7, weil die Träume auf der geübten Seite beginnen; die Richtungen
1, 2 und 8 kommen nur auf 600–1550 Beispiele. Bester Validierungs-Schritt von D: 500 (`real`) bzw. 250 (`dream`).
Live lokal mit niedriger Priorität, 100 + 100 Szenen, 10 Schritte, je Checkpoint ein eigener Policy-Server.
Die Arm-Zeilen wurden direkt an `results/arm_plan.jsonl` angehängt.
Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - R5, Phase F am Arm: den Planer im Schlaf in einen schnellen Kopf destillieren (Auftrag Nutzer 2026-12-01). Auf
>   den R4-Checkpoints (Seeds 0 und 1, Wert aus Träumen): Der Planer `look3` beschriftet 30 000 Zustände mit seiner
>   ersten Aktion; ein neuer wacher Kopf D (gleiches MLP wie W, von vorn, Kreuzentropie, Validierungs-Abbruch) lernt
>   sie und ersetzt W; zur Laufzeit keine Suche. Zustände: `real` = Latente zufälliger Bilder aus `reachrand`
>   (Wiederabspielen aufgabenfreier Erfahrung, beide Seiten); `dream` = im Latent geträumt: Start an einem Bild der
>   geübten Seite (reachseq rechts), dann 1–8 zufällige Aktionen durch P. Nirgends Aufgaben-Etiketten. Lernen und
>   Offline-Prüfung auf dem Worker (`--module arm_plan --distills real dream`, 6 Kerne), live lokal 100 + 100 Szenen,
>   10 Schritte, Spieler random, expert, wake (= D) (Tags `r5_<states>_s<seed>`).
>   Vorher gesehen (offengelegt): Rauchtest mit nur 640 Zuständen und 250 Updates, Seed 0: offline zurückgehaltene
>   Seite D `closer` 0,97 (`real`) bzw. 0,82 (`dream`).
>   **Vorhersage vor dem Lauf (2026-12-01):** (1) Live, zurückgehaltene Seite, `real`: D ≥ 0,85 am Ende über dem
>   Würfel bei beiden Seeds (Planer `look3` 0,93 / 0,97, W 0,27 / 0,32). (2) Live, gesehene Seite, `real`: D ≥ 0,95.
>   (3) `dream` liegt auf der zurückgehaltenen Seite unter `real`, aber im Mittel der Seeds ≥ 0,60. (4) Offline,
>   zurückgehaltene Seite, `real`: D `closer` ≥ 0,95.

**Ergebnis.** Live, am Ende über dem Würfel, gesehene / nie geübte Seite (Abstand am Ende auf der nie geübten Seite):

| Spieler | Seed 0 | Seed 1 |
|---|---|---|
| D aus `real` | 0,97 / 0,84 (0,9 cm) | 0,96 / 0,95 (0,7 cm) |
| D aus `dream` | 0,99 / 0,84 (1,3 cm) | 0,97 / 0,94 (0,9 cm) |
| Planer `look3` (R4, Lehrer) | 0,99 / 0,93 (0,8 cm) | 0,98 / 0,97 (0,7 cm) |
| W, nur rechts geübt (R4) | 0,98 / 0,27 (9,3 cm) | 0,99 / 0,32 (8,7 cm) |
| Experte / random | 0,99 / 1,00 und 0,01 / 0,02 | |

Offline `closer` auf der nie geübten Seite: D `real` 0,98 / 0,99, D `dream` 0,96 / 0,97 (Planer `look3` 0,99, W
0,68–0,71). Übereinstimmung mit dem Experten 0,68–0,71, so viel wie beim Planer selbst (0,69). Schritte bis
erreicht (nie geübt): D 5,0–5,6, Planer 4,9–5,1, Experte 4,7.

**Vergleich mit der Vorhersage.**
- (1) Knapp verfehlt: Seed 0 erreicht 0,84 statt ≥ 0,85, also eine Szene zu wenig; Seed 1 erreicht 0,95.
- (2) Getroffen: 0,97 / 0,96.
- (3) Nicht getroffen. Formal liegt `dream` im Mittel um eine Szene unter `real` (0,89 gegen 0,895), Seed 0 ist
  gleich auf. Die vorhergesagte Lücke gibt es aber nicht; der zweite Teil (≥ 0,60) wird weit übertroffen.
- (4) Getroffen: 0,98 / 0,99.

Bilanz: 2 von 4.

**Schluss.**
- (a) **Der Schlaf überträgt den Planer in einen schnellen Kopf.**
  - Der Kopf rechnet nur einen Vorwärtsschritt statt 729 Folgen.
  - Live auf der nie geübten Seite: 0,84 / 0,95 statt 0,27 / 0,32 beim einseitig geübten Netz. Er kommt fast so weit
    wie sein Lehrer (0,93 / 0,97) und fast so schnell.
  - Auf der geübten Seite verliert er nichts.
  - Alles ist aufgabenfrei gelernt: Bewegung, Erfolg, Wert und Beschriftung stammen aus Zufalls-Bewegen und Schlaf.
- (b) **Träume reichen als Stoff.**
  - Zustände, die nur durch das Weltmodell vorgestellt sind (Start auf der geübten Seite, dann 1–8 zufällige
    Schritte), geben einen ebenso guten Kopf wie wiederabgespielte echte Bilder beider Seiten.
  - Das ist bemerkenswert, weil die Etiketten der Träume schief verteilt sind.
  - Die Lücke, die ich erwartet hatte (Vorhersage 3), gibt es nicht. Offen ist, ob der kurze Weg des Abrollens (bis
    8 Schritte reicht von rechts weit nach links) dafür entscheidend ist.
- (c) **Seed 0 bleibt bei Lehrer wie Schüler schwächer.** Lehrer 0,93, Schüler 0,84. Der Kopf übernimmt also auch die
  Schwächen des Lehrers und verliert 0,02–0,09 dazu.
- (d) **Für den Roboter:** Wach handeln mit dem schnellen Kopf, im Schlaf mit Weltmodell und Wert planen und das
  Ergebnis in den Kopf übertragen. Das ist der Kreislauf aus „Wach und Schlaf“, jetzt geschlossen für eine Lage, die
  der Kopf nie geübt hat.

Nächste Schritte:
- Schlaf über mehrere Nächte mit neuer Erfahrung (Lernen während des Handelns).
- Als Gegenstück die Destillation in ein bewiesenes ProveNet-Programm (K-C, PLAN_TRAINER Abschnitt 10).

**Belege.** `results/arm_plan.jsonl` (+4 Zeilen, Feld `distill`), `results/robot_live_arm.jsonl` (12 Zeilen, Tags
`r5_real_s0`, `r5_real_s1`, `r5_dream_s0`, `r5_dream_s1`), Checkpoints
`results/checkpoints/arm_plan_side_full_babble_succ_rand_dist{real,dream}_s{0,1}.pt` (nicht im Repo, auch im Share
unter `results/20261201-105148-r5_distill/checkpoints`).

## 2026-12-01 — R6 Arm: Schlaf über mehrere Nächte mit eigener Erfahrung

**Frage.** Lernt das System eine nie geübte Lage, wenn es abwechselnd am Tag selbst handelt (mit Erkunden) und nachts
aus der neuen Erfahrung Weltmodell, Erfolg und Wert neu lernt und den Planer in den schnellen Kopf überträgt? Wie
viele Nächte braucht es, und leidet die geübte Seite?

**Gemacht.**
> - R6, Phase F am Arm: Schlaf über mehrere Nächte mit neuer Erfahrung (Auftrag Nutzer 2026-12-01). Start wie R3b:
>   Wahrnehmung auf beiden Seiten gelernt, alles andere (Weltmodell P, Erfolg S, Wert V, wacher Kopf) nur aus der
>   geübten Seite (reachseq rechts). Nacht n (Worker, `arm_plan night --babble-data day --days n --distills replay`,
>   Seeds 0 und 1): P, S und V lernen auf der geübten Seite plus der eigenen Erfahrung der Tage 1..n, V im Schlaf aus
>   Träumen; dann wird der Planer `look3` auf wiederabgespielten Bildern dieser Erfahrung in den schnellen Kopf D
>   destilliert (wie R5). Tag n+1 (lokal, MuJoCo, `netresearch_live_arm.py --record`): das System handelt selbst mit
>   D_n und 30 % zufälligen Aktionen in 2000 frischen Szenen beider Seiten, 8 Schritte; die Erfahrung (Bilder, eigene
>   Aktionen, Erfolgs-Ereignis aus dem Simulator) geht in die nächste Nacht. Nächte 0–4, Tage 1–4. Nach jeder Nacht
>   live 100 + 100 Szenen wie bisher (Spieler wake = D und `look3`; Tags `r6_n<n>_s<seed>`, Tage `r6_day<k>_s<seed>`).
>   Vorher gesehen (offengelegt): Rauchtest der Aufzeichnung mit 6 Szenen (Zahlen ohne Aussage), keine Nacht gerechnet.
>   **Vorhersage vor dem Lauf (2026-12-01):** (1) Nacht 0 (nur geübte Seite), live zurückgehalten: D und `look3` je
>   ≤ 0,45 (beide Seeds). (2) Nach Nacht 1: `look3` zurückgehalten ≥ 0,80 bei beiden Seeds. (3) Nach Nacht 1: D
>   zurückgehalten im Mittel der Seeds ≥ 0,70. (4) Nach Nacht 4: D und `look3` zurückgehalten im Mittel der Seeds je
>   ≥ 0,90. (5) Die geübte Seite leidet nicht: D gesehen im Mittel der Seeds ≥ 0,95 nach jeder Nacht. (6) Beim Handeln
>   am Tag (mit Erkunden) steigt der Erfolg auf der zurückgehaltenen Seite von Tag 1 bis Tag 4 (Tag 4 über Tag 1, beide
>   Seeds).

Ablauf vollautomatisch: Nächte auf dem Worker (6 Kerne, je 62–88 min), Tage und Messungen lokal mit niedriger
Priorität (je etwa 18 min), 12:48–20:14. Die Erfahrung eines Tages ist 2000 Folgen zu 8 Schritten, also 16 000
Bilder; nach Tag 4 kommen 8000 eigene Folgen zu den 10 292 der geübten Seite.

**Ergebnis.** Live, am Ende über dem Würfel, nie geübte Seite (in Klammern die geübte Seite), Seeds 0 / 1:

| nach | D | `look3` | Abstand am Ende (D, nie geübt) |
|---|---|---|---|
| Nacht 0 | 0,20 (0,91) / 0,27 (0,99) | 0,24 (0,95) / 0,24 (0,96) | 8,0 / 7,2 cm |
| Nacht 1 | 0,91 (0,99) / 0,92 (0,97) | 0,91 (1,00) / 0,89 (0,96) | 1,5 / 1,5 cm |
| Nacht 2 | 0,99 (0,98) / 0,99 (0,99) | 0,99 (0,99) / 1,00 (0,98) | 0,6 / 0,6 cm |
| Nacht 3 | 0,97 (0,98) / 1,00 (0,96) | 0,99 (1,00) / 0,96 (0,97) | 0,7 / 0,7 cm |
| Nacht 4 | 0,99 (0,98) / 0,99 (1,00) | 0,97 (0,98) / 1,00 (0,99) | 0,6 / 0,8 cm |

Am Tag (D der Vornacht mit 30 % Zufall, 8 Schritte, rund 1000 Szenen je Seite), nie geübte / geübte Seite:
Tag 1 0,14 / 0,58 und 0,19 / 0,59; Tag 2 0,58 / 0,62 und 0,57 / 0,61; Tag 3 0,63 / 0,64 und 0,63 / 0,65; Tag 4
0,65 / 0,63 und 0,63 / 0,63. Mit 30 % Zufall ist um 0,63 die Decke; ab Tag 3 sind beide Seiten gleich.

Offline (Prüffolgen, nie geübte Seite, `closer`): D 0,62 / 0,67 nach Nacht 0, 0,96 / 0,96 nach Nacht 1, ab Nacht 2
0,99. Übereinstimmung mit dem Experten nach Nacht 4: D 0,77 / 0,73, Planer 0,71 / 0,69. Der Schüler liegt hier also
näher am Experten als sein Lehrer.

**Vergleich mit der Vorhersage.**
- (1) Getroffen: D 0,20 / 0,27, `look3` 0,24 / 0,24 (≤ 0,45).
- (2) Getroffen: `look3` 0,91 / 0,89.
- (3) Getroffen, deutlich übertroffen: D im Mittel 0,915 (≥ 0,70).
- (4) Getroffen: D 0,99, `look3` 0,985.
- (5) Getroffen, nach Nacht 0 genau auf der Grenze: D gesehen im Mittel 0,95 (0,91 / 0,99), danach 0,98 / 0,985 /
  0,97 / 0,99. (In einer Zwischenmeldung an den Nutzer hatte ich (5) fälschlich als verfehlt bezeichnet; 0,95 erfüllt
  ≥ 0,95.)
- (6) Getroffen: Tag 1 0,14 / 0,19, Tag 4 0,65 / 0,63.

Bilanz: 6 von 6. Unterschätzt habe ich das Tempo: Schon eine Nacht mit einem Tag Erfahrung reicht für 0,9, zwei
Nächte für 0,99.

**Schluss.**
- (a) **Der Kreislauf aus Handeln und Schlaf lernt eine nie geübte Lage selbst.** Ausgangspunkt ist ein System, das
  die linke Seite nie erlebt hat (0,20–0,27). Am ersten Tag handelt es schlecht, aber mit Erkunden; dabei fallen auf
  der linken Seite nur 14–19 % Erfolge an. Das reicht der ersten Nacht, um Weltmodell, Erfolg und Wert dort zu lernen
  und den Planer in den Kopf zu übertragen: 0,91–0,92. Nach der zweiten Nacht ist die Seite gelernt (0,99).
- (b) **Keine Beschriftung, kein Lehrer von außen.** Das einzige Signal aus der Welt ist das Erfolgs-Ereignis „Hand
  über dem Würfel“. Die Richtung lernt der Kopf vom eigenen Planer im Schlaf.
- (c) **Die geübte Seite leidet nicht** (0,96–1,00 nach jeder Nacht), obwohl die Erfahrung ab Tag 2 zur Hälfte von
  links kommt.
- (d) **Gegenüber R4/R5 ist weniger nötig:** Dort lag zufälliges Bewegen beider Seiten schon vor. Hier holt sich das
  System die Erfahrung selbst, und schon ein Tag mit seiner eigenen (noch schlechten) Politik genügt.
- (e) **Für den Roboter:** Das ist das Schema für Lernen während des Handelns. Tagsüber mit dem schnellen Kopf
  handeln und aufzeichnen, nachts im Latent lernen, planen und übertragen. Grenze: Die Welt hier ist einfach (eine
  Aufgabe, ein Erfolgs-Ereignis aus dem Simulator). Offen sind ein Erfolgs-Signal ohne Simulator, mehrere Aufgaben
  und ob alte Erfahrung bei wechselnder Welt vergessen werden darf.

**Belege.** `results/robot_live_arm.jsonl` (+28 Zeilen, Tags `r6_n<0–4>_s<0,1>`, `r6_day<1–4>_s<0,1>`),
`results/arm_plan.jsonl` (+20 Zeilen, Feld `days`), Tagesdaten `data/robot/r6day_s{0,1}_d{1–4}.npz` im Share,
Checkpoints `results/checkpoints/arm_plan_side_full_babble_succ_day{0–4}_distreplay_s{0,1}.pt` (nicht im Repo; im
Share unter `results/20261201-*-r6_n*/checkpoints`), Abbildung Wiki `images/arm_nights.png`. Jobs
`20261201-124848-r6_n0`, `-141028-r6_n1`, `-155714-r6_n2`, `-172515-r6_n3`, `-185159-r6_n4` (alle Commit 40a7126).

## 2026-12-01 — K-A: ein bewiesenes ProveNet-Programm steuert den Arm live, mit unserer Wahrnehmung als Code

**Frage.** Kann ein Programm von ProveNet, synthetisiert und bewiesen nur aus der geübten Seite, den Arm live zum
Würfel führen, auch auf der nie geübten Seite? Und trägt es, wenn nicht der Simulator, sondern unser eingefrorenes
Netz den Code (die Hand-Zelle) aus dem Kamerabild liefert?

**Gemacht.**
> - K-A, Kopplung mit ProveNet am Arm (PLAN_TRAINER Abschnitt 10, Stufe K0): ProveNet hat aus `arm_codes_train.csv`
>   nur mit `side = 0` (geübte Seite) ein Programm code → Aktion synthetisiert und bewiesen; geliefert als
>   Wahrheitstabelle über alle 65 536 Codes (`results/provenet/ka_truth_table_v0.csv`, ProveNet exp30). Live in MuJoCo
>   (`netresearch_live_arm.py --table`, 100 + 100 Szenen, Saat 77000, 10 Schritte, wie R3–R6), zwei Spieler: `table` =
>   Zellen aus dem Simulator; `tablenet` = Hand-Zelle so, wie unser eingefrorenes Netz mit breiter Wahrnehmung
>   (`robot_handcell`, layer_s) sie aus der Fovea liest (Würfel-Zelle aus dem Simulator, der Blick ruht auf dem
>   Würfel); dazu `expert` zur Kontrolle.
>   Vorher gesehen (offengelegt): ProveNets Offline-Zahlen und meine Nachprüfung auf `arm_codes_test.csv`
>   (Übereinstimmung mit dem Experten geübt 0,804, zurückgehalten 0,664; Obergrenze 0,81 / 0,78); die Lesegenauigkeit
>   des Netzes für die Hand-Zelle (Spalte 0,79, Zeile 0,81, beide auf ±1 genau 0,93); ein Funktionstest mit 4 Szenen
>   (Zahlen nicht angesehen).
>   **Vorhersage vor dem Lauf (2026-12-01):** (1) `table`: am Ende über dem Würfel, geübte Seite ≥ 0,85, zurückgehaltene
>   ≥ 0,75. (2) `tablenet` liegt je Seite höchstens 0,15 unter `table`. (3) `tablenet` zurückgehalten ≥ 0,60, also
>   deutlich über dem einseitig geübten wachen Kopf W (0,27 / 0,32). (4) Beide Tabellen-Spieler bleiben auf der
>   zurückgehaltenen Seite unter dem Kopf D nach vier Nächten R6 (0,99), je ≤ 0,95.

ProveNet-Seite (laut ihrer Antwort über ACC, nicht von uns geprüft außer der Tabelle): 12-Bit-Ring1D(4)-Programm,
Synthese nur aus 120 744 Bildern mit `side = 0`, Eigenschaften über alle 65 536 Codes per SAT bewiesen (gültiger
Aktionsbereich, 0xFFFF → 5, strikte Annäherung, Geometrie), C99-Export 544 B Code. Unsere Nachprüfung der Tabelle auf
`arm_codes_test.csv` gibt ihre Zahlen genau wieder (0,8041 / 0,6635).

**Ergebnis.** Live, am Ende über dem Würfel, 100 + 100 Szenen (Abstand am Ende):

| Spieler | geübte Seite | nie geübte Seite |
|---|---|---|
| `expert` | 0,99 (0,6 cm) | 1,00 (0,5 cm) |
| `table` (Zellen aus dem Simulator) | 0,91 (0,8 cm) | 0,65 (1,4 cm) |
| `tablenet` (Hand-Zelle von unserem Netz gelesen) | 0,90 (0,9 cm) | 0,59 (2,2 cm) |
| zum Vergleich: wacher Kopf W, nur rechts geübt (R4) | 0,98–0,99 | 0,27 / 0,32 |
| zum Vergleich: D nach vier Nächten R6 | 0,98 / 1,00 | 0,99 / 0,99 |

Auf der nie geübten Seite ist „irgendwann erreicht“ gleich „am Ende über dem Würfel“ (0,65 / 0,59): Die Fehlschläge
kommen nie an, die Hand bleibt im Mittel knapp außerhalb von 1,5 cm stehen oder pendelt. Offline (Testbilder, nie
geübte Seite) liegt die Tabelle in 4,1 % um zwei und mehr Oktanten daneben (geübt 0,2 %), und in den Zellen um den
Würfel bleibt sie in 49 % stehen, wo der Experte nie bleibt. Vermutete Ursache (nicht live geprüft): Eine Zelle
neben dem Würfel liegt links wegen der Perspektive der Kamera metrisch weiter weg als rechts. Das Programm hat
„hier bleiben“ von rechts gelernt und hält links zu früh an (ProveNet weist selbst auf die Parallaxe hin).

**Vergleich mit der Vorhersage.**
- (1) Halb getroffen, zählt als verfehlt: geübte Seite 0,91 (≥ 0,85), nie geübte Seite 0,65 statt ≥ 0,75.
- (2) Getroffen: `tablenet` liegt 0,01 (geübt) und 0,06 (nie geübt) unter `table`.
- (3) Knapp verfehlt: 0,59 statt ≥ 0,60, eine Szene zu wenig. Über W (0,27 / 0,32) liegt es deutlich.
- (4) Getroffen: 0,65 und 0,59 (≤ 0,95).

Bilanz: 2 von 4. Überschätzt habe ich, wie gut ein Programm, das nur Zellen der geübten Seite gesehen hat, auf die
andere Seite überträgt.

**Schluss.**
- (a) **Die Kopplung funktioniert.** Unser eingefrorenes Netz liefert die Hand-Zelle (auf eine Zelle genau nur zu
  0,79–0,81), das bewiesene Programm wählt den Schritt. Die Wahrnehmung kostet fast nichts: 0,01 auf der geübten
  und 0,06 auf der nie geübten Seite. Ein Programm von 544 Byte steuert damit den Arm auf der geübten Seite zu 0,90.
- (b) **Auf der nie geübten Seite überträgt das Programm besser als unser einseitig geübtes Netz** (0,59–0,65
  gegen 0,27–0,32): Die Struktur des Programms (Ring, Geometrie) verallgemeinert über die Seite hinweg, das Netz
  nicht.
- (c) **Aber es kommt nicht an die Systeme heran, die die Seite erlebt haben** (Vorausschau R4 0,93–0,97, D nach
  R6 0,99). Ohne Erfahrung links fehlt die Kenntnis, wann man links da ist.
- (d) **Nächste Schritte für ProveNet (Vorschlag):**
  - Version mit der eigenen Erfahrung des Systems: ProveNet synthetisiert auf den R6-Tagesdaten (beide Seiten,
    Aktionen und Erfolg aus dem eigenen Handeln, keine Experten-Etiketten) und lernt „bleiben“ aus dem
    Erfolgs-Ereignis.
  - K-B (Capture-Go-Taktik-Orakel), wie in `results/provenet/SPEC.md`.

**Belege.** `results/robot_live_arm.jsonl` (+3 Zeilen, Tag `ka_v0`, Feld `table`),
`results/provenet/ka_truth_table_v0.csv`, rdf_thalamus_sml `src/pc_cvnn/netresearch_live_arm.py --table`, NetResearch
`scripts/policy_server.py` Op `arm_cells`. ProveNet: `experiments/brains/exp30_*`, `exports/ka_arm_provenet.c`.

## 2026-12-01 — K-B: ein bewiesenes ProveNet-Taktik-Orakel in unserer Capture-Go-Vorausschau

**Frage.** Spielt unsere Vorausschau im Latent (gelerntes V und P) mit dem Taktik-Orakel von ProveNet so gut wie mit
den Regeln? Und was kostet es, wenn unser Latent das Brett liest, das dem Orakel gegeben wird?

**Gemacht.**
> - K-B, Kopplung mit ProveNet an Capture-Go (PLAN_TRAINER Abschnitt 10, Stufe K0): ProveNet liefert einen bewiesenen
>   Taktik-Kernel (me, op) → (legal, cap, reply_cap[25]) (ProveNet Commit a35efa5; laut ProveNet 7 Instruktionen,
>   6 Theoreme bewiesen). Seine Testausgaben stimmen mit `cg_positions_test.csv` auf allen 554 Stellungen und 29
>   Feldern bit-genau überein (von mir geprüft). Neu in `cg_value.py`: Spieler `look_kb` (Orakel auf dem wahren Brett
>   statt C, E, O; Fang → 1, fangende Antwort möglich → −1, sonst Mittel von V(P(h, a, b)) über die leeren Punkte b)
>   und `look_kbnet` (dasselbe auf dem Brett, das ein linearer Leser aus unserem Latent liest; ein Zug, der auf dem
>   wahren Brett illegal ist, wird abgelehnt und die Partie zählt als verloren). Das Orakel rechnet bei uns mit
>   unseren Regeln wie `provenet_batch.py`; alle abgefragten Bretter werden gespeichert und an ProveNet geschickt.
>   Stimmt der Kernel dort überall bit-genau, wären die Partien mit dem Kernel dieselben. Lauf wie G2b (30 000
>   Partien, 10 % Validierung, 6000 Schritte, eps 0,4), Seeds 0–1, Spieler `wake`, `look_rules`, `look_kb`,
>   `look_kbnet`, je 300 Partien gegen Zufalls- und Tiefe-1-Gegner, Worker.
>   Vorher gesehen (offengelegt): Funktionstest mit 300 Partien und 4 Spielen (nur die Lesegenauigkeit angesehen: je
>   Punkt 0,984, ganzes Brett 0,757; keine Spielzahlen).
>   **Vorhersage vor dem Lauf (2026-12-01):** (1) `look_kb` liegt gegen den Zufallsgegner im Mittel der Seeds höchstens
>   0,05 neben `look_rules` (gleiche Taktik, nur O über leere statt legale Punkte). (2) `look_kb` gegen den
>   Zufallsgegner ≥ 0,85 Rendite. (3) Brett-Leser auf den Validierungsstellungen: je Punkt ≥ 0,99, ganzes Brett
>   ≥ 0,85. (4) `look_kbnet` gegen den Zufallsgegner höchstens 0,15 unter `look_kb`; abgelehnte Züge in ≤ 5 % der
>   Partien. (5) Gegen den Tiefe-1-Gegner bleiben alle drei Vorausschau-Spieler unter `wake` (wie G2b).

Erster Start (Job `kb_v0`) nach 4 min ohne Ergebnis abgebrochen: Der Pfad zum eingefrorenen Netz zeigte auf diesen
Rechner (behoben in ac41591, Netz im Share unter `data/robot`). Gelaufen: Job `20261201-212415-kb_v0b`, Worker,
19 min.

**Ergebnis.** Rendite (Sieg +1, Niederlage −1), je 300 Partien, Seeds 0 / 1:

| Spieler | gegen Zufallsgegner | gegen Tiefe-1-Gegner |
|---|---|---|
| `wake` | 0,92 / 0,88 | −0,02 / −0,01 |
| `look_rules` (Regeln für C, E, O) | 0,93 / 0,85 | −0,26 / −0,48 |
| `look_kb` (Orakel, wahres Brett) | 0,91 / 0,85 | −0,26 / −0,46 |
| `look_kbnet` (Orakel, Brett aus dem Latent gelesen) | 0,79 / 0,74 | −0,44 / −0,62 |

Brett-Leser (linear, auf den Validierungsstellungen): je Punkt 0,997, ganzes Brett richtig 0,928. Im Spiel war das
gelesene Brett in 8–11 % der eigenen Züge falsch (Zufallsgegner) und in 25–37 % (Tiefe-1-Gegner, dessen Stellungen
nicht in den Trainingspartien vorkommen). Abgelehnte Züge (auf dem wahren Brett illegal, Partie verloren): 18 und 17
von 300 Partien gegen den Zufallsgegner (6,0 % / 5,7 %), 101 und 168 gegen den Tiefe-1-Gegner.

Abgefragt hat das Orakel 4688 verschiedene Bretter (beide Seeds, alle Spieler), darunter auch fehlgelesene. Sie
liegen in `results/provenet/kb_queries_v0.csv` und gehen an ProveNet zur Prüfung auf Bit-Gleichheit; unsere
erwarteten Ausgaben stehen in `kb_queries_v0_expected.csv`. Bis zur Bestätigung gilt das Ergebnis für die
Schnittstelle, für den Kernel nur über seine Testprüfung (554 von 554 bit-genau).

**Vergleich mit der Vorhersage.**
- (1) Getroffen: `look_kb` 0,883 gegen `look_rules` 0,893 im Mittel (Abstand 0,01).
- (2) Getroffen: 0,883 (Seed 1 mit 0,853 knapp darüber).
- (3) Getroffen: 0,997 je Punkt, 0,928 ganzes Brett.
- (4) Halb getroffen, zählt als verfehlt: Der Verlust beträgt 0,117 (≤ 0,15), aber abgelehnte Züge gibt es in 5,7–6,0 %
  der Partien statt ≤ 5 %.
- (5) Getroffen: Gegen den Tiefe-1-Gegner liegen alle Vorausschau-Spieler unter `wake`.

Bilanz: 4 von 5.

**Schluss.**
- (a) **Das bewiesene Orakel ersetzt die Regeln vollständig.** Mit ihm spielt die Vorausschau so gut wie mit den
  Regeln (0,88 gegen 0,89) und wie das wache Netz (0,90). Der Engpass aus G2b/G2c (gelernte Taktik 0,24–0,37) ist
  damit durch ein Modul von wenigen Byte geschlossen, das wir nicht lernen mussten.
- (b) **Die Wahrnehmung kostet hier mehr als am Arm** (0,12 statt 0,01–0,06). Fast der ganze Verlust kommt von
  abgelehnten Zügen: Ein einziger falsch gelesener Punkt reicht, damit das Orakel einen besetzten Punkt für legal
  hält. Ein diskreter, exakter Leser braucht ein exaktes Bild: 0,997 je Punkt ist für 25 Punkte zu wenig.
- (c) **Außerhalb der Trainingsverteilung bricht der Leser ein** (25–37 % falsch gelesene Züge gegen den
  Tiefe-1-Gegner). Das ist kein Problem des Orakels, sondern unseres Lesers.
- (d) **Nächste Schritte:**
  - Ein Leser, der Unsicherheit meldet. Zum Beispiel nur Punkte übergeben, die sicher gelesen sind, und unsichere
    Züge meiden; oder das Orakel über mehrere wahrscheinliche Bretter fragen.
  - Das ist genau der Ansatz für K1/K2: Unser Netz lernt, die Codes so zu schreiben, wie das Programm sie braucht.

**Belege.** `results/cg_value_kb.jsonl` (2 Zeilen; Feld `board_reader`, `look_kbnet` mit `illegal`,
`misread_turns`), `results/provenet/kb_queries_v0.csv` (4688 Bretter), `kb_queries_v0_expected.csv`; Commits 91af92b,
ac41591; ProveNet Commit a35efa5 (Testausgaben `exp31_kb_cg_test_predictions.csv`).

## 2026-12-02 — K-B Nachprüfung: ProveNets Kernel stimmt auf allen 4688 im Spiel abgefragten Brettern bit-genau

**Frage.** Hätte ProveNets bewiesener Kernel in den Partien von K-B v0 (Eintrag 2026-12-01) dieselben Ausgaben
geliefert wie unser Orakel, das dort mit unseren Regeln rechnete?

**Gemacht.** ProveNet hat die 4688 abgefragten Bretter (`results/provenet/kb_queries_v0.csv`) durch seinen
Kernel gerechnet (ProveNet-Commit 852db30) und als `results/provenet/kb_queries_v0_provenet.csv` zurückgegeben.
Wir haben sie Spalte für Spalte (`legal`, `cap`, `reply_cap_0..24`) mit `kb_queries_v0_expected.csv` verglichen.
Ihren Code haben wir nicht ausgeführt, verglichen werden nur die Daten.

**Ergebnis.** 4688 / 4688 Bretter, dieselben Schlüssel (me, op), 0 Abweichungen. Darunter sind auch die
fehlgelesenen Bretter aus `look_kbnet`, die im Spiel nie vorkommen können.

**Vergleich mit der Vorhersage.** Keine eigene Vorhersage. Die Prüfung war im Eintrag K-B v0 als offen vermerkt.

**Schluss.** Alle Partien von K-B v0 wären mit ProveNets Kernel identisch verlaufen. Die Zahlen dort (0,88 auf dem
wahren, 0,77 auf dem gelesenen Brett) gelten damit für das bewiesene Modul selbst.

ProveNet schlägt für K1 eine dritte 25-Bit-Maske `uncertain` vor (Punkte, die unser Leser nicht sicher liest).
`legal & ~uncertain` gäbe dann Züge, die nie abgelehnt werden. Das ist ein Kandidat für den nächsten Schritt
(Leser mit Unsicherheit).

**Belege.** `results/provenet/kb_queries_v0.csv`, `kb_queries_v0_expected.csv`, `kb_queries_v0_provenet.csv`.

## 2026-12-02 — K-A v1: aus unserer eigenen Erfahrung synthetisiert, steuert ein bewiesenes ProveNet-Programm den Arm live auch auf der nie geübten Seite (0,96 mit wahren, 0,91 mit gelesenen Zellen; v0 aus Expertenetiketten 0,65 / 0,59)

**Frage.** In v0 (Eintrag 2026-12-01) hat ProveNet aus Expertenaktionen der geübten Seite synthetisiert. Kann es
ein Programm Code → Schritt allein aus dem gewinnen, was unser System selbst erlebt hat? Das sind die R6-Tage mit
Zelle vorher und nachher, eigener Aktion und Erfolgsbit, ohne Experte und ohne Abstand. Und wie viel trägt dafür
schon Tag 1, als unser System links noch kaum Erfolg hatte (0,16)?

**Gemacht.**
- Export `scripts/provenet_ka_v1.py` → `results/provenet/ka_v1_transitions.csv`: 128 000 Schritte, Tage 1–4,
  Seeds 0 und 1, beide Startseiten.
- ProveNet (laut ihrer ACC-Antwort, nicht von uns geprüft außer den Tabellen):
  - Sie bauen aus den Übergängen ein geglättetes empirisches Modell (257 Zustände) und optimieren darin ein
    12-Bit-Ring1D(4)-Programm auf Erfolg am Ende (Horizont 10).
  - Die Eigenschaften sind über alle 65 536 Codes bewiesen; der C99-Export ist 544 B groß.
  - v1a ist nur aus Tag 1 synthetisiert, v1b aus allen Tagen.
- Live in MuJoCo (`netresearch_live_arm.py --table`): je Tabelle `table` (wahre Zellen) und `tablenet` (Hand-Zelle
  von unserem eingefrorenen Netz gelesen, `arm_cells`), 100 + 100 Szenen, dieselben wie in v0 (`scene_seed` 77000).
  Lokal mit niedriger Priorität, je Tabelle ein frischer Server.

> - **K-A v1 (live in MuJoCo, gestartet 2026-12-02):** ProveNet hat aus unseren R6-Tagesdaten
>   (`ka_v1_transitions.csv`: nur eigene Aktionen und Erfolgsbit, kein Experte) zwei Tabellen synthetisiert: v1a nur
>   aus Tag 1, v1b aus allen Tagen. Je Tabelle laufen `table` (wahre Zellen) und `tablenet` (Hand-Zelle von unserem
>   Netz gelesen), 100 + 100 Szenen, dieselben Szenen wie in v0. Vorher gesehen:
>   - ProveNets eigene Schätzung im empirischen Modell (v1a 0,96 / 0,98, v1b 0,98 / 0,99; für v0 schätzten sie
>     0,94 / 0,92, live waren es 0,91 / 0,65);
>   - die Übereinstimmung mit v0 auf den Codes mit Würfel in (7, 7): 0,70 (v1a) und 0,75 (v1b).
>   Live ist nichts gesehen.
>   **Vorhersage vor dem Lauf (2026-12-02):**
>   - (1) v1b `table`: geübte Seite ≥ 0,85, zurückgehaltene ≥ 0,75.
>   - (2) v1b `table` zurückgehalten liegt mindestens 0,05 über v0 `table` (0,65).
>   - (3) v1a `table` zurückgehalten liegt unter v1b `table` zurückgehalten, weil Tag 1 links kaum Erfolge hat.
>   - (4) `tablenet` liegt bei beiden Tabellen je Seite höchstens 0,15 unter `table`.
>   - (5) Alle Tabellen-Spieler bleiben auf der zurückgehaltenen Seite ≤ 0,95, also unter D nach R6 (0,99).

**Ergebnis.** Live, am Ende über dem Würfel, geübte / nie geübte Seite (Abstand am Ende auf der nie geübten
Seite):

| Spieler | v0 (Experte, nur geübte Seite) | v1a (eigene Erfahrung, Tag 1) | v1b (eigene Erfahrung, Tage 1–4) |
|---|---|---|---|
| `table` (wahre Zellen) | 0,91 / 0,65 (1,4 cm) | 0,94 / 0,91 (1,2 cm) | 0,97 / 0,96 (1,0 cm) |
| `tablenet` (gelesene Zelle) | 0,90 / 0,59 (2,2 cm) | 0,89 / 0,89 (1,5 cm) | 0,98 / 0,91 (1,7 cm) |

Experte in denselben Szenen 0,99 / 1,00, D nach R6 0,99 / 0,99. Schritte bis erreicht auf der nie geübten Seite
(`table`): v1a 5,1, v1b 5,0, Experte 4,7.

**Vergleich mit der Vorhersage.**
- (1) Getroffen: 0,97 / 0,96.
- (2) Getroffen: 0,96 gegen 0,65, also 0,31 darüber.
- (3) Getroffen, aber knapp: 0,91 gegen 0,96, das sind 5 von 100 Szenen.
- (4) Getroffen: Der größte Abstand ist 0,05 (v1a geübt, v1b nie geübt).
- (5) Verfehlt: v1b `table` erreicht auf der nie geübten Seite 0,96 (> 0,95); die anderen drei liegen darunter.

Bilanz: 4 von 5. Unterschätzt habe ich, wie viel schon Tag 1 trägt.

**Schluss.**
- (a) **Eigene Erfahrung ersetzt den Experten und überträgt besser.** Ohne ein einziges Expertenetikett schlägt das
  Programm v0 mit wahren Zellen auf beiden Seiten (mit gelesenen Zellen geübt v1a 0,89 gegen 0,90, sonst auch). Auf der nie geübten Seite liegt es mit wahren Zellen 0,26–0,31 und mit gelesenen
  0,30–0,32 darüber.
- (b) **Schon Tag 1 genügt fast.** Unser System hatte links nur 0,16 Erfolg, die Episoden dort enthielten aber
  30 % Zufallsschritte und Erfolge in der Nähe des Würfels. Daraus allein kommt das Programm auf 0,91 / 0,89. Unser
  eigenes Netz brauchte dafür eine Nacht Schlaf: D nach Nacht 1 hatte 0,91–0,92.
- (c) **Die Wahrnehmung kostet weiter wenig:** höchstens 0,05.
- (d) **Unser Planer bleibt vorn, aber knapp.** D nach vier Nächten kommt auf 0,99 / 0,99. Das bewiesene Programm
  aus denselben Daten erreicht 0,97 / 0,96 und ist 544 Byte groß. Die Lücke ist kleiner als zwischen v0 und D.
- (e) **ProveNets Modellschätzung ist diesmal realistisch:** v1b 0,98 / 0,99 geschätzt, live 0,97 / 0,96. Für v0
  lag die Schätzung auf der nie geübten Seite um 0,27 daneben. Ihr Modell aus Übergängen beider Seiten kennt die
  linke Seite, das Expertenmodell aus v0 kannte sie nicht.

**Belege.** `results/provenet/ka_v1_transitions.csv`, `ka_truth_table_v1a.csv`, `ka_truth_table_v1b.csv`,
`results/robot_live_arm.jsonl` (5 Zeilen `ka_v1a` / `ka_v1b`), `scripts/provenet_ka_v1.py`; ProveNet-Commit 852db30.

## 2026-12-02 — K-B v1: ein Leser, der unsichere Punkte meldet, beseitigt fast alle abgelehnten Züge (Tiefe-1-Gegner 101 / 168 → 12 / 16), der Ertrag steigt aber kaum; der Engpass wandert von der Legalität zur Bewertung auf dem falsch gelesenen Brett

**Frage.** In K-B v0 (2026-12-01) verlor die Vorausschau mit dem aus dem Latent gelesenen Brett vor allem durch
abgelehnte Züge: Ein falsch gelesener Punkt genügte, damit das Orakel einen besetzten Punkt oder einen
Selbstmordzug für legal hielt. Hilft es, wenn der Leser meldet, wo er unsicher ist, und nur sichere Züge
erlaubt sind?

**Gemacht.** `netresearch/cg_value.py`, Spieler `look_kbsafe`:
- **Unsicherheitsmaske:** Der Leser bildet aus seinen Klassenwerten die Maske `uncertain`.
- **Schwelle tau:** Sie ist auf den Validierungsstellungen festgelegt, sodass 99 % der falsch gelesenen Punkte
  markiert sind. tau = 0,47; markiert sind 8 % der Punkte, 0,1 % der Bretter haben einen falsch gelesenen Punkt
  ohne Markierung.
- **Erlaubte Züge:** `legal & ~uncertain`, die außerdem legal bleiben, wenn die unsicheren Punkte als Gegner und als
  leer gelesen werden. Bleibt kein Zug übrig, gilt `legal`.
- **Lauf:** Worker-Job `20261202-083440-kb_v1`, sonst wie v0.
- **Export für ProveNet** (`scripts/provenet_kb_export.py`):
  - `results/provenet/kb_queries_v1.csv` mit `kb_queries_v1_expected.csv`: 11 486 abgefragte Bretter;
  - `kb_uncertain_v1_expected.csv`: 3980 Tripel (me, op, uncertain) mit `safe_legal`.

> - **K-B v1: Leser mit Unsicherheit (Worker-Job `kb_v1`, gestartet 2026-12-02):**
>   - Aufbau wie K-B v0: 30 000 Partien, `--val 0.1`, Seeds 0 und 1, je 300 Partien gegen den Zufallsgegner und
>     gegen den Tiefe-1-Gegner.
>   - Neuer Spieler `look_kbsafe`:
>     - Der Leser meldet eine 25-Bit-Maske `uncertain`: Punkte, deren Abstand zwischen bester und zweitbester
>       Klasse unter tau liegt.
>     - tau wird auf den Validierungsstellungen so gewählt, dass 99 % der falsch gelesenen Punkte markiert sind.
>     - Erlaubt sind nur Züge in `legal & ~uncertain`, die außerdem legal sind, wenn man die unsicheren Punkte als
>       Gegner liest (pessimistisch) und wenn man sie als leer liest (optimistisch).
>   - Vorher gesehen nur der Rauchtest (600 Partien, schwacher Leser, 20 Spiele): Mit `legal & ~uncertain` allein kam
>     ein Selbstmordzug durch, weil nur ein Nachbar falsch gelesen war. Daher gibt es die Prüfung über die beiden
>     Brettvarianten. Live-Werte des echten Laufs habe ich nicht gesehen.
>   **Vorhersage vor dem Lauf (2026-12-02):**
>   - (1) Gegen den Zufallsgegner endet höchstens 1 % der Partien von `look_kbsafe` mit einem abgelehnten Zug, je
>     Seed ≤ 3 von 300 (v0: 18 / 17).
>   - (2) Gegen den Zufallsgegner liegt `look_kbsafe` im Mittel beider Seeds höchstens 0,05 unter `look_kb`
>     (v0: 0,88).
>   - (3) Gegen den Tiefe-1-Gegner sinken die abgelehnten Züge mindestens auf die Hälfte (v0: 101 / 168).
>   - (4) Gegen den Tiefe-1-Gegner liegt `look_kbsafe` im Mittel mindestens 0,10 über `look_kbnet`.
>   - (5) Die Abdeckung der falsch gelesenen Punkte im Spiel ist gegen den Zufallsgegner ≥ 0,97 und gegen den
>     Tiefe-1-Gegner niedriger, weil solche Stellungen nicht im Training vorkommen.
>   - (6) `look_kbnet` wiederholt die v0-Werte je Seed und Gegner auf ±0,02 (gleiche Seeds).

**Ergebnis.** Ertrag je 300 Partien, Seed 0 / Seed 1:

| Spieler | Zufallsgegner | abgelehnte Züge | Tiefe-1-Gegner | abgelehnte Züge |
|---|---|---|---|---|
| `look_kb` (wahres Brett) | 0,91 / 0,85 | – | −0,26 / −0,46 | – |
| `look_kbnet` (gelesen, v0) | 0,79 / 0,74 | 18 / 17 | −0,44 / −0,62 | 101 / 168 |
| `look_kbsafe` (gelesen, mit Unsicherheit) | 0,84 / 0,75 | 4 / 4 | −0,42 / −0,63 | 12 / 16 |

Im Spiel:
- **Markierte Punkte je Zug:** 3,2 / 2,7 gegen den Zufallsgegner, 5,1 / 5,7 gegen den Tiefe-1-Gegner.
- **Falsch gelesene Punkte je Zug:** 0,14 / 0,12 und 0,64 / 0,49.
- **Abdeckung** (Anteil der falsch gelesenen Punkte, die markiert sind): 0,986 / 0,983 und 0,991 / 0,998.
- **Kein sicherer Zug übrig:** 11 / 10 und 19 / 25 Züge. Dann spielt der Spieler einen Zug aus `legal`. Wie viele
  der verbliebenen Ablehnungen daher kommen, ist nicht protokolliert.
- **Partien werden länger:** Mit Unsicherheit dauern sie länger (Züge 1587 statt 1524 usw.). Partien, die vorher
  durch einen abgelehnten Zug endeten, laufen jetzt weiter.

**Vergleich mit der Vorhersage.**
- (1) Verfehlt: Je Seed endeten 4 Partien mit einem abgelehnten Zug, vorhergesagt waren ≤ 3 (1,3 % statt ≤ 1 %).
- (2) Verfehlt: Im Mittel 0,79 gegen 0,88 für `look_kb`, das sind 0,09 statt ≤ 0,05 Abstand.
- (3) Getroffen: Die Ablehnungen sinken von 101 / 168 auf 12 / 16.
- (4) Verfehlt: Im Mittel −0,53 gegen −0,53, keine Verbesserung (vorhergesagt ≥ 0,10).
- (5) Verfehlt: Gegen den Zufallsgegner trifft ≥ 0,97 zu (0,986 / 0,983). Gegen den Tiefe-1-Gegner ist die Abdeckung
  aber höher (0,991 / 0,998), nicht niedriger. Die Schwelle markiert dort mehr Punkte (5–6 je Zug).
- (6) Getroffen: `look_kbnet` wiederholt v0 exakt.

Bilanz: 2 von 6. Falsch war die Annahme, dass die abgelehnten Züge die Partien kosten. Diese Partien gehen jetzt
auf andere Weise verloren.

**Schluss.**
- (a) **Die Unsicherheit wirkt, wofür sie gebaut ist.** Gegen den Tiefe-1-Gegner fallen die Ablehnungen auf
  ein Zehntel, obwohl dort 25–39 % der Züge auf einem falsch gelesenen Brett beruhen. Der Leser weiß also, wo er
  sich irrt, auch in Stellungen, die er nicht trainiert hat. Er markiert dort einfach mehr.
- (b) **Der Ertrag folgt nicht.** Gegen den Tiefe-1-Gegner gewinnt der Spieler keine Partie zusätzlich. Ein
  falsch gelesener Punkt verfälscht auch `cap` und `reply_cap`: Ein übersehenes Atari bleibt übersehen, ob der Zug
  legal ist oder nicht. Der Engpass verschiebt sich von der Legalität zur Bewertung.
- (c) **Der Abstand zum wahren Brett** ist gegen den Zufallsgegner etwas kleiner geworden (Seed 0: 0,07 statt
  0,12). Gegen den Tiefe-1-Gegner ist er unverändert (0,16–0,17).
- (d) **Nächster Schritt:** Auch die Bewertung braucht die Unsicherheit, zum Beispiel eine pessimistische
  `reply_cap` über die unsicheren Punkte (unsicher als Gegner gelesen), oder ein Leser, der auf Stellungen gegen
  den Tiefe-1-Gegner nachlernt.

**Belege.** `results/cg_value_kb.jsonl` (2 Zeilen `tag` kb_v1), Worker-Job `20261202-083440-kb_v1`,
`results/provenet/kb_queries_v1*.csv`, `kb_uncertain_v1_expected.csv`, `scripts/provenet_kb_export.py`.

## 2026-12-02 — K-B v1 Nachprüfung: ProveNets Kernel stimmt auch auf den Brettern und Unsicherheits-Tripeln von v1 bit-genau

**Frage.** Hätte ProveNets Kernel in K-B v1 dieselben Ausgaben geliefert wie unser Orakel, auch für `safe_legal`?

**Gemacht.** ProveNet hat die Exporte von v1 durch seinen Kernel gerechnet (ProveNet-Commit 45e72e8):
- `kb_queries_v1.csv` → `results/provenet/kb_queries_v1_provenet.csv`;
- `kb_uncertain_v1_expected.csv` → `kb_uncertain_v1_provenet.csv`.

Wir haben beide Spalte für Spalte mit unseren Dateien verglichen, nur die Daten, ohne ihren Code.

**Ergebnis.** 11 486 / 11 486 Bretter (27 Spalten) und 3980 / 3980 Tripel (`legal`, `legal_pess`, `legal_opt`,
`safe_legal`), dieselben Schlüssel, 0 Abweichungen.

**Vergleich mit der Vorhersage.** Keine eigene Vorhersage.

**Schluss.** Die Partien von K-B v1 gelten auch für das bewiesene Modul. ProveNet bietet für v2 eine pessimistische
Taktik über die unsicheren Punkte an. Laut ProveNet ist sie exakt über alle 3^|U| Belegungen und gegen Brute Force
getestet; von uns ist das nicht geprüft.
- `cap_certain`: Fänge, die bei jeder Belegung gelten.
- `reply_cap_pess`: Antworten des Gegners, die bei irgendeiner Belegung fangen.

**Belege.** `results/provenet/kb_queries_v1_provenet.csv`, `kb_uncertain_v1_provenet.csv`.

## 2026-12-02 — K-B v2: pessimistische Taktik über die unsicheren Punkte schadet stark (Zufallsgegner 0,35 statt 0,79): bei jeder Belegung vorsichtig zu sein, macht im Schnitt die Hälfte der Züge zu Verlustzügen

**Frage.** In K-B v1 blieb nach dem Leser mit Unsicherheit die Bewertung als Engpass: Falsch gelesene Punkte
verfälschen `cap` und `reply_cap`. Hilft es, die Taktik über die unsicheren Punkte pessimistisch zu rechnen? Ein Fang
zählt dann nur, wenn er bei jeder Belegung gelingt. Eine Gefahr zählt, wenn der Gegner bei irgendeiner Belegung
fangen kann.

**Gemacht.** `netresearch/cg_value.py`, Spieler `look_kbpess`, `kb_pess`:
- **Semantik:** mit ProveNet abgestimmt (Gruppen aus oder über unsichere Punkte zählen mit; Belegungen, in denen
  a illegal ist oder selbst fängt, entfallen).
- **Vorab-Prüfung:** Unsere Aufzählung und ProveNets Kernel stimmen bit-genau mit der Brute-Force-Referenz
  überein (1370 Tripel, |U| ≤ 3). Eine erste, aus ProveNets Beschreibung übertragene Formel für die Antworten
  wich ab; ProveNet hat daraufhin seinen Kernel korrigiert.
- **Lauf:** Worker-Job `20261202-105946-kb_v2` (18 min).
- **Export für ProveNet:** `results/provenet/kb_pess_v2_expected.csv` (3556 Zeilen me, op, uncertain = U',
  moves, `cap_certain`, `reply_cap_any_0..24`) und `kb_queries_v2.csv` mit `kb_queries_v2_expected.csv`
  (14 192 Bretter).

> - **K-B v2: vorsichtige Taktik über die unsicheren Punkte (Worker-Job `kb_v2`, gestartet 2026-12-02, vom Nutzer
>   freigegeben in der Variante „6 unsicherste Punkte“):** Aufbau wie K-B v1. Neuer Spieler `look_kbpess`:
>   - **Zugauswahl:** dieselben sicheren Züge wie `look_kbsafe`.
>   - **Taktik:** Sie ist pessimistisch über die 6 unsichersten Punkte U' der Maske und exakt über alle 3^|U'|
>     Belegungen. Die übrigen unsicheren Punkte gelten als richtig gelesen.
>   - **`cap_certain`:** Züge, die bei jeder Belegung fangen.
>   - **`reply_cap_any[a]`:** Fangantworten des Gegners bei irgendeiner Belegung, in der a legal ist und nicht fängt.
>   - **Prüfung:** Unsere Aufzählung stimmt mit der Brute-Force-Referenz (1370 Tripel) überein, ProveNets Kernel
>     ebenfalls.
>   - **Vorher gesehen:** Rauchtest mit 600 Partien, schwachem Leser und 20 Spielen. `look_kbpess` lag dort unter
>     `look_kbsafe` (Zufall 0,00 gegen 0,30, Tiefe-1 −0,70 gegen −0,50). Viele Züge bekommen pessimistisch −1, und
>     bei Gleichstand wählt der Spieler wie bisher den ersten Zug.
>   **Vorhersage vor dem Lauf (2026-12-02):**
>   - (1) Abgelehnte Züge bleiben auf dem Niveau von v1, je Seed ≤ 5 gegen den Zufallsgegner und ≤ 20 gegen den
>     Tiefe-1-Gegner.
>   - (2) Gegen den Zufallsgegner liegt `look_kbpess` im Mittel beider Seeds nicht über `look_kbsafe` (± 0,05 oder
>     darunter). Die Vorsicht kostet dort mehr, als sie nützt.
>   - (3) Gegen den Tiefe-1-Gegner liegt `look_kbpess` im Mittel mindestens 0,05 über `look_kbsafe`.
>   - (4) Gegen den Tiefe-1-Gegner schließt `look_kbpess` höchstens die Hälfte der Lücke zum wahren Brett
>     (`look_kb` −0,36, `look_kbsafe` −0,53), bleibt also ≤ −0,445.
>   - (5) `look_kbsafe` wiederholt v1 exakt.

**Ergebnis.** Ertrag je 300 Partien, Seed 0 / Seed 1 (abgelehnte Züge):

| Spieler | Zufallsgegner | Tiefe-1-Gegner |
|---|---|---|
| `look_kbsafe` (v1) | 0,84 / 0,75 (4 / 4) | −0,42 / −0,63 (12 / 16) |
| `look_kbpess` | 0,35 / 0,35 (1 / 0) | −0,70 / −0,78 (2 / 4) |
| zum Vergleich `look_kb` (wahres Brett, v1) | 0,91 / 0,85 | −0,26 / −0,46 |

Gegen den Zufallsgegner ergeben beide Seeds zufällig dasselbe Ergebnis, 202 Siege von 300.

**Diagnose** (danach, auf den 3556 geloggten Stellungen von `look_kbpess`, ohne Gewichtung nach Häufigkeit):
- Pessimistisch gilt im Mittel 55 % der erlaubten Züge eine Gefahr, mit der Taktik des gelesenen Bretts 17 %.
- In 36 % der Stellungen sind alle Züge −1, mit dem gelesenen Brett in 6 %.
- Dann entscheidet der Gleichstand: Der Spieler nimmt den ersten Zug, also einen beliebigen.

**Vergleich mit der Vorhersage.**
- (1) Getroffen: 1 / 0 und 2 / 4 abgelehnte Züge.
- (2) Getroffen, aber nur, weil „darunter“ offen gelassen war: 0,35 gegen 0,79. Den Absturz habe ich nicht
  vorhergesehen.
- (3) Verfehlt: Gegen den Tiefe-1-Gegner kommt −0,74 statt mindestens −0,48 heraus.
- (4) Getroffen, aber ebenfalls nur durch den Absturz (−0,74 ≤ −0,445).
- (5) Getroffen: `look_kbsafe` wiederholt v1 exakt.

Bilanz: 4 von 5. Inhaltlich lag ich falsch: Ich hatte gegen den Tiefe-1-Gegner einen kleinen Gewinn erwartet und
bekam einen deutlichen Verlust. (2) und (4) treffen nur wegen ihrer offenen Formulierung.

**Schluss.**
- (a) **Volle Vorsicht ist zu viel.** Schon bei 3–4 unsicheren Punkten gibt es fast immer eine Belegung, bei der
  der Gegner etwas fangen kann. Meist ist es eine Belegung, die der Leser für sehr unwahrscheinlich hält. Die
  Bewertung verliert dadurch ihre Unterscheidungskraft.
- (b) **Die Unsicherheit braucht Wahrscheinlichkeiten, nicht nur eine Maske.** Der Leser hat Klassenwerte je
  Punkt. Eine Gefahr sollte nach der Wahrscheinlichkeit der Belegungen gewichtet werden, mit der man sie erreicht,
  statt „irgendeine Belegung“ zu zählen. Eine einfache Stufe davor wäre, nur die zweitbeste Klasse je Punkt
  zuzulassen.
- (c) **Der Gleichstand bei −1** sollte nach V entschieden werden und nicht nach dem ersten Zug. Das gilt für alle
  Orakel-Spieler; bei v1 betraf es nur 6 % der Stellungen.
- (d) **Für die Kopplung** bleibt das bewiesene Modul brauchbar, als Rechenwerk für alle Belegungen. Wie man die
  Belegungen gewichtet, muss unser Teil beitragen.

**Belege.** `results/cg_value_kb.jsonl` (2 Zeilen `tag` kb_v2), Worker-Job `20261202-105946-kb_v2`,
`results/provenet/kb_pess_v2_expected.csv`, `kb_queries_v2*.csv`, `kb_v2_reference_small*.csv`,
`scripts/provenet_kb_export.py`.

## 2026-12-02 — K-B v2 Nachprüfung: ProveNets Kernel stimmt auf allen Stellungen der pessimistischen Taktik bit-genau

**Frage.** Hätte ProveNets Kernel in K-B v2 dieselbe pessimistische Taktik geliefert wie unsere Aufzählung, auch für
große Masken?

**Gemacht.** ProveNet hat `kb_pess_v2_expected.csv` und `kb_queries_v2.csv` durch seinen Kernel gerechnet
(ProveNet-Commit 45f920d). Die Ergebnisse liegen in `results/provenet/kb_pess_v2_provenet.csv` und
`kb_queries_v2_provenet.csv`. Wir haben sie Spalte für Spalte verglichen, nur die Daten.

**Ergebnis.**
- 3556 / 3556 Stellungen (`cap_certain`, `reply_cap_any_0..24`), darunter laut ProveNet 1445 mit |U'| = 6:
  0 Abweichungen.
- 14 192 / 14 192 Bretter: 0 Abweichungen.

**Vergleich mit der Vorhersage.** Keine eigene Vorhersage.

**Schluss.**
- **Das Ergebnis gilt auch für den Kernel:** ProveNets Kernel rechnet die Taktik ohne Aufzählung und stimmt mit
  der exakten Aufzählung über 3^6 Belegungen überein. Das schlechte Ergebnis von v2 ist also ein Ergebnis der
  Semantik („irgendeine Belegung“), nicht der Rechnung.
- **ProveNets Angebot für den nächsten Schritt:** statt der Vereinigung die Bedingung über U', unter der eine
  Antwort fängt, als BDD oder als kurze Konjunktionen. Unser Leser kann dann die Wahrscheinlichkeit berechnen.

**Belege.** `results/provenet/kb_pess_v2_provenet.csv`, `kb_queries_v2_provenet.csv`.

## 2026-12-02 — K-B v3: nach den Wahrscheinlichkeiten des Lesers gewichtete Belegungen heben den Absturz von v2 auf, bringen gegenüber v1 aber kaum etwas (Zufallsgegner 0,80 gegen 0,79, Tiefe-1 −0,50 gegen −0,53); der kalibrierte Leser legt auf die unsicheren Punkte im Median nur 1,3 % Gegenmasse

**Frage.** K-B v2 zeigte: Zählt jede Belegung der unsicheren Punkte, wird die Bewertung wertlos. Hilft es, die
Belegungen nach den Wahrscheinlichkeiten des Lesers zu gewichten?

**Gemacht.** `netresearch/cg_value.py`, Spieler `look_kbprob`, `kb_prob`, `calibrate_temp`. Worker-Job
`20261202-121748-kb_v3` (17 min).
- Die Temperatur kommt aus den Validierungsstellungen: T = 0,06, NLL 0,0097 je Punkt.
- Export für ProveNet: `results/provenet/kb_prob_v3_expected.csv`. Das sind 4126 Zeilen mit me, op, U', Zügen,
  den Wahrscheinlichkeiten je Punkt und P_cap, P_rep, P_ill je Zug auf 9 Stellen. Dazu `kb_queries_v3.csv` mit
  `_expected` (10 848 Bretter).

> - **K-B v3: gewichtete Belegungen (Worker-Job `kb_v3`, gestartet 2026-12-02, vom Nutzer beauftragt):** Aufbau wie
>   K-B v2. Neuer Spieler `look_kbprob`:
>   - **Zugauswahl:** dieselben sicheren Züge wie `look_kbsafe`, dieselben 6 unsichersten Punkte U'.
>   - **Gewichtung:** Jede Belegung von U' wird mit der Wahrscheinlichkeit gewichtet, die der Leser ihr gibt:
>     Softmax der Klassenwerte mit Temperatur T, T per Likelihood auf den Validierungsstellungen.
>   - **Je Zug a:** P_cap (a fängt), P_rep (a legal, fängt nicht, der Gegner kann fangen), P_ill (a illegal).
>   - **Bewertung:** Q = P_cap − P_rep − P_ill + Rest · mittleres V. Gleichstände entscheidet damit V.
>   - **Prüfung:** Die Aufzählung ist konsistent mit v2. P_cap = 1 genau bei `cap_certain`, P_rep > 0 genau bei
>     `reply_cap_any`, 5275 Züge geprüft.
>   - **Vorher gesehen:** nur der Rauchtest (600 Partien, schwacher Leser, 20 Spiele, T = 0,08). `look_kbprob` lag
>     gegen den Zufallsgegner bei 0,50 gegen 0,30 für `look_kbsafe`, gegen den Tiefe-1-Gegner bei −0,60 gegen −0,50.
>   **Vorhersage vor dem Lauf (2026-12-02):**
>   - (1) Gegen den Zufallsgegner liegt `look_kbprob` im Mittel beider Seeds ≥ 0,82, also mindestens 0,03 über
>     `look_kbsafe` (0,79).
>   - (2) Gegen den Tiefe-1-Gegner liegt `look_kbprob` im Mittel ≥ −0,48, also mindestens 0,05 über `look_kbsafe`
>     (−0,53).
>   - (3) `look_kbprob` bleibt unter dem wahren Brett (`look_kb`: 0,88 und −0,36), gegen beide Gegner.
>   - (4) Abgelehnte Züge je Seed ≤ 5 gegen den Zufallsgegner und ≤ 20 gegen den Tiefe-1-Gegner.
>   - (5) `look_kbsafe` wiederholt v1 exakt.

**Ergebnis.** Ertrag je 300 Partien, Seed 0 / Seed 1 (abgelehnte Züge):

| Spieler | Zufallsgegner | Tiefe-1-Gegner |
|---|---|---|
| `look_kbsafe` (v1) | 0,84 / 0,75 (4 / 4) | −0,42 / −0,63 (12 / 16) |
| `look_kbpess` (v2) | 0,35 / 0,35 | −0,70 / −0,78 |
| `look_kbprob` (v3) | 0,86 / 0,74 (3 / 3) | −0,39 / −0,61 (13 / 13) |
| `look_kb` (wahres Brett, v1) | 0,91 / 0,85 | −0,26 / −0,46 |

**Diagnose** (danach, auf den 17 641 unsicheren Punkten der geloggten Stellungen von `look_kbprob`):
- Auf die anderen Klassen entfällt im Median nur 1,3 % der Wahrscheinlichkeit, bei 30 % der Punkte ≥ 5 %, bei 13 %
  ≥ 20 %.
- Mit T = 0,06 bekommt die zweite Klasse bei einem Abstand von 0,2 nur noch 3,6 %. An der Schwelle tau = 0,47 sind
  es 0,04 %.
- Die Gewichte liegen also fast ganz auf dem gelesenen Brett. `look_kbprob` spielt darum fast wie `look_kbsafe`,
  dazu entscheidet bei Gleichstand V.

**Vergleich mit der Vorhersage.**
- (1) Verfehlt: Im Mittel 0,80 statt ≥ 0,82 (+0,01 über v1).
- (2) Verfehlt: Im Mittel −0,50 statt ≥ −0,48 (+0,03 über v1).
- (3) Getroffen: Gegen beide Gegner bleibt `look_kbprob` unter dem wahren Brett.
- (4) Getroffen: 3 / 3 und 13 / 13 abgelehnte Züge.
- (5) Getroffen: `look_kbsafe` wiederholt v1 exakt.

Bilanz: 3 von 5. Die Richtung stimmt, die Gewinne sind aber kleiner als vorhergesagt und liegen im Rauschen. Bei
300 Partien beträgt der Standardfehler des Ertrags etwa 0,05.

**Schluss.**
- (a) **Die Gewichtung repariert v2.** Unwahrscheinliche Belegungen zählen nicht mehr, und der Absturz verschwindet
  (0,80 statt 0,35).
- (b) **Über v1 hinaus bringt sie fast nichts**, weil der Leser selbst kaum unsicher ist. Die Fehllesungen gegen
  den Tiefe-1-Gegner (31–41 % der Züge) entstehen mit hoher Zuversicht. Die Gewichte können nur die Unsicherheit
  weitergeben, die der Leser ausdrückt.
- (c) **Vermutung, nicht geprüft:** Kalibriert ist der Leser nur auf Stellungen gegen den Zufallsgegner. Gegen den
  Tiefe-1-Gegner ist er vermutlich überzuversichtlich.
- (d) **Der Engpass ist die Wahrnehmung, nicht die Taktik.** Ein bewiesenes Orakel kann ein falsch gelesenes Brett
  nicht retten. Nächste Schritte:
  - ein Leser, der auf Stellungen gegen den Tiefe-1-Gegner nachlernt;
  - eine Kalibrierung auf genau diesen Stellungen, um (c) zu prüfen;
  - K1: Unser Netz lernt, die Brett-Codes so zu schreiben, dass das Orakel sie richtig bekommt.

**Belege.** `results/cg_value_kb.jsonl` (2 Zeilen `tag` kb_v3), Worker-Job `20261202-121748-kb_v3`,
`results/provenet/kb_prob_v3_expected.csv`, `kb_queries_v3*.csv`, `scripts/provenet_kb_export.py`.

## 2026-12-02 — K-B v3 Nachprüfung: ProveNets Kernel rechnet auch die gewichtete Taktik bis auf Rundung gleich

**Frage.** Liefert ProveNets Kernel für K-B v3 dieselben Wahrscheinlichkeiten P_cap, P_rep und P_ill wie unsere
Aufzählung, und dieselben Ausgaben auf den abgefragten Brettern?

**Gemacht.** ProveNet hat die Exporte von v3 gerechnet (ProveNet-Commit 05bf57e). Für die Wahrscheinlichkeiten
nutzt es laut eigener Angabe gewichtetes Modellzählen über ein Entscheidungsdiagramm. Die Ergebnisse liegen in
`results/provenet/kb_prob_v3_provenet.csv` und `kb_queries_v3_provenet.csv`. Wir haben sie mit unseren Dateien
verglichen, nur die Daten.

**Ergebnis.**
- 4126 / 4126 Zeilen. Die größte Abweichung über alle 75 Wahrscheinlichkeiten je Zeile beträgt 1,0e-9; das ist die
  Rundung in der 9. Nachkommastelle.
- 10 848 / 10 848 Bretter: 0 Abweichungen.

**Vergleich mit der Vorhersage.** Keine eigene Vorhersage.

**Schluss.** Auch die gewichtete Taktik gilt für das bewiesene Modul. In allen vier K-B-Stufen hat der Kernel
dieselben Ausgaben geliefert wie unsere Rechnung. Ob das Orakel hilft, hängt allein an unserer Wahrnehmung.

**Belege.** `results/provenet/kb_prob_v3_provenet.csv`, `kb_queries_v3_provenet.csv`.

## 2026-12-02 — K-B v4: lernt der Leser auf Stellungen gegen den Tiefe-1-Gegner nach, liest er dort 0,93 statt 0,81 der Bretter richtig, und alle Orakel-Spieler gewinnen gegen diesen Gegner 0,03–0,10; die Lücke zum wahren Brett schrumpft auf etwa 0,1

**Frage.** K-B v3 ergab: Der Engpass ist die Wahrnehmung. Gegen den Tiefe-1-Gegner irrt der Leser mit Zuversicht.
Hilft es, den Leser auch auf Stellungen dieser Verteilung zu trainieren?

**Gemacht.** `netresearch/cg_value.py --reader mix`, Worker-Job `20261202-133140-kb_v4` (46 min, drei Spieler).
Der Export für ProveNet steht in `results/provenet/`:
- `kb_queries_v4.csv` mit `_expected` (11 453 Bretter);
- `kb_uncertain_v4_expected.csv` (4068 Tripel);
- `kb_prob_v4_expected.csv` (4177 Zeilen).

> - **K-B v4: Leser lernt auf Stellungen gegen den Tiefe-1-Gegner nach (Worker-Job `kb_v4`, gestartet 2026-12-02,
>   vom Nutzer beauftragt):** Aufbau wie K-B v3, mit `--reader mix`.
>   - **Training des Lesers:** zusätzlich auf 80 % der Partien des Datensatzes `mid`. Das sind Partien der
>     Datenpolitik gegen den Tiefe-1-Gegner mit Brett-Etiketten aus dem Simulator, nicht die Auswertungspartien.
>   - **Validierung:** lambda, tau und T auf den zurückgehaltenen Stellungen beider Verteilungen.
>   - **Spieler:** `look_kbnet`, `look_kbsafe` und `look_kbprob` mit diesem Leser.
>   - **Vorher gesehen:** nur der Rauchtest (600 Partien, 10 Spiele). Brett-Lesung auf zurückgehaltenen
>     mid-Stellungen: ohne Nachlernen 0,72, mit 0,83 (163 Stellungen).
>   **Vorhersage vor dem Lauf (2026-12-02):**
>   - (1) Ganze Bretter auf den zurückgehaltenen mid-Stellungen: Der Mix-Leser liegt mindestens 0,03 über dem alten
>     Leser.
>   - (2) Gegen den Tiefe-1-Gegner sinkt der Anteil der Züge auf falsch gelesenem Brett bei `look_kbnet` von
>     0,37 / 0,25 auf ≤ 0,20 je Seed.
>   - (3) Gegen den Tiefe-1-Gegner halbieren sich die Partien mit abgelehntem Zug bei `look_kbnet` mindestens
>     (v0: 101 / 168, also ≤ 50 / 84).
>   - (4) Gegen den Tiefe-1-Gegner liegt `look_kbprob` im Mittel beider Seeds ≥ −0,45 (v3: −0,50, wahres Brett −0,36).
>   - (5) Gegen den Zufallsgegner verliert `look_kbprob` nichts: Mittel ≥ 0,78 (v3: 0,80).

**Ergebnis.**

Leser auf den zurückgehaltenen mid-Stellungen (7842 Stellungen, beide Seeds gleich):

| Leser | je Punkt | ganzes Brett |
|---|---|---|
| alt (nur Trainingsstellungen gegen den Zufallsgegner) | 0,990 | 0,813 |
| mix | 0,997 | 0,926 |

Auf der gemeinsamen Validierung beider Verteilungen liest der Mix-Leser 0,929 der Bretter richtig. Wie gut er auf
der alten Verteilung allein liest, ist nicht getrennt gemessen. Im Spiel gegen den Zufallsgegner sinkt der Anteil
der Züge auf falsch gelesenem Brett bei `look_kbnet` von 0,11 / 0,08 auf 0,08 / 0,06. Die Kalibrierung ändert sich
kaum: tau 0,47, T 0,06.

Ertrag je 300 Partien, Seed 0 / Seed 1 (abgelehnte Züge; Anteil der Züge auf falsch gelesenem Brett):

| Spieler | Zufallsgegner v4 | Zufallsgegner vorher | Tiefe-1 v4 | Tiefe-1 vorher |
|---|---|---|---|---|
| `look_kbnet` | 0,82 / 0,79 (12 / 12) | 0,79 / 0,74 (18 / 17) | −0,32 / −0,53 (52 / 89; 0,21 / 0,08) | −0,44 / −0,62 (101 / 168; 0,37 / 0,25) |
| `look_kbsafe` | 0,85 / 0,75 (3 / 2) | 0,84 / 0,75 | −0,35 / −0,56 (4 / 3) | −0,42 / −0,63 |
| `look_kbprob` | 0,83 / 0,75 (3 / 1) | 0,86 / 0,74 | −0,37 / −0,57 (5 / 5) | −0,39 / −0,61 |
| `look_kb` (wahres Brett) | | 0,91 / 0,85 | | −0,26 / −0,46 |

**Vergleich mit der Vorhersage.**
- (1) Getroffen: Der Mix-Leser liest 0,11 mehr ganze Bretter richtig (0,93 gegen 0,81).
- (2) Verfehlt: Seed 0 liegt bei 0,21 (≤ 0,20 vorhergesagt), Seed 1 bei 0,08.
- (3) Knapp verfehlt: 52 / 89 abgelehnte Züge statt ≤ 50 / 84, also fast genau halbiert.
- (4) Verfehlt: Im Mittel −0,47 statt ≥ −0,45.
- (5) Getroffen: Gegen den Zufallsgegner im Mittel 0,79 (≥ 0,78).

Bilanz: 2 von 5. Die Richtung stimmt überall, die Schwellen lagen etwas zu hoch.

**Schluss.**
- (a) **Nachlernen auf der richtigen Verteilung wirkt.** Die Brett-Lesung gegen den Tiefe-1-Gegner steigt von 0,81
  auf 0,93. Gegen den Zufallsgegner liest der Mix-Leser im Spiel eher besser als der alte. Alle drei Spieler legen gegen den Tiefe-1-Gegner zu, um
  0,10 (`look_kbnet`), 0,07 (`look_kbsafe`) und 0,03 (`look_kbprob`). Die Lücke zum wahren Brett (−0,36) beträgt
  nun 0,07–0,11.
- (b) **Mit dem besseren Leser bringen Absicherungen kaum noch etwas.** `look_kbnet` ohne jede Absicherung ist gegen
  den Tiefe-1-Gegner im Mittel am besten (−0,43), obwohl 52 / 89 Partien mit einem abgelehnten Zug enden. Die
  Unterschiede zwischen den drei Spielern liegen aber im Rauschen (Standardfehler etwa 0,05). Die Maske vermeidet
  Ablehnungen und verliert diese Partien dann auf andere Weise; das zeigte schon v1.
- (c) **Seed 0 liest im Spiel weiter schlecht** (21 % der Züge auf falsch gelesenem Brett gegen 8 % bei Seed 1),
  bei gleichem Leser. Die Auswertungspartien von Seed 0 führen offenbar in Stellungen, die auch der Datensatz
  `mid` (Datenpolitik gegen den Tiefe-1-Gegner) kaum enthält. Die eigenen Partien des Spielers bilden eine dritte
  Verteilung.
- (d) **Nächster Schritt:** Der Leser lernt auf den Stellungen, die die Orakel-Spieler selbst erreichen (Tag und
  Nacht wie in R6, Etiketten aus dem Simulator). Oder er geht über zu K1: Unser Netz lernt, die Brett-Codes so zu
  schreiben, dass das Orakel sie braucht.

**Belege.** `results/cg_value_kb.jsonl` (2 Zeilen `tag` kb_v4), Worker-Job `20261202-133140-kb_v4`,
`results/provenet/kb_*_v4*.csv`.

## 2026-12-02 — K-B v4 Nachprüfung: ProveNets Kernel stimmt auch auf allen Stellungen von v4

**Frage.** Liefert ProveNets Kernel auf den Brettern, Tripeln und gewichteten Stellungen von K-B v4 dieselben
Ausgaben wie unsere Rechnung?

**Gemacht.** ProveNet hat die drei Exporte von v4 gerechnet (ProveNet-Commit e7ca0d9). Die Rückgaben liegen in
`results/provenet/kb_*_v4_provenet.csv`. Wir haben sie mit unseren `_expected`-Dateien verglichen, nur die Daten.

**Ergebnis.**
- 11 453 / 11 453 Bretter: 0 Abweichungen.
- 4068 / 4068 Tripel: 0 Abweichungen.
- 4177 / 4177 gewichtete Stellungen: größte Abweichung 1,0e-9, also Rundung.

**Vergleich mit der Vorhersage.** Keine eigene Vorhersage.

**Schluss.** Die Partien von K-B v4 gelten auch für das bewiesene Modul. Das gilt nun für alle fünf K-B-Stufen
(v0 bis v4).

**Belege.** `results/provenet/kb_queries_v4_provenet.csv`, `kb_uncertain_v4_provenet.csv`,
`kb_prob_v4_provenet.csv`.

## 2026-12-02 — K1: schreibt unser Netz den Brett-Code selbst (Kopie mit Schreib-Kopf, Ende zu Ende gelernt), ist jedes Brett im Spiel richtig, und die Vorausschau mit dem bewiesenen Orakel spielt exakt wie auf dem wahren Brett (0,88 / −0,36)

**Frage.** In K-B v0–v4 las ein linearer Leser den Brett-Code aus dem Latent des eingefrorenen Netzes ab. Selbst
nachgelernt blieb er gegen den Tiefe-1-Gegner bei 0,93 ganzen Brettern. Kann unser Netz lernen, den Code so zu
schreiben, wie das ProveNet-Orakel ihn braucht (Stufe K1, PLAN_TRAINER Abschnitt 10)?

**Gemacht.** `netresearch/cg_value.py`: `train_writer`, `writer_logits` und Spieler `look_kbwrite`. Worker-Job
`20261202-150650-k1_v0` (40 min). Export für ProveNet: `results/provenet/kb_queries_k1.csv` mit `_expected`
(4352 Bretter).

> - **K1: unser Netz schreibt den Brett-Code (Worker-Job `k1_v0`, gestartet 2026-12-02, vom Nutzer beauftragt):**
>   Aufbau wie K-B v4 (`--reader mix`). Neuer Spieler `look_kbwrite`:
>   - **Schreiber:** Eine Kopie des eingefrorenen Netzes mit einem Schreib-Kopf (Latent → 25 × 3) wird Ende zu Ende
>     auf die Brett-Etiketten trainiert. Es sind dieselben Stellungen wie beim Mix-Leser: Training plus 80 % von
>     `mid`. 6 Epochen, Adam 1e-3; behalten wird die Epoche mit der besten Brett-Lesung auf den zurückgehaltenen
>     Stellungen.
>   - **Spiel:** Die Kopie läuft im Spiel neben dem Original mit eigenem Zustand und schreibt den Code für das
>     Orakel. P und V bekommen weiter das Latent des Originals. Sonst wie `look_kbnet`, ohne Absicherung.
>   - **Vorher gesehen:** nur der Rauchtest (600 Partien, 20 Spiele). Nach 6 Epochen las der Schreiber 0,77 der
>     Bretter richtig und lernte noch, der lineare Mix-Leser 0,83. Im Spiel lag er gleich oder darunter.
>   **Vorhersage vor dem Lauf (2026-12-02):**
>   - (1) Der Schreiber liest auf den zurückgehaltenen mid-Stellungen ≥ 0,97 der ganzen Bretter richtig (linearer
>     Mix-Leser 0,93).
>   - (2) Gegen den Tiefe-1-Gegner beruhen bei `look_kbwrite` ≤ 10 % der Züge auf falsch gelesenem Brett, je Seed
>     (v4 `look_kbnet` 0,21 / 0,08).
>   - (3) Gegen den Tiefe-1-Gegner enden ≤ 25 Partien je Seed mit abgelehntem Zug (v4 `look_kbnet` 52 / 89).
>   - (4) Gegen den Tiefe-1-Gegner liegt `look_kbwrite` im Mittel ≥ −0,40 (v4 `look_kbnet` −0,43, wahres Brett
>     −0,36).
>   - (5) Gegen den Zufallsgegner liegt `look_kbwrite` im Mittel ≥ 0,83 (v4 `look_kbnet` 0,80, wahres Brett 0,88).
>   - (6) `look_kbnet` wiederholt v4 exakt.

**Ergebnis.**
- **Der Schreiber** liest auf den zurückgehaltenen Stellungen ab der ersten Epoche jedes Brett richtig: 1,000 je
  Punkt und je Brett, auch auf den 7842 mid-Stellungen. Der lineare Mix-Leser kam dort auf 0,926.
- **Im Spiel** beruht kein einziger Zug auf einem falsch gelesenen Brett, gegen beide Gegner und beide Seeds.
- **Ertrag** je 300 Partien, Seed 0 / Seed 1 (abgelehnte Züge):

| Spieler | Zufallsgegner | Tiefe-1-Gegner |
|---|---|---|
| `look_kbnet` (linearer Mix-Leser, v4) | 0,82 / 0,79 (12 / 12) | −0,32 / −0,53 (52 / 89) |
| `look_kbwrite` (K1, Code geschrieben) | 0,91 / 0,85 (0 / 0) | −0,26 / −0,46 (0 / 0) |
| `look_kb` (wahres Brett, v1) | 0,91 / 0,85 | −0,26 / −0,46 |

`look_kbwrite` erreicht in allen vier Fällen exakt die Werte von `look_kb`. Da jeder Code stimmt, trifft der
Spieler in jeder Partie dieselben Entscheidungen wie mit dem wahren Brett.

**Vergleich mit der Vorhersage.**
- (1) Getroffen: Der Schreiber liest 1,000 der Bretter richtig (≥ 0,97).
- (2) Getroffen: 0 % der Züge auf falsch gelesenem Brett (≤ 10 %).
- (3) Getroffen: 0 / 0 abgelehnte Züge (≤ 25).
- (4) Getroffen: Gegen den Tiefe-1-Gegner im Mittel −0,36 (≥ −0,40).
- (5) Getroffen: Gegen den Zufallsgegner im Mittel 0,88 (≥ 0,83).
- (6) Getroffen: `look_kbnet` wiederholt v4 exakt.

Bilanz: 6 von 6. Unterschätzt habe ich, wie leicht die Aufgabe Ende zu Ende ist. Der Rauchtest mit 600 Partien
hatte nach 6 Epochen erst 0,77 erreicht.

**Schluss.**
- (a) **Der Engpass von K-B v0–v4 war das Ablesen, nicht die Wahrnehmung.** Das Bild zeigt das Brett vollständig.
  Das eingefrorene Netz ist aber auf Züge trainiert und hält in seinem Latent nicht jeden Punkt linear lesbar fest.
  Darf das Netz den Code selbst schreiben, ist er sofort exakt.
- (b) **Damit ist die Kopplung für Capture-Go vollständig.** Unser Netz schreibt den Code, das bewiesene Orakel
  rechnet Legalität und Taktik, unser Weltmodell und Wert bewerten den Rest. Das Ergebnis entspricht exakt dem Spiel
  mit dem wahren Brett. Unsicherheitsmaske und Gewichtung (v1–v3) werden überflüssig, wenn der Code stimmt.
- (c) **Grenze:** Hier gibt es Etiketten für den Code, nämlich das Brett aus dem Simulator. K1 heißt: die Codes
  festgelegt, das Schreiben gelernt. K2 wäre der Schritt ohne festgelegte Codes, bei dem beide Seiten sie gemeinsam
  finden. Die eigentliche Schwäche des Orakel-Spielers bleibt die Spielstärke gegen den Tiefe-1-Gegner (−0,36).
  Sie liegt am Wert V und an der Vorausschau von nur einer Runde, nicht an der Kopplung.

**Belege.** `results/cg_value_kb.jsonl` (2 Zeilen `tag` k1_v0), Worker-Job `20261202-150650-k1_v0`,
`results/provenet/kb_queries_k1*.csv`.

## 2026-12-02 — K1 Nachprüfung: ProveNets Kernel stimmt auf allen 4352 Brettern von K1 bit-genau

**Frage.** Liefert ProveNets Kernel auf den Brettern, die das Orakel in K1 gefragt wurde, dieselben Ausgaben wie
unser Orakel?

**Gemacht.** ProveNet hat `kb_queries_k1.csv` mit seinem Kernel gerechnet (ProveNet-Commit eddf831); die Rückgabe
liegt in `results/provenet/kb_queries_k1_provenet.csv`. Wir haben sie Spalte für Spalte mit
`kb_queries_k1_expected.csv` verglichen, nur die Daten.

**Ergebnis.** 4352 / 4352 Bretter, 0 Abweichungen.

**Vergleich mit der Vorhersage.** Keine eigene Vorhersage.

**Schluss.** Die K1-Partien gelten auch für das bewiesene Modul. Unser Netz schreibt den Code, ProveNets Kernel
rechnet, und das Spiel ist exakt das auf dem wahren Brett.

**Belege.** `results/provenet/kb_queries_k1_provenet.csv`.

## 2026-12-02 — K1 am Arm: länger und mit eigener Erfahrung trainierte Schreiber treffen die Hand-Zelle öfter exakt (0,73 statt 0,66), live hilft das nicht (nie geübte Seite 0,89 gegen 0,91); anders als beim Brett zeigt das Bild die Zelle nicht eindeutig

**Frage.** Bei Capture-Go (K1) schrieb ein Ende zu Ende trainiertes Netz den Code fehlerfrei, und das Orakel
spielte wie auf dem wahren Brett. Gelingt das am Arm auch? Dort steuert die bewiesene Tabelle v1b aus K-A v1 mit
wahren Zellen 0,97 / 0,96, mit der Zelle des alten Encoders 0,98 / 0,91.

**Gemacht.**
- Worker-Job `20261202-160623-k1_arm` (9 min): Schreiber `long` und `r6` mit `netresearch/arm_writer.py`, je
  50 000 Updates. Sie liegen auf dem Share als `data/robot/robot_handwriter_<v>_s0.pt`.
- Live in MuJoCo, lokal mit niedriger Priorität: `policy_server.py --cells-net <Schreiber>`, Spieler `tablenet`
  mit der v1b-Tabelle, 100 + 100 Szenen wie in K-A v0/v1.
- Am Roboter-Code hat sich nichts geändert.

> - **K1 am Arm: unser Netz schreibt die Hand-Zelle (Worker-Job `k1_arm`, dann live; gestartet 2026-12-02, vom
>   Nutzer beauftragt):**
>   - **Ausgangslage:** In K-A v0/v1 schrieb schon ein eigenes Netz die Zelle: der R3b-Encoder `robot_handcell`,
>     Ende zu Ende auf die Zelle trainiert, 6000 Updates. Er trifft aber nur zu 0,79 die exakte Spalte und zu 0,81
>     die Zeile.
>   - **Neue Schreiber** (`netresearch/arm_writer.py`, layer_s 100k wie der Encoder, je 50 000 Updates):
>     - `long`: nur die reachseq-Trainingsbilder.
>     - `r6`: dazu die R6-Tagesbilder (eigenes Handeln, beide Seiten).
>   - **Danach live in MuJoCo** mit der v1b-Tabelle, Spieler `tablenet`, 100 + 100 Szenen wie in v0/v1: einmal mit
>     jedem neuen Schreiber (`policy_server.py --cells-net`). Die Spieler `table` (wahre Zellen, 0,97 / 0,96) und der
>     alte Encoder (0,98 / 0,91) sind aus K-A v1 bekannt.
>   - **Vorher gesehen:** der alte Encoder auf den reachseq-Testbildern: exakte Zelle (Spalte und Zeile) 0,657,
>     geübt 0,649, nie geübt 0,665, ±1 Zelle 0,93. Dazu Rauchtests mit 50–200 Updates, ohne Aussage.
>   **Vorhersage vor dem Lauf (2026-12-02):**
>   - (1) Der Schreiber `r6` trifft auf den reachseq-Testbildern die exakte Zelle zu ≥ 0,80 (alter Encoder 0,657).
>   - (2) `r6` liegt dabei mindestens so hoch wie `long`.
>   - (3) Live mit dem besten Schreiber erreicht `tablenet` auf der nie geübten Seite ≥ 0,94 (alter Encoder 0,91,
>     wahre Zellen 0,96) und auf der geübten Seite ≥ 0,96.
>   - (4) Auf der nie geübten Seite liegt dieser Schreiber höchstens 0,02 unter den wahren Zellen.

**Ergebnis.** Schreiber auf den reachseq-Testbildern (36 000 Bilder):

| Schreiber | exakte Zelle | geübt | nie geübt | Spalte | Zeile | ±1 Zelle |
|---|---|---|---|---|---|---|
| alter Encoder (6000 Updates) | 0,657 | 0,649 | 0,665 | 0,793 | 0,800 | 0,933 |
| `long` (50 000) | 0,723 | 0,719 | 0,727 | 0,828 | 0,842 | 0,943 |
| `r6` (50 000, + R6-Tage) | 0,734 | 0,726 | 0,741 | 0,836 | 0,849 | 0,947 |

Live, Tabelle v1b, am Ende über dem Würfel, geübte / nie geübte Seite (Abstand am Ende auf der nie geübten Seite):

| Zelle aus | Erfolg | Abstand |
|---|---|---|
| Simulator (wahr, K-A v1) | 0,97 / 0,96 | 1,0 cm |
| alter Encoder (K-A v1) | 0,98 / 0,91 | 1,7 cm |
| Schreiber `r6` | 0,96 / 0,89 | 1,4 cm |
| Schreiber `long` | 0,98 / 0,89 | 1,6 cm |

**Vergleich mit der Vorhersage.**
- (1) Verfehlt: `r6` trifft 0,734 der Zellen exakt, vorhergesagt waren ≥ 0,80.
- (2) Getroffen: `r6` liegt mit 0,734 über `long` mit 0,723, aber nur knapp.
- (3) Verfehlt: Auf der nie geübten Seite 0,89 statt ≥ 0,94. Auf der geübten Seite 0,96 / 0,98.
- (4) Verfehlt: Der Abstand zu den wahren Zellen beträgt 0,07 statt ≤ 0,02.

Bilanz: 1 von 4. Ich habe aus Capture-Go auf den Arm geschlossen und dabei übersehen, dass die Zelle hier nicht
eindeutig im Bild steht.

**Schluss.**
- (a) **Mehr Training hilft der Zelle nur wenig.** Achtmal so viele Updates und fast doppelt so viele Bilder heben
  die exakte Zelle von 0,66 auf 0,73. Bei ±1 Zelle sind es von 0,93 auf 0,95.
- (b) **Vermutung, nicht geprüft:** Das spricht für eine Grenze in den Daten, nicht im Netz. Die Zelle ist eine
  Quantisierung des Greifpunkts im Simulator. Liegt die Hand nahe einer Zellgrenze, zeigt das 16×16-Bild nicht
  eindeutig, auf welcher Seite der Greifpunkt liegt. Beim Brett ist jeder Punkt im Bild eindeutig, daher dort 1,000.
- (c) **Live ändert sich nichts.** Die Zellen werden zwar öfter exakt, der Erfolg auf der nie geübten Seite liegt
  aber bei 0,89 statt 0,91. Bei 100 Szenen beträgt der Standardfehler etwa 0,03; die Abweichung liegt also im
  Rauschen. Was die Tabelle braucht, ist nicht die genauere Zelle im Mittel, sondern die richtige an den Stellen,
  an denen sie anhält.
- (d) **Folgerung für die Kopplung:** Wenn der Code nicht eindeutig im Bild steht, sollte das Programm auf den Codes
  synthetisiert werden, die unser Netz tatsächlich schreibt. Dafür kämen Übergänge wie in K-A v1, aber mit der
  geschriebenen statt der wahren Zelle. Das ist der Übergang zu K2: Das Programm passt sich unserer Wahrnehmung an.

**Belege.** `results/arm_writer.jsonl` (3 Zeilen), `results/robot_live_arm.jsonl` (2 Zeilen `k1_arm_r6` /
`k1_arm_long`), `netresearch/arm_writer.py`, Worker-Job `20261202-160623-k1_arm`.

## 2026-12-02 — K-A v2: auch auf unseren geschriebenen Zellen synthetisierte ProveNet-Tabellen kommen live auf der nie geübten Seite nicht über 0,91 (wahre Zellen 0,96); die Lücke liegt im Code selbst, nicht in der Tabelle

**Frage.** K1 am Arm zeigte: Die Hand-Zelle steht nicht eindeutig im Bild, und ein besserer Schreiber hilft live
nicht. Schließt sich die Lücke, wenn ProveNet seine Tabelle auf genau den Codes synthetisiert, die unsere Netze
schreiben?

**Gemacht.**
- **Daten:** Export `scripts/provenet_ka_v2.py` → `results/provenet/ka_v2_transitions.csv`. Das sind die
  R6-Übergänge mit den geschriebenen Zellen zweier Schreiber; die wahre Zelle ist nicht enthalten.
- **Synthese bei ProveNet** (laut ACC-Antwort, nicht von uns geprüft außer den Tabellen; ProveNet-Commit 52935f1):
  - `ka_truth_table_v2_enc.csv` und `ka_truth_table_v2_long.csv`;
  - Ring1D(4)-Basis plus 24–26 Ausnahmen, bewiesen über alle 65 536 Codes.
- **Live in MuJoCo**, lokal mit niedriger Priorität, 100 + 100 Szenen wie bisher; je Tabelle `table` (wahre Zellen)
  und `tablenet` mit genau ihrem Schreiber.

> - **K-A v2: Tabellen auf den geschriebenen Zellen, live (gestartet 2026-12-02, vom Nutzer beauftragt):**
>   - **Synthese bei ProveNet:** aus `ka_v2_transitions.csv` je Schreiber eine Tabelle (ProveNet-Commit 52935f1),
>     ohne wahre Zellen. `ka_truth_table_v2_enc.csv` gehört zum R3b-Encoder, `ka_truth_table_v2_long.csv` zum
>     K1-Schreiber `long`.
>   - **Live in MuJoCo** mit der v1b-Tabelle als Vergleich, 100 + 100 Szenen wie bisher; je Tabelle `tablenet` mit
>     genau ihrem Schreiber und `table` mit wahren Zellen.
>   - **Vorher gesehen:**
>     - ProveNets Schätzung im eigenen Modell der Übergänge, v2 gegen v1b: H = 8 0,94 / 0,97 gegen 0,93 / 0,96, also
>       etwa +0,01.
>     - Die Zahl der Codes mit Würfel in (7, 7), auf denen sich v2 von v1b unterscheidet, habe ich mir angesehen.
>     - Live nichts.
>   **Vorhersage vor dem Lauf (2026-12-02):**
>   - (1) v2_enc mit dem Encoder (`tablenet`) erreicht auf der nie geübten Seite ≥ 0,93 (v1b mit demselben Encoder
>     0,91).
>   - (2) v2_long mit dem Schreiber `long` erreicht auf der nie geübten Seite ≥ 0,92 (v1b mit `long` 0,89).
>   - (3) Auf der geübten Seite bleiben beide ≥ 0,96.
>   - (4) Mindestens eine der beiden liegt auf der nie geübten Seite höchstens 0,03 unter v1b mit wahren Zellen
>     (0,96).
>   - (5) Mit wahren Zellen (`table`) sind die v2-Tabellen auf der nie geübten Seite nicht besser als v1b (≤ 0,96).
>     Sie sind auf geschriebene Codes zugeschnitten.

**Ergebnis.** Live, am Ende über dem Würfel, geübte / nie geübte Seite (Abstand am Ende auf der nie geübten Seite):

| Tabelle | wahre Zellen | Encoder schreibt | Schreiber `long` schreibt |
|---|---|---|---|
| v1b (K-A v1, wahre Zellen) | 0,97 / 0,96 (1,0 cm) | 0,98 / 0,91 (1,7 cm) | 0,98 / 0,89 (1,6 cm) |
| v2_enc (auf Encoder-Codes) | 0,98 / 0,96 (0,9 cm) | 0,98 / 0,91 (1,7 cm) | – |
| v2_long (auf `long`-Codes) | 0,97 / 0,96 (0,9 cm) | – | 0,99 / 0,91 (1,6 cm) |

Erreicht (irgendwann näher als 1,5 cm), nie geübte Seite: mit geschriebenen Zellen 0,93 (v2_enc) und 0,91
(v2_long); mit wahren Zellen 0,96.

**Vergleich mit der Vorhersage.**
- (1) Verfehlt: v2_enc mit dem Encoder 0,91 statt ≥ 0,93. Das ist derselbe Wert wie mit v1b.
- (2) Verfehlt, knapp: v2_long mit `long` 0,91 statt ≥ 0,92 (+0,02 gegenüber v1b mit `long`).
- (3) Getroffen: auf der geübten Seite 0,98 / 0,99.
- (4) Verfehlt: Der Abstand zu den wahren Zellen beträgt 0,05 statt ≤ 0,03.
- (5) Getroffen: Mit wahren Zellen kommen die v2-Tabellen auf 0,96, also nicht über v1b.

Bilanz: 2 von 5. ProveNets Schätzung von etwa +0,01 war die bessere.

**Schluss.**
- (a) **Die Lücke liegt im Code, nicht in der Tabelle.** Mit vier Tabellen und drei Schreibern landet die nie geübte
  Seite mit geschriebenen Zellen immer bei 0,89–0,91, mit wahren Zellen bei 0,96. Auch eine Tabelle, die nur
  geschriebene Codes kennt, kommt nicht weiter. Eine Funktion Code → Schritt kann nicht unterscheiden, was der Code
  nicht unterscheidet.
- (b) **Wo es fehlt:** Mit geschriebenen Zellen ist der Abstand am Ende größer (1,6–1,7 cm gegen 0,9–1,0 cm). Die
  Hand bleibt also oft knapp außerhalb von 1,5 cm stehen. Vermutlich meldet der Code „über dem Würfel“, obwohl die
  Hand eine Zelle daneben steht.
- (c) **Was helfen könnte:**
  - mehr als eine Zelle im Code, etwa die vorige Zelle oder den letzten Schritt, damit das Programm zeitlich
    mitteln kann;
  - ein feineres Signal als die Zelle, als gemeinsamer Code in K2;
  - oder der Planer selbst: D nach R6 erreicht 0,99 / 0,99, er arbeitet im Latent und nicht auf Zellen.
- (d) **Für die Kopplung gilt:** Bei Capture-Go ist der Code eindeutig im Bild, und K1 löst alles. Am Arm ist er es
  nicht, und dann verliert der Umweg über einen von Hand festgelegten, groben Code. Genau dafür ist K2 gedacht: Die
  Codes werden gemeinsam gefunden und nicht vorgegeben.

**Belege.** `results/robot_live_arm.jsonl` (4 Zeilen `ka_v2_enc` / `ka_v2_long`),
`results/provenet/ka_v2_transitions.csv`, `ka_truth_table_v2_enc.csv`, `ka_truth_table_v2_long.csv`,
`scripts/provenet_ka_v2.py`.

## 2026-12-02 — K-A v3: der Zeitkontext im Code (vorige geschriebene Hand-Zelle) bringt live nichts (nie geübte Seite 0,90 gegen 0,91); die Grenze des groben Zellcodes bleibt

**Frage.** K-A v2: Mit geschriebenen Zellen bleibt jede Tabelle auf der nie geübten Seite bei 0,91. Hilft es, wenn
der Code zusätzlich die vorige Zelle trägt, sodass das Programm die Bewegung sieht?

**Gemacht.**
- Export `scripts/provenet_ka_v3.py` → `results/provenet/ka_v3_transitions.csv`. Die oberen 8 Bit des Codes tragen
  die vorige geschriebene Zelle statt der konstanten Würfel-Zelle.
- Roboter-Client: neuer Spieler `tablenet_ctx` (rdf_thalamus_sml b708d6c).
- ProveNet hat die Tabelle `ka_truth_table_v3.csv` synthetisiert (ProveNet-Commit edcc022).
- Live in MuJoCo, lokal mit niedriger Priorität, 100 + 100 Szenen wie bisher.

> - **K-A v3: Code mit Zeitkontext, live (gestartet 2026-12-02, vom Nutzer beauftragt):**
>   - **Tabelle:** ProveNet hat `ka_truth_table_v3.csv` aus `ka_v3_transitions.csv` synthetisiert (ProveNet-Commit
>     edcc022): Basis wie v2 plus 26 Ausnahmen für die aktuelle Zelle und 16 Ausnahmen, die die Bewegung nutzen. Ein
>     Beispiel: nicht zu früh anhalten, wenn die Hand sich noch bewegt.
>   - **Live:** Spieler `tablenet_ctx`; die Zellen schreibt der R3b-Encoder. 100 + 100 Szenen wie bisher.
>   - **Vorher gesehen:** ProveNets Schätzung im eigenen Modell mit Bewegung, mit Kontext gegen ohne. Bei H = 8 sind es
>     0,937 / 0,965 gegen 0,934 / 0,964, in der Kreuzvalidierung über die Seeds 0,933 / 0,959 gegen 0,932 / 0,958.
>     Das ist also kaum ein Gewinn.
>   **Vorhersage vor dem Lauf (2026-12-02):**
>   - (1) Auf der nie geübten Seite liegt `tablenet_ctx` innerhalb von ± 0,03 um 0,91 (v2_enc mit Encoder-Zellen). Der
>     Zeitkontext bringt keinen klaren Gewinn, wie ProveNets Modell schätzt.
>   - (2) Auf der geübten Seite bleibt es bei ≥ 0,96.
>   - (3) Auf der nie geübten Seite bleibt `tablenet_ctx` unter den wahren Zellen (0,96).

**Ergebnis.** Live, geübte / nie geübte Seite: am Ende über dem Würfel 0,98 / 0,90, irgendwann erreicht 0,99 / 0,93.
Abstand am Ende auf der nie geübten Seite 1,7 cm.

| Code und Tabelle | geübt | nie geübt |
|---|---|---|
| v2_enc, Encoder-Zelle | 0,98 | 0,91 |
| v3, Encoder-Zelle + vorige Zelle | 0,98 | 0,90 |
| wahre Zelle (v1b / v2) | 0,97–0,98 | 0,96 |

**Vergleich mit der Vorhersage.**
- (1) Getroffen: 0,90, also innerhalb von ± 0,03 um 0,91.
- (2) Getroffen: 0,98 auf der geübten Seite.
- (3) Getroffen: Auf der nie geübten Seite bleibt v3 unter den wahren Zellen (0,96).

Bilanz: 3 von 3. Ich bin ProveNets Modellschätzung gefolgt, die in v1b und v2 realistisch war.

**Schluss.**
- (a) **Die vorige Zelle hilft nicht.** Sie ist genauso grob und genauso fehlerhaft geschrieben wie die aktuelle.
  Die Bewegung zwischen zwei unsicheren Zellen ist kein besseres Signal. Die 16 Bewegungs-Ausnahmen der Tabelle
  ändern live nichts.
- (b) **Damit sind alle billigen Wege über den festen Zellcode ausgeschöpft:**
  - ein besserer Schreiber (K1 am Arm);
  - eine Tabelle auf den geschriebenen Codes (v2);
  - ein Zeitkontext (v3).

  Alle landen bei 0,89–0,91 gegen 0,96 mit wahren Zellen. Der Engpass ist der von Hand festgelegte Code selbst: die
  Zelle des Greifpunkts im 16×16-Bild.
- (c) **Das spricht für K2.** Der Code wird nicht mehr vorgegeben, sondern von beiden Seiten gemeinsam gefunden:
  - ein diskreter Engpass in unserem Netz;
  - ProveNet synthetisiert per CEGIS auf diesen Codes;
  - unser Netz lernt per Gradient mit festgehaltenem Programm.

  So kann der Code tragen, was das Programm wirklich braucht, etwa „noch eine Zelle links vom Würfel“, statt einer
  Quantisierung, die das Bild nicht hergibt.

**Belege.** `results/robot_live_arm.jsonl` (1 Zeile `ka_v3`), `results/provenet/ka_v3_transitions.csv`,
`ka_truth_table_v3.csv`, `scripts/provenet_ka_v3.py`; rdf_thalamus_sml b708d6c (`tablenet_ctx`).

## 2026-12-02 — K2.0 am Arm: ein frei gelernter Code bildet den Planer D ab, mit 16 Bit zu 0,90 (1917 Codes) und mit 8 Bit zu 0,88 (145 Codes)

**Frage.** Erster Schritt von K2 (PLAN_TRAINER Abschnitt 10, „K2 am Arm“). Der Code hat keine vorgegebene Bedeutung
mehr. Wie gut kann ein B-Bit-Code, den unser Netz frei lernt, die Entscheidung des Planers D tragen? Wie viele
Codes braucht es dafür?

**Gemacht.** `netresearch/arm_code.py`, Worker-Job `20261202-191804-k20` (11 min). Danach lokal der Export für
ProveNet: `results/provenet/k2_k20_b16_tuples.csv` und `k2_k20_b8_tuples.csv`, je 288 000 Schritte aus R6-Tagen und
reachseq-Training. Die Encoder liegen auf dem Share als `data/robot/robot_k2enc_k20_b<B>_s0.pt`.

> - **K2.0 am Arm: freier Code, gelernt auf den Planer D (Worker-Job `k20`, gestartet 2026-12-02, vom Nutzer
>   beauftragt):**
>   - **Training** (`netresearch/arm_code.py run --bits 16 8 --updates 30000`): Encoder E (layer_s 100k) mit
>     B-Bit-Engpass (Straight-Through) und ein kleiner Decoder (Bits → 2 × 32 → 9), gemeinsam auf die Aktion von D.
>     D ist der R6-Kopf; seine Etiketten kommen aus eigener Erfahrung.
>   - **Daten:** reachseq-Training plus R6-Tagesbilder (324 000 Bilder).
>   - **Prüfung auf den reachseq-Testbildern:**
>     - Übereinstimmung mit D für den Decoder;
>     - Übereinstimmung mit D für die beste Tabelle Code → Aktion (Mehrheit je Code auf dem Training, die
>       LUT-Obergrenze);
>     - Zahl der genutzten Codes.
>   - **Danach:** Export der Tupel für ProveNet (K2.1).
>   - **Vorher gesehen:** nur der Rauchtest (8 Bit, 300 Updates): Decoder 0,69, LUT 0,70, 105 Codes.
>   **Vorhersage vor dem Lauf (2026-12-02):**
>   - (1) 16 Bit: Der Decoder stimmt auf den Testbildern zu ≥ 0,88 mit D überein.
>   - (2) 8 Bit: ≥ 0,85.
>   - (3) Geübte und nie geübte Seite liegen je Variante höchstens 0,05 auseinander. D ist auf beiden Seiten gleich
>     gut.
>   - (4) Die LUT-Obergrenze liegt je Variante höchstens 0,02 über dem Decoder. Der Decoder schöpft den Code also aus.
>   - (5) 16 Bit nutzt auf dem Training höchstens 3000 verschiedene Codes.

**Ergebnis.** Übereinstimmung mit D auf den reachseq-Testbildern (36 000), geübt / nie geübt:

| Bits | Decoder | beste Tabelle (LUT) | Codes Training / Test | Test-Codes nie im Training |
|---|---|---|---|---|
| 16 | 0,898 (0,891 / 0,905) | 0,896 | 1917 / 812 | 0,4 % |
| 8 | 0,885 (0,868 / 0,903) | 0,885 | 145 / 98 | 0,03 % |

**Vergleich mit der Vorhersage.**
- (1) Getroffen: 16 Bit erreichen 0,898 (≥ 0,88).
- (2) Getroffen: 8 Bit erreichen 0,885 (≥ 0,85).
- (3) Getroffen: Geübte und nie geübte Seite liegen 0,015 bzw. 0,034 auseinander.
- (4) Getroffen: Die beste Tabelle liegt nicht über dem Decoder (0,896 gegen 0,898).
- (5) Getroffen: 16 Bit nutzen 1917 Codes (≤ 3000).

Bilanz: 5 von 5.

**Schluss.**
- (a) **Ein freier Code trägt die Entscheidung des Planers zu etwa 0,9.** Der Rest sind vermutlich Fälle, in denen D
  zwischen Nachbarrichtungen schwankt; geprüft ist das nicht. Wichtiger ist die Live-Messung.
- (b) **8 Bit reichen fast:** 145 Codes statt 1917, bei 0,013 weniger. Für ProveNets kleine Programme (≤ 16 oder
  ≤ 32 Knoten) ist das der interessantere Kandidat.
- (c) **Keine Tabelle kann mehr aus dem Code holen als der Decoder.** Ein bewiesenes Programm T kann also höchstens
  0,90 bzw. 0,89 Übereinstimmung erreichen. Die Frage für K2.1 ist, wie nah ein kleines T daran kommt.
- (d) **Nächster Schritt:** ProveNet synthetisiert T_tiny und T_small auf beiden Codes (K2.1). Danach messen wir
  live und trainieren E mit festem T nach (K2.2).

**Belege.** `results/arm_code.jsonl` (2 Zeilen), `results/provenet/k2_k20_b16_tuples.csv`,
`k2_k20_b8_tuples.csv`, `netresearch/arm_code.py`, Worker-Job `20261202-191804-k20`.

## 2026-12-02 — K2.1 am Arm: auf einem frei gelernten 8-Bit-Code führt ein bewiesener Entscheidungsbaum von 49 Byte die Hand live auch auf der nie geübten Seite zum Würfel (0,97 / 0,98, Abstand 0,6 cm), besser als jeder feste Zellcode, selbst mit wahren Zellen (0,96, 0,9 cm)

**Frage.** In K2.0 lernte unser Encoder einen freien Code, der die Entscheidung des Planers D trägt. Wie gut steuern
kleine, bewiesene ProveNet-Programme auf diesem Code den Arm live? Wie viel kosten kleinere Programme und weniger
Bits?

**Gemacht.**
- ProveNet hat vier Programme synthetisiert (ProveNet-Commit 813a03e). Es sind Bit-Entscheidungsbäume, bewiesen
  über alle 65 536 Codes:

| Programm | innere Knoten | Baum-ROM | genutzte Bits |
|---|---|---|---|
| T_tiny_b16 | 16 | 49 B | 12 von 16 |
| T_small_b16 | 32 | 97 B | 13 von 16 |
| T_tiny_b8 | 16 | 49 B | ≤ 8 |
| T_small_b8 | 32 | 97 B | ≤ 8 |

  Die genutzten Bits sind laut ProveNet bewiesen; bei 8 Bit haben die Bits 8–15 beweisbar keinen Einfluss.
- Live in MuJoCo, lokal mit niedriger Priorität: Spieler `tablecode` (rdf_thalamus_sml e890301). Der Server läuft mit
  `--code-net` und dem K2.0-Encoder der jeweiligen Code-Breite, 100 + 100 Szenen wie bisher.

> - **K2.1 am Arm: kleine bewiesene Programme auf dem freien Code, live (gestartet 2026-12-02):**
>   - **Synthese bei ProveNet** (Commit 813a03e): auf den K2.0-Tupeln vier Bit-Entscheidungsbäume, jeweils als Tabelle
>     `code,action`. Größen: T_tiny 16 innere Knoten (Baum-ROM 49 B), T_small 32 Knoten (97 B), je für 16 und 8 Bit;
>     bewiesen über alle 65 536 Codes.
>   - **Live in MuJoCo:** Spieler `tablecode` mit genau dem K2.0-Encoder der jeweiligen Code-Breite, 100 + 100 Szenen
>     wie bisher.
>   - **Vorher gesehen:**
>     - ProveNets Übereinstimmung mit D auf den Tupeln (also auf den Trainingsdaten): 0,92–0,93.
>     - Unsere eigene Prüfung auf den reachseq-Testbildern: tiny_b16 0,888, small_b16 0,894, tiny_b8 0,884,
>       small_b8 0,885. Die volle Tabelle schafft dort 0,896 bzw. 0,885.
>     - Live nichts.
>   **Vorhersage vor dem Lauf (2026-12-02):**
>   - (1) T_small_b16 erreicht live auf beiden Seiten ≥ 0,95.
>   - (2) Alle vier Programme erreichen auf der nie geübten Seite ≥ 0,93 und liegen damit über dem festen Zellcode
>     (0,89–0,91).
>   - (3) tiny und small unterscheiden sich je Code-Breite und Seite um höchstens 0,03.
>   - (4) 8 und 16 Bit unterscheiden sich bei gleicher Programmgröße je Seite um höchstens 0,03.
>   - (5) Das beste Programm erreicht auf der nie geübten Seite ≥ 0,96, so viel wie die wahren Zellen.

**Ergebnis.** Live, am Ende über dem Würfel, geübte / nie geübte Seite (Abstand am Ende auf der nie geübten Seite):

| Programm auf freiem Code | Erfolg | Abstand | Schritte bis erreicht |
|---|---|---|---|
| T_small_b16 (97 B) | 0,98 / 0,97 | 0,60 cm | 4,8 |
| T_tiny_b16 (49 B) | 0,98 / 0,96 | 0,64 cm | 4,9 |
| T_small_b8 (97 B) | 0,98 / 0,98 | 0,56 cm | 4,8 |
| T_tiny_b8 (49 B) | 0,97 / 0,98 | 0,59 cm | 4,8 |
| zum Vergleich: | | | |
| fester Zellcode, wahre Zellen (v1b) | 0,97 / 0,96 | 0,96 cm | 5,0 |
| fester Zellcode, geschriebene Zellen (v1b–v3) | 0,96–0,99 / 0,89–0,91 | 1,4–1,7 cm | |
| Planer D (R6) | 0,99 / 0,99 | | |
| Experte | 0,99 / 1,00 | 0,52 cm | 4,7 |

Irgendwann erreicht, nie geübte Seite: 0,98–1,00.

**Vergleich mit der Vorhersage.**
- (1) Getroffen: T_small_b16 erreicht 0,98 / 0,97.
- (2) Getroffen: Alle vier liegen auf der nie geübten Seite bei 0,96–0,98 (≥ 0,93).
- (3) Getroffen: tiny und small unterscheiden sich um höchstens 0,01.
- (4) Getroffen: 8 und 16 Bit unterscheiden sich um höchstens 0,02.
- (5) Getroffen: Das beste Programm kommt auf 0,98 (≥ 0,96).

Bilanz: 5 von 5.

**Schluss.**
- (a) **K2 löst, was der feste Code nicht konnte.** Alle Wege über die von Hand festgelegte Hand-Zelle endeten mit
  geschriebenen Zellen bei 0,89–0,91. Ein Code, den unser Netz frei auf die Entscheidung des Planers lernt, bringt
  ein bewiesenes Programm auf 0,96–0,98. Es ist sogar genauer als der feste Code mit wahren Zellen: 0,6 cm Abstand
  am Ende statt 0,96 cm, und das Experten-Niveau liegt bei 0,52 cm.
- (b) **Klein reicht.** 8 Bit (145 Codes) und ein Baum mit 16 Knoten (49 Byte Baum-ROM) genügen. Doppelte Größe oder
  doppelte Bitbreite bringen nichts Messbares. Das bewiesene Programm ist damit kein Nachschlagewerk, das D einfach
  durchreicht. Es ist ein winziger Regler auf einem gelernten Merkmal.
- (c) **Rollen in der Kopplung:** Unser Netz übernimmt die Wahrnehmung und das, was der Code bedeutet. ProveNet
  übernimmt die bewiesene Entscheidung. Der Planer D bleibt mit 0,99 / 0,99 knapp vorn. Das Programm erreicht das
  Niveau aber mit 49 Byte und mit Beweisen über alle Codes.
- (d) **Offen:**
  - K2.2: E mit festgehaltenem T nachtrainieren. Bei 0,97–0,98 bleibt wenig Spielraum, ein Test mit T_tiny_b8 wäre
    die strengste Probe.
  - Ein zweiter Seed für E.
  - Prüfen, ob die 8 Bit etwas Lesbares tragen, zum Beispiel Richtung oder Abstand zum Würfel.

**Belege.** `results/robot_live_arm.jsonl` (4 Zeilen `k21_*`), `results/provenet/k2_T_*.csv`,
`results/arm_code.jsonl`, Encoder `<share>/data/robot/robot_k2enc_k20_b{16,8}_s0.pt`; rdf_thalamus_sml e890301
(`tablecode`).

## 2026-12-03 — HexaPush S2b-1: Die breite Wahrnehmung lernt die 270 Szenen auswendig (Dosen im Test 15,5 cm daneben, im Training 2,6 cm) und sieht auf echten Bildern keine Dose

**Frage.** Lernt ein Encoder aus eigener Zufallserfahrung in der HexaPush-Simulation, wo Dosen und Tore relativ zum
Roboter liegen? Das ist die Grundlage für Weltmodell und Planer (S2b-2, S2c). Und trägt diese Wahrnehmung auf die
echten Kalibrierbilder des RaspClaws?

**Gemacht.**
- Netz: `netresearch/hexa_percept.py`, Worker-Job `20261203-095319-hexa_percept_b300`.
  - Fovea-CNN (48×48 → 3×3×128) und Peripherie-CNN (16×16 → 4×4×96), dazu Pan und Tilt.
  - Daraus MLP zu einem Latent mit 128 Dimensionen (tanh).
  - Köpfe: Lage (x, y) im Roboterrahmen und Sichtbarkeit der 4 Dosen und 2 Tore.
- Labels aus `gt_*`:
  - Die Sichtbarkeit ist geometrisch berechnet: Sichtkegel mit fovy 41°, Neigung −4,5°, Verdeckung nicht berücksichtigt.
  - Die Lage wird auch für Unsichtbares mitgelernt, mit Gewicht 0,1.
- Daten: 300 Babble-Episoden aus `sim_s1_v3` (85 101 Bilder).
- Training: 30 000 Updates mit Batch 128 (AdamW, OneCycle). Die letzten 30 Episoden sind Test.
- Danach habe ich zusätzlich die Trainingsepisoden 0–29 ausgewertet (lokal) und die 7 echten Kalibrierbilder
  (`hexa_percept real`).

**Ergebnis.** Lage in Sicht (Median-Fehler) und Sichtbarkeit:

| | Test (30 neue Szenen) | Training (Episoden 0–29) |
|---|---|---|
| Dosen, gesamt | 15,5 cm (≤ 5 cm: 0,10) | 2,6 cm (≤ 5 cm: 0,80) |
| Dosen < 0,3 m / 0,3–0,6 / 0,6–1,0 / > 1 m | 9,5 / 18,0 / 33,0 / 54,1 cm | 2,2 / 3,0 / 2,7 / 3,4 cm |
| Tore, gesamt | 14,1 cm | 2,1 cm |
| Sichtbarkeit richtig | 0,968 (Recall in Sicht 0,82) | 1,000 |

Echte Kalibrierbilder:
- Die rote Dose gilt auf allen 7 Bildern als unsichtbar (≤ 0,05).
- Die geschätzte Lage liegt 21–96 cm daneben, oft hinter dem Roboter.
- Tor B gilt auf zwei Bildern als sichtbar (0,96 / 0,90), obwohl keins im Blick ist.

**Vergleich mit der Vorhersage.**

> - **HexaPush S2b-1, breite Wahrnehmung (Vorhersage, 2026-12-03, vor dem Lauf):**
>   - Aufbau:
>     - Ein Encoder (Fovea-CNN, Peripherie-CNN und Kopfwinkel, Latent mit 128 Dimensionen) lernt aus 300
>       Babble-Episoden der HexaPush-Sim (`sim_s1_v3`, 85 101 Bilder, eigene Erfahrung, Schild an).
>     - Er soll Lage (x, y im Roboterrahmen) und Sichtbarkeit der 4 Dosen und 2 Tore sagen.
>     - Die Labels kommen aus `gt_*`, nie als Eingabe. 30 000 Updates; die letzten 10 % der Episoden sind Test.
>   - Gesehen vor der Vorhersage: nur die Datenstatistik und ein Kurztest mit 200 Updates (Tore: Median-Fehler 24 cm).
>   - Erwartet:
>     - (1) Dosen in Sicht: Median-Fehler ≤ 5 cm.
>     - (2) Dosen in Sicht im Nahbereich (< 0,3 m): Median-Fehler ≤ 3 cm.
>     - (3) Tore in Sicht: Median-Fehler ≤ 10 cm. Sie sind breit und oft am Bildrand.
>     - (4) Sichtbarkeit insgesamt ≥ 0,95 richtig.
>     - (5) Echte Kalibrierbilder: Die rote Dose wird bei 20 und 40 cm als sichtbar gemeldet und liegt dort auf
>       ≤ 10 cm genau.
>     - (6) Bei 60 cm liegt sie auf ≤ 15 cm genau.

- (1) Verfehlt: 15,5 cm statt ≤ 5 cm.
- (2) Verfehlt: 9,5 cm statt ≤ 3 cm.
- (3) Verfehlt: 14,1 cm statt ≤ 10 cm.
- (4) Getroffen: 0,968 (≥ 0,95). Das ist aber billig, weil die meisten Objekte meist außer Sicht sind.
- (5) Verfehlt: Die Dose wird nie als sichtbar gemeldet.
- (6) Verfehlt.

Bilanz: 1 von 6.

**Schluss.**
- (a) **Auswendiglernen statt Sehen.** Im Training liegt der Fehler bei 2–3 cm, unabhängig vom Abstand. Im Test wächst
  er mit dem Abstand (9,5 → 54 cm). Das Netz erkennt die Szene an Raum, Licht und Störobjekten wieder und ruft die
  Lagen dieser Episode ab, statt die Dose im Bild zu lesen. 270 Szenen sind zu wenige: Jede Episode zeigt rund 280
  Bilder derselben festen Szene.
- (b) **Folge für die Daten:** Viel mehr, dafür kürzere Episoden bei gleichem Bildbudget, also mehr verschiedene
  Szenen. Außerdem eine Szene nur in Training oder nur in Test. Dazu Augmentierung (Helligkeit, Farbton, Rauschen),
  damit Licht und Raum nicht als Schlüssel taugen.
- (c) **Sim zu echt:** Auf echten Bildern versagt das Netz ganz. Das war bei einem auswendig lernenden Netz zu
  erwarten. Ob die Lücke danach kleiner wird, zeigt erst ein Netz, das in der Sim verallgemeinert. Die echten Dosen
  (Rot mit gelben Bändern, Papierglanz) und der echte Raum weichen zudem sichtbar ab.
- (d) Die Sichtbarkeits-Labels kennen keine Verdeckung. Für Dosen hinter Dosen sind sie daher falsch. Das ist ein
  kleiner Teil und erklärt (a) nicht.

**Belege.** `results/hexa_percept.jsonl` (Zeile `b300`), Encoder `<share>/data/hexapush/hexa_percept_b300_s0.pt`,
Daten `<share>/data/hexapush/s1_babble_v3`, HexaPush 8ebffb0 (`sim_s1_v3`).

## 2026-12-03 — HexaPush S2b-1b: 3000 kurze Episoden statt 300 langer senken den Testfehler für Dosen von 15,5 auf 10,4 cm; erst mit Augmentierung sieht das Netz die echte rote Dose (20 cm: 9 cm daneben, 40 cm: 2 cm)

**Frage.** S2b-1 hat die 270 Trainingsszenen auswendig gelernt. Helfen mehr verschiedene Szenen (gleiches Bildbudget,
kürzere Episoden) und photometrische Augmentierung dagegen? Und was davon trägt auf die echten Kalibrierbilder?

**Gemacht.**
- Gleiches Netz wie S2b-1, gleiche 30 000 Updates, Test = letzte 10 % der Episoden (neue Szenen), dazu ein Check auf den
  ersten 10 % der Trainingsepisoden.
- Augmentierung: Helligkeit ×0,6–1,4, Farbstich je Kanal ±12 %, Versatz ±15, Rauschen 4.
- Neue Daten: `s1_babble_short_v3`, 3000 Babble-Episoden ≤ 30 Schritte (92 910 Bilder, lokal mit niedriger Priorität
  erzeugt, 35 min).
- Worker-Jobs:
  - A `20261203-105338-hexa_percept_A_short_aug` (kurz, mit Aug.)
  - B `20261203-105339-hexa_percept_B_short_noaug` (kurz, ohne Aug.)
  - C `20261203-101926-hexa_percept_C_long_aug` (300 lange, mit Aug.)
- Danach `hexa_percept real` für alle drei auf den 7 echten Kalibrierbildern.

**Ergebnis.** Median-Fehler der Lage in Sicht:

| | b300 (S2b-1) | C: lang + Aug. | B: kurz | A: kurz + Aug. |
|---|---|---|---|---|
| Dosen Test | 15,5 cm | 12,7 cm | 11,1 cm | **10,4 cm** |
| Dosen Training | 2,6 cm | 4,5 cm | 3,2 cm | 5,2 cm |
| Dosen Test < 0,3 / 0,3–0,6 / 0,6–1,0 / > 1 m | 9,5 / 18,0 / 33,0 / 54,1 | 7,9 / 14,4 / 32,4 / 56,5 | 6,3 / 10,3 / 20,6 / 42,8 | 5,7 / 9,8 / 19,9 / 42,4 |
| Tore Test | 14,1 cm | 13,4 cm | 11,7 cm | 10,6 cm |
| Tore Test < 0,3 / 0,3–0,6 m | — | 6,6 / 9,7 | 4,3 / 7,5 | 3,9 / 6,0 |
| Sichtbarkeit richtig (Recall Dosen) | 0,968 (0,82) | 0,967 (0,83) | 0,973 (0,84) | 0,974 (0,86) |

Echte Kalibrierbilder, rote Dose:

| Bild | A: kurz + Aug. | B: kurz | C: lang + Aug. |
|---|---|---|---|
| im Schieber (0,13 m) | unsichtbar | unsichtbar | unsichtbar |
| 20 cm (0,285 m) | sichtbar 1,00, 9,1 cm daneben | unsichtbar | unsichtbar (0,05) |
| 40 cm (0,485 m) | sichtbar 1,00, **1,6 cm** daneben | unsichtbar | unsichtbar |
| 60 cm (0,685 m) | unsichtbar (0,01) | unsichtbar | unsichtbar |

Auf den drei Bildern ohne Dose meldet A keine Dose. Tor B gilt bei A auf 5 von 7 Bildern als sichtbar, obwohl keins im
Blick ist (B: 4, C: 4).

**Vergleich mit der Vorhersage.**

> - **HexaPush S2b-1b, Szenenvielfalt gegen Auswendiglernen (Vorhersage, 2026-12-03, vor dem Lauf):**
>   - Gleiches Netz, gleiche 30 000 Updates. Drei Läufe:
>     - **A:** 3000 kurze Babble-Episoden (≤ 30 Schritte, `s1_babble_short_v3`, etwa gleich viele Bilder wie vorher)
>       mit Augmentierung (Helligkeit, Farbstich, Versatz, Rauschen).
>     - **B:** wie A ohne Augmentierung.
>     - **C:** die alten 300 langen Episoden mit Augmentierung.
>   - Gesehen vor der Vorhersage: nur S2b-1 (b300: Test 15,5 cm, Training 2,6 cm). Die neuen Daten noch nicht.
>   - Erwartet:
>     - (1) A: Dosen in Sicht im Test, Median ≤ 8 cm.
>     - (2) A: Dosen < 0,3 m im Test ≤ 5 cm.
>     - (3) A: Test-Fehler höchstens doppelt so groß wie der Trainings-Fehler.
>     - (4) B schlechter als A, aber deutlich besser als b300 (≤ 12 cm).
>     - (5) C bleibt beim Auswendiglernen (Test ≥ 12 cm). Die Vielfalt zählt mehr als die Augmentierung.
>     - (6) A auf echten Bildern: Die rote Dose wird auf mindestens 2 der 4 Dosenbilder als sichtbar gemeldet.

- (1) Verfehlt: 10,4 cm statt ≤ 8 cm.
- (2) Verfehlt: 5,7 cm statt ≤ 5 cm, knapp.
- (3) Getroffen, auf der Grenze: 10,4 / 5,2 = 2,0.
- (4) Getroffen: B 11,1 cm, schlechter als A, ≤ 12 cm.
- (5) Getroffen: C 12,7 cm. Die Augmentierung allein bringt in der Sim 15,5 → 12,7, die Vielfalt allein 15,5 → 11,1.
- (6) Getroffen: sichtbar bei 20 und 40 cm (2 von 4).

Bilanz: 4 von 6.

**Schluss.**
- (a) **Vielfalt wirkt in der Sim, Augmentierung auf echten Bildern.** In der Sim bringt die Szenenvielfalt mehr als die
  Augmentierung, beide zusammen am meisten. Auf echten Bildern sieht dagegen nur A die Dose: Ohne Augmentierung (B)
  bleibt das Netz trotz 3000 Szenen blind. Mit Augmentierung, aber wenigen Szenen (C) ebenso. Es braucht beides.
- (b) **Das Auswendiglernen ist kleiner, aber nicht weg.** Der Abstand Test zu Training sinkt von Faktor 6 auf 2. Mit
  dem Abstand wächst der Testfehler weiter stark (5,7 cm nah, 42 cm über 1 m). Ferne Dosen sind auf der 48×48-Fovea und
  der 16×16-Peripherie nur wenige Pixel groß; dort liegt vermutlich auch eine Grenze der Retina, nicht nur der Daten.
- (c) **Echte Lücken:** Die Dose im Schieber (sehr nah, groß, unten am Bild) und bei 60 cm wird nicht gesehen. Tor B
  wird auf echten Bildern oft erfunden; die echte Wand, die Möbel oder die weiße Bande sehen für das Netz offenbar wie
  die Zielscheibe aus. Bis echte Tafeln im Bild sind, ist die Tor-Sichtbarkeit auf dem Roboter nicht zu trauen.
- (d) **Für S2b-2 reicht der Nahbereich.** Für Schieben zählt vor allem < 0,6 m (5,7 / 9,8 cm). Der Encoder A ist der
  Startpunkt für das Weltmodell im Latent. Mehr Szenen (z. B. 10 000 kurze Episoden) sind der naheliegende nächste
  Hebel für die Wahrnehmung und laufen am besten neben S2b-2.

**Belege.** `results/hexa_percept.jsonl` (Zeilen `short_aug`, `short_noaug`, `b300aug`), Encoder
`<share>/data/hexapush/hexa_percept_{short_aug,short_noaug,b300aug}_s0.pt`, Daten `<share>/data/hexapush/s1_babble_short_v3`,
netresearch d8ddcc3, HexaPush 8ebffb0 (`sim_s1_v3`).

## 2026-12-03 — HexaPush S2b-2: S und Traumwert im Latent sind gut (AUC 0,99 / 0,90), aber der Planner schiebt die Zieldose nicht öfter in den Schieber als Zufall (3,7 % / 3,7 %); ohne Dose im Blick steht er still

**Frage.** Tragen Weltmodell, Erfolgssignal und Traumwert im Latent der eigenen Wahrnehmung (Encoder A aus S2b-1b) einen
Planner, der in der Sim die Zieldose der Aufgabe in den Schieber bringt? Das ist die erste Hälfte des Dosenspiels und das
Gegenstück zu R3c/R6 am Arm.

**Gemacht.**
- `netresearch/hexa_world.py`, Worker-Job `20261203-133359-hexa_world_short` (8 min). Der erste Versuch `…133131…` brach
  sofort ab, weil das Modul das Worker-Kommando `run` nicht kannte (13ba2e7).
- Auf dem eingefrorenen 128-d-Latent von Encoder A (standardisiert):
  - P(z, a) → z′: Residual-MLP, 13 Aktionen, 3 Schritte ausgerollt, 20 000 Updates.
  - S(z): Dose k im Schieber, mit Early Stopping.
  - V(z): Wertiteration auf Ein-Schritt-Träumen (γ = 0,9, 40 × 300).
  - Daten: 2700 Trainings- und 300 Test-Episoden aus `s1_babble_short_v3`.
- Live (lokal, Sim mit Schild): 80 Szenen (Aufgabe e mod 8), je 60 Schritte, look2 / look1 / babble auf denselben
  Szenen.
- Danach Diagnose (`scripts/hexa_world_diag.py`): 16 Szenen × 40 Schritte look2, mit Aktionen, S, V und wahrer Lage der
  Zieldose je Schritt.

**Ergebnis.** Offline (Test-Episoden):

| k | Dosen in Sicht, Lage aus vorhergesagtem z | aus kopiertem z_t | aus wahrem z_t+k | vorhergesagt besser als kopiert (bewegte Schritte) | AUC S auf vorhergesagtem z |
|---|---|---|---|---|---|
| 1 | 14,2 cm | 11,6 cm | 10,4 cm | 0,39 | 0,989 |
| 2 | 16,6 | 13,9 | 10,4 | 0,43 | 0,985 |
| 3 | 19,0 | 16,5 | 10,4 | 0,47 | 0,982 |
| 4 | 21,2 | 18,7 | 10,4 | 0,48 | 0,975 |

- S auf dem wahren Latent: AUC 0,991, Recall 0,80, Präzision 0,60 (Anteil positiv 1,1 %).
- V: trennt „Dose binnen 10 Schritten im Schieber“ von „nicht“ mit AUC 0,903 (Mittel 0,77 gegen 0,31).

Live, Zieldose gerät in den Schieber:

| Spieler | alle 80 Szenen | Zieldose am Start in Sicht (13) | Schritte bis dahin (Median) |
|---|---|---|---|
| look2 | 0,037 (3) | 0,15 (2) | 9 |
| look1 | 0,013 (1) | 0,08 (1) | 4 |
| babble | 0,037 (3) | 0,15 (2) | 6 |

Diagnose (look2, 16 Szenen, 576 Schritte):
- Aktionen: STOP 336, LOOK_HOME 151, LOOK_DOWN 78, LOOK_LEFT/RIGHT 29; alle Fahraktionen zusammen nur 46.
- Typisch: Die Zieldose gerät aus dem Blick (hier 0,3 m, −123°), danach fällt V auf 0,17. Alle Aktionsfolgen erhalten
  dieselbe Bewertung, und der Gleichstand fällt auf Aktion 0 (STOP); der Roboter steht bis zum Ende.
- V korreliert über alle Schritte kaum mit dem wahren Abstand (r = −0,18).

**Vergleich mit der Vorhersage.**

> - **HexaPush S2b-2, Weltmodell und Traumwert im Latent (Vorhersage, 2026-12-03, vor dem Lauf):**
>   - Aufbau (`netresearch/hexa_world.py`), alles auf dem eingefrorenen Latent von Encoder A (S2b-1b, `short_aug`):
>     - P(z, a) → z′ (Residual-MLP, 13 Aktionen, 3 Schritte ausgerollt, 20 000 Updates).
>     - S(z): Dose k im Schieber (4 Ausgänge, `gt_can_in_pusher` nur als Label).
>     - V(z) im Schlaf: Wertiteration auf Ein-Schritt-Träumen durch P (γ = 0,9, 40 Runden).
>     - Daten: 2700 Trainings-Episoden von `s1_babble_short_v3`, Test die letzten 300.
>     - Spieler look1 / look2: Suche über alle 13^d Aktionsfolgen, Ziel ist die Zieldose der Aufgabe (task_id // 2).
>   - Live (lokal, Sim mit Schild): 80 Szenen, je 60 Schritte, look2 / look1 / babble auf denselben Szenen.
>     Erfolg = Zieldose gerät in den Schieber.
>   - Gesehen vor der Vorhersage: nur ein Smoke-Lauf (60 Episoden, 300 P-Updates; P schlechter als Kopieren, im Test
>     keine Dose im Schieber) und ein Live-Smoke (2 Szenen × 6 Schritte, kein Treffer). In den Babble-Daten liegt die
>     Zieldose in 1 % der Bilder im Schieber (18 Eintritte in 600 Episoden).
>   - Erwartet:
>     - (1) P, k = 1: Lagefehler der Dosen in Sicht aus dem vorhergesagten Latent kleiner als aus dem kopierten.
>     - (2) P, k = 4: vorhergesagt ≤ kopiert.
>     - (3) S auf dem wahren Latent: AUC ≥ 0,95.
>     - (4) V trennt „Dose binnen 10 Schritten im Schieber“ von „nicht“: AUC ≥ 0,8.
>     - (5) Live: look2 bringt die Zieldose in ≥ 25 % der Szenen in den Schieber, mindestens 3× so oft wie babble.
>     - (6) Live: look2 ≥ look1.

- (1) Verfehlt: 14,2 cm vorhergesagt gegen 11,6 cm kopiert.
- (2) Verfehlt: 21,2 gegen 18,7 cm.
- (3) Getroffen: 0,991.
- (4) Getroffen: 0,903.
- (5) Verfehlt: 3,7 %, genau so oft wie babble.
- (6) Getroffen, aber wertlos: 3 gegen 1 Treffer.

Bilanz: 3 von 6.

**Schluss.**
- (a) **Bewerten kann das System, planen nicht.** S und V erkennen und sagen „Dose gleich im Schieber“ gut voraus, auch
  auf vorhergesagten Latents. Das Weltmodell bewegt die gelesenen Dosenlagen aber nicht richtig: Der vorhergesagte
  Zustand liest sich schlechter als der unveränderte. Damit unterscheiden sich die Aktionsfolgen im Planner kaum.
- (b) **Ohne Gedächtnis kein Suchen.** Das Latent kommt aus einem einzigen Bild. Ist die Zieldose außer Sicht (am Start
  in 67 von 80 Szenen), weiß das System nichts über sie. Alle Folgen sind gleich gut, und es bleibt stehen. Anders als
  am Arm (der Würfel war immer im Blick) braucht das Dosenspiel einen Zustand über die Zeit: wo die Dose zuletzt war und
  wie man sich seitdem bewegt hat.
- (c) Ein zufälliger Gleichstandsbrecher allein würde nur babble nachahmen; er löst (a) und (b) nicht.
- (d) **Nächste Stufe (S2b-3):**
  - Ein Gedächtniszustand: rekurrent über Encoder-Latent und Aktion, mit eigener Erfahrung gelernt, ohne Bildvorhersage.
    Darauf lernen P, S und V.
  - Mehr Daten: die 10 000 kurzen Episoden (`s1_babble_short10k_v3`, in Arbeit), auch für einen neuen Encoder.
  - Eine Prüfung, ob P die Lage auch ohne Rekurrenz lernen kann: P mit einem Hilfskopf auf die Lagen (nur als
    Messlatte).

**Belege.** `results/hexa_world.jsonl` (Zeile `short`), `results/hexa_world_live.jsonl`, Checkpoint
`<share>/data/hexapush/hexa_world_short_s0.pt`, `scripts/hexa_world_diag.py`, netresearch 13ba2e7, HexaPush 8ebffb0.

## 2026-12-03 — HexaPush S2b-3: Mit einem gelernten Gedächtnis bringt der Planner die Zieldose live in 17,5 % der Szenen in den Schieber (Zufall 3,7 %, gleicher Planner ohne Gedächtnis 0 %)

**Frage.** S2b-2 scheiterte am Einzelbild: Ist die Zieldose außer Sicht, sind alle Aktionsfolgen gleich, und der Planner
steht. Hilft ein rekurrentes Gedächtnis, das nur aus der Vorhersage künftiger Latents lernt (keine Bilder, keine
Karte, keine Lage-Labels)? Und bringt es den Planner live in der Sim voran?

**Gemacht.**
- `netresearch/hexa_memory.py`. Gedächtnis m_t = GRU(m_t−1, [z_t, a_t−1]), 256-d, auf dem eingefrorenen Encoder-Latent.
  F(m, a) → ẑ; das Gedächtnis läuft 5 Schritte auf den eigenen Vorhersagen weiter. Darauf S, V (Schlaf) und
  look1/look2 in der Vorstellung.
- Messlatte: Eine MLP-Sonde liest die Lage aller 4 Dosen aus m und, ohne Gedächtnis, aus z (Test-Episoden).
- **Lauf a:** `s1_babble_short10k_v3`, 8603 Episoden ≤ 30 Schritte, Encoder A (`20261203-150933-hexa_memory_a`).
  - Die Erzeugung der 10 000 Episoden brach nach 8607 ab, ohne Meldung. Vermutlich lag es am vollen Laufwerk
    (5,5 GB frei); nachgeprüft ist das nicht. 4 abgeschnittene Dateien habe ich gelöscht.
- **Lauf b:** `sim_s1_v4` (HexaPush c9b80d8, Kopf wie am echten RaspClaws: 15° je LOOK, LOOK_DOWN −9,93°).
  - Daten: 6000 Episoden ≤ 40 Schritte (`s1_babble_v4`).
  - Neuer Encoder `v4_aug` (`20261203-164002-hexa_percept_v4`): Dosen in Sicht auf neuen Szenen 9,5 cm, Training
    7,4 cm.
  - Dann das Gedächtnis (`20261203-173432-hexa_memory_b`) und live 80 Szenen × 60 Schritte (lokal).
- **Kontrolle, erst nach dem Live-Ergebnis beschlossen:**
  - Der Planner ohne Gedächtnis aus S2b-2 (`hexa_world`) auf demselben Encoder `v4_aug` und denselben Daten
    (`20261203-183748-hexa_world_v4`), live auf denselben 80 Szenen.
  - Grund: Seit S2b-2 hatten sich Encoder, Daten und Sim mitgeändert.
- Wiederholung im neuen Prüfrahmen `netresearch/hexa_code.py` (babble, gru) mit Protokoll der lesbaren Codes v0
  für ProveNet: `<share>/data/hexapush/code_v0/traces_80x60_v4.npz`.

**Ergebnis.** Sonde, Median-Fehler der Dosenlage (Test-Episoden):

| | a: aus m | a: aus z | b: aus m | b: aus z |
|---|---|---|---|---|
| Dose in Sicht | 11,9 cm | 11,5 cm | 10,7 cm | 11,1 cm |
| außer Sicht, vorher gesehen | **30,6** | 42,8 | **29,2** | 44,0 |
| außer Sicht, nie gesehen | 45,6 | 48,0 | 44,2 | 47,7 |

Vorstellung (MSE ẑ gegen das wahre z, Kopieren als Vergleich), S und V:

| | a | b |
|---|---|---|
| k = 1: vorhergesagt / kopiert | 0,417 / 0,493 | 0,367 / 0,427 |
| k = 5: vorhergesagt / kopiert | 0,666 / 1,058 | 0,628 / 0,966 |
| S AUC | 0,995 | 0,995 |
| V AUC (binnen 10 Schritten im Schieber) | 0,929 | 0,933 |

Live in `sim_s1_v4`, 80 Szenen × 60 Schritte, Zieldose gerät in den Schieber:

| Spieler | gesamt | Dose am Start in Sicht (13) | am Start außer Sicht (67) | STOP-Anteil |
|---|---|---|---|---|
| look2 mit Gedächtnis | **0,175** (14) | 0,615 | 0,090 | 0,33 |
| look1 mit Gedächtnis | 0,125 | 0,538 | 0,045 | 0,40 |
| babble | 0,037 | 0,154 | 0,015 | 0,17 |
| Kontrolle: look2 ohne Gedächtnis | 0,000 | 0,000 | — | — |
| Kontrolle: look1 ohne Gedächtnis | 0,025 | 0,077 | — | — |

- Im Prüfrahmen wiederholt: GRU 0,175, babble 0,037.
- Eine fremde Dose im Tor (`wrong_can_in_goal`): GRU 1, babble 3. Kein Erfolg bis ins Tor (das ist nicht Ziel
  dieser Stufe).
- Die Zieldose ist beim GRU-Planner in 30 % der Schritte im Code sichtbar, bei babble in 13 %.
- Die Kontrolle ohne Gedächtnis ist offline nicht schlechter als in S2b-2 (P k = 1: 11,5 cm gegen Kopieren 10,6 cm;
  S 0,991, V 0,930).

**Vergleich mit der Vorhersage.**

> - **HexaPush S2b-3, gelerntes Gedächtnis statt Einzelbild (Vorhersage, 2026-12-03, vor dem Lauf):**
>   - Aufbau (`netresearch/hexa_memory.py`):
>     - Gedächtnis m_t = GRU(m_t−1, [z_t, a_t−1]), 256-d, auf dem eingefrorenen Encoder-Latent z.
>     - Gelernt nur durch Vorhersage künftiger Latents: F(m, a) → ẑ, das Gedächtnis läuft 5 Schritte auf den eigenen
>       Vorhersagen weiter. Keine Bilder, keine Karte, keine Lage-Labels im Training.
>     - Darauf S (Dose im Schieber), V im Schlaf und look1/look2 in der Vorstellung, wie in S2b-2.
>     - Messlatte: Eine Sonde liest die Lage aller 4 Dosen aus m und, als Kontrolle ohne Gedächtnis, aus z.
>   - Läufe:
>     - **a:** `s1_babble_short10k_v3` (8603 Episoden ≤ 30 Schritte), Encoder A, nur offline.
>     - **b:** `sim_s1_v4` (Kopf wie am echten RaspClaws: 15° je LOOK, LOOK_DOWN −9,93°), 6000 Episoden ≤ 40 Schritte.
>       Neuer Encoder darauf (wie A: Augmentierung), dann Gedächtnis, dann live in `sim_s1_v4`:
>       80 Szenen × 60 Schritte, look2 / look1 / babble.
>   - Gesehen vor der Vorhersage: nur ein Smoke-Lauf (80 Episoden, 60 Updates) und ein Live-Smoke (2 Szenen × 6
>     Schritte, kein Treffer; der Planner schaut fast nur nach unten).
>   - Erwartet (für a und b, wenn nicht anders gesagt):
>     - (1) Dose außer Sicht, aber vorher in dieser Episode gesehen: Die Sonde liest sie aus m mit höchstens 0,6× dem
>       Fehler aus z.
>     - (2) Dose in Sicht: aus m höchstens 2 cm schlechter als aus z.
>     - (3) Vorstellung, k = 1: ẑ liegt näher am wahren z_t+1 als das kopierte z_t (MSE).
>     - (4) S: AUC ≥ 0,95; V trennt „binnen 10 Schritten im Schieber“ mit AUC ≥ 0,85.
>     - (5) b live: look2 bringt die Zieldose in ≥ 15 % der Szenen in den Schieber, mindestens 2× so oft wie babble.
>     - (6) b live: In Szenen, in denen die Zieldose am Start außer Sicht ist, trifft look2 öfter als babble.

- (1) Verfehlt: Faktor 0,71 (a) und 0,66 (b) statt ≤ 0,6.
- (2) Getroffen: +0,4 cm (a), −0,4 cm (b).
- (3) Getroffen in a und b.
- (4) Getroffen: S 0,995 / 0,995, V 0,929 / 0,933.
- (5) Getroffen: 17,5 %, 4,7× babble.
- (6) Getroffen: 9,0 % gegen 1,5 %. Das sind 6 gegen 1 Treffer, also wenig.

Bilanz: 5 von 6.

**Schluss.**
- (a) **Das Gedächtnis macht den Unterschied.** Auf demselben Encoder, denselben Daten und denselben Szenen trifft
  der Planner ohne Gedächtnis 0 bzw. 2,5 %, mit Gedächtnis 17,5 bzw. 12,5 %. Erstaunlich: Der Unterschied ist auch
  dann groß, wenn die Dose am Start sichtbar ist (61,5 % gegen 0 %). Das Einzelbild verliert die Dose schon beim
  Anfahren, sobald sie unter den Bildrand oder an den Rand rutscht. Das Gedächtnis trägt sie über diese Lücken.
- (b) **Das Gedächtnis entsteht aus Vorhersage.** Es wurde nie auf Lagen trainiert. Dass die Sonde Dosen außer Sicht
  aus m rund ein Drittel genauer liest, kommt allein aus dem Ziel, das Wiedersehen vorherzusagen. Mit 29 cm ist das
  noch grob. Längere Episoden und längere Vorstellung (mehr als 5 Schritte) sind die naheliegenden Hebel.
- (c) **Suchen bleibt die Schwäche.** Ist die Dose am Start außer Sicht, trifft look2 nur in 9 %. Bei einer nie
  gesehenen Dose weiß auch das Gedächtnis nichts, und STOP bleibt mit 33 % die häufigste Aktion. Hier setzt der
  Vergleich mit ProveNets bewiesenem Automaten an. Der kann eine Suchrichtung festhalten.
- (d) Der Planner bringt die Dose bisher nur in den Schieber, nicht ins Tor. Das ganze Spiel (Schieben zum Tor,
  fremde Dosen meiden) folgt mit S2c und dem Umgebungsgedächtnis.

**Belege.** `results/hexa_memory.jsonl` (Zeilen `mem10k`, `mem_v4`), `results/hexa_memory_live.jsonl`,
`results/hexa_world.jsonl` und `results/hexa_world_live.jsonl` (Kontrolle `world_v4`), `results/hexa_code.jsonl`,
`results/hexa_percept.jsonl` (`v4_aug`), Daten `<share>/data/hexapush/s1_babble_v4`,
`<share>/data/hexapush/code_v0/traces_80x60_v4.npz`, netresearch 871d639, HexaPush c9b80d8.

## 2026-12-04 — HexaPush A/B Kurzzeitgedächtnis: ProveNets bewiesener Automat auf unserem Code v0 bringt die Zieldose in 72,5 % der Szenen in den Schieber, unser GRU-Planner in 17,5 %; die Wahrnehmung kostet nur 12,5 Punkte

**Frage.** Unser gelerntes GRU-Gedächtnis (S2b-3) gegen ein bewiesenes Kurzzeitgedächtnis von ProveNet. Die Idee kam
vom Nutzer, nicht als Vorgabe. Beide sehen die Welt durch unsere Wahrnehmung, der Automat nur durch den lesbaren
12-Bit-Code v0.

**Gemacht.**
- ProveNet (HexaPush e5fa387, `provenet/hexapush_fsm.py`, `exports/hexapush_fsm_v0.npz`).
  - 64 Zustände:
    - 32 Suchzustände: 28 × TURN_LEFT, dann FORWARD zum Umsetzen; LOOK_HOME, wenn der Kopf nicht mittig steht.
    - 32 Gedächtniszustände: Zieldose zuletzt vorne nah / vorne fern / links / rechts × Alter 0–7.
    - Rücksetzen nach 8 Schritten ohne Sicht.
  - Bewiesen über alle 4 194 304 Paare (Zustand, Port); C99-Export bit-gleich (laut ProveNet, nicht von uns geprüft).
  - Den Automaten hat ProveNet von Hand entworfen. Er ist nicht aus unserem Lehrer destilliert.
- Bei uns läuft er nur als Tabelle im Prüfrahmen `netresearch/hexa_code.py`: dieselben 80 Szenen in `sim_s1_v4`,
  60 Schritte, Schild wie auf dem Roboter.
- Spieler:
  - fsm: Code v0 aus unserem Encoder `v4_aug`.
  - fsmgt: derselbe Automat mit Code v0 aus der Sim-Wahrheit, nur als Messlatte.
  - gru: S2b-3, `mem_v4`, look2.
  - babble.
- Protokoll: `<share>/data/hexapush/code_v0/traces_ab_fsm_v0.npz`.

**Ergebnis.** 80 Szenen × 60 Schritte, Zieldose gerät in den Schieber:

| Spieler | gesamt | Dose am Start in Sicht (13) | am Start außer Sicht (67) | bis ins Tor | fremde Dose im Tor | Zieldose im Code sichtbar |
|---|---|---|---|---|---|---|
| fsm (unser Code) | **0,725** (58) | 0,692 | 0,731 | 5 | 4 | 65 % der Schritte |
| fsmgt (Wahrheit) | 0,850 (68) | 0,923 | 0,836 | 4 | 4 | 78 % |
| gru (S2b-3) | 0,175 (14) | 0,615 | 0,090 | 0 | 1 | 30 % |
| babble | 0,037 (3) | 0,154 | 0,015 | 0 | 3 | 13 % |

**Vergleich mit der Vorhersage.**

> - **HexaPush A/B Kurzzeitgedächtnis: ProveNets bewiesener Automat gegen unser GRU (Vorhersage, 2026-12-04, vor dem Lauf):**
>   - ProveNet (HexaPush e5fa387, `exports/hexapush_fsm_v0.npz`): 64 Zustände (32 Suche, 32 Gedächtnis), Eingabe Code v0
>     plus Sicherheitsbits. Bewiesen über alle 4 194 304 Paare (Zustand, Port).
>   - Bei uns läuft er nur als Tabelle im Prüfrahmen `hexa_code.py`: dieselben 80 Szenen in `sim_s1_v4`, 60 Schritte,
>     Schild wie auf dem Roboter. Spieler: fsm (Code v0 aus unserem Encoder `v4_aug`), fsmgt (Code v0 aus der
>     Sim-Wahrheit, nur als Messlatte), gru (S2b-3), babble.
>   - Gesehen vor der Vorhersage: ProveNets eigene Probe mit Code aus der Wahrheit (86 %, mit künstlichem Rauschen
>     89 %), dazu ein Smoke-Lauf (2 Szenen × 6 Schritte, kein Treffer).
>   - Erwartet:
>     - (1) fsm (unser Code) ≥ gru (17,5 %).
>     - (2) fsm ≥ 30 %.
>     - (3) fsmgt − fsm ≥ 30 Prozentpunkte: Die Wahrnehmung ist der Engpass, nicht das Gedächtnis.
>     - (4) Zieldose am Start außer Sicht: fsm trifft öfter als gru (9 %).
>     - (5) fsm schiebt höchstens 3 fremde Dosen ins Tor.

- (1) Getroffen: 72,5 % gegen 17,5 %.
- (2) Getroffen: 72,5 %.
- (3) Verfehlt: Der Abstand beträgt nur 12,5 Punkte (85,0 gegen 72,5). Unsere Wahrnehmung ist nicht der Engpass.
- (4) Getroffen: 73 % gegen 9 %.
- (5) Verfehlt: 4 fremde Dosen im Tor.

Bilanz: 3 von 5.

**Schluss.**
- (a) **Der Engpass ist unser Planer, nicht unsere Wahrnehmung.**
  - Durch die 12 Bit unserer Wahrnehmung kommt der Automat auf 72,5 %, mit Wahrheits-Code auf 85 %. Die
    Wahrnehmung kostet also nur 12,5 Punkte.
  - Unser GRU-Planner nutzt dieselbe Wahrnehmung (sogar das volle Latent) und schafft 17,5 %.
- (b) **Suchen ist der Unterschied.**
  - Ist die Dose am Start sichtbar, liegen Automat und GRU nah beieinander (69 % / 62 %).
  - Ist sie außer Sicht, trifft der Automat 73 %, das GRU 9 %. Der Automat hat eine feste Suchstrategie: drehen, bis
    die Dose auftaucht, sonst umsetzen. Unser Planner hat keine: Sein Wert V ist für eine nie gesehene Dose überall
    gleich, und Suchen bringt in 2 Schritten Vorausschau nichts ein.
- (c) **Der Vergleich ist nicht fair, und das ist sein Inhalt.**
  - Der Automat ist von Hand entworfen und trägt Wissen über die Aufgabe (wie man sucht und anfährt).
  - Unser Planner hat alles aus Zufallserfahrung gelernt.
  - Das Ergebnis zeigt, wie viel ein guter Lehrer bringen würde. Es zeigt nicht, dass bewiesene Automaten besser lernen.
- (d) **Folgen:**
  - Unser Planner braucht eine Suchstrategie, die aus dem Lernen kommt: längere Vorausschau, ein Wert für
    „Unbekanntes sehen“ (Neugier) oder Wertiteration über längere Träume.
  - Der lesbare Code v0 trägt genug für 72,5 %. Er ist ein brauchbarer Port für die Zwischenstufe.
  - Fremde Dosen ins Tor (4 von 80) zeigen: Das Umgebungsgedächtnis (fremde Dosen meiden) wird beim Weg zum Tor nötig.
  - Für S2c: ProveNets Automat könnte als Lehrer neben unserem Planner dienen. Das braucht die Entscheidung des
    Nutzers, denn bisher galt „keine Tupel aus Experten“.

**Belege.** `results/hexa_code.jsonl` (Zeile mit fsm/fsmgt/gru/babble),
`<share>/data/hexapush/code_v0/traces_ab_fsm_v0.npz`, HexaPush e5fa387 (Automat), netresearch 9586f02.

## 2026-12-04 — HexaPush S2b-4: Von drei gelernten Suchbausteinen hilft nur die tiefere Vorausschau (look3 22,5 % gegen 17,5 %); „im Blick halten“ und Neugier schaden (7,5 % / 3,7 %)

**Frage.** Im A/B gegen ProveNets Automaten (72,5 %) fehlte unserem Planner eine Suchstrategie. Lassen sich mit
allgemeinen Bausteinen, ohne aufgabenspezifische Regel, gelernte Suchbewegungen erzeugen?

**Gemacht.**
- `netresearch/hexa_search.py` auf dem eingefrorenen S2b-3-Gedächtnis `mem_v4`, gleiche Daten `s1_babble_v4`.
  Worker-Job `20261204-115952-hexa_search_v4` (14 min).
- see: Kopf „Dose k im Blick“ auf dem Gedächtnis (AUC 0,986). Im Traumwert gilt er als Belohnung mit β = 0,1:
  V_k ← max_a [s′ + β v′ + γ (1 − s′) V′].
- curious: 5 Köpfe sagen das nächste Latent vorher (Bootstrap). Ihre Uneinigkeit korreliert mit dem Fehler
  (r = 0,48). Bonus κ = 0,1 in Einheiten der mittleren Uneinigkeit, nur auf den ersten Schritt.
- look3: 3 statt 2 Schritte Vorausschau.
- Live lokal, `sim_s1_v4`, dieselben 80 Szenen, 60 Schritte.

**Ergebnis.**

| Spieler | gesamt | Dose am Start in Sicht (13) | außer Sicht (67) | STOP-Anteil | fremde Dose im Tor |
|---|---|---|---|---|---|
| look2 (= S2b-3) | 0,175 | 0,615 | 0,090 | 0,33 | 1 |
| **look3** | **0,225** | 0,615 | 0,149 | 0,33 | 2 |
| see2 | 0,075 | 0,385 | 0,015 | 0,33 | 0 |
| curious2 | 0,037 | 0,231 | 0,000 | 0,55 | 0 |
| see_curious2 | 0,025 | 0,154 | 0,000 | 0,53 | 0 |

Nebenbefund für ProveNet (`scripts/hexa_bearing_check.py`, 600 zurückgehaltene v4-Episoden): Der Encoder erkennt
Dosen auch bei geschwenktem Kopf (0,88–0,92). Die Richtung im Code stimmt aber nur bei Pan 0 (Sektor richtig
0,86); bei 1–20° sind es 0,75, bei 20–40° 0,46, bei 40–60° 0,04. Geschwenkte Bilder sind in den Babble-Daten selten.

**Vergleich mit der Vorhersage.**

> - **HexaPush S2b-4, gelernte Suchstrategie (Vorhersage, 2026-12-04, vor dem Lauf):**
>   - Aufbau (`netresearch/hexa_search.py`) auf dem eingefrorenen S2b-3-Gedächtnis `mem_v4`, gleiche Daten
>     `s1_babble_v4`. Drei allgemeine Bausteine, keine aufgabenspezifische Regel:
>     - see: „Dose k im Blick“ als zweites Wahrnehmungsereignis (Kopf auf dem Gedächtnis, Label = Sichtbarkeit), im
>       Traumwert mit kleinem Gewicht β = 0,1.
>     - curious: 5 Köpfe sagen das nächste Latent vorher (Bootstrap); ihre Uneinigkeit, in Einheiten ihres Mittels,
>       gibt einen Bonus κ = 0,1 auf den ersten Schritt.
>     - look3: 3 statt 2 Schritte Vorausschau.
>   - Live (lokal, `sim_s1_v4`, dieselben 80 Szenen, 60 Schritte): look2 (= S2b-3), look3, see2, curious2,
>     see_curious2.
>   - Gesehen vor der Vorhersage: nur Smoke-Läufe (60 Episoden: Sicht-AUC 0,999, Uneinigkeit korreliert mit dem
>     Fehler r = 0,60; live 2 Szenen × 5 Schritte, kein Treffer).
>   - Erwartet:
>     - (1) look2 wiederholt S2b-3: 17,5 % ± 2 Punkte.
>     - (2) Mindestens ein neuer Spieler ≥ 30 %.
>     - (3) Zieldose am Start außer Sicht: Der beste neue Spieler trifft ≥ 2× so oft wie look2 (9 %).
>     - (4) see2 > look2.
>     - (5) curious2 > look2.
>     - (6) STOP-Anteil des besten neuen Spielers ≤ 20 % (look2: 33 %).
>     - (7) Kein neuer Spieler erreicht den Automaten auf unserem Code (72,5 %).

- (1) Getroffen: 17,5 %, genau wiederholt.
- (2) Verfehlt: Der beste neue Spieler ist look3 mit 22,5 %.
- (3) Verfehlt: 14,9 % gegen 9,0 %, also 1,7×.
- (4) Verfehlt: 7,5 %.
- (5) Verfehlt: 3,7 %.
- (6) Verfehlt: 33 %.
- (7) Getroffen.

Bilanz: 2 von 7.

**Schluss.**
- (a) **Nur die Tiefe hilft.** Ein Schritt mehr Vorausschau hebt die Trefferquote bei unsichtbarer Startdose von 9 auf
  15 %. Das spricht für längere Horizonte. Der Traumwert V allein trägt die Suche nicht.
- (b) **„Im Blick halten“ war falsch gewichtet.**
  - β = 0,1 je Schritt summiert sich bei γ = 0,9 auf bis zu 1,0. Das ist so viel wie die Dose im Schieber.
  - Den Planner lohnt es also, die Dose anzuschauen statt sie anzufahren. Folge: weniger Treffer, auch bei
    sichtbarer Startdose (38 % gegen 62 %).
  - Ein Ereignis „Dose taucht auf“ (nur der Übergang von unsichtbar zu sichtbar) würde dieses Verweilen nicht
    belohnen. Das habe ich nicht getestet.
- (c) **Neugier fördert Stillstand.** Mit dem Bonus steigt STOP von 33 auf 55 %. Die Uneinigkeit der Köpfe ist
  offenbar gerade bei STOP und den Kopfaktionen hoch. Diese Aktionen sind in den Babble-Daten seltener, also
  unsicherer. Dahinter steckt Neugier auf das schlecht Gelernte, nicht auf das Unbekannte in der Welt. Nicht weiter
  untersucht.
- (d) **Nächste Hebel:**
  - Daten mit länger gehaltenem Kopf und ein neuer Encoder, damit Richtungen bei geschwenktem Kopf stimmen. So mit
    ProveNet vereinbart.
  - Danach `sim_s1_v5` mit echten Schrittweiten je Gangzyklus, sobald ProveNet sie gemessen hat.
  - Für die Suche längere Horizonte: look4, oder Wertiteration über mehrstufige Träume statt einstufige.

**Belege.** `results/hexa_search.jsonl`, `results/hexa_search_live.jsonl`, `scripts/hexa_bearing_check.py`,
Checkpoint `<share>/data/hexapush/hexa_search_search_v4_s0.pt`, netresearch 6c853e4.

## 2026-12-04 — HexaPush Encoder mit geschwenktem Kopf: Richtung bei 20–40° von 0,46 auf 0,66, bei 40–60° von 0,16 auf 0,49 (Vorhersage 1 von 4)

**Frage.** Wird die Richtung zur Dose bei geschwenktem Kopf brauchbar, wenn der Encoder auf Daten trainiert, in
denen der Kopf öfter geschwenkt ist? ProveNets `hexapush_fsm_v1` sucht mit dem Kopf und braucht dafür die Richtung.

**Gemacht.**
- Neue Daten `s1_babble_head_v4` (HexaPush c2b392d, Strategie `babble_head`): 4000 Episoden ≤ 40 Schritte,
  Seed 5, lokal in 45 min. |Pan| ≥ 20° in 16 % der Bilder (vorher 4 %), Pan 0 in 48 % (vorher 71 %).
- Encoder `v4head_aug` auf 4000 Episoden `s1_babble_v4` plus 4000 Episoden `s1_babble_head_v4`, 30 000 Updates,
  Augmentierung. Worker-Job `20261204-133353-hexa_percept_v4head`.
- `scripts/hexa_bearing_check.py` auf den letzten 600 Kopf-Episoden. Das ist der Test-Teil von `v4head_aug`, und
  `v4_aug` hat diese Episoden nie gesehen.

**Ergebnis.**

| \|Pan\| | n | Sektor richtig `v4_aug` | Sektor richtig `v4head_aug` | Richtungsfehler (Median) alt → neu |
|---|---|---|---|---|
| 0 | 6452 | 0,86 | 0,87 | 5,0° → 4,7° |
| 1–20° | 4908 | 0,77 | 0,83 | 11,6° → 7,3° |
| 20–40° | 1591 | 0,46 | 0,66 | 23,4° → 10,7° |
| 40–60° | 853 | 0,16 | 0,49 | 39,8° → 21,2° |

Dosen in Sicht im Test (gemischter Test-Teil): Median 10,4 cm, im Nahbereich bis 0,3 m 6,1 cm; Erkennung 0,91.
Sichtbarkeit richtig 0,985.

**Vergleich mit der Vorhersage.**

> - **HexaPush Encoder mit geschwenktem Kopf (Vorhersage, 2026-12-04, vor dem Lauf):**
>   - Neue Daten `s1_babble_head_v4` (HexaPush c2b392d, Strategie `babble_head`: p_look 0,35, LOOK_HOME 1/6 der Blicke).
>     4000 Episoden ≤ 40 Schritte; |Pan| ≥ 20° in 16 % der Bilder (vorher 4 %).
>   - Encoder `v4head_aug` wie `v4_aug` (30 000 Updates, Augmentierung) auf den ersten 4000 Episoden von
>     `s1_babble_v4` plus `s1_babble_head_v4`. Test = die letzten 10 % (Kopf-Daten).
>   - Prüfung: `scripts/hexa_bearing_check.py` auf den letzten 600 Kopf-Episoden, die `v4_aug` nie gesehen hat. Beide
>     Encoder werden geprüft.
>   - Gesehen vor der Vorhersage: nur die Pan-Verteilung der neuen Daten. Dazu `v4_aug` auf v4-Daten (Sektor richtig
>     0,86 / 0,75 / 0,46 / 0,04 bei Pan 0 / 1–20 / 20–40 / 40–60°).
>   - Erwartet:
>     - (1) `v4head_aug`, Sektor richtig bei |Pan| 20–40°: ≥ 0,70.
>     - (2) bei 40–60°: ≥ 0,50.
>     - (3) bei Pan 0: ≥ 0,82 (nicht schlechter als −0,04 gegen `v4_aug`).
>     - (4) Dosen in Sicht im Test: Median ≤ 10 cm.

- (1) Verfehlt: 0,66.
- (2) Verfehlt, knapp: 0,49.
- (3) Getroffen: 0,87.
- (4) Verfehlt, knapp: 10,4 cm.

Bilanz: 1 von 4. Die Richtung ist klar besser geworden, aber weniger stark als vorhergesagt.

Nach dem Lauf angesehen, nicht Teil der Vorhersage: ProveNets Live-Lauf 4 am echten Roboter
(`HexaPush/data/episodes/live_fsm/live_fsm_live_task0_1796389023.npz`, `fsm_v1`, Code von `v4_aug`). Beide Encoder
auf denselben 30 Bildern:
- Die rote Dose, die bei Schritt 0 klar zu sehen ist, erkennt `v4_aug` nicht (vis 0,00), `v4head_aug` schon (0,66).
- Schritte 3–6 und 8: `v4_aug` sieht die Dose nur in 1 von 5 Bildern, `v4head_aug` in allen 5.
- Schritte 23–25, Dose direkt vor dem Roboter, etwa 12 cm vor dem Schieber: `v4_aug` vis 0,20 / 0,07 / 0,01, also
  „nicht da“. `v4head_aug` vis 0,01 / 0,48 / 1,00, bei Schritt 25 mit 0,29 m Abstand ab Vorderkante; das passt
  ungefähr zu den 12 cm vor dem Schieber.
- Die echte Dose hat gelbe Bänder, die Sim-Dosen sind einfarbig. Das ist eine Lücke zwischen Sim und Realität,
  die hier vermutlich mitspielt. Nicht getestet.

**Schluss.**
- (a) Mehr Bilder mit geschwenktem Kopf helfen der Richtung deutlich. Der Fehler halbiert sich bei 20–60°. Bei
  40–60° stimmt der Sektor aber nur in jedem zweiten Bild. Für die Kopf-Suche von `fsm_v1` reichen ohnehin die
  Pan-Bits, nicht der Sektor.
- (b) Auf den echten Bildern sieht der neue Encoder die rote Dose deutlich öfter, auch aus der Nähe. Das sind
  einzelne Bilder eines Laufs, keine Messung.
- (c) Nächstes: A/B der Automaten mit `v4head_aug` in der Sim. Dann ProveNet anbieten, den Encoder für den nächsten
  Lauf am Roboter zu wechseln. Für die Lücke zwischen Sim und Realität: Dosen in der Sim mit zufälligen Bändern und
  Mustern zeichnen (allgemeine Randomisierung, keine Regel für eine Dose).

**Belege.** `results/hexa_percept.jsonl` (Zeile `v4head_aug`), Checkpoint
`<share>/data/hexapush/hexa_percept_v4head_aug_s0.pt`, `scripts/hexa_bearing_check.py`, HexaPush c2b392d,
netresearch 9201199.

## 2026-12-04 — HexaPush A/B auf `sim_s1_v5` (gemessene 1-s-Gangzyklen): `fsm_v0` 71,3 %, `fsm_v1` 62,5 %

**Frage.** Wie verändern die am Roboter gemessenen Gangzyklen und STRAFE als Drehung die beiden Automaten von
ProveNet auf unserem Code v0? Das Ergebnis dient als Ausgangswert für ProveNets `fsm_v2`.

**Gemacht.** `sim_s1_v5` (HexaPush 3b6a5ed, Tests 6/6). `hexa_code eval --spec sim_s1_v5`, Encoder `v4head_aug`,
dieselben 80 Szenen, 60 Schritte. Lokal mit niedriger Priorität.

**Ergebnis.**

| Automat | v4 (`v4head_aug`) | v5 | Start in Sicht / außer Sicht (v5) | Tor / fremde Dose im Tor (v5) |
|---|---|---|---|---|
| `fsm_v1` (±60) | 70,0 % | 62,5 % | 61,5 % / 62,7 % | 3 / 4 |
| `fsm_v0` | 77,5 % | 71,3 % | 76,9 % / 70,1 % | 3 / 2 |

**Vergleich mit der Vorhersage.**

> - **HexaPush A/B auf `sim_s1_v5` (Vorhersage, 2026-12-04, vor dem Lauf):**
>   - `sim_s1_v5` (HexaPush 3b6a5ed): Fortbewegung = ein 1-s-Gangzyklus mit den am Roboter gemessenen Weiten (FORWARD
>     3,2 cm, TURN 13°, ARC 2 cm + 10°), STRAFE dreht wie TURN (die Hardware hat keinen Seitwärtsgang).
>   - `hexa_code eval --spec sim_s1_v5`, Encoder `v4head_aug` (auf v4-Daten trainiert), dieselben 80 Szenen,
>     60 Schritte: `fsm_v1` (±60) und `fsm_v0`.
>   - Gesehen vor der Vorhersage: nur die Tests (6/6) und ein Smoke-Lauf mit 2 Episoden × 5 Schritten (babble).
>     Auf v4 mit `v4head_aug`: `fsm_v1` 70,0 %, `fsm_v0` 77,5 %.
>   - Erwartet:
>     - (1) `fsm_v1` auf v5: 63–77 %.
>     - (2) `fsm_v0` auf v5: 70–85 %.
>     - (3) `fsm_v0` bleibt vor `fsm_v1`.
>     - (4) Fremde Dose im Tor bei `fsm_v0`: höchstens so oft wie auf v4 (7). Ausweichen per STRAFE wird zur Drehung,
>       das schiebt eher seltener fremde Dosen.

- (1) Verfehlt, knapp: 62,5 %.
- (2) Getroffen: 71,3 %.
- (3) Getroffen.
- (4) Getroffen: 2.

Bilanz: 3 von 4.

Nach dem Lauf gelesen, nicht Teil der Vorhersage: ProveNets Live-Läufe 5 und 6 am echten Roboter mit `fsm_v1` und
`v4head_aug`.
- Lauf 5: Die rote Dose wurde ab Schritt 24 in 6 von 6 Bildern gesehen. Davor war sie richtig nicht in Sicht.
- Lauf 6: **Erster echter Fang.** Die Dose kam bei Schritt 26 in den Schieber und wurde bis zum Ende geschoben, vom
  Nutzer bestätigt.
  - Unser Code meldet in den Schritten 26–46 meist sichtbar mit Abstand 0. Die Richtung springt aber zwischen
    Sektor 1 und 6, deshalb dreht der Automat hin und her.
  - Ab Schritt 48 meldet der Code bei Dose im Schieber immer „nicht sichtbar“. Der Automat sucht dann, obwohl er die
    Dose trägt.

**Schluss.**
- (a) Mit echten Gangzyklen verlieren beide Automaten 6–8 Punkte. Die Reihenfolge bleibt.
- (b) Live trägt der neue Encoder die Suche und das Anfahren. Der erste Fang ist da.
- (c) Die Schwäche liegt jetzt im Nahbereich: Dose im Schieber. Die Babble-Daten enthalten kaum Bilder mit Dose im
  Schieber, und die Sim-Dose sieht von oben anders aus als die echte (Deckel, Bänder).
- (d) Nächste Hebel:
  - Sim-Daten mit vielen Bildern einer Dose im und kurz vor dem Schieber.
  - Zufällige Bänder und Muster auf den Dosen.
  - Die vom Nutzer bestätigten echten Bilder aus Lauf 6 (Schritte 26–59 im Schieber, 19–25 Anfahrt) dienen als
    Prüfmenge, nicht als Training.

**Belege.** `results/hexa_code.jsonl` (Zeile `sim_s1_v5`), HexaPush 3b6a5ed, netresearch 900a5bf, Live-Daten
`HexaPush/data/episodes/live_fsm/live_fsm_live_task0_1796391024.npz` und `…1796391128.npz`.

## 2026-12-04 — HexaPush Encoder mit Nahbereich (`v5near_aug`): in der Sim besser (4,5 statt 5,5 cm), am echten Schieber schlechter (Dose gesehen 32 % statt 47 %); Vorhersage 1 von 4

**Frage.** Hilft es dem Nahbereich, wenn der Encoder viele Sim-Bilder mit der Dose kurz vor und im Schieber sieht?
Live scheitert der Roboter gerade dort (ProveNets Läufe 6 und 7).

**Gemacht.**
- Daten `s1_expert_v5`: 2000 Episoden mit dem Sim-Experten auf `sim_s1_v5`, Zieldose in 14 % der Bilder im
  Schieber.
- Encoder `v5near_aug` auf `s1_babble_v4` + `s1_babble_head_v4` (je 4000) + `s1_expert_v5` (2000), 30 000 Updates,
  Augmentierung. Worker-Job `20261204-174445-hexa_percept_v5near`.
- Prüfung `scripts/hexa_near_check.py` (neu) und `scripts/hexa_bearing_check.py`.

**Ergebnis.**

| | `v4head_aug` | `v5near_aug` |
|---|---|---|
| (a) Sim, Experten-Test, Dosen bis 0,3 m: Median-Fehler | 5,5 cm | 4,5 cm |
| (b) Lauf 6, Dose im Schieber (34 Bilder): vis > 0,5 | 0,47 | 0,32 |
| (b) davon Sektor 3 oder 4 (Anteil aller 34) | 0,35 | 0,26 |
| (b) Sektoren der gesehenen Bilder (0…7) | 0 2 1 7 5 0 1 0 | 0 0 2 5 4 0 0 0 |
| (c) Kopf-Daten, Sektor richtig bei Pan 0 / 20–40° / 40–60° | 0,87 / 0,66 / 0,49 | 0,90 / 0,67 / 0,55 |

Achtung bei (c): Die geprüften 600 Kopf-Episoden waren für `v5near_aug` Trainingsdaten (alle 4000 Kopf-Episoden
sind im Training, der Test-Teil liegt jetzt in den Experten-Daten). Das habe ich erst nach dem Lauf bemerkt. (c) ist
deshalb kein fairer Vergleich.

**Vergleich mit der Vorhersage.**

> - **HexaPush Encoder mit Nahbereich (Vorhersage, 2026-12-04, vor dem Lauf):**
>   - Neue Daten `s1_expert_v5`: 2000 Episoden mit dem Sim-Experten `gt_expert` auf `sim_s1_v5`, ≤ 80 Schritte,
>     Seed 6. Die Zieldose ist in 14 % der Bilder im Schieber (bei Babble kaum).
>   - Encoder `v5near_aug` wie `v4head_aug` (30 000 Updates, Augmentierung) auf `s1_babble_v4` + `s1_babble_head_v4`
>     (je 4000) + `s1_expert_v5` (2000). Test = die letzten 10 % (Experten-Daten).
>   - Prüfungen:
>     - (a) Sim: Experten-Test, Dosen im Nahbereich bis 0,3 m, `v5near_aug` gegen `v4head_aug`.
>     - (b) Echt: ProveNets Lauf 6 (`…1796391128`), Schritte 26–59, Dose im Schieber (vom Nutzer bestätigt). Anteil
>       der Bilder mit vis > 0,5 und mit Sektor 3 oder 4 (geradeaus).
>     - (c) Kopf-Test wie zuvor, Sektor richtig bei Pan 0.
>   - Gesehen vor der Vorhersage: der Anteil der Schieber-Bilder in den neuen Daten. ProveNets Beschreibung von Lauf 6
>     (mit `v4head_aug`: vis = 1 in den meisten Bildern 26–46, Sektoren verstreut, ab 48 vis = 0).
>     `v4head_aug` in der Sim ohne Schlagseite der Richtung (Median ±1° bis 0,6 m), am echten Bild von Lauf 7 etwa
>     10° nach links.
>   - Erwartet:
>     - (1) (a) Median-Fehler im Nahbereich mit `v5near_aug` mindestens 20 % kleiner als mit `v4head_aug`.
>     - (2) (b) vis > 0,5 in ≥ 70 % der Schieber-Bilder von Lauf 6, mit `v5near_aug` mehr als mit `v4head_aug`.
>     - (3) (b) Sektor 3 oder 4 in ≥ 60 % der Schieber-Bilder, mit `v5near_aug` mehr als mit `v4head_aug`.
>     - (4) (c) Sektor richtig bei Pan 0 ≥ 0,85.

- (1) Verfehlt, knapp: 18 % kleiner.
- (2) Verfehlt: 0,32, weniger als zuvor.
- (3) Verfehlt: 0,26.
- (4) Formal getroffen (0,90), aber auf Trainingsdaten, siehe oben. Daher nicht gewertet.

Bilanz: 0 von 3 gewerteten Punkten, formal 1 von 4.

**Schluss.**
- (a) Mehr Sim-Nahbilder verbessern die Sim, aber nicht die Wirklichkeit.
  - Am echten Schieber sieht `v5near_aug` die Dose seltener.
  - Wenn er sie sieht, liegt die Richtung enger beim Geradeaus (Sektoren 2–4 statt 1–6).
  - Die Lücke ist das Aussehen: Die echte Dose ist aus der Nähe ein großer roter Zylinder mit gelben Bändern und
    hellem Deckel, die Sim-Dose ist einfarbig.
- (b) Live bleibt `v4head_aug`; ProveNet bekommt keinen Wechsel angeboten.
- (c) Nächster Hebel: das Aussehen der Sim-Dosen zufällig machen.
  - Bänder in zufälliger Farbe, Höhe und Breite.
  - Heller Deckel.
  - Glanz.
  - Das gilt für alle Dosen, als allgemeine Randomisierung.
  - Danach dieselbe Prüfung (b) und Lauf 7.
- (d) Methodisch: Bei mehreren Datenordnern muss der Test-Teil für alle verglichenen Encoder derselbe und für alle
  ungesehen sein. Für den nächsten Vergleich halte ich die letzten 600 Kopf-Episoden aus dem Training heraus.

**Belege.** `results/hexa_percept.jsonl` (Zeile `v5near_aug`), `scripts/hexa_near_check.py`, Checkpoint
`<share>/data/hexapush/hexa_percept_v5near_aug_s0.pt`, Daten `<share>/data/hexapush/s1_expert_v5`.

## 2026-12-04 — HexaPush Encoder mit zufälligem Dosen-Aussehen (`v5look_aug`): am echten Schieber sieht er die Dose öfter (59 % statt 47 %), geradeaus 53 % statt 35 %; Vorhersage 1 von 3

**Frage.** Schließt zufälliges Aussehen der Sim-Dosen (Bänder, heller Deckel) die Lücke zur echten Dose im
Nahbereich?

**Gemacht.**
- Sim HexaPush 908e127, `generate --can-look`.
- Daten: `s1_look_babble_v5` (4000, `babble_head`, Seed 7) und `s1_look_expert_v5` (2000, Experte, Seed 8).
- Encoder `v5look_aug`: 30 000 Updates mit Augmentierung auf fünf Ordnern, zusammen 16 000 Episoden.
  Worker-Job `20261204-215837-hexa_percept_v5look`, 59 min.
- Prüfung `scripts/hexa_near_check.py`.
- Nach der Vorhersage dazugenommen (Vorschlag von ProveNet, nachdem der Lauf schon lief): Lauf 10
  (`…1796417800`), Schritte 44–59. Dort steht die rote Dose frei sichtbar etwa 25–30 cm vor dem Roboter (nach
  ProveNets Beschreibung). Skript im Scratchpad, gleiche Rechnung wie (b).

**Ergebnis.**

| | `v4head_aug` | `v5near_aug` | `v5look_aug` |
|---|---|---|---|
| Sim-Test, Dosen-Median (eigener Test-Teil) | 10,4 cm | 6,7 cm | 10,8 cm |
| Sim-Test, Sichtbarkeit richtig | 0,985 | 0,981 | 0,984 |
| (a) Sim-Experte, Dosen bis 0,3 m | 5,5 cm | 4,5 cm* | 3,6 cm* |
| (b) Lauf 6, Dose im Schieber (34 Bilder): vis > 0,5 | 0,47 | 0,32 | 0,59 |
| (b) davon Sektor 3 oder 4 (Anteil aller 34) | 0,35 | 0,26 | 0,53 |
| (b) Sektoren der gesehenen Bilder (0…7) | 0 2 1 7 5 0 1 0 | 0 0 2 5 4 0 0 0 | 0 0 0 9 9 1 1 0 |
| Zusatz: Lauf 10, Schritte 44–59 (16 Bilder): vis > 0,5 | 0,62 | 0,75 | 0,94 |
| Zusatz: davon Sektor 3 oder 4 | 0,62 | 0,75 | 0,94 |
| Zusatz: Sektoren | 0 0 0 6 4 0 0 0 | 0 0 0 4 8 0 0 0 | 0 0 0 13 2 0 0 0 |
| Zusatz: geschätzte Entfernung (Median, gesehen) | 35 cm | 28 cm | 21 cm |

\* Für `v5near_aug` und `v5look_aug` sind die geprüften Experten-Episoden Trainingsdaten. (a) ist für diese beiden
kein fairer Wert.

Die Test-Teile der Sim sind nicht dieselben. Für `v4head_aug` sind es Kopf-Episoden, für `v5near_aug`
Experten-Episoden und für `v5look_aug` Kopf-Episoden mit Bändern. Den Sim-Median vergleiche ich deshalb nur grob.
Die Prüfung auf denselben Test für alle (Schluss (d) des letzten Eintrags) habe ich wieder nicht eingebaut.

**Vergleich mit der Vorhersage.**

> - **HexaPush Encoder mit zufälligem Dosen-Aussehen (Vorhersage, 2026-12-04, vor dem Lauf):**
>   - Sim (HexaPush 908e127, `generate --can-look`): je Dose mit p 0,7 ein bis drei Bänder (Höhe, Breite, Farbe
>     zufällig) und mit p 0,5 ein heller Deckel; nur Optik, alle Dosen gleich behandelt.
>   - Neue Daten: `s1_look_babble_v5` (Strategie `babble_head`, 4000 × ≤ 40 Schritte) und `s1_look_expert_v5`
>     (Experte, 2000 × ≤ 80).
>   - Encoder `v5look_aug` (30 000 Updates, Augmentierung) auf `s1_babble_v4`, `s1_babble_head_v4`, `s1_expert_v5`,
>     `s1_look_expert_v5`, `s1_look_babble_v5`, je bis 4000 Episoden. Test = letzte 10 % (= Ende von
>     `s1_look_babble_v5`).
>   - Prüfung wie zuvor (`scripts/hexa_near_check.py`): (b) Lauf 6, Schritte 26–59, Dose im Schieber.
>   - Gesehen vor der Vorhersage: ein Vorschaubild der neuen Dosen; `v4head_aug` 0,47 / 0,35 und `v5near_aug`
>     0,32 / 0,26 auf (b); ProveNets Beschreibung der Läufe 8 und 9 (Dose aus der Nähe verloren, blaue Dose als Ziel
>     genommen, Seitenwechsel am Bildrand).
>   - Erwartet:
>     - (1) (b) vis > 0,5 in ≥ 60 % der Schieber-Bilder (`v4head_aug` 0,47).
>     - (2) (b) Sektor 3 oder 4 in ≥ 45 % (`v4head_aug` 0,35).
>     - (3) Sim-Test (mit Bändern): Dosen-Median ≤ 8 cm, Sichtbarkeit richtig ≥ 0,97.

- (1) Verfehlt, um ein Bild: 20 von 34 = 0,59.
- (2) Getroffen: 0,53.
- (3) Verfehlt: Sichtbarkeit 0,984 ja, aber der Dosen-Median liegt bei 10,8 cm, nicht ≤ 8 cm.

Bilanz: 1 von 3.

**Schluss.**
- (a) Zufälliges Aussehen ist der erste Sim-Eingriff, der am echten Bild hilft. Am Schieber (Lauf 6) und vor dem
  Schieber (Lauf 10) sieht `v5look_aug` die rote Dose deutlich öfter als die beiden Vorgänger. Die Richtung liegt
  fast nur noch in den Sektoren 3 und 4.
- (b) Mehr Nahbilder allein (`v5near_aug`) halfen nicht, dieselben Nahbilder mit Bändern helfen. Das stützt die
  Deutung aus dem letzten Eintrag: Die Lücke war das Aussehen.
- (c) Lauf 10: 13 von 15 gesehenen Bildern liegen in Sektor 3. Die Seite springt also nicht mehr, sie hat aber eine
  leichte Schlagseite nach einer Seite der 0°-Grenze. Ob die Dose dort wirklich mittig stand, prüfe ich nicht.
- (d) Die Entfernung schätzt `v5look_aug` mit 21 cm kürzer als ProveNets Augenmaß (25–30 cm). Das ist ohne Messung
  nicht zu bewerten.
- (e) Die Sim-Genauigkeit über alle Entfernungen hat sich nicht verbessert (10,8 cm). Der Fehler liegt wie zuvor
  in der Ferne (1–2 m: 40 cm).
- (f) Ich biete ProveNet den Wechsel auf `v5look_aug` an. Vorher ein A/B auf `sim_s1_v5` mit `fsm_v5_scan30`,
  damit die Sim-Rate nicht fällt.
- (g) Offen bleiben Glanz in der Sim und ein gemeinsamer, ungesehener Test-Teil für alle Encoder.

**Belege.** `results/hexa_percept.jsonl` (Zeile `v5look_aug`), `scripts/hexa_near_check.py`, Checkpoint
`<share>/data/hexapush/hexa_percept_v5look_aug_s0.pt`, Daten `<share>/data/hexapush/s1_look_{babble,expert}_v5`.

## 2026-12-05 — HexaPush Encoder mit Störobjekten und Tor-Aussehen (`v5scene_aug`): die Holztür gilt nicht mehr als Tor B (82 % → 1 %), die echte Zielscheibe wird erkannt (17 % → 72 %); Lötstation weiter falsch; Vorhersage 2 von 5

**Frage.** Hilft eine Sim mit Störobjekten außerhalb der Bande, zufälligem Aussehen der Tor-Tafeln und richtig
stehenden Ringen an Tor B dem Encoder, die Tore auf echten Bildern zu erkennen und nichts anderes für ein Tor zu
halten?

**Gemacht.**
- HexaPush 42d2d4c: `<compiler angle="radian"/>` (die Ringe der Zielscheibe lagen seit S1 flach), dazu
  `Randomization.clutter_p` und `goal_look_p` (`generate --scene-look` setzt beide auf 0,8).
- Daten: `s1_scene_babble_v5` (`babble_head`, `--can-look --scene-look`, 6000 × ≤ 40, Seed 9) und
  `s1_scene_expert_v5` (Experte, 3000 × ≤ 80, Seed 10), lokal erzeugt.
- Encoder `v5scene_aug` auf dem Worker (Job `20261205-113016-hexa_percept_v5scene`, 30 000 Updates, Augmentierung,
  67 min). Nur die neuen Daten, 9000 Episoden (`v5look_aug`: 16 000).
- Prüfung: `goals_real.py` (ProveNets Beschriftung der Läufe 15 und 16, Anteil der Bilder mit vis > 0,5 je Tor),
  `scripts/hexa_near_check.py` (Lauf 6, Dose im Schieber), Sim-Test aus dem Trainingslauf.
- Nach dem Ergebnis entschieden (Kontrollen): (i) `v5look_aug` auf demselben neuen Test-Teil, (ii) Fangen in der Sim
  mit `fsm_v5b_scan30`, 80 Szenen, Seed 7, beide Encoder (die Sim hat jetzt richtige Ringe).

**Ergebnis.**

Echte Bilder, Anteil mit vis > 0,5 (A = Schachbrett, B = Zielscheibe):

| Lauf, Schritte | Beschriftung | `v5look_aug` A / B | `v5scene_aug` A / B |
|---|---|---|---|
| 16, 0–17 | Zielscheibe | 0,44 / 0,17 | 0,17 / 0,72 |
| 16, 18–21 | Rand | 0,25 / 0,00 | 0,00 / 0,00 |
| 16, 22–46 | keine Tafel (Lötstation) | 0,52 / 0,36 | 0,08 / 0,60 |
| 16, 47–52 | Schachbrett | 0,83 / 0,00 | 0,67 / 0,00 |
| 16, 53–119 | keine Tafel (Holztür) | 0,06 / 0,82 | 0,00 / 0,01 |
| 15, 42–74 | keine Tafel, Dose im Schieber | 0,70 / 0,09 | 0,12 / 0,55 |
| 15, 75–83 | Zielscheibe | 0,33 / 0,22 | 0,00 / 0,89 |
| 15, 84–89 | keine Tafel, Dose im Schieber | 0,17 / 1,00 | 0,17 / 0,83 |
| 15, 90–182 | keine Tafel (Dose voraus) | 0,20 / 0,72 | 0,04 / 0,44 |

- Lauf 6, Dose im Schieber (n = 34): vis > 0,5 0,59 → 0,71; Sektor 3/4 0,53 → 0,71.
- Sim-Test (letzte 10 %, neue Szenen), Tore: Recall 0,928, Median 12,7 cm; Dosen 0,903 / 11,8 cm. Auf den ersten 10 %
  des Trainings: Tore 0,994 / 6,1 cm, Dosen 0,985 / 4,9 cm.
- Kontrolle (i), `v5look_aug` auf demselben Test-Teil: Tore Recall 0,496, Median 32,2 cm; Dosen 0,918 / 10,5 cm.
- Kontrolle (ii), Fangen in der Sim (Standard-Aussehen): `v5look_aug` 73,8 %, `v5scene_aug` 75,0 %.
- Sim nah (0–0,3 m, `hexa_near_check` (a)): Dosen-Median 3,6 → 4,3 cm.

**Vergleich mit der Vorhersage.**

> - **HexaPush Encoder mit Störobjekten und Tor-Aussehen (Vorhersage, 2026-12-05, vor dem Lauf):**
>   - Anlass: Live (ProveNets Läufe 15 und 16, Rückkehr) meldet `v5look_aug` Tor B auf Lötstation, Holztür und naher
>     Dose und erkennt die echte Zielscheibe kaum als Tor B. Nutzer 2026-12-05: angehen.
>   - Sim (HexaPush, `generate --scene-look`): je Szene mit p 0,8 zwei bis sieben Störobjekte knapp außerhalb der
>     Bande (Holzflächen, Geräte mit Knöpfen, Streifenflächen) und mit p 0,8 zufälliges Aussehen der Tor-Tafeln
>     (Weiß, Schwärze, Rahmen, Größe ±5 %). Dazu `--can-look`.
>   - Fehler gefunden beim Vorschaubild: MuJoCo liest `euler` in Grad. Die Ringe der Zielscheibe an Tor B lagen seit
>     S1 flach, Tor B war in allen bisherigen Daten eine weiße Tafel mit einem Strich. Behoben mit
>     `<compiler angle="radian"/>` (gilt für alle Szenen).
>   - Neue Daten: `s1_scene_babble_v5` (`babble_head`, 6000 × ≤ 40, Seed 9) und `s1_scene_expert_v5` (Experte,
>     3000 × ≤ 80, Seed 10). Alte Daten nehme ich nicht dazu, weil dort Tor B falsch aussieht.
>   - Encoder `v5scene_aug` (30 000 Updates, Augmentierung) auf `s1_scene_expert_v5`, `s1_scene_babble_v5`. Test =
>     letzte 10 % (Ende von `s1_scene_babble_v5`).
>   - Echte Prüfung: ProveNets Beschriftung der Läufe 15 und 16 aus den Videos (welche Tafel sichtbar ist), Anteil
>     der Bilder mit vis > 0,5 je Tor; dazu wie zuvor Lauf 6 (Dose im Schieber).
>   - Gesehen vor der Vorhersage: `v5look_aug` auf diesen Bildern (Zielscheibe: A 0,44 / B 0,17; Schachbrett: A 0,83 /
>     B 0,00; Holztür: B 0,82; Lötstation: A 0,52 / B 0,36; Dose voraus in Lauf 15: B 0,72); `v4head_aug` ähnlich;
>     zwei Vorschaubilder der neuen Szenen.
>   - Erwartet:
>     - (1) Lauf 16, Zielscheibe sichtbar (Schritte 0–17): B gesehen ≥ 0,6 und A ≤ 0,2.
>     - (2) Bilder ohne Tafel (Lauf 16: 22–46 und 53–119; Lauf 15: 90–182): B gesehen ≤ 0,25 im Mittel über alle.
>     - (3) Lauf 16, Schachbrett (47–52): A gesehen ≥ 0,8.
>     - (4) Lauf 6, Dose im Schieber: vis > 0,5 ≥ 0,5 (`v5look_aug` 0,59).
>     - (5) Sim-Test: Tore gesehen (Recall) ≥ 0,95, Tor-Median ≤ 10 cm.

- (1) Getroffen: B 0,72, A 0,17.
- (2) Verfehlt: B im Mittel über die 185 Bilder ohne Tafel 0,31 (Holztür 0,01, aber Lötstation 0,60 und Lauf 15
  Dose voraus 0,44).
- (3) Verfehlt: A 0,67 (4 von 6 Bildern; vorher 5 von 6).
- (4) Getroffen: 0,71.
- (5) Verfehlt: Recall 0,928, Median 12,7 cm.

Bilanz: 2 von 5.

**Schluss.**
- (a) Der Ring-Fehler war die Hauptursache dafür, dass die echte Zielscheibe nicht als Tor B galt. Mit richtigen
  Ringen erkennt der Encoder sie in beiden Läufen (0,72 und 0,89).
- (b) Die Holztür ist als falsches Tor B fast verschwunden. Die Störobjekte wirken also, aber nicht für alles: Die
  Lötstation (0,60) und die Szenen „Dose voraus“ in Lauf 15 (0,44) gelten weiter oft als Tor B. Vermutlich fehlen
  in der Sim Objekte, die der Lötstation ähnlich genug sind, und Lauf 15 zeigt wohl Teile der Umgebung, die ich nicht
  kenne. Welche, prüfe ich auf den Bildern.
- (c) Tor A wird auf echten Bildern seltener gemeldet, auch dort, wo es zu sehen ist (Schachbrett 4 von 6). Die
  falschen A-Meldungen sind fast weg. Der Encoder ist bei A vorsichtiger geworden.
- (d) In der Sim lernt der Encoder die neuen Szenen auswendig: Tore 6,1 cm im Training, 12,7 cm im Test. Mit nur
  9000 Episoden ist das zu wenig Vielfalt. Die alten Encoder sind auf den neuen Szenen aber viel schlechter
  (Recall 0,50, 32 cm), der neue Test ist also schwerer, nicht der Encoder schwächer.
- (e) Fangen in der Sim gleich gut (75,0 % gegen 73,8 %), die Dose im Schieber auf echten Bildern besser. Für die
  Rückkehr ist `v5scene_aug` klar der bessere Encoder (Tor B), für das Fangen mindestens gleichwertig.
- (f) Nächste Schritte: mehr Szenen-Daten (Ziel ≥ 16 000 Episoden), Deckel pro Dose wie in echt (Nutzer
  2026-12-05: die grüne Dose hat einen grünen Deckel; der Dosen-Look gab jeder Dose mit p 0,5 einen hellen Deckel),
  Störobjekte nach den echten Bildern der Lötstation, dann wieder dieselbe Prüfung. Zuerst die Rückkehr-A/B mit
  `v5scene_aug`.

**Belege.** `results/hexa_percept.jsonl` (Zeile `v5scene_aug`), `results/hexa_code.jsonl` (zwei Zeilen
2026-12-05), Checkpoint `<share>/data/hexapush/hexa_percept_v5scene_aug_s0.pt`, Daten
`<share>/data/hexapush/s1_scene_{babble,expert}_v5`, HexaPush 42d2d4c.

## 2026-12-05 — HexaPush Rückkehr mit richtiger Zielscheibe: `v5look_aug` fällt auf 0–4 %, `v5scene_aug` 57,5 / 63,7 %; ohne Vorhersage

**Frage.** Wie gut kehrt ProveNets Rückkehr-Automat in der Sim zurück, seit die Ringe an Tor B richtig stehen
(HexaPush 42d2d4c), mit dem alten und dem neuen Encoder?

**Gemacht.** `netresearch.hexa_home eval`, Start nach einer Episode (`fsm_v5b_scan30`, 60 Schritte, 3× zurück, 80
Schritte Rückkehr), 80 Szenen je Seed 7 und 11, Spieler `home_h2` und `home_h4` (HexaPush 4de54d8), Encoder
`v5look_aug` und `v5scene_aug`. Keine Vorhersage: als Kontrolle nach dem Encoder-Eintrag gerechnet.

**Ergebnis.** Anteil innerhalb 10 cm / 15°:

| Encoder | Seed 7 | Seed 11 |
|---|---|---|
| `v5look_aug` | 0,0 % (Median 32,6 cm, 78°) | 3,7 % (34,7 cm, 67°) |
| `v5scene_aug` | 57,5 % (9,2 cm, 6°) | 63,7 % (7,2 cm, 6°) |

- Zum Vergleich vor der Korrektur (flache Ringe, `v5look_aug`): 62,5 / 66,2 %.
- `home_h4` gibt in allen vier Zeilen genau dasselbe wie `home_h2`. Die Tabellen unterscheiden sich, aber unsere
  Wertung führt jede Aktion einmal aus und liest ProveNets neue Ausgabe `amount` (Zahl der Gangzyklen) nicht.
  `home_h4` ist damit noch nicht wirklich geprüft.

**Schluss.**
- (a) Die früheren Rückkehr-Zahlen mit `v5look_aug` hingen am Sim-Fehler: Der Encoder kannte Tor B nur als weiße
  Tafel mit Strich. Mit richtiger Zielscheibe findet er Tor B nicht mehr.
- (b) `v5scene_aug` bringt die Rückkehr fast auf den alten Stand zurück, jetzt mit einer Zielscheibe wie in echt.
  Für die Rückkehr live ist er der Encoder der Wahl; `v5look_aug` erkannte die echte Zielscheibe ohnehin nur in
  17 % der Bilder.
- (c) Für `home_h4` muss die Wertung `amount` ausführen (Gangzyklen halten, später gebrochene Zyklen in der Sim).

**Belege.** `results/hexa_home.jsonl` (vier Zeilen 2026-12-05), Encoder wie im Eintrag davor.

## 2026-12-05 — HexaPush Rückkehr `home_h4` (gehaltene Doppel-Drehungen) gegen `home_h2`: gleich gut, 16 % weniger Entscheidungen; ohne Vorhersage

**Frage.** Bringt ProveNets `home_h4`, der Drehungen in der Suche 2 Gangzyklen am Stück hält, mehr als `home_h2`,
wenn beide dasselbe Budget an Gangzyklen haben?

**Gemacht.**
- Wertung nach ProveNets Semantik (wie HexaPush `robot/live_fsm.py`): `FSM` liest die optionale Tabelle `amount`
  (× `amount_unit_cycles`); eine Bewegung wird so viele Zyklen gehalten, ohne neue Entscheidung und ohne erneute
  Prüfung durch den Schild; der Automat macht einen Schritt je Entscheidung. Budget der Rückkehr = 80 Gangzyklen
  (STOP / LOOK zählen 1). Bruchteile von Zyklen lehnt die Wertung ab (h4 gibt nur 1 und 2 aus).
- Encoder `v5scene_aug`, Seeds 7 und 11, Start nach einer Episode und fern; dazu `fsmgt` (Sim-Wahrheit).
- Keine Vorhersage: kurze Kontrolle auf ProveNets Wunsch.

**Ergebnis.** Anteil innerhalb 10 cm / 15°, `h2` / `h4`:

| Start, Seed | Encoder | Sim-Wahrheit | Entscheidungen h4 (h2: 80) |
|---|---|---|---|
| Episode, 7 | 57,5 / 55,0 % | 76,2 / 73,8 % | 67 |
| Episode, 11 | 63,7 / 62,5 % | 77,5 / 78,7 % | 69 |
| fern, 7 | 26,3 / 22,5 % | 32,5 / 32,5 % | 66 |
| fern, 11 | 23,7 / 22,5 % | 25,0 / 25,0 % | 64 |

`h2` mit der neuen Wertung = genau die Zahlen von vorher (ohne `amount` ändert sich nichts).

**Schluss.**
- (a) `home_h4` ist gleich gut wie `home_h2`, mit etwa 16 % weniger Entscheidungen. Live spart das Bilder und
  Zeit, in der Sim ändert es den Erfolg nicht.
- (b) Engpass bleiben ferne Startlagen (≈ 25 %, auch mit Sim-Wahrheit), also der Automat, nicht der Encoder.
- (c) ProveNet meldet live (Läufe 17 und 18, `v5scene_aug` + `home_h2b`, vom Nutzer bestätigt): Fang und Rückkehr
  bis vor Tor B. Häufigster Fehler: Leiter und Holzkommode neben dem Tisch als nahes Tor B. Das sind die nächsten
  Störobjekte für die Sim.

**Belege.** `results/hexa_home.jsonl` (vier Zeilen 2026-12-05, `"budget": "gait_cycles"`),
`netresearch/hexa_home.py`, `netresearch/hexa_code.py` (`FSM.amount`), HexaPush 4de54d8.

## 2026-12-06 — HexaPush Encoder mit echtem Aussehen (`v6real_aug`): B-Fehlalarme auf echten Bildern unverändert (0,45 → 0,48), A-Erkennung fällt (0,95 → 0,79), Dose im Schieber besser (0,71 → 0,82); Vorhersage 2 von 6

**Frage.** Senkt eine Sim mit echterem Aussehen (verwackelte, verrauschte Kamera, unruhige und wechselnde
Hintergründe, nahe Möbel, fremde Dosen, Tor ohne pinken Rand) die Fehlalarme für Tor B auf den echten Bildern?

**Gemacht.**
- HexaPush 8f65329, `generate --real-look` auf dem Worker (`hexa_remote`): `s1_real_babble_v5` (10 000 Episoden,
  `babble_head`) und `s1_real_expert_v5` (6000, Experte). Encoder `v6real_aug`, nur diese Daten, 40 000 Updates
  (Worker, 40 min).
- Prüfung wie vorhergesagt: `scripts/hexa_real_goals.py v5scene_aug v6real_aug` (alle beschrifteten Läufe, 1069
  Bilder), `scripts/hexa_near_check.py` (Lauf 6), Fangen in der Sim mit `fsm_v8_scan30`, Seed 7.

**Ergebnis.**

| | `v5scene_aug` | `v6real_aug` |
|---|---|---|
| A Recall / A falsch | 0,95 / 0,03 | 0,79 / 0,01 |
| B Recall / B falsch | 0,96 / 0,45 | 0,97 / 0,48 |
| Lauf 27 B falsch (120 Bilder ohne Tafel) | 0,93 | 0,93 |
| Lauf 15 B falsch | 0,48 | 0,73 |
| Lauf 6, Dose im Schieber vis > 0,5 | 0,71 | 0,82 |
| Sim nah 0–0,3 m, Median | 4,3 cm | 4,0 cm |
| Fangen Sim Seed 7 (`fsm_v8_scan30`) | 75,0 % | 71,3 % |

Sim-Test von `v6real_aug` (letzte Episoden, eigenes Aussehen): Dosen Median 13,1 cm (Training 5,6 cm), Tore
14,5 cm (7,4 cm), vis 0,974. Der Abstand Test / Training ist viel größer als bei früheren Encodern.

**Vergleich mit der Vorhersage.**
> - (1) B falsch über alle Läufe ≤ 0,25.
> - (2) B Recall ≥ 0,90.
> - (3) A Recall ≥ 0,90 und A falsch ≤ 0,05.
> - (4) Lauf 27 (Leiter, Stativ, Kommode, 120 Bilder ohne Tafel): B falsch ≤ 0,5.
> - (5) Lauf 6, Dose im Schieber: vis > 0,5 ≥ 0,6.
> - (6) Fangen in der Sim (Standard-Aussehen, `fsm_v8_scan30`, Seed 7): höchstens 3 Punkte unter `v5scene_aug`.

- (1) daneben (0,48). (2) getroffen (0,97). (3) daneben (A Recall 0,79). (4) daneben (0,93).
  (5) getroffen (0,82). (6) daneben (3,7 Punkte, 3 Episoden von 80). **2 von 6.**

**Schluss.**
- (a) Das echtere Aussehen allein löst die B-Fehlalarme nicht. Leiter, Stativ und Kommode in Lauf 27 bleiben
  fast immer „Tor B“. Die Sim-Möbel treffen offenbar nicht das, was der Encoder an den echten Möbeln als Zielscheibe
  liest.
- (b) Die Kamera-Störungen helfen nah an der Dose (Lauf 6), kosten aber die Tafel A und etwas Fangen in der Sim.
- (c) Der große Abstand Sim-Test / Training spricht für zu wenig Vielfalt je Bild oder zu kurzes Training bei der
  schwereren Aufgabe; 40 000 Updates sind für 16 000 Episoden knapp.
- (d) Nächster Schritt: echte Fehlalarm-Bilder als harte Negative (P2, nach Lauf getrennt) statt weiter nur an der
  Sim zu drehen. `v5scene_aug` bleibt der Live-Encoder.

**Belege.** `results/hexa_percept.jsonl` (Zeile `v6real_aug`), `results/hexa_code.jsonl` (2026-12-06, Seed 7),
`scripts/hexa_real_goals.py`, `scripts/hexa_near_check.py`, Worker-Jobs `20261205-230241-gen_real_babble`,
`20261205-230242-gen_real_expert`, `20261205-234717-hexa_percept_v6real`, HexaPush 8f65329.

## 2026-12-06 — HexaPush L1: gelernte Fang-Policy (GRU auf dem Port-Wort) = v8 nach DAgger, REINFORCE bringt nichts; ProveNet destilliert sie fast verlustfrei in einen bewiesenen Automaten; ohne Vorhersage

**Frage.** Kann ein kleines Netz die Entscheidung selbst lernen (nicht nur die Wahrnehmung), auf genau dem Port-Wort,
das ProveNets Automaten lesen, so dass ProveNet es wieder in einen beweisbaren Automaten übersetzen kann (L2)?

**Gemacht.**
- `netresearch/hexa_policy.py`: Eingabe 16 Port-Bits + vorige ausgeführte Aktion (one-hot), Linear 64, GRU 64,
  13 Aktionen (Seitwärts gesperrt). `dagger` vom Lehrer `fsm_v8_scan30` (5 Runden × 400 Sim-Episoden, Szenen
  100–104, nie die Benchmark-Seeds), `reinforce` (12 × 400 gesampelte Episoden, Temperatur 1,5, Belohnung = Fang +
  0,3 × Annäherung, Kreuzentropie zum Lehrer × 0,05 als Anker, bestes Zwischenergebnis auf Szenen 190 behalten).
  Beides auf dem Worker.
- Spuren (Seeds 3 / 5, 2 × 160 Episoden) an ProveNet; er destilliert (`distill-gru`: k-means auf h → 64 Zustände,
  Bit-Bäume für Aktion und Folgezustand, Schild, Sicherheitssätze).
- Keine Vorhersage: Aufbau- und Machbarkeitslauf im Nachtplan mit ProveNet.

**Ergebnis.** Benchmark `hexa_code eval`, `v5scene_aug`, 80 Episoden, 60 Schritte, Seed 7 / 11:

| Steuerung | Seed 7 | Seed 11 |
|---|---|---|
| `fsm_v8_scan30` (Lehrer) | 75,0 % | 71,3 % |
| `pol_v8_d0` (DAgger, 100 % Übereinstimmung) | 75,0 % | 71,3 % |
| `pol_v8_rl1` (REINFORCE; Prüfszenen 0,68 → 0,71) | 73,8 % | 71,3 % |
| ProveNet: `pol_v8_d0` destilliert, k-means einfach | 67,5 % | 66,2 % |
| ProveNet: destilliert, Ziele vom GRU an den Zentren | 72,5 % | 71,3 % |

Alle destillierten Varianten: 7 / 7 Sicherheitssätze bewiesen. ProveNet hat dasselbe auch für die Rückkehr
`home_h3bc3` gezeigt (Spuren aus `hexa_home`, destilliert 61,3 / 65,0 % gegen 61,3 / 68,8 %).

**Schluss.**
- (a) Die Kette „gelerntes Netz → bewiesener Automat“ läuft: Verlust 0–2 von 80 Episoden, im Rauschen.
- (b) DAgger kopiert v8 exakt; das Netz kann also mindestens so viel wie der Automat.
- (c) REINFORCE mit dieser Belohnung und diesem Anker verbessert nicht. Rollouts schwanken 0,67–0,72 ohne Trend; mehr
  Iterationen oder ein Wertnetz wären nötig, wenn man über den Lehrer hinaus will.
- (d) Nächster Schritt: gelernte Rückkehr-Policy `pol_home_d0` (DAgger von `home_h3bc3`, Worker-Job
  `20261206-070851-pol_home_d0`).

**Belege.** `results/hexa_code.jsonl` (2026-12-05 / 06, `pol:`-Spieler), Worker-Jobs `20261205-230240-pol_v8_d0`,
`20261205-232657-pol_v8_rl1` (`hexa_policy.jsonl` im Job-Ordner), `netresearch/hexa_policy.py`, ProveNet HexaPush
d5dc10c (ACC 2026-12-06).

## 2026-12-06 — HexaPush Encoder auf den neuen Läufen 31–33 (mit Fangphase): `v6real_aug` halbiert dort die A-Fehlalarme (0,10 → 0,03), B gleich; ohne Vorhersage

**Frage.** Wie schlagen sich `v5scene_aug` und `v6real_aug` auf frisch beschrifteten Läufen, die auch die Fangphase
enthalten (zwei misslungene Fänge)?

**Gemacht.** ProveNet hat die Läufe 31, 32, 33 auf Bitte beschriftet (`HexaPush/data/labels/live_labels_r31_r33.json`,
lokal, nicht im Repo; ganze Episode, A / B / keins, dazu sichtbare Dose und Dose im Schieber).
`scripts/hexa_real_goals.py` liest jetzt beide Label-Dateien. Kontrolle nach dem `v6real`-Ergebnis, ohne Vorhersage.

**Ergebnis.** 453 Bilder:

| | `v5scene_aug` | `v6real_aug` |
|---|---|---|
| A Recall / A falsch | 0,90 / 0,10 | 0,89 / 0,03 |
| B Recall / B falsch | 0,98 / 0,22 | 0,99 / 0,20 |
| Lauf 31 A falsch | 0,28 | 0,08 |
| Lauf 33 B falsch | 0,34 | 0,33 |

**Schluss.**
- (a) In der Fangphase (Kopf 10° nach unten, viel Tisch und nahe Dosen) meldet `v5scene_aug` oft Tor A, wo keins
  ist; `v6real_aug` nicht. Das Bild aus dem Eintrag davor (A Recall fällt) zeigt sich hier nicht.
- (b) B-Fehlalarme bleiben bei beiden ≈ 0,2–0,3. Die harten Negative (Kommode mit Flasche / Rollen, Alu-Leiter,
  Stativ, Holzkiste, Lötstation, Kiste mit Dose) sind jetzt beschriftet und für das Training nutzbar.
- (c) Die Wahl des Live-Encoders bleibt offen; über alle 11 Läufe ist keiner klar besser.

**Belege.** `scripts/hexa_real_goals.py`, `live_labels_r31_r33.json` (HexaPush, lokal), Encoder wie im Eintrag davor.

## 2026-12-06 — HexaPush Encoder mit echten harten Negativen (`v7hn`): B-Fehlalarme auf ungesehenen echten Läufen 0,39 → 0,03, Lauf 27 0,93 → 0,00, Scans 0,23 → 0,07 / 0,10; Sim unverändert; Vorhersage 9 von 9

**Frage.** Senken echte, beschriftete Bilder (auch Fehlalarm-Szenen) im Training die Fehlalarme für Tor B auf echten
Läufen, die das Modell nicht gesehen hat, ohne die Sim-Leistung zu kosten?

**Gemacht.**
- `scripts/hexa_real_goals.py --export` → `real_goal_frames_v1.npz` (11 Läufe, 1522 Bilder) auf dem Share.
  `hexa_percept run --real ... --real-runs ...`: Sim-Daten wie `v6real_aug`, 40 000 Updates, je Update 128 Sim-Bilder
  + 16 echte, Verlust auf den echten nur für die Sichtbarkeit von Tor A / B. Zwei Hälften nach Lauf (`v7hn_a`,
  `v7hn_b`), Worker je 44 min.
- Pannen: der erste Versuch lief ohne `--module hexa_percept` (Worker startete `bench`, Abbruch nach 1 min); der
  zweite hatte `run` doppelt und wurde vor dem Start gelöscht. Dritter Versuch wie vorhergesagt.
- Prüfung: jeder der 11 Läufe mit dem Modell, das ihn nicht kennt; ProveNets Scans (29 Läufe, 1667 Bilder, von
  keinem Modell gesehen) mit beiden; Sim-Test; Fangen Seed 7.

**Ergebnis.**

| | `v6real_aug` | `v7hn` (Läufe: Modell ohne diesen Lauf; Scans: a / b) |
|---|---|---|
| 11 Läufe: B falsch / B Recall | ≈ 0,39 / ≈ 0,98 | 0,03 / 0,98 |
| 11 Läufe: A Recall / A falsch | ≈ 0,85 / ≈ 0,015 | 0,91 / 0,005 |
| Lauf 27 B falsch | 0,93 | 0,00 |
| Scans: B falsch / B Recall | 0,23 / 0,86 | 0,07 / 0,86 · 0,10 / 0,85 |
| Scans: A Recall / A falsch | 0,73 / 0,04 | 0,75 / 0,03 · 0,73 / 0,01 |
| p5 (Leiter-Ecke) B falsch / B Recall | 0,34 / 0,30 | 0,05 / 0,48 · 0,08 / 0,61 |
| Sim-Test vis_acc | 0,974 | 0,972 · 0,972 |
| Fangen Sim Seed 7 (`fsm_v8_scan30`) | 71,3 % | 71,3 % (`v7hn_a`) |

**Vergleich mit der Vorhersage.**
> - **HexaPush Encoder mit echten harten Negativen `v7hn` (Vorhersage, 2026-12-06, vor dem Lauf):**
>   - Anlass: `v6real_aug` (Sim mit Echt-Look) senkt die B-Fehlalarme auf echten Bildern nicht. ProveNet hat die Läufe
>     31–33 beschriftet; damit sind 11 Läufe mit 1522 Bildern beschriftet (A / B / keins).
>   - Gemacht wird: `scripts/hexa_real_goals.py --export` → `real_goal_frames_v1.npz` (Share). `hexa_percept run
>     --real ... --real-runs ...`: dieselben Sim-Daten wie `v6real_aug` (`s1_real_expert_v5,s1_real_babble_v5`,
>     40 000 Updates, Seed 0), dazu je Update 16 echte Bilder mit Verlust nur auf der Sichtbarkeit von Tor A / B
>     (Gewicht 1). Zwei Hälften nach Lauf: `v7hn_a` lernt auf 16, 17, 25, 29, 31, 33 und wird auf 15, 18, 27, 30, 32
>     bewertet; `v7hn_b` umgekehrt. Jeder Lauf zählt nur beim Modell, das ihn nicht gesehen hat.
>   - Vergleich: `v6real_aug` auf denselben Bildern, alle 11 Läufe: B falsch ≈ 0,39 (853 Bilder ohne B), B Recall ≈ 0,98,
>     A Recall ≈ 0,85, A falsch ≈ 0,015, Lauf 27 B falsch 0,93. Sim-Fangen Seed 7 mit `fsm_v8_scan30`: 71,3 %.
>   - Gesehen vor der Vorhersage: alle Zahlen oben; ProveNets Liste der Verwechsler; ein Kurztest (30 Updates) lief
>     ohne Fehler.
>   - Erwartet:
>     - (1) B falsch über alle 11 Läufe (je Lauf das Modell, das ihn nicht kennt) ≤ 0,25.
>     - (2) B Recall ≥ 0,90.
>     - (3) Lauf 27 (Leiter, Stativ, Kommode) B falsch ≤ 0,6.
>     - (4) A Recall ≥ 0,80 und A falsch ≤ 0,05.
>     - (5) Sim-Test (letzte 10 % der Episoden) vis_acc höchstens 0,01 unter `v6real_aug` (0,974), beide Modelle.
>     - (6) Sim-Fangen Seed 7 (`v7hn_a`, `fsm_v8_scan30`) ≥ 68 %.
>   - Nachtrag 2026-12-06, vor den Ergebnissen von `v7hn_a` / `v7hn_b`: neuer, von keinem Modell gesehener Test =
>     ProveNets Scan-Aufnahmen (29 Läufe, 1667 Bilder: Rundum-Scans p1–p7, Dosen von Hand, Gehen, Kombinationen;
>     `live_labels_scan_2026-12-06.json`). Gesehen vorher: `v5scene_aug` / `v6real_aug` auf den Scans: B falsch 0,26 / 0,23,
>     B Recall 0,85 / 0,86, A Recall 0,72 / 0,73, A falsch 0,05 / 0,04, p5 (Leiter-Ecke) B falsch 0,31 / 0,34.
>     - (7) Scans, beide Modelle: B falsch ≤ 0,18.
>     - (8) Scans, beide Modelle: B Recall ≥ 0,80 und A Recall ≥ 0,65.
>     - (9) p5, `v7hn_b` (hat Lauf 27 im Training): B falsch ≤ 0,25.

- (1) getroffen (0,03). (2) getroffen (0,98). (3) getroffen (0,00). (4) getroffen (0,91 / 0,005). (5) getroffen
  (0,972). (6) getroffen (71,3 %). (7) getroffen (0,07 / 0,10). (8) getroffen. (9) getroffen (0,08). **9 von 9.**

**Schluss.**
- (a) Wenige hundert echte Bilder mit nur einem Sichtbarkeits-Label bringen, was die Sim mit Echt-Look nicht
  brachte. Die Sim bleibt für Positionen und Fangen zuständig, die echten Bilder lehren „was ist kein Tor“.
- (b) Einschränkung: alle Läufe und Scans stammen aus demselben Raum mit denselben Möbeln. „Ungesehen“ heißt neuer
  Lauf / neue Stelle, nicht neuer Raum. In einem anderen Raum ist das nicht geprüft.
- (c) Offen bleibt der B-Recall an Bildrändern und in der Leiter-Ecke (p5 0,48–0,61) und A an p2 / p4 / p5.
- (d) Nächster Schritt: Live-Kandidat mit allen 40 beschrifteten Läufen (inkl. Scans) und den Sim-Daten mit
  Metallring am Deckel.

**Belege.** `results/hexa_percept.jsonl` (`v7hn_a`, `v7hn_b`), `results/hexa_code.jsonl` (2026-12-06, `v7hn_a`),
Worker-Jobs `20261206-135715-hexa_percept_v7hn_a`, `20261206-135716-hexa_percept_v7hn_b`,
`scripts/hexa_real_goals.py`, `netresearch/hexa_percept.py` (`--real`), Labels HexaPush `data/labels/` (lokal).

## 2026-12-06 — HexaPush Live-Kandidat `v8live` (Sim mit Metallring + alle 40 echten Läufe): Sim und Lauf 6 wie erwartet; Vorhersage 4 von 4

**Frage.** Ist ein Encoder aus Ring-Sim-Daten und allen beschrifteten echten Bildern in Sim und am unbeschrifteten
Lauf 6 mindestens so gut wie die Vorgänger, so dass er live getestet werden kann?

**Gemacht.** Worker-Job `20261206-153256-hexa_percept_v8live` (44 min): `s1_rim_expert_v5,s1_rim_babble_v5`
(je 10 000 Limit), `real_goal_frames_v2.npz` alle 40 Läufe (3189 Bilder: A 416, B 986), 40 000 Updates.
Prüfung wie vorhergesagt.

**Ergebnis.**
- Sim-Test (Ring-Daten): vis_acc 0,968, Dosen Median 14,4 cm, Tore 15,4 cm, Tor-Recall 0,875.
- Fangen Sim Seed 7 (`fsm_v8_scan30`): 72,5 % (`v7hn_a` 71,3, `v6real_aug` 71,3, `v5scene_aug` 75,0).
- Lauf 6, Dose im Schieber: 0,79 (`v6real_aug` 0,82, `v5scene_aug` 0,71); Sim nah 4,6 cm.
- Trainingsläufe selbst: A / B Recall 1,00, A / B falsch 0,00 (auswendig gelernt; sagt nichts über neue Läufe).

**Vergleich mit der Vorhersage.**
> - **HexaPush Live-Kandidat `v8live` (Vorhersage, 2026-12-06, vor dem Lauf):**
>   - Gemacht wird: Sim-Daten mit Metallring am Deckel (`s1_rim_expert_v5`, `s1_rim_babble_v5`, HexaPush 8648c49,
>     sonst wie `s1_real_*`), dazu alle 40 beschrifteten echten Läufe (`real_goal_frames_v2.npz`, 3189 Bilder,
>     inkl. Scans), 40 000 Updates, 16 echte Bilder je Update. Kein echter Test mehr übrig (alles im Training); geprüft
>     werden Sim und der unbeschriftete Lauf 6 (Dose im Schieber), danach live.
>   - Gesehen vorher: alle `v7hn`-Ergebnisse; Nahaufnahmen der Ring-Dosen.
>   - Erwartet:
>     - (1) Sim-Test vis_acc ≥ 0,96.
>     - (2) Fangen Sim Seed 7 (`fsm_v8_scan30`) ≥ 68 %.
>     - (3) Lauf 6, Dose im Schieber: vis > 0,5 ≥ 0,7 (v6real 0,82, v5scene 0,71).
>     - (4) Auf den Trainingsläufen selbst (nur Plausibilität): B falsch ≤ 0,05.

- (1) getroffen (0,968). (2) getroffen (72,5 %). (3) getroffen (0,79). (4) getroffen (0,00). **4 von 4.**

**Schluss.**
- (a) Ring-Daten und alle echten Bilder kosten in der Sim nichts. `v8live` ist der Live-Kandidat.
- (b) Wie gut er auf neuen Läufen ist, sagt nur `v7hn` (B falsch 0,03 / Scans 0,07–0,10); `v8live` hat mehr
  echte Bilder, also eher besser, aber ungeprüft. Der nächste Live-Lauf ist sein Test und sollte beschriftet werden.

**Belege.** `results/hexa_percept.jsonl` (`v8live`), `results/hexa_code.jsonl` (2026-12-06, `v8live`), Encoder
`data/hexapush/hexa_percept_v8live_s0.pt` (Share).

## 2026-12-06 — HexaPush: Encoder mit echten Dosenfarben `v9col_t`

**Frage.** Erkennt ein Encoder, der in der Sim auch die echten Dosenfarben (mint, cyan, ocker) sieht, die grüne Dose
im Live-Lauf 36 und die anderen Farben im Schieber, ohne dass Rot, Tore und das Fangen in der Sim leiden?

**Gemacht.** HexaPush 663d2eb `can_real_rgb_p` (je Dose mit p 0,7 Farbe zwischen alter Sim-Farbe und echter Farbe),
Daten `s1_col_babble_v5` / `s1_col_expert_v5` (Worker), Encoder `v9col_t` (40 000 Updates, `real_goal_frames_v3.npz`
ohne Läufe 34–36, `--real-can`). Bewertet mit `scripts/hexa_real_goals.py` (Tore, `--cans`) auf 34–36, mittlere vis
je Dose in den vier Schieber-Scans, `hexa_code eval` Seed 7 mit `fsm_v8_scan30`. Vergleich jeweils `v8live`.

Vorhersage:

> - **HexaPush Encoder mit echten Dosenfarben `v9col_t` (Vorhersage, 2026-12-06, vor dem Lauf):**
>   - Anlass: Live-Lauf 36 (Aufgabe 2, grüne Dose): `v8live` sieht die Dose nie (vis 0 in allen Bildern). Ursache: die
>     Sim-Dosen 1 / 2 sind dunkelgrün / tiefblau, die echten hell mintgrün / himmelblau-cyan; dazu hat der Echt-Look
>     Cyan als fremde Dose gezeigt (Encoder seit `v6real` lernten „Cyan ist kein Ziel“).
>   - Gemacht wird: HexaPush 663d2eb `can_real_rgb_p` (je Dose mit p 0,7 Farbe zwischen alter Sim-Farbe und echter
>     Farbe, Anteil U(0,4, 1); Cyan nicht mehr als fremde Dose), Daten `s1_col_babble_v5` / `s1_col_expert_v5` (sonst wie
>     Ring-Daten). Encoder `v9col_t`: diese Daten + `real_goal_frames_v3.npz` ohne die Läufe 34, 35, 36 (Test), mit
>     `--real-can` (Sichtbarkeit der Zieldose, wo beschriftet: Läufe 31–36 und Scans, dort nur rot), 40 000 Updates.
>   - Gesehen vorher: `v8live` auf 34–36 (B falsch 0,04, B Recall 0,98, A Recall 0,93; Zieldose rot Recall 0,92–1,00,
>     grün Lauf 36 0,00); `v5scene_aug` grün Lauf 36 0,27; Scans im Schieber mittlere vis von `v8live`: grün (Dose 1)
>     0,51, cyan (Dose 2) 0,00, gelb (Dose 3) 0,27; Kamerabilder der vier Dosen im Schieber.
>   - Erwartet:
>     - (1) Lauf 36, grüne Dose sichtbar (11 Bilder): Recall ≥ 0,5.
>     - (2) Scans im Schieber, mittlere vis der jeweiligen Dose: grün ≥ 0,6, cyan ≥ 0,5, gelb ≥ 0,5.
>     - (3) Läufe 34, 35, rote Dose: Recall ≥ 0,85, falsch ≤ 0,05.
>     - (4) Läufe 34–36, Tore: B falsch ≤ 0,08, B Recall ≥ 0,93.
>     - (5) Fangen Sim Seed 7 (`fsm_v8_scan30`, Standard-Farben) ≥ 68 %.

**Ergebnis.**

| Messung | `v8live` | `v9col_t` |
|---|---|---|
| Lauf 36 grüne Dose Recall (11 Bilder) | 0,00 | 0,27 |
| Scan Schieber grün: vis Dose 1 | 0,51 | 0,08 |
| Scan Schieber cyan: vis Dose 2 | 0,00 | 0,92 |
| Scan Schieber gelb: vis Dose 3 | 0,27 | 0,26 |
| Scan Schieber rot: vis Dose 0 | 0,88 | 1,00 |
| Läufe 34 / 35 rote Dose Recall | 0,92 / 1,00 | 0,84 / 0,83 |
| Läufe 34 / 35 rote Dose falsch | 0,01 / 0,03 | 0,00 / 0,00 |
| Läufe 34–36 Tor B falsch / Recall | 0,04 / 0,98 | 0,05 / 0,98 |
| Läufe 34–36 Tor A Recall / falsch | 0,93 / 0,02 | 0,93 / 0,02 |
| Sim vis_acc (Testteil, eigene Daten) | 0,968 | 0,955 |
| Fangen Sim Seed 7 | 72,5 % | 63,7 % |
| Zieldose in der Sim sichtbar (Anteil) | 0,653 | 0,591 |

Im Scan „grün im Schieber“ steigt bei `v9col_t` die vis von Dose 2 (blau/cyan) auf 0,10; im roten Scan sehen beide
Encoder nebenbei grün / gelb (0,26–0,34), wohl die anderen Dosen am Rand.

**Vergleich mit der Vorhersage.** 1 von 5. (1) daneben (0,27 statt ≥ 0,5). (2) daneben: nur Cyan getroffen (0,92),
Grün fällt sogar (0,51 → 0,08), Gelb unverändert 0,26. (3) knapp daneben (Recall 0,84 / 0,83 statt ≥ 0,85; falsch
0,00 getroffen). (4) getroffen (B falsch 0,05, Recall 0,98). (5) daneben (63,7 % statt ≥ 68 %).

**Schluss.** Die echten Farben in der Sim lösen nur Cyan. Grün bleibt ungelöst, und die gemischten Farben kosten in
der Sim Sichtbarkeit der Standard-Farben (0,653 → 0,591) und damit 9 Punkte Fangen; auch Rot live wird etwas
schwächer. `v9col_t` ist kein Live-Kandidat, `v8live` bleibt. Für Grün und Gelb fehlt echte Aufsicht: die Scans
werden bisher alle als „Zieldose rot“ beschriftet, also lernt der Encoder an den grünen / gelben / cyanen Scans nur
„Rot nicht sichtbar“. Nächster Schritt (`v9live`): Zieldose der Scans aus dem Namen (`can_green_*` → Dose 1 usw.),
alle Läufe bis 42, Farbmischung schwächer (p 0,3), Vorhersage vorher.

**Belege.** `results/hexa_percept.jsonl` (`v9col_t`), `results/hexa_code.jsonl` (2026-12-06, `v9col_t`), Worker-Jobs
`20261206-165246-gen_col_babble`, `-gen_col_expert`, `20261206-165604-hexa_percept_v9col_t`, Encoder
`data/hexapush/hexa_percept_v9col_t_s0.pt` (Share), HexaPush 663d2eb.

## 2026-12-07 — HexaPush: Tor-Abstand der Encoder gegen die Deckenkamera (ohne Vorhersage)

**Frage.** ProveNet meldet aus der Live-Serie 43–47 (rot, `fsm_v8_scan30` + `home_h3bc3`, Encoder `v8live`, 5/5
gefangen und heimgekehrt): die Rückkehr endet 24–29 cm vor der Mitte Richtung B, weil `h0` den Abstand zu Tor B zu
groß liest. Stimmt das an der gemessenen Wahrheit, und betrifft es nur `v8live`?

**Gemacht.** Die fünf Episoden haben erstmals echte Posen je Schritt (Deckenkamera `overhead_v1`, Felder wie in der
Sim). Bilder mit `gt_valid` und |dt| ≤ 60 ms (507 Bilder); wahre Torlage im Roboterrahmen aus `gt_robot_xy_yaw`,
„im Bild“ aus der Geometrie wie im Training; verglichen wird der vom Encoder gelesene Abstand, wo vis > 0,5.
Skript im Scratchpad (`bdist.py`), Encoder ohne Neutraining.

**Ergebnis.** Median (gelesen − wahr) für Tor B, wahr 0,4–0,6 m (n = 305–306) / 0,6–1,0 m (n = 29–30):

| Encoder | B 0,4–0,6 m | B 0,6–1,0 m | A 0,4–0,6 m (n = 43–44) |
|---|---|---|---|
| `v5scene_aug` | +0,5 cm | +5,4 cm | −3,7 cm |
| `v6real_aug` | −3,0 cm | +9,7 cm | +0,5 cm |
| `v7hn_a` | +2,5 cm | +11,1 cm | +3,7 cm |
| `v7hn_b` | +3,0 cm | +6,1 cm | −2,4 cm |
| `v8live` | **+12,2 cm** (× 1,23) | +10,3 cm | −0,3 cm |
| `v9col_t` | +1,6 cm | −4,5 cm | −2,2 cm |

Richtungsfehler zu B bei allen 0–6 °. Tor A ist bei `v8live` unverzerrt.

**Schluss.** ProveNets Befund bestätigt: `v8live` liest B im Bereich 0,4–0,6 m um ein Viertel zu weit, das passt zum
Halt bei 0,50–0,57 m statt 0,75 m. Es ist eine Eigenheit dieses einen Trainingslaufs, kein gemeinsamer Fehler: die
anderen Encoder liegen dort bei −3 bis +3 cm. Ursache: die echten Bilder trainieren bisher nur die Sichtbarkeit, nie
die Lage; wohin der Lage-Kopf bei der echten Zielscheibe driftet, ist dem Zufall überlassen. Die Deckenkamera gibt
jetzt echte Lagen: nächster Encoder (`v9live`) mit Lage-Verlust auf echten Bildern (Tore und Dosen, wo gültig),
geprüft getrennt nach Läufen. Einschränkung: nur 5 Läufe, alle rot, fast nur die Rückkehr-Nähe von B.

**Belege.** HexaPush `data/episodes/live_fsm/live_fsm_live_task0_1796634215` / `-343` / `-487` / `-623` / `-838`
(lokal), ProveNet-Nachricht 2026-12-07.

## 2026-12-07 — HexaPush: Encoder `v9live_t` mit Lage-Verlust aus der Deckenkamera

**Frage.** Behebt ein Lage-Verlust auf echten Bildern mit Deckenkamera-Wahrheit den Tor-B-Abstandsfehler von
`v8live` (+12 cm), ohne Rot, Tore und das Fangen in der Sim zu verschlechtern, und hilft er bei Grün?

**Gemacht.** Wie in der Vorhersage (unten). Erster Versuch (Jobs `20261207-114525/-114526`) kollabierte: die
ungültigen Dosenlagen der Deckenkamera waren NaN, und die Maske per Multiplikation ließ sie in den Verlust (ab Update
2000 `loss nan`, alle Sichtbarkeiten 0). Fix efd0a0b (Lagen auf 0, Maske bleibt), Lokaltest 2000 Updates, neu
eingereicht `20261207-140943-hexa_percept_v9live_t`. Bewertet mit `scripts/hexa_overhead_eval.py` (Läufe 47, 50),
`scripts/hexa_real_goals.py` (34–36, Tore und `--cans`), `hexa_code eval` Seed 7.
Achtung Sim-Stand: das lokale HexaPush stand bei der Fang-Messung schon auf a9088b1 (ProveNet `safety_v2.2`, neues
Schieber-Bit, ändert die Sim-Sicherheitsbits); deshalb `v8live` auf demselben Stand nachgemessen.

Vorhersage:

> - **HexaPush Encoder `v9live` mit Deckenkamera-Lagen (Vorhersage, 2026-12-07, vor dem Lauf):**
>   - Anlass: `v8live` liest Tor B um +12 cm zu weit (Eintrag 2026-12-07), Grün / Blau / Gelb live kaum gesehen
>     (ProveNet Läufe 48–50: Ziel sichtbar 37 / 31 / 17 %), in Lauf 49 ein blauer Lötgriff als Ziel. ProveNet bittet um
>     `v9live` (Anfrage 2026-12-07).
>   - Gemacht wird: `scripts/hexa_overhead_export.py` → `real_overhead_v1.npz` (Läufe 43–50, 1307 Bilder mit
>     `gt_valid` und |dt| ≤ 150 ms; Lage aller 6 Objekte im Roboterrahmen, Sichtbarkeit aus der Geometrie wie in der
>     Sim, Maske: Tore immer, Rot in 43–49, Grün / Blau in 48 / 49 aus den Maßbandlagen bis zur ersten Annäherung
>     < 0,25 m, alle Dosen ab 50). `hexa_percept --overhead`: je Update 16 solche Bilder mit dem Lage- und
>     Sichtbarkeitsverlust der Sim, maskiert. Daneben die Handlabels `real_goal_frames_v4.npz` (bis Lauf 42; die drei
>     Farb-Scans „Dose im Schieber“ jetzt als sichtbare Grün / Cyan / Gelb-Dose statt nur „Rot nicht sichtbar“),
>     `--real-can`. Sim-Daten wie `v8live` (Ring, alte Farben), 40 000 Updates.
>     `v9live_t`: ohne Deckenkamera-Läufe 47, 50 und ohne Handläufe 34–36 (Test). `v9live`: alles (Live-Kandidat).
>   - Gesehen vorher: auf 47 + 50 (`scripts/hexa_overhead_eval.py`) `v8live` / `v5scene_aug` / `v9col_t`: B-Abstand
>     bei 0,4–0,6 m +12,3 / −9,7 / −5,0 cm, B-Lagefehler 12,7 / 11,5 / 8,5 cm, Rot Recall 0,85 / 0,82 / 0,69 (falsch
>     0,02 / 0,01 / 0,00), Grün (Lauf 50, 22 Bilder) 0,36 / 0,23 / 0,18, Gelb (5 Bilder) 0 / 0 / 0, Blau (3 Bilder)
>     0 / 1 / 1; Bildzahlen je Objekt im Export; Handlabel-Zahlen von `v8live` / `v9col_t` auf 34–36.
>   - Erwartet für `v9live_t`:
>     - (1) Läufe 47 + 50, Tor B bei 0,4–0,6 m: |Median gelesen − wahr| ≤ 4 cm.
>     - (2) Läufe 47 + 50, Tor B Lagefehler Median ≤ 8 cm.
>     - (3) Läufe 47 + 50, Rot: Recall ≥ 0,80, falsch ≤ 0,03.
>     - (4) Lauf 50, Grün: Recall ≥ 0,5.
>     - (5) Lauf 50, Gelb: Recall bleibt < 0,5 (kaum echte gelbe Bilder im Training).
>     - (6) Handläufe 34–36: B falsch ≤ 0,08, B Recall ≥ 0,93, Rot 34 / 35 Recall ≥ 0,85.
>     - (7) Fangen Sim Seed 7 (`fsm_v8_scan30`) ≥ 68 %.

**Ergebnis.** `v9live_t` gegen `v8live` (Läufe 47 + 50 nicht im Training, Handläufe 34–36 ebenso):

| Messung | `v8live` | `v9live_t` |
|---|---|---|
| Tor B 0,4–0,6 m, gelesen − wahr (n = 218) | +12,3 cm | −1,4 cm |
| Tor B Lagefehler Median | 12,7 cm | 1,9 cm |
| Tor A Lagefehler Median / Recall | 8,8 cm / 0,92 | 8,0 cm / 0,94 |
| Rot Recall / falsch (47 + 50) | 0,85 / 0,02 | 0,96 / 0,00 |
| Rot Lagefehler Median | 7,7 cm | 6,7 cm |
| Grün Lauf 50 Recall (22) | 0,36 | 0,23 |
| Blau Lauf 50 Recall (3) | 0,00 | 0,33 |
| Gelb Lauf 50 Recall (5) / falsch (187) | 0,00 / 0,04 | 0,00 / 0,11 |
| Handläufe 34–36: B falsch / B Recall | 0,04 / 0,98 | 0,03 / 0,98 |
| Handläufe 34 / 35 Rot Recall | 0,92 / 1,00 | 1,00 / 1,00 |
| Handlauf 36 Grün Recall (11) | 0,00 | 0,45 |
| Sim vis_acc | 0,968 | 0,954 |
| Fangen Sim Seed 7 (HexaPush a9088b1) | 73,8 % | 70,0 % |

**Vergleich mit der Vorhersage.** 6 von 7. (1) getroffen (−1,4 cm). (2) getroffen (1,9 cm). (3) getroffen (0,96 /
0,00). (4) daneben (Grün Lauf 50 0,23 statt ≥ 0,5; in Handlauf 36 dagegen 0,45). (5) getroffen (Gelb 0,00).
(6) getroffen. (7) getroffen (70,0 % ≥ 68 %), aber auf geändertem Sim-Stand gemessen und 3,8 Punkte unter `v8live`
auf demselben Stand.

**Schluss.** Die echten Lagen beheben den Tor-B-Fehler fast vollständig (Lagefehler 12,7 → 1,9 cm) und machen Rot
live besser; der Abstandsfehler war also ein Lernproblem, keines der Kamera. Grün bleibt schwach und Gelb erzeugt jetzt
mehr Fehlalarme (0,11): für die Nicht-roten Dosen gibt es noch zu wenige echte Bilder (Grün 7 im Training). Das
Fangen in der Sim kostet etwas (−3,8 Punkte). `v9live` (alles im Training) ist der Live-Kandidat; nächster Schritt
für die Farben: die 32 Schieber-Scans von ProveNet und neue Läufe mit stabilem Orakel dazunehmen.

**Belege.** `results/hexa_percept.jsonl` (`v9live_t`), `results/hexa_code.jsonl` (2026-12-07, `v9live_t`, `v8live`),
Export `data/hexapush/real_overhead_v1.npz` / `real_goal_frames_v4.npz` (Share), Worker-Job
`20261207-140943-hexa_percept_v9live_t`, netresearch efd0a0b.

## 2026-12-08 — HexaPush: `v9live` auf den neuen Live-Läufen 51–57 (ohne Vorhersage)

**Frage.** ProveNet fährt mit `v9live` live (Läufe 51–57, rot, Heim-FSM `h3bc3` / `h3bc3m1`) und findet: Heimweg-Halt
weiter ~0,56 m vor B, Tor-A-Sektor um ~10° versetzt. Hält der Gewinn von `v9live_t` (Tor B 1,9 cm auf 47 / 50) auf
neuen Läufen?

**Gemacht.** `scripts/hexa_overhead_export.py --runs` für 51–57 → `real_overhead_t51.npz` (1262 Bilder, Orakel
stabil, alle Dosen; 1152 Bilder Heimphase). Keiner dieser Läufe ist im Training. `hexa_overhead_eval.py` und
Peilungsfehler (Median gelesen − wahr, positiv = links).

**Ergebnis.**

| Messung (51–57) | `v8live` | `v9live_t` | `v9live` |
|---|---|---|---|
| Tor B 0,4–0,6 m gelesen − wahr (n = 103–104) | +13,0 cm | +23,5 cm | +20,3 cm |
| Tor B Fehlalarme (B außerhalb der Bildgeometrie) | 0,27 | 0,52 | 0,53 |
| Tor B Peilung | −5,7° | – | −8,5° |
| Tor A Peilung (\|Fehler\| Median) | +0,9° (3,1°) | – | +8,2° (12,1°) |
| Rot Recall / Lagefehler | 0,97 / 18,6 cm | 0,87 / 37,3 cm | 0,87 / 42,3 cm |
| Grün / Gelb Recall | 0,52 / 0,39 | 0,27 / 0,24 | 0,11 / 0,21 |

Zum Vergleich auf den Trainingsläufen 43–50: `v9live` Tor-A-Peilung −0,1°, Tor B 0,3°. B-Fehlalarme liegen meist
bei B näher als 0,9 m und innerhalb 40° der Blickachse (teils Rand der Geometrie-Labels). Im Export liegen nur 61 von
786 B-Bildern bei 0,6–0,9 m (676 bei 0,4–0,6 m).

**Schluss.** `v9live` hat die acht Deckenkamera-Läufe auswendig gelernt (1307 Bilder, bei 16 je Update über 40 000
Updates jedes rund 500-mal gesehen). Der Test von `v9live_t` auf 47 / 50 war zu nah an den Trainingsläufen (gleiche
Serie, gleiche Wege) und hat das überschätzt; auf den neuen Läufen ist `v9live` in fast allem schlechter als
`v8live`, und der Tor-A-Versatz ist ein Fehler von `v9live`. Empfehlung an ProveNet: live zurück auf `v8live`.
Nächster Versuch nur mit allen Läufen 43–57, Kreuzprüfung nach Serien (nicht nach Einzelläufen), kleinerem
Echtbild-Anteil und Vorhersage vorher.

**Belege.** `data/hexapush/real_overhead_t51.npz` (Share), HexaPush-Episoden `live_fsm_live_task0_1796658485`,
`-658692`, `-658858`, `-711353`, `-712574`, `-712677`, `-712800`, ProveNet-Nachrichten 2026-12-08.

## 2026-12-08 — HexaPush: Encoder `v10` (alle Live-Serien 43–60 + Tor-Scans), Kreuzprüfung nach ganzen Serien

**Frage.** Wird ein Encoder besser als `v8live`, wenn er auf allen Live-Läufen mit Deckenkamera-Wahrheit lernt, die
echten Bilder aber seltener sieht als `v9live`? Und wie sieht das auf Serien aus, die er nicht gesehen hat? Gemessen
werden die vier Zahlen, die ProveNets Heim-Steuerung braucht.

**Vorhersage** (aus „Laufend", vor dem Lauf):

> - **Vorhersage (2026-12-08) — HexaPush-Encoder `v10` (Nachfolger von `v8live`), Kreuzprüfung nach ganzen Serien.**
>   Auftrag von ProveNet (ACC message_MuiCVS93zb7htNCqQl9XLA), Plan von mir vom 2026-12-08. Daten `real_overhead_v2.npz`
>   (`scripts/hexa_overhead_export.py --v2`, 3314 Bilder mit Deckenkamera-Wahrheit): Serien s1 = Läufe 43–50 (1307),
>   s2 = 51–53 (554), s3 = 54–57 (708), s4 = 58–60 (478), dazu ProveNets Tor-Scans (Roboter steht 0.35–1.05 m vor einer
>   Tormitte, Kopf −22.5/0/+22.5°) nach Licht: scan_on (126, Lampe an, zwei Positionen mit Störern ausgelassen,
>   `_clean` dafür drin), scan_day (141, Tageslicht). Neu im Export: Dosen, die das Orakel in den Rumpf legt (< 0.09 m,
>   blaue Platine vor HexaPush 7e3771e), sind maskiert.
>   Training wie `v9live` (Sim-Daten, `real_goal_frames_v4`, `--real-can`, 40000 Updates), aber `--ov-n 6` statt 16
>   (je Bild etwa 70 statt 490 Wiederholungen). Vier Falten: f1 ohne s1 + Scans Tageslicht, f2 ohne s2 + Scans Lampe,
>   f3 ohne s3 + Scans Tageslicht, f4 ohne s4 + Scans Lampe (die ausgelassenen Scans sind die Prüf-Scans der Falte).
>   Endmodell `v10` auf allem. Gemessen wird jede Falte auf ihrer ausgelassenen Serie gegen `v8live` auf derselben
>   Serie (`scripts/hexa_overhead_eval.py --pn`).
>   Vorher gesehen: `v8live` und `v9live` auf allen Serien mit diesen Maßen. `v8live` (s1/s2/s3/s4): Umschaltpunkt
>   B Bin 3→2 (Soll 0.90) 0.75/0.73/0.75/0.85 m; |Peilfehler| B 3.2/3.7/5.9/4.2°, A 4.9/2.8/3.6/2.7°; B-Fehlalarme
>   0.04/0.06/0.50/0.11; Scans (Tag/Lampe) B-Umschaltpunkt 0.86/0.85, |Peilfehler| A 12.0/9.6°, B 7.1/5.2°. Außerdem
>   gesehen: Die Läufe starten meist schon näher als 0.90 m an B (erstes gültiges Bild 0.47–0.88 m); deshalb ist der
>   Umschaltpunkt bildweise gemessen (wahre Distanz, an der „gelesen < 0.90" am besten trennt, Bilder ±0.25 m um die Grenze).
>   1. B-Umschaltpunkt näher an 0.90 als `v8live` in mindestens 3 von 4 Serien; Median der 4 Falten ≥ 0.82 m.
>   2. |Peilfehler| B ≤ `v8live` in mindestens 3 von 4 Serien, keine Serie über 5°.
>   3. |Peilfehler| A: kein Rückfall wie bei `v9live` — keine Serie über 6°, mindestens 3 von 4 ≤ `v8live` + 1°.
>   4. B-Fehlalarme: s3 von 0.50 auf ≤ 0.25; die anderen Serien höchstens `v8live` + 0.03.
>   5. Prüf-Scans (anderes Licht): |Peilfehler| B ≤ `v8live` in beiden Lichtern, B-Trefferquote ≥ 0.85.
>   6. Sim-Prüfung `vis_acc` aller fünf Modelle ≥ 0.955.
>   A-Umschaltpunkt 0.40: zu wenige Bilder je Serie (15–22), nur berichtet, ohne Vorhersage.
>   Entscheidung: `v10` geht als Kandidat an ProveNet, wenn 1, 2 und 4 halten; live nur nach dem Nutzer.

**Gemacht.** `scripts/hexa_overhead_export.py --v2` → `real_overhead_v2.npz` (3314 Bilder; v2p = dasselbe mit dem Feld
`phase`). Vier Falten und das Endmodell auf dem Worker (`v10_f1`..`f4`, `v10`; je 40000 Updates, `--ov-n 6`), Jobs
20261208-130432 … -130435. Bewertung `scripts/hexa_overhead_eval.py --pn`: jede Falte auf ihrer ausgelassenen Serie
und dem ausgelassenen Licht, `v8live` auf denselben Bildern. Nach dem Lauf kamen ProveNets neue Serien s5–s10 dazu,
die **kein** Modell gesehen hat (`--v2 --later` → `real_overhead_v3.npz`, 6306 Bilder): s5 sechs reine Heimwege, s6
fünf task0-Läufe, s7 ein Lauf mit gedämpfter Lampe, s8 vier Läufe bei hellem Licht, s9 drei Läufe mit Grün als Ziel
(während s9 fiel ein Bein-Servo aus), s10 ein Lauf mit gesenktem Kopf (nicht ausgewertet, nur 55 Bilder, für den
Schieber-Kopf). Diese Serien sind ein zusätzlicher, ehrlicher Test (ohne Vorhersage).

**Ergebnis — Falten auf ihrer ausgelassenen Serie** (Umschaltpunkt B in m, Soll 0.90; Peilfehler Median |°|):

| Serie | Umschaltpunkt B `v8live` / `v10_fk` | Peilung B | Peilung A | B-Fehlalarme |
|---|---|---|---|---|
| s1 (43–50), f1 | 0.75 / **0.98** | 3.2 / 8.0 | 4.9 / 9.0 | 0.035 / 0.036 |
| s2 (51–53), f2 | 0.73 / **0.84** | 3.7 / 3.9 | 2.8 / 3.5 | 0.056 / 0.035 |
| s3 (54–57), f3 | 0.75 / **0.84** | 5.9 / **0.9** | 3.6 / 3.8 | 0.50 / 0.47 |
| s4 (58–60), f4 | 0.85 / **0.88** | 4.2 / **1.3** | 2.7 / 3.9 | 0.11 / 0.05 |
| Scans Tag (f1 / f3) | 0.86 / 1.02, 1.02 | 7.1 / 5.9, 4.5 | 12.0 / 7.2, 6.7 | |
| Scans Lampe (f2 / f4) | 0.85 / 1.00, 0.99 | 5.2 / 7.8, 9.2 | 9.6 / 7.0, 6.8 | |

Sim-Prüfung `vis_acc`: 0.946 / 0.948 / 0.943 / 0.944, `v10` 0.944 (`v8live` 0.968, `v9live` 0.957).

**Ergebnis — neue Serien s5–s9, von keinem Modell gesehen** (`v8live` / `v10`; die vier Falten liegen meist nahe `v10`):

| Serie | Umschaltpunkt B | B-Fehler 0.75–1.05 m | Peilung B | Peilung A | B-Fehlalarme |
|---|---|---|---|---|---|
| s5 Heimwege | 0.72 / **0.96** | +5.6 / −2.3 cm | 4.7 / 2.3 | 3.4 / 7.5 | 0 / 0 |
| s6 task0 | 0.78 / **0.91** | +4.4 / −2.7 | 2.8 / 2.2 | 3.2 / 4.3 | 0.03 / 0.03 |
| s7 gedämpft | 0.65 / **0.79** | +8.9 / +1.3 | 6.6 / 2.2 | 2.5 / 3.7 | 0.15 / 0.19 |
| s8 hell | 0.89 / 0.87 | +0.4 / +2.4 | 2.0 / 5.5 | 2.8 / 2.7 | 0.04 / 0.03 |
| s9 Grün | 0.74 / 0.74 | +10.3 / +9.6 | 7.8 / 0.9 | 4.5 / 3.5 | 0.02 / 0.01 |

Zum B-Fehlalarm in s3: 123 der 134 Fehlalarme stammen aus Lauf 55, in dem der Roboter lange steht und Tor B 28.8° neben
der Blickrichtung liegt — genau am Rand des Bildfelds, wo die geometrische Sichtbarkeit „nicht im Bild" sagt, das Tor
aber teilweise zu sehen ist. Das ist eher ein Label-Rand als ein echter Fehlalarm.
Der Umschaltpunkt A 0.40 (ohne Vorhersage) bleibt bei 15–22 Bildern je Serie unbrauchbar (Werte springen auf 0.15,
den Rand des Suchgitters).

**Vergleich mit der Vorhersage.** 1 von 6.
1. Umschaltpunkt B näher an 0.90 in ≥ 3 von 4, Median ≥ 0.82 — **getroffen** (4 von 4, Median 0.86; f1 schießt mit
   0.98 über das Soll hinaus).
2. Peilung B ≤ `v8live` in ≥ 3 von 4, keine über 5° — **verfehlt** (2 von 4; s1 8.0°).
3. Peilung A keine Serie über 6° — **verfehlt** (s1 9.0°).
4. B-Fehlalarme s3 ≤ 0.25 — **verfehlt** (0.47; s. Label-Rand oben).
5. Scans anderes Licht: Peilung B ≤ `v8live` in beiden Lichtern, Trefferquote ≥ 0.85 — **verfehlt** (Lampe 7.8 / 9.2
   gegen 5.2; f3 Tag 0.83).
6. `vis_acc` ≥ 0.955 — **verfehlt** (0.943–0.948).

**Schluss.**
- Der Hauptfehler des Heimwegs, das zu späte Umschalten vor B, ist mit Deckenkamera-Training behebbar und
  verallgemeinert: auf allen ausgelassenen Serien und auf vier der fünf neuen Serien schaltet `v10` näher an 0.90
  (s5 0.72 → 0.96, s6 0.78 → 0.91, s7 0.65 → 0.79); der B-Abstandsfehler um die Grenze fällt von +4..+9 auf −3..+2 cm.
- Die Peilung gewinnt nicht verlässlich. Fehlt die große Serie s1 im Training (f1), entsteht ein fester Versatz
  (B −7.7°, A +6.1°) — dieselbe Art Fehler wie bei `v9live`, nur kleiner. Auf den neuen Serien ist A bei `v10` in
  drei von fünf schlechter (s5 7.5° gegen 3.4°).
- Die Sim-Prüfung sinkt um gut 2 Punkte; der Echt-Anteil zieht das Modell von der Simulation weg.
- Nach meiner eigenen Regel (1, 2 und 4 müssen halten) ist `v10` **kein** Kandidat für live. Was die Steuerung davon
  nutzen könnte (nur der B-Abstand), ist eine Entscheidung von ProveNet und dem Nutzer.
- Nächster Versuch: die neuen Serien s5–s9 ins Training (dann 6 statt 4 Fahrt-Serien), Peilung gezielt prüfen;
  Sichtbarkeits-Label am Bildrand (z. B. Teilsicht als „unsicher" maskieren) vor einer neuen Fehlalarm-Vorhersage klären.

**Belege.** Commits 6456098 (Vorhersage, Export v2, Bewertung), b165bef (Heimphase); Gewichte
`hexa_percept_v10*_s0.pt` im Share; Zeilen in `results/hexa_percept.jsonl`; Daten `real_overhead_v2p.npz`,
`real_overhead_v3.npz` (Share `data/hexapush`).

## 2026-12-08 — HexaPush: Encoder `v11` (`v10` + Serien s5–s9, Rand-Maske für Tore)

**Frage.** Hält der Gewinn beim B-Umschaltpunkt, wenn ProveNets neue Serien s5–s9 mittrainiert werden, und wird die
Peilung dabei stabiler? Nach `v10` will ProveNet diesen Versuch trotz verfehlter Regel (ACC message_Qtf8N7G4Kiz7hjACV4mEIA).

**Vorhersage** (aus „Laufend", vor dem Lauf):

> - **Vorhersage (2026-12-08) — HexaPush-Encoder `v11`: `v10` plus ProveNets neue Serien s5–s9, Rand-Maske für Tore.**
>   ProveNet will `v11` trotz `v10`-Ergebnis (ACC message_Qtf8N7G4Kiz7hjACV4mEIA); live entscheidet der Nutzer.
>   Daten `real_overhead_v4.npz` (`--v2 --later`, 6306 Bilder): s1–s4 wie bei `v10`, s5 Heimwege (596), s6 task0 (1003),
>   s7 gedämpfte Lampe (184), s8 hell (752), s9 Grün als Ziel (402), Scans nach Licht; s10 (Kopf unten, 55) nicht im
>   Training. Neu: Feld `edge` — ein Tor, dessen Mitte innerhalb ±6° vom seitlichen Bildrand liegt, ist im
>   Sichtbarkeits-Label unsicher (das Tor ist breiter als die 4 cm der Regel; Anlass: Lauf 55 in `v10`); im Training
>   bekommen diese Tor-Bilder keinen Verlust (10.8 % der B-, 2 % der A-Bilder), in der Bewertung zählt `B_fa_core`
>   die Fehlalarme ohne sie. Training sonst wie `v10` (`--ov-n 6`, 40000 Updates). Falten nach Gruppen:
>   f1 ohne s1 + Scans Tag, f2 ohne s5+s6 + Scans Lampe, f3 ohne s7+s8+s9 + Scans Tag, f4 ohne s2+s3+s4 + Scans Lampe;
>   Endmodell `v11` auf allem.
>   Vorher gesehen, `v8live` auf den Gruppen (s1 / s5+s6 / s7+s8+s9 / s2+s3+s4): Umschaltpunkt B 0.75/0.72/0.89/0.85;
>   Peilung B 3.2/3.3/3.3/4.9°, A 4.9/3.2/3.1/2.9°; `B_fa_core` 0.029/0.010/0.012/0.055; Scans Lampe/Tag Peilung B
>   5.2/7.1°, A 9.6/12.0°, B-Treffer 0.99/0.85. `v10` (hat s1–s4 gesehen, s5–s9 nicht): Umschaltpunkt s5+s6 0.95,
>   s7+s8+s9 0.86.
>   1. Umschaltpunkt B näher an 0.90 als `v8live` in mindestens 3 von 4 Gruppen; alle vier zwischen 0.82 und 0.98 m.
>   2. Peilung B ≤ `v8live` + 0.5° in mindestens 3 von 4 Gruppen, keine über 6°.
>   3. Peilung A ≤ `v8live` + 1.5° in mindestens 3 von 4 Gruppen, keine über 7°.
>   4. `B_fa_core` ≤ 0.06 in allen vier Gruppen.
>   5. Prüf-Scans (anderes Licht): Peilung B ≤ `v8live` in beiden Lichtern, B-Treffer ≥ 0.85.
>   6. Sim `vis_acc` aller fünf Modelle ≥ 0.940.
>   7. f2 und f3 auf s5+s6 bzw. s7+s8+s9 mindestens so nah an 0.90 wie `v10` (Toleranz 0.02).
>   Entscheidung: `v11` geht als Kandidat an ProveNet (Sim-Prüfung dort), wenn 1, 2, 3 und 4 halten.

**Gemacht.** `real_overhead_v4.npz` (Feld `edge`), fünf Jobs 20261208-174308 … -174312 (je 44–50 min, nacheinander),
Bewertung `hexa_overhead_eval.py --pn` jede Falte auf ihrer ausgelassenen Gruppe und dem ausgelassenen Licht.
Zwischendurch (nach der Vorhersage, vor der Auswertung) gesehen: ProveNets Sim-Prüfung von `v10` auf dem Heimweg
(home_b ok 0.58–0.71 mit `v8live` → 0.19–0.39 mit `v10`) und drei Live-Heimwege mit `v10` (6.7 / 0.7 / 47.6 cm), dazu
drei Live-Läufe, in denen das Schieber-Bit von `v10` an der Bande blind blieb.

**Ergebnis** (Falte auf ihrer ausgelassenen Gruppe; `v8live` / `v11_fk`):

| Gruppe | Umschaltpunkt B (Soll 0.90) | B-Fehler 0.75–1.05 m | Peilung B | Peilung A | `B_fa_core` |
|---|---|---|---|---|---|
| s1, f1 | 0.75 / **0.88** | +4.8 / −4.6 cm | 3.2 / 4.6 | 4.9 / 5.3 | 0.029 / 0.021 |
| s5+s6, f2 | 0.72 / **0.94** | +4.9 / −4.9 | 3.3 / 2.8 | 3.2 / 3.9 | 0.010 / 0.006 |
| s7+s8+s9, f3 | 0.89 / 0.88 | +1.0 / +2.4 | 3.3 / 1.8 | 3.1 / 4.0 | 0.012 / 0.033 |
| s2+s3+s4, f4 | 0.85 / 0.98 | −0.3 / −10.9 | 4.9 / 2.9 | 2.9 / 4.2 | 0.055 / 0.017 |

Prüf-Scans (anderes Licht), Peilung B `v8live` / Falte: Tag 7.1 / 4.2 (f1), 3.5 (f3); Lampe 5.2 / 9.1 (f2), 6.8 (f4);
B-Treffer Tag 0.85 / 0.64 (f1), 0.77 (f3). Sim `vis_acc` 0.932 / 0.939 / 0.935 / 0.933, `v11` 0.935 (`v10` 0.944,
`v8live` 0.968).

**Vergleich mit der Vorhersage.** 4 von 7.
1. Umschaltpunkt B näher an 0.90 in ≥ 3 von 4, alle 0.82–0.98 — **verfehlt**: alle im Band, aber nur 2 von 4 näher;
   s7+s8+s9 lag mit `v8live` schon bei 0.89, und f4 schießt auf 0.98 hinaus (liest B jetzt 11 cm zu nah).
2. Peilung B ≤ `v8live` + 0.5° in ≥ 3 von 4, keine über 6° — **getroffen** (3 von 4; s1 4.6 gegen 3.7).
3. Peilung A ≤ `v8live` + 1.5° in ≥ 3 von 4, keine über 7° — **getroffen** (4 von 4, höchstens 5.3°).
4. `B_fa_core` ≤ 0.06 überall — **getroffen** (0.006–0.033).
5. Prüf-Scans — **verfehlt** (Lampe 9.1 / 6.8° gegen 5.2°; B-Treffer Tag 0.64 / 0.77).
6. Sim `vis_acc` ≥ 0.940 — **verfehlt** (0.932–0.939).
7. f2 / f3 mindestens so nah an 0.90 wie `v10` — **getroffen** (0.94 gegen 0.95, 0.88 gegen 0.86).

**Schluss.**
- Mehr Serien machen die Peilung stabil: der feste Versatz von `v10_f1` (B 8.0°, A 9.0° ohne s1) ist bei `v11_f1` weg
  (4.6° / 5.3°). Die Rand-Maske nimmt die Schein-Fehlalarme heraus; echte B-Fehlalarme liegen bei 1–3 %.
- Der B-Umschaltpunkt wird früher, kippt aber in einer Gruppe ins Gegenteil (0.98, −11 cm): der Encoder liest B jetzt
  zu nah statt zu weit. Unverzerrt ist das noch nicht.
- Die Sim-Leistung sinkt mit jedem Echt-Anteil weiter (0.968 → 0.944 → 0.935). ProveNets Sim-Prüfung von `v10` zeigt,
  dass das den Heimweg in der Simulation deutlich kostet; live waren zwei von drei `v10`-Heimwegen die besten bisher.
  Sim und live widersprechen sich also; die Sim-Prüfung ist als Filter für Encoder mit Echt-Training fraglich,
  solange die Simulation selbst nicht wie die echten Bilder aussieht.
- Nach meiner Regel (1–4 müssen halten) ist `v11` **kein** Kandidat. Nächster Versuch: Sim-Anteil halten (Echt-Gewicht
  `--ov-w` 0.5 oder mehr Updates) und das Schieber-Bit gezielt mit ProveNets Bande-/Kopf-unten-Läufen (s10, s13)
  trainieren — das ist der Fehler, der live zuletzt Fänge gekostet hat.

**Belege.** Commit 58c70ae (Vorhersage, Rand-Maske); Gewichte `hexa_percept_v11*_s0.pt` im Share; Zeilen in
`results/hexa_percept.jsonl`.

## 2026-12-08 — HexaPush: Sim-Zwillinge — die Simulation liest dieselbe Szene ~10 cm näher als die Wirklichkeit

**Frage.** Wo genau weicht die Simulation von den echten Bildern ab? Anlass: Encoder mit Echt-Training werden in der
Sim schlechter, ProveNets Sim-Prüfung widerspricht den Live-Heimwegen; der Nutzer möchte die Simulation so
realistisch, dass sie als Filter nützlich bleibt.

**Vorhersage** (aus „Laufend", vor dem Lauf):

> - **Vorhersage (2026-12-08) — Sim-Zwillinge: wo weicht die Simulation von echten Bildern ab?**
>   `scripts/hexa_sim_twin.py` stellt die Simulation für jedes dritte Live-Bild mit Deckenkamera-Wahrheit
>   (`real_overhead_v4t.npz`, s1–s10 und Scans, 2104 Bilder) auf denselben Zustand (Pose, Dosen, Kopfwinkel) und
>   rendert zwei Zwillinge: `look` (Randomisierung wie im Encoder-Training) und `plain` (ohne Looks). Gemessen wird mit
>   `v8live` (Sim-trainiert + echte Sichtbarkeits-Labels) je Objekt: Trefferquote, Positionsfehler, signierter
>   Peilfehler, auf echt / look / plain.
>   Vorher gesehen: ein Probelauf mit 173 Bildern, Bildvergleich von sechs Tor-A-Scans: das echte Tor A ist ein
>   Schachbrett aus dunkelblauen und weißen Feldern und erscheint deutlich größer und mittiger als im Zwilling
>   (A5-Tafel 21 × 15 cm, Schwarz/Weiß).
>   1. Tor-Positionsfehler von `v8live` auf echten Bildern mindestens doppelt so groß wie auf `look`-Zwillingen
>      (Median über s2–s9).
>   2. Der signierte Peilfehler von Tor A unterscheidet sich zwischen echt und `look` um mindestens 3° (Median):
>      die Zwillinge zeigen einen Geometrie-/Pose-Versatz.
>   3. Rote Dose: Trefferquote echt ≥ `look` − 0.05 (rot ist gut gelernt); Grün / Blau / Gelb: echt mindestens
>      0.15 unter `look`.
>   4. `plain` liegt bei Positionsfehlern näher an `look` als an echt (der Abstand zur Wirklichkeit ist nicht die
>      fehlende Randomisierung, sondern die Geometrie / das Aussehen der Objekte).

**Gemacht.** `scripts/hexa_sim_twin.py` (2128 Bilder, jedes dritte Live-Bild aus s1–s10 und den Scans, je ein `look`-
und ein `plain`-Zwilling, 8 min lokal), `scripts/hexa_sim_twin_eval.py` mit `v8live` und (nach der Vorhersage,
nicht vorhergesagt) `v10`. Bildvergleiche: `results/figures/hexa_twin_goalA.png`, `hexa_twin_goalB.png`,
`hexa_twin_red.png` (Spalten: echt, look, plain, Peripherie echt, Peripherie plain).

**Ergebnis** (`v8live`, Median auf s2–s9, Tore ohne Bildrand-Bilder; signierter Distanzfehler gelesen − wahr):

| Objekt | Treffer echt / look / plain | Positionsfehler echt / look / plain | Distanzfehler echt / look / plain |
|---|---|---|---|
| Rot (982) | 0.89 / 0.95 / 0.99 | 15.1 / 6.9 / 7.9 cm | **+12.8** / −0.5 / −2.2 cm |
| Grün (80) | 0.46 / 0.82 / 0.95 | 21.5 / 10.8 / 10.1 | +0.0 / −0.6 / −4.8 |
| Blau (223) | **0.04** / 0.57 / 0.61 | 23.7 / 16.1 / 8.8 | −9.4 / +7.0 / −4.1 |
| Gelb (221) | **0.12** / 0.76 / 0.98 | 20.0 / 8.6 / 8.4 | −6.4 / −0.9 / +1.2 |
| Tor A (159) | 0.96 / 0.97 / 1.00 | 8.8 / 6.2 / 6.0 | **−6.7** / +0.2 / −2.8 |
| Tor B (985) | 1.00 / 0.99 / 1.00 | 14.5 / 6.4 / 6.0 | **+11.3** / +1.4 / +0.7 |

Peilfehler (signiert) überall klein (Tor A echt +0.5°, look −0.4°; Gelb echt −14.7° bei 12 % Treffern).
`v10` (hat die echten Bilder im Training): echt B +0.2 cm, rot −0.1 cm — aber auf den Zwillingen derselben Szenen
liest er B jetzt **−8.1 cm** (look) / −5.5 (plain) und Blau −13.5 cm: das Echt-Training hat den Abstand um ~8–10 cm
verschoben, und in der Simulation fehlt dieselbe Verschiebung.

Bildvergleich: Tor A ist live ein Schachbrett aus **dunkelblauen** und weißen Feldern und erscheint bei gleicher Pose
deutlich größer als die A5-Tafel der Sim (Schwarz/Weiß); Tor B (Zielscheibe) hat live etwa die Größe der Sim-Tafel,
sitzt im Bild aber anders; die Dose im Schieber steht live tiefer im Bild als im Zwilling.

**Vergleich mit der Vorhersage.** 1 von 4.
1. Tor-Positionsfehler echt ≥ 2 × look — **verfehlt** (B 2.3 ×, A nur 1.4 ×).
2. Peilversatz Tor A echt gegen look ≥ 3° — **verfehlt** (+0.5° gegen −0.4°; der Versatz ist eine Distanz, keine Peilung).
3. Rot echt ≥ look − 0.05, Grün/Blau/Gelb echt ≥ 0.15 darunter — **verfehlt** knapp bei Rot (0.89 gegen 0.95);
   die drei anderen Farben stimmen (−0.36 / −0.53 / −0.64).
4. `plain` näher an `look` als an echt — **getroffen** (alle sechs Objekte).

**Schluss.**
- Die größte Lücke ist **Geometrie, nicht Aussehen**: bei derselben Pose liest der Sim-trainierte Encoder Tor B und die
  rote Dose live ~11–13 cm zu weit, auf den Zwillingen richtig; der echt-trainierte `v10` liest live richtig und in
  der Sim ~8 cm zu nah. Dieselbe Szene ist also in der Sim „näher" als live. Das erklärt den späten B-Umschaltpunkt
  von `v8live` live und, umgekehrt, warum `v10` in ProveNets Sim-Prüfung zu früh umschaltet und schlechter heimkehrt.
- Mögliche Ursachen, die sich mit Messen klären lassen: der Bezugspunkt der Deckenkamera-Pose gegenüber der
  Körpermitte der Sim (ein Versatz entlang der Blickrichtung wirkt genau so), die Kameraposition/-höhe/-neigung am Kopf,
  Objektgrößen. Tor A liest live 7 cm zu **nah** — passt zu einer live größeren Tafel, die einen solchen Versatz
  überdeckt.
- Aussehen zählt für Blau und Gelb (live fast unsichtbar für `v8live`, Zwilling 0.57 / 0.76) und für die Farbe von
  Tor A; die fehlende Randomisierung (`plain`) ist dagegen nicht das Problem.
- Nächster Schritt: Bezugspunkt der Pose, Kamera-Einbaumaß, echte Tor- und Dosengrößen von ProveNet / dem Nutzer
  erfragen, dann die Sim-Geometrie anpassen und die Zwillinge neu rendern — Ziel: `v8live` liest echt und Zwilling
  gleich (Distanzfehler-Differenz < 3 cm). Erst dann ist die Sim ein brauchbarer Filter für echt-trainierte Encoder.

**Belege.** Commit 4d3a4df (Vorhersage, Zwillings-Skript); `sim_twin_v1.npz` im Share `data/hexapush`; Bilder unter
`results/figures/hexa_twin_*.png`.

## 2026-12-09 — HexaPush: Encoder `v12a` / `v12b` (Echt-Gewicht 0.3)

**Frage.** Bleibt die Sim-Leistung erhalten, wenn die echten Bilder nur mit Gewicht 0.3 statt 1.0 eingehen, und hält
dabei der Gewinn beim B-Umschaltpunkt? Hilft eine längere Trainingszeit (60000 statt 40000 Updates)?

**Vorhersage** (aus „Laufend", vor dem Lauf):

> - **Vorhersage (2026-12-08) — HexaPush-Encoder `v12a` / `v12b`: Sim-Anteil halten (Echt-Gewicht 0.3).**
>   Anlass: `vis_acc` fällt mit dem Echt-Anteil (0.968 `v8live` → 0.944 `v10` → 0.935 `v11`), ProveNets Sim-Prüfung
>   von `v10` auf dem Heimweg brach ein. Daten und Falten wie `v11` (`real_overhead_v4.npz`, Rand-Maske, f1 ohne s1,
>   f2 ohne s5+s6, f3 ohne s7+s8+s9, f4 ohne s2+s3+s4, jeweils mit Licht-Split der Scans), `--ov-n 6`, `--threads 14`.
>   `v12a`: `--ov-w 0.3`, 40000 Updates. `v12b`: `--ov-w 0.3`, 60000 Updates. Vergleich mit `v11` (Echt-Gewicht 1.0)
>   und `v8live` auf denselben Gruppen; Werte von `v11` stehen im Eintrag davor.
>   1. Sim `vis_acc` aller acht Falten ≥ 0.948; `v12b` im Mittel ≥ `v12a`.
>   2. Umschaltpunkt B: im Mittel der vier Gruppen näher an 0.90 als `v8live` (Mittel 0.80), aber weniger weit als
>      `v11` (Mittel 0.92): Mittel zwischen 0.83 und 0.91 bei beiden Varianten; keine Gruppe über 0.95.
>   3. Peilung B und A: keine Gruppe über 6°.
>   4. `B_fa_core` ≤ 0.06 in allen Gruppen.
>   5. Der Abstandsfehler bei 0.75–1.05 m liegt in allen Gruppen zwischen −6 und +6 cm (`v11` f4: −10.9).
>   Entscheidung: Die bessere Variante wird Endmodell (auf allem) und Kandidat für ProveNets Sim-Prüfung, wenn 1–4 halten.

**Gemacht.** Acht Jobs 20261208-222412 … -222418 (je ~52 min mit 14 Threads, nacheinander), Bewertung
`hexa_overhead_eval.py --data real_overhead_v4.npz --pn`, jede Falte auf ihrer ausgelassenen Gruppe und dem
ausgelassenen Licht der Scans. Zwischen Vorhersage und Auswertung gesehen: nur die Sim-Zwillings-Studie (Eintrag davor).

**Ergebnis** (Falte auf ihrer ausgelassenen Gruppe; `v8live` / `v11` / `v12a` / `v12b`):

| Gruppe | Umschaltpunkt B (Soll 0.90) | B-Fehler 0.75–1.05 m (cm) | Peilung B (°) | Peilung A (°) | `B_fa_core` |
|---|---|---|---|---|---|
| s1, f1 | 0.75 / 0.88 / 0.79 / 0.80 | +4.8 / −4.6 / +1.3 / −1.8 | 3.2 / 4.6 / 2.2 / 3.9 | 4.9 / 5.3 / 4.0 / 5.5 | 0.029 / 0.021 / 0.012 / 0.021 |
| s5+s6, f2 | 0.72 / 0.94 / 0.94 / 1.01 | +4.9 / −4.9 / −4.3 / −5.9 | 3.3 / 2.8 / 3.5 / 1.9 | 3.2 / 3.9 / 3.9 / 3.4 | 0.010 / 0.006 / 0.006 / 0.006 |
| s7+s8+s9, f3 | 0.89 / 0.88 / 0.89 / 0.89 | +1.0 / +2.4 / +1.8 / +0.2 | 3.3 / 1.8 / 2.7 / 2.8 | 3.1 / 4.0 / 3.2 / 3.0 | 0.012 / 0.033 / 0.035 / 0.031 |
| s2+s3+s4, f4 | 0.85 / 0.98 / 0.90 / 1.08 | −0.3 / −10.9 / −8.0 / −6.7 | 4.9 / 2.9 / 3.6 / 3.1 | 2.9 / 4.2 / 4.2 / 4.6 | 0.055 / 0.017 / 0.023 / 0.009 |
| Mittel | 0.80 / 0.92 / 0.88 / 0.95 | | | | |

Sim `vis_acc`: `v12a` 0.967 / 0.969 / 0.969 / 0.969 (wieder auf `v8live`-Niveau 0.968; `v11` 0.932–0.939);
`v12b` 0.939 / 0.958 / 0.959 / 0.965. Prüf-Scans (anderes Licht), Peilung B `v8live` / `v12a` / `v12b`: Tag 7.1 /
5.6, 7.9 / 4.7, 6.4; Lampe 5.2 / 5.9, 11.2 / 7.1, 4.0; B-Treffer Tag 0.85 / 0.80, 0.75 / 0.78, 0.82.

**Vergleich mit der Vorhersage.** 2 von 5.
1. `vis_acc` aller acht ≥ 0.948, `v12b` ≥ `v12a` — **verfehlt**: `v12a` hält (0.967–0.969), `v12b` ist schlechter
   (f1 0.939), nicht besser.
2. Umschaltpunkt-Mittel 0.83–0.91 bei beiden, keine Gruppe über 0.95 — **verfehlt**: `v12a` hält (Mittel 0.88,
   höchstens 0.94), `v12b` schießt hinaus (Mittel 0.95; 1.01 und 1.08).
3. Peilung B und A nirgends über 6° — **getroffen** (höchstens 5.5°).
4. `B_fa_core` ≤ 0.06 — **getroffen** (0.006–0.035).
5. B-Fehler 0.75–1.05 m in ±6 cm — **verfehlt**: f4 liest B bei beiden 7–8 cm zu nah (`v12a` −8.0, `v12b` −6.7).

**Schluss.**
- Echt-Gewicht 0.3 bei 40000 Updates hält die Sim-Leistung vollständig (0.969 statt 0.935) und behält trotzdem den
  größten Teil des B-Gewinns (Mittel 0.88 statt 0.80); die Peilung ist so gut wie bei `v11`.
- Länger trainieren (`v12b`) schadet: weniger Sim-Leistung und ein B-Umschaltpunkt, der über 0.90 hinausschießt.
  Mehr Updates passen das Netz offenbar stärker an die wenigen echten Bilder an — trotz des kleinen Gewichts.
- Der verbleibende Fehler ist s2+s3+s4 (f4): B wird dort 8 cm zu nah gelesen, s1 dagegen noch etwas zu weit (0.79).
  Das passt zur Geometrie-Lücke der Sim-Zwillinge; mit gleicher Geometrie in Sim und echt sollte sich das ausgleichen.
- Prüf-Scans bleiben uneinheitlich (Lampe f4 11.2°); die Scans sind wenige Bilder in einem anderen Aufbau.
- Nach meiner Regel (1–4 für die Variante) ist `v12a` Kandidat: Endmodell `v12a` auf allem läuft (Job
  20261209-063411), danach geht es an ProveNet zur Sim- und Live-Prüfung.

**Belege.** Commit 8fcd8be (Vorhersage); Gewichte `hexa_percept_v12{a,b}_f{1..4}_s0.pt` im Share `data/hexapush`;
Zeilen in `results/hexa_percept.jsonl`.

## 2026-12-09 — HexaPush: `sim_s1_v6` — gemessene Kamera; die Live-Lücke ist nicht (nur) Geometrie

**Frage.** Erklärt die Kamera-Geometrie (Lage, Höhe, Schwenkachse, Neigung, Bildwinkel), warum `v8live` dieselbe
Szene live ~10 cm weiter liest als im Sim-Zwilling?

**Vorhersage** (aus „Laufend", vor dem Lauf):

> - **Vorhersage (2026-12-09) — HexaPush `sim_s1_v6`: gemessene Kamera-Geometrie, Neigung an den Sim-Zwillingen gefittet.**
>   Anlass: Sim-Zwillinge (Eintrag 2026-12-08): `v8live` liest live Tor B +11.3 cm und Rot +12.8 cm zu weit, auf den
>   Zwillingen ≈ 0; A live −6.7 cm. Maße vom Nutzer (2026-12-09): Linse 4.5 cm vor der Mitte der Rumpf-Marker (Sim 3.5),
>   14 cm über dem Tisch (Sim 13), Schwenkachse 3.5 cm hinter der Linse auf Linsenhöhe (Sim: Kamera dreht auf der
>   Stelle), Tor-Tafeln an der Tischkante (wie Sim), A5 weiß mit schwarzen Markierungen, Dosen 11 cm hoch, 7.2 cm
>   Durchmesser (Sim 7.5, bleibt). `sim_s1_v6` = `v5` plus diese Kamera (Lage, Höhe, Schwenkachse); Neigung und
>   Bildwinkel bleiben zunächst (−4.5°, 41°). Zwillinge „plain" ohne Zittern von Neigung, Bildwinkel und Höhe, jedes
>   3. Bild; Messgerät `v8live` (Differenz echt − Zwilling im Distanzfehler, Serien wie im Zwillings-Eintrag).
>   Vorher überschlagen (ein Strahl auf den Fuß von B bei 0.9 m, nur Höhe und Neigung): die gemessene Höhe allein lässt
>   den Zwilling näher lesen (Lücke wächst um ~7 cm); dass echt B als 1.01 m gelesen wird, passt zu einer echten Neigung
>   von etwa −6°.
>   1. `v6` mit −4.5°: Lücke für B wird größer, ≥ +15 cm (`v5` ohne Zittern als Bezug mitgerechnet).
>   2. Neigungs-Scan (−8° … −3° in 1°-Schritten, Bildwinkel 41°): die beste Neigung für B liegt zwischen −7.5° und −5.0°.
>   3. Mit einer gemeinsamen besten Neigung liegen die Lücken für B und Rot beide innerhalb ±3 cm.
>   4. Tor A bleibt daneben: Lücke ≤ −4 cm (die Geometrie erklärt A nicht; eher das Aussehen der echten Tafel).
>   5. Blau und Gelb: Trefferquote im Zwilling bleibt ≥ 0.3 über live (Farbe, nicht Geometrie).
>   Entscheidung: Hält 3, bekommt `sim_s1_v6` die gefittete Neigung als Standard-Montage; dann neue Sim-Daten in `v6`
>   und ein Encoder nur aus Sim, um zu sehen, ob die Live-Lücke ohne echtes Training schrumpft. Farben von Dosen, Tisch,
>   Bande und Hintergrund aus den Roboterbildern übernehmen (Vorschlag Nutzer) ist der nächste Schritt danach.

**Gemacht.** HexaPush a2f8793: `SimConfig(spec="sim_s1_v6")` = `v5` + `GEOMETRY_V6` (Linse x 0.045, z 0.14, Schwenkachse
x 0.010, die Linse kreist beim Schwenken); Standard bleibt `v5`, Sim-Tests grün. `hexa_sim_twin.py --scan` rendert
„plain"-Zwillinge ohne Zittern je Variante spec:Neigung:Bildwinkel (`sim_twin_v6scan.npz` jedes 3. Bild, 2128;
`sim_twin_v6fovy.npz`; `sim_twin_v6grid.npz` jedes 6. Bild, Neigung −6 … −9 × Bildwinkel 47 … 60). Messgerät 1:
`v8live`, Distanzfehler echt gegen Zwilling (`hexa_sim_twin_eval.py`). Messgerät 2 (ohne Vorhersage, nachgeschoben,
weil 1 nicht trug): Korrelation der Kantenbilder (Grauwert-Gradient, je Bild normiert) echt gegen Zwilling, Fovea und
Peripherie, Läufe ohne Scans.

**Ergebnis.** Distanzfehler von `v8live` (cm, Median, gelesen − wahr; live: B +11.3, Rot +12.8, A −6.7):

| Zwilling | B | Rot | A |
|---|---|---|---|
| `v5` −4.5° / 41° | +0.9 | −1.4 | −2.3 |
| `v6` −3° / −4.5° / −6° / −8° (41°) | −5.2 / −5.1 / +1.1 / +4.7 | −8.7 / −3.5 / −1.4 / −0.5 | −8.1 / −5.2 / −2.6 / +0.9 |
| `v6` −6°, Bildwinkel 38 / 44 / 47 / 50 / 53° | −5.0 / +3.8 / +6.4 / +9.5 / +11.8 | −3.6 / +0.5 / +3.8 / +2.9 / +4.6 | −7.1 / +1.5 / +4.4 / +6.5 / +10.2 |

Die Neigung verschiebt die Lesung nur um ~2 cm je Grad (der Encoder hat mit ±2° Neigungszittern gelernt, sie
weitgehend zu übergehen). Ein größerer Bildwinkel lässt alles weiter wirken, aber kein Wert passt für alle: B will
~53°, Rot mehr, A weniger als 38°. Das echte Fehlerbild ist anders gebaut: Steigung gelesen gegen wahr live / Zwilling
(−6°/41°) für die Peilung im Bild Rot 0.43 / 0.97, B 0.70 / 0.90; für den Abstand B 0.75 (+0.27 m Achsenabschnitt) /
1.02 — live zieht die Lesung zur Mitte (nahe B +12 cm, bei 1 m +2 cm), wie bei Bildern außerhalb der Trainingsverteilung.
Kantenkorrelation (Fovea / Peripherie): `v5` 0.178 / 0.351; `v6` −4.5° 0.141 / 0.272; −6° 0.183 / 0.354; −7° 0.209 /
0.399; −8° 0.208 / 0.419 (alle 41°); bestes Gitterfeld −8°/50° 0.237 / 0.429, −7°/50° 0.234 / 0.422; über 53°
fällt sie wieder. Blau / Gelb im Zwilling 0.6–1.0 erkannt, live 0.04 / 0.12.

**Vergleich mit der Vorhersage.** 3 von 5.
1. `v6` mit −4.5° vergrößert die B-Lücke auf ≥ +15 cm — **getroffen** (+11.3 − (−5.1) = +16.4).
2. Beste Neigung für B zwischen −7.5° und −5.0° — **verfehlt**: die Lücke schrumpft bis zum Rand des Scans (−8°:
   noch +6.6 cm); kein Minimum im Bereich. (Das Bild-Messgerät 2 findet −7° … −8°, aber das war nicht die Vorhersage.)
3. B und Rot mit einer Neigung beide in ±3 cm — **verfehlt**.
4. A bleibt ≤ −4 cm daneben — **getroffen** (−7° −5.6, −8° −7.6).
5. Blau / Gelb im Zwilling ≥ 0.3 über live — **getroffen**.

**Schluss.**
- Die Live-Lücke des Encoders ist keine reine Geometrie: Neigung und Bildwinkel verschieben sie, erzeugen aber nicht
  das echte Muster (Zug zur Mitte, objektabhängig). Der größere Teil ist Aussehen (Farben, Licht, Hintergrund) — dazu
  passen Blau und Gelb, die live fast nie erkannt werden.
- Die Geometrie selbst war trotzdem falsch: Die Kantenbilder passen mit den gemessenen Maßen und −7° … −8° Neigung
  klar besser als mit `v5` (Peripherie 0.42 gegen 0.35). `sim_s1_v6` bekommt −7.5° als Montage-Neigung.
- Der Bildwinkel bleibt offen: Die Kanten mögen ~50° vertikal, das ginge mit der Pi-Kamera v1 und normalem Objektiv
  (voll ~53.5° × 41.4°, 4:3) nicht. ProveNet liest den Sensormodus / Bildausschnitt am Pi aus (Nutzer-Freigabe in
  ProveNets Sitzung); bis dahin bleibt 41°.
- Nächste Schritte: Farben von Dosen, Tisch, Bande und Hintergrund aus den Roboterbildern übernehmen (Vorschlag
  Nutzer), dann Sim-Daten in `v6` und ein Encoder nur aus Sim; Prüfstein ist, ob die Live-Lücke ohne echtes Training
  schrumpft.

**Belege.** Commits 5e3e05b (Vorhersage), HexaPush a2f8793 (`sim_s1_v6`); `sim_twin_v6scan.npz`, `sim_twin_v6fovy.npz`,
`sim_twin_v6grid.npz` im Share `data/hexapush`; `scripts/hexa_sim_twin.py --scan`, `scripts/hexa_sim_twin_eval.py`.

## 2026-12-09 — HexaPush: Encoder `v13` mit gelerntem Schieber-Kopf; Korrektur der Sim-Zahlen von `v12a`

**Frage.** Erkennt ein eigener gelernter Kopf „Zieldose im Schieber" die Dose auch bei Kopf unten und an der Bande,
wo ProveNets Pixel-Regel blind war, ohne Tor B und die Sim-Leistung zu verschlechtern?

**Vorhersage** (aus „Laufend", vor dem Lauf):

> - **Vorhersage (2026-12-09) — HexaPush-Encoder `v13`: gelernter Schieber-Kopf („Zieldose im Schieber“).**
>   Anlass: live mit `v12a` (s14, 1796803287) lag die rote Dose 41 Schritte im Schieber, ProveNets Fang-Bit feuerte nur
>   7-mal. Vorher geprüft (ACC an ProveNet): dieses Bit ist ProveNets Pixel-Regel (Sicherheitsbit 2, feste Tasche
>   `periph[:,13:16,2:14]`), nicht der Encoder; bei Kopf unten (tilt −10) fast blind. Neu: ein eigener Kopf (4 Logits,
>   Dose k im Schieber) auf dem Latent, getrennt im Checkpoint (`cip_head`, Schwelle 0.5); Labels Sim
>   `gt_can_in_pusher` und Überkopf-Orakel `gt_can_in_pusher` (`real_overhead_v5.npz`: s1–s15 ohne s11, neu s12–s15,
>   Felder `cip`, `cip_m`, `safety`), Bilder mit Kopf unten ×4. Sonst `v12a`-Rezept (`--ov-w 0.3`, `--ov-n 6`, 40000
>   Updates, `--cip-w 1 --cip-down-w 4`). Falten: f1 ohne s13 + Scans Lampe (Kopf unten an der Bande), f2 ohne s10+s14
>   + Scans Tag (Kopf unten, Tischmitte), f3 ohne s2+s3+s4 + Scans Lampe, f4 ohne s5+s6 + Scans Tag; Endmodell auf allem.
>   Bewertung `hexa_overhead_eval.py --cip` und `--pn` auf der ausgelassenen Gruppe.
>   Vorher gesehen (Trefferquote auf Bildern mit Zieldose im Schieber, Pixel-Regel / code v0 „sichtbar und Abstand 0“
>   von `v12a` bzw. der passenden `v12a`-Falte): s13 Kopf unten 0.00 / 0.33, Bande 0.00 / 0.47; s10+s14 Kopf unten
>   0.14 / 0.37, Bande 0.07 / 0.32; s2+s3+s4 Kopf oben 0.58 / 0.98 (Fehlalarm 0.009 / 0.19); s5+s6 Kopf oben 0.92 /
>   0.82 (Fehlalarm 0.010 / 0.11).
>   1. Kopf unten: Trefferquote des Kopfs ≥ 0.70 auf s13 (f1) und auf s10+s14 (f2).
>   2. An der Bande: ≥ 0.60 auf s13 und s10+s14.
>   3. Fehlalarm des Kopfs ≤ 0.03 in allen vier ausgelassenen Gruppen.
>   4. Kopf oben: Trefferquote ≥ Pixel-Regel − 0.05 auf s2+s3+s4 (0.58) und s5+s6 (0.92).
>   5. Tor B unverändert: Umschaltpunkt auf s2+s3+s4 (f3) und s5+s6 (f4) innerhalb ±0.03 von `v12a` (0.90 / 0.94),
>      Peilung A und B ≤ 6°, `B_fa_core` ≤ 0.06.
>   6. Sim: `vis_acc` ≥ 0.96 in allen Falten; Trefferquote des Kopfs auf Sim-Testbildern ≥ 0.90 bei Fehlalarm ≤ 0.02.
>   Entscheidung: Halten 1, 3 und 5, geht das Endmodell `v13` an ProveNet (Op `hexa_cip`, live nur in der
>   Fang-Abstimmung zusätzlich zur Pixel-Regel; Nutzer 2026-12-09 über ProveNet).

**Gemacht.** Fünf Jobs 20261209-113812 … -113815 (`v13_f1` … `v13_f4`, Endmodell `v13`), Bewertung
`hexa_overhead_eval.py --data real_overhead_v5.npz --cip` und `--pn` je Falte auf ihrer ausgelassenen Gruppe. Zwischen
Vorhersage und Auswertung gesehen: ProveNets neue Pixel-Regel `safety_v2.3` (HexaPush 725dbae, Tasche wandert mit dem
Kopfwinkel; ProveNet meldet Kopf unten 10 % → 66 %); sie ist als zusätzlicher Vergleich `pix23` eingerechnet (je Bild
ohne Zustands-Tracker neu berechnet), die Vorhersage bezog sich auf die live geloggte Regel `v2.2`.

**Ergebnis** (Trefferquote auf Bildern mit Zieldose im Schieber; Kopf = `v13`-Falte bei Schwelle 0.5; n in Klammern):

| Gruppe | Kopf unten: Pixel v2.2 / v2.3 / Kopf | Bande: v2.2 / v2.3 / Kopf | Kopf oben: v2.2 / v2.3 / Kopf | Fehlalarm v2.3 / Kopf |
|---|---|---|---|---|
| s13 (f1) | 0.00 / 0.59 / 0.59 (88) | 0.00 / 0.72 / 0.85 (78) | 0.00 / 0.59 / 0.81 (54) | 0.00 / 0.08 (50) |
| s10+s14 (f2) | 0.14 / 0.80 / 0.83 (65) | 0.07 / 0.73 / 0.76 (41) | 0.00 / 0.00 / 0.64 (11) | 0.005 / 0.016 (182) |
| s2+s3+s4 (f3) | 0.67 / 0.67 / 0.50 (6) | – | 0.58 / 0.58 / 0.92 (50) | 0.010 / 0.002 (1539) |
| s5+s6 (f4) | – | – | 0.92 / 0.92 / 0.94 (316) | 0.010 / 0.001 (681) |

Kopf ODER Pixel v2.3: Kopf unten s13 0.72, s10+s14 0.94; Fehlalarm 0.01–0.02, s13 0.08 (4 von 50 Bildern). Endmodell
`v13` auf s12+s15 (gesehen): Kopf oben 0.93, Pixel v2.2 0.34. Tor B (Falte / passende `v12a`-Falte): Umschaltpunkt
s2+s3+s4 0.98 / 0.90 (B-Fehler 0.75–1.05 m −16.2 / −8.0 cm), s5+s6 0.86 / 0.94; Peilung A 3.3–5.3°, B 0.2–4.5°;
`B_fa_core` 0.000–0.017. Sim (ausgelassene Episoden): `vis_acc` 0.953–0.955; Kopf auf Sim-Testbildern Trefferquote
0.60 (Kopf unten 0.41), Fehlalarm 0.001.

**Vergleich mit der Vorhersage.** 2 von 6.
1. Kopf unten ≥ 0.70 auf s13 und s10+s14 — **verfehlt** (s13 0.59; s10+s14 0.83).
2. Bande ≥ 0.60 — **getroffen** (0.85 / 0.76).
3. Fehlalarm ≤ 0.03 überall — **verfehlt** (s13 0.08; sonst 0.001–0.016).
4. Kopf oben ≥ Pixel − 0.05 — **getroffen** (0.92 gegen 0.58, 0.94 gegen 0.92).
5. Tor B innerhalb ±0.03 von `v12a` — **verfehlt** (0.98 gegen 0.90, 0.86 gegen 0.94).
6. Sim `vis_acc` ≥ 0.96 und Kopf in der Sim ≥ 0.90 — **verfehlt** (0.953–0.955; 0.60).

**Korrektur zu `v12a` / `v12b` (Eintrag davor).** Dort stehen als Sim-`vis_acc` die Werte der Trainings-Episoden
(`check_train`), nicht der ausgelassenen (`check`). Richtig: `v12a` 0.953 / 0.954 / 0.956 / 0.954, Endmodell 0.9545
(nicht 0.967–0.969 und 0.9695); `v12b` 0.939 / 0.949 / 0.949 / 0.952. `v8live` 0.968, `v10` 0.943–0.948, `v11`
0.932–0.939 waren richtig. Damit gilt: Echt-Gewicht 0.3 holt die Sim-Leistung nur zum Teil zurück (0.935 → 0.954),
nicht ganz; Punkt 1 jener Vorhersage bleibt verfehlt (`v12b` f1 0.939), Trefferzahl dort unverändert 2 von 5.
ProveNets Sim-Prüfung von `v12a` (Heimweg leicht schlechter als `v8live`, kein Einbruch) passt dazu.

**Schluss.**
- Der gelernte Kopf sieht die Dose im Schieber dort, wo die alte Pixel-Regel blind war, und ist bei Kopf oben klar
  besser als sie. Gegen die neue Regel `v2.3` ist er bei Kopf unten gleich auf, an der Bande und bei Kopf oben besser;
  beide zusammen (ODER) geben die besten Quoten (Kopf unten 0.72 / 0.94).
- Fehlalarme des Kopfs bleiben bis auf s13 klein; s13 hat nur 50 Bilder ohne Dose im Schieber (4 Fehlalarme, meist
  Dose dicht am Schieber), live mildert die Abstimmung über ein Fenster (3 aus 8) das.
- Tor B wackelt von Lauf zu Lauf um ±0.05–0.08 m im Umschaltpunkt (`v11` / `v12a` / `v13` auf denselben Gruppen); der
  Kopf ist nicht nachweislich die Ursache, aber `v13` als Ganzes ersetzt `v12a` nach meiner Regel nicht.
- Nach meiner Regel (1, 3, 5) ist `v13` kein Kandidat als Encoder. Der Server kann jetzt den Kopf von `v13` neben
  `v12a` laden (`hexa_load` mit `cip_encoder`), der Code bleibt bei `v12a`; ob die ODER-Abstimmung live getestet wird,
  entscheiden ProveNet und der Nutzer.

**Belege.** Commit 42bd0e6 (Vorhersage, Kopf, Server-Op, Export, Bewertung); Gewichte `hexa_percept_v13*_s0.pt` im
Share; Zeilen in `results/hexa_percept.jsonl`.

## 2026-12-09 — HexaPush: Encoder nur aus Sim, `sim_s1_v6` (gemessene Kamera und Farben) gegen `v5`

**Frage.** Macht die gemessene Kamera (Maßband, Neigung −7.5°, Bildwinkel 41°) und die aus echten Bildern gemessene
Farbe von Tisch, Bande und Tafel-Weiß einen Encoder, der nie ein echtes Bild gesehen hat, live besser?

> - **Vorhersage (2026-12-09) — HexaPush: Encoder nur aus Sim, `sim_s1_v6` (gemessene Kamera und Farben) gegen `v5`.**
> `sim_s1_v6` (HexaPush dcbf5a2): Kamera nach Maßband (Linse 4.5 cm vor Markermitte, 14 cm hoch, Schwenkachse), Neigung
> −7.5° (Kantenfit), Bildwinkel 41° (von ProveNet am Pi bestätigt: Sensormodus 640×480 aus 2560×1920, 4:3, ≈ 40.9° ×
> 52.9°), Farben von Tisch, Bande und Tafel-Weiß aus den echten Bildern (`scripts/hexa_real_colors.py`; nach der
> Änderung echt / Zwilling je Kanal 0.90–1.10 statt 0.73–0.95). Daten wie `s1_rim_*_v5` (gleiche Seeds, `--can-look
> --real-look`): `s1_v6_babble` (10 000 × 40 Schritte) und `s1_v6_expert` (6000 × 80). Zwei Encoder ohne jedes echte
> Bild, sonst wie `v12a` (40 000 Updates, Schieber-Kopf `--cip-w 1`): `e5sim` auf `s1_rim_*_v5`, `e6sim` auf
> `s1_v6_*`. Bewertung auf allen Live-Bildern mit Überkopf-Wahrheit (`real_overhead_v5.npz`, Läufe s1–s15 ohne s11,
> zusammen; alles ungesehen) und auf dem Sim-Test der eigenen Version.
> 1. B-Umschaltpunkt (Bild für Bild): `e6sim` näher an 0.90 als `e5sim`.
> 2. B-Abstandsfehler bei 0.75–1.05 m: |`e6sim`| ≤ halb so groß wie |`e5sim`|.
> 3. Peilung A und B: `e6sim` ≤ `e5sim` + 0.5°.
> 4. `B_fa_core`: `e6sim` ≤ `e5sim` + 0.02.
> 5. Sim-Test der eigenen Version: `vis_acc` beider ≥ 0.96.
> 6. Blau und Gelb live (Trefferquote, sichtbar): beide < 0.3 (die Dosenfarben sind nicht geändert).
> Entscheidung: Halten 1 und 2, trainieren die nächsten Encoder auf `sim_s1_v6`-Daten (plus echte Bilder mit
> Gewicht 0.3); sonst bleibt `v5` die Sim-Basis.

**Gemacht.** Daten-Jobs 20261209-180357 (`s1_v6_babble`) und -180358 (`s1_v6_expert`, HexaPush dcbf5a2), Encoder-Jobs
20261209-180416 (`e6sim`) und -180417 (`e5sim`), je 40 000 Updates, `--cip-w 1`, kein echtes Bild. Bewertung
`scripts/hexa_overhead_eval.py e5sim e6sim --data real_overhead_v5.npz` auf s1–s15 ohne s11 zusammen (`--pn`, Standard,
`--cip`); Sim-Test `check.vis_acc` aus runs.jsonl.

**Ergebnis** (live, 14 Reihen zusammen; `e5sim` / `e6sim`):

| Größe | `e5sim` | `e6sim` |
|---|---|---|
| B-Umschaltpunkt Bild für Bild (Ziel 0.90; Anteil richtig) | 0.85 (0.70) | 0.84 (0.75) |
| B-Abstandsfehler 0.75–1.05 m | +3.3 cm | +1.0 cm |
| B-Abstandsfehler 0.4–0.6 m | +7.5 cm | +3.3 cm |
| Peilung A / B | 3.8° / 2.9° | 3.8° / 3.2° |
| `B_fa_core` | 0.122 | 0.052 |
| A0.40 Bild für Bild | 0.40 | 0.44 |
| Rot: Trefferquote / Fehlalarm / Lagefehler | 0.85 / 0.06 / 8.9 cm | 0.83 / 0.01 / 8.2 cm |
| Grün | 0.50 / 0.14 / 19.9 cm | 0.77 / 0.16 / 14.7 cm |
| **Blau** | **0.03** / 0.03 / 20.4 cm | **0.85** / 0.06 / 8.8 cm |
| Gelb | 0.13 / 0.03 / 16.7 cm | 0.27 / 0.02 / 10.2 cm |
| Schieber-Kopf live, Zieldose: Kopf oben / unten / Rand / Fehlalarm | 0.74 / 0.18 / 0.28 / 0.002 | 0.71 / 0.30 / 0.37 / 0.002 |
| Sim-Test der eigenen Version `vis_acc` | 0.9696 | 0.9705 |
| Sim-Test Schieber-Kopf (alle / Kopf unten) | 0.68 / 0.56 | 0.53 / 0.33 |

**Vergleich mit der Vorhersage.** 4 von 6.
1. Umschaltpunkt näher an 0.90: **nein** (0.84 gegen 0.85; der Unterschied liegt in der Gitterweite und unter dem
   bekannten Wackeln von ±0.05 m zwischen Läufen; der Anteil im richtigen Fach steigt 0.70 → 0.75).
2. Abstandsfehler halbiert: **ja** (+1.0 gegen +3.3 cm).
3. Peilung ≤ +0.5°: **ja** (A gleich, B +0.3°).
4. `B_fa_core`: **ja** (0.052 gegen 0.122).
5. Sim-Test ≥ 0.96: **ja** (beide 0.97).
6. Blau und Gelb < 0.3: **nein** — Blau springt mit `e6sim` auf 0.85 (Gelb 0.27 bleibt darunter), obwohl die
   Dosenfarben nicht geändert sind.

**Schluss.**
- Nach meiner Entscheidungsregel (1 und 2) bleibt `v5` die Sim-Basis; Punkt 1 fällt um 0.01. Die Regel war zu eng
  gewählt: Fast alles andere spricht für `v6` — Abstand von B im Mittel- und Nahbereich halbiert, Tor-B-Fehlalarm im
  Kern halbiert, Lagefehler der Dosen 8–15 statt 9–20 cm, Blau zum ersten Mal überhaupt gesehen, ohne ein echtes Bild.
  Das ändere ich nicht nachträglich, sondern prüfe `v6` mit eigener Vorhersage im Rezept mit echten Bildern (Block C).
- Warum Blau sichtbar wird, ist nicht geklärt; die Dose selbst ist gleich geblieben. Naheliegend ist der Kontrast zum
  jetzt helleren, gelblicheren Tisch und zur Bande (die echte „blaue“ Dose ist türkis), das ist aber nicht getestet.
- Der Schieber-Kopf wird im Sim-Test von `v6` schlechter (0.53 gegen 0.68), live mit Kopf unten besser (0.30 gegen
  0.18); beide sind ohne echte Bilder weit unter `v13` (0.59–0.83).

**Belege.** Jobs oben; Gewichte `hexa_percept_e5sim_s0.pt`, `hexa_percept_e6sim_s0.pt` im Share; Vorhersage 060611b.

## 2026-12-10 — HexaPush: Datenblock C (echte Läufe Ziel grün / blau / gelb) — Lernkurve `v14`

**Frage.** Lernt der Encoder aus 11 echten Läufen mit Ziel grün / blau / gelb die echten Dosenfarben und den
Schieber-Kopf für diese Farben, und wie steil ist die Lernkurve (reichen 11 Läufe)?

> - **Vorhersage (2026-12-09) — HexaPush: Datenblock C (echte Läufe mit Ziel grün / blau / gelb) für Dosenfarben und
> Schieber-Kopf; reichen 11 Läufe?** Export `real_overhead_v6.npz` = v5 plus s16 (task0, `v12a`), s18 (je ein Lauf
> rot / gelb / grün / blau, `v12a` + Kopf `v13`), s19 (task0 ×3 mit Farb-Gate), s20 = Block C (11 Läufe: grün 4,
> blau 3, gelb 4). Block C in zwei Hälften geteilt, je mit Ziel-im-Schieber-Läufen: C_A = 2812, 4787, 2943, 4519,
> 5195, 2683; C_B = 3153, 5332, 4918, 3037, 4655 (Stempel 179684xxxx gekürzt). Rezept wie `v13` (Sim `s1_rim_*_v5`,
> `--ov-w 0.3 --cip-w 1 --cip-down-w 4`), dazu s16 + s19: `v14_fA` lernt C_B (testet C_A), `v14_fB` lernt C_A
> (testet C_B); Viertel `v14_qA` / `v14_qB` lernen nur je 3 Läufe der anderen Hälfte (3153, 3037, 5332 / 2812,
> 2943, 5195); s18 ist überall Test. Grundlinie `v13` (kein Bild aus s16–s20). Endmodell `v14` lernt alles.
> Vorher gesehen: s18 (`v12a` liest Grün als Gelb, Blau fast nie gesehen) und ProveNets Meldung, dass der `v13`-Kopf
> in Block C für die Zieldose ~0 meldet und die Pixel-Regel v2.4 Gelb 0/32 trifft.
> 1. Blau sichtbar (Trefferquote, Test-Hälften + s18 zusammen): `v13` ≤ 0.2, Halb-Falten ≥ 0.6.
> 2. Gelb-Fehlalarm (Gelb nicht im Bild, als gesehen gelesen): Halb-Falten ≤ 0.10 und ≤ halb so viel wie `v13`.
> 3. Kopf, Zieldose grün / blau / gelb im Schieber (Test, zusammen): `v13` ≤ 0.1, Halb-Falten ≥ 0.6; Fehlalarm ≤ 0.03.
> 4. Rot und Tore leiden nicht: Rot-Trefferquote und Tor-B-Trefferquote auf s18 je ≥ `v13` − 0.05.
> 5. Lernkurve: Von Viertel zu Halb wachsen Blau-Trefferquote oder Kopf-Trefferquote noch um ≥ 0.10.
> Entscheidung: Hält 5, bitte ich ProveNet um weitere ~10 Läufe Block C (die Kurve ist nicht flach); halten 1–4,
> geht `v14` an ProveNet zum Live-Test mit Ziel grün / blau / gelb.
> Nachtrag vor jedem Lauf (noch kein Job gestartet): ProveNet lieferte 10 weitere Läufe (s21: Ziel gelb 5 / blau 5,
> Zieldose im Schieber laut Überkopf gelb 8 / 8 / 6, blau 1 / 2 / 6 Schritte). Die Falten bleiben wie oben (ohne s21);
> s21 ist für alle Falten und `v13` ein zweiter, ganz ungesehener Test, Punkte 1–3 gelten dort ebenso (eigene Zeile).
> Das Endmodell `v14` lernt s21 mit.

**Gemacht.** Export `real_overhead_v6.npz` (s16, s18, s19, s20, s21, s22; 12 118 Bilder). Jobs 20261209-204746 …
-204749 (`v14_fA`, `v14_fB`, `v14_qA`, `v14_qB`), -211928 (`v14`, lernt alles bis s21). Bewertung mit einem Skript im
Notizordner (Zählungen je Falte auf ihrer Test-Menge, dann zusammengezählt; s21 / s22 mit beiden Falten gezählt; Kopf =
Zieldose task // 2 im Schieber, Schwelle 0.5) und `pn` aus `scripts/hexa_overhead_eval.py` auf s18 + s21 + s22.

**Ergebnis** (Test: ungesehene C-Hälfte + s18; Trefferquote, n = Bilder mit Dose sichtbar bzw. Zieldose im Schieber):

| | `v13` | Viertel `q` | Halb `f` | `v14` Endmodell auf s22 (ungesehen) |
|---|---|---|---|---|
| Rot | 0.65 | 0.74 | 0.73 | 0.89 |
| Grün (457) | 0.17 | 0.20 | 0.23 | 0.35 |
| Blau (1008) | 0.57 | 0.82 | 0.80 | 0.95 |
| Gelb (1049) | 0.19 | 0.68 | 0.69 | 0.76 |
| Gelb-Fehlalarm | 0.16 | 0.08 | 0.15 | 0.08 |
| Tor B | 0.88 | 0.97 | 0.95 | 0.98 |
| Kopf grün / blau / gelb (124 / 72 / 26) | 0.01 / 0 / 0 | 0 / 0 / 0 | 0 / 0.03 / 0 | gelb 0.30 (10) |
| Kopf-Fehlalarm | 0 | 0 | 0 | 0 |

s21 (ungesehen von allen Falten): Blau `v13` 0.76 / `f` 0.89, Gelb 0.33 / 0.49, Gelb-Fehlalarm 0.16 / 0.24, Kopf
0 / 0.06 (62). s18: Rot 0.53 → 0.81, Tor B 0.90 → 0.93, Gelb 0.14 → 0.88. Auf den gelernten Läufen trifft der Kopf von
`v14` fast alles (Block C 0.98, s21 0.84): er lernt die Läufe auswendig, nicht die Dose. Tor B auf s18 + s21 + s22:
Abstandsfehler 0.75–1.05 m `v13` −14.7 cm, Falten −4.9 cm, Umschaltpunkt `v13` 1.11, Falten 0.95.

**Vergleich mit der Vorhersage.** 1 von 5.
1. **nein** — die Falten erreichen 0.80 (≥ 0.6), aber `v13` sieht Blau hier schon zu 0.57, nicht ≤ 0.2 (s18 hatte ich
   mit `v12a` gesehen, nicht mit `v13`). Auf s21 ebenso (0.76 / 0.89).
2. **nein** — Gelb-Fehlalarm der Halb-Falten 0.15 (s21 0.24), nicht ≤ 0.10.
3. **nein** — Kopf auf ungesehenen Läufen 0.01 (s21 0.06), nicht ≥ 0.6; `v13` ≤ 0.1 stimmte.
4. **ja** — Rot 0.81 gegen 0.53, Tor B 0.93 gegen 0.90 auf s18.
5. **nein** — Viertel → Halb: Blau 0.82 → 0.80, Kopf 0.00 → 0.01; die Kurve ist ab 3 Läufen flach.

**Schluss.**
- Die Farben lernt der Encoder schon aus wenigen Läufen (Gelb 0.19 → 0.68 mit 3 Läufen), mehr Läufe derselben Art helfen
  bei 5–6 Läufen nicht weiter. Grün bleibt schlecht (0.23), Gelb-Fehlalarme bleiben: die echte grüne Dose wird weiter als
  Gelb gelesen. Das ist eine Verwechslung, keine Datenmenge.
- Der Kopf generalisiert für grün / blau / gelb nicht auf neue Läufe (nur 4–5 Läufe mit Zieldose im Schieber je Farbe,
  wenige Bilder je Lauf); er lernt die Läufe auswendig. Mehr Läufe helfen nach der Kurve allein nicht sicher.
- Nach der Regel (5 hält nicht) bitte ich nicht pauschal um weitere ~10 Läufe; nach der Regel (1–4) geht `v14` nicht an
  ProveNet. Zum Endmodell siehe den nächsten Eintrag (`v14s6`).

**Belege.** Jobs oben; Gewichte `hexa_percept_v14*_s0.pt` im Share; Vorhersage 73d22cd, Nachtrag 4109f38.

## 2026-12-10 — HexaPush: Block-C-Falten auf `sim_s1_v6` (`v14s6`)

**Frage.** Hilft die neue Sim-Basis `sim_s1_v6` auch im Rezept mit echten Bildern?

> - **Vorhersage (2026-12-10) — HexaPush: dieselben Block-C-Falten auf `sim_s1_v6` statt `v5`.** Nach dem Ergebnis
> `e5sim` / `e6sim` (Blau ohne echtes Bild 0.85, B-Fehler und Kern-Fehlalarm halbiert; Regel hielt um 0.01 nicht):
> `v14s6_fA` / `v14s6_fB` = `v14_fA` / `v14_fB`, nur `--data s1_v6_expert,s1_v6_babble`. Test wie dort: ungesehene
> C-Hälfte + s18, dazu s21 und s22 (s22 = 6 Läufe Ziel gelb mit safety_v2.5, 1796847585 … 8273, nachträglich
> exportiert, von keiner Falte gelernt). Gesehen vor der Vorhersage: nur die Zahlen von `e5sim` / `e6sim`.
> 1. Blau sichtbar (Test zusammen): `v14s6`-Falten ≥ `v14`-Falten + 0.05.
> 2. |B-Abstandsfehler 0.75–1.05 m| auf s18 + s21 + s22: `v14s6` ≤ `v14`.
> 3. `B_fa_core` dort: `v14s6` ≤ `v14` + 0.02.
> 4. Schieber-Kopf, Zieldose grün / blau / gelb im Schieber (Test zusammen): `v14s6` ≥ `v14` − 0.05.
> Entscheidung: Halten 1–3, wird das Endmodell auf `sim_s1_v6` trainiert (`v14s6`) und geht statt `v14` an ProveNet.

**Gemacht.** Jobs 20261209-235741 (`v14s6_fA`, `v14s6_fB`), Bewertung wie im Eintrag davor; Tor B auf s18 + s21 + s22
mit beiden Falten zusammen (Median über alle Bilder).

**Ergebnis** (`v14`-Falten / `v14s6`-Falten):
- Test (C-Hälfte + s18): Blau 0.80 / **0.91**, Gelb 0.69 / 0.72, Grün 0.23 / 0.25, Rot 0.73 / 0.81, Gelb-Fehlalarm
  0.15 / 0.13, Tor B 0.95 / 0.92; s21: Blau 0.89 / 0.98, Gelb-Fehlalarm 0.24 / 0.12; s22: Gelb 0.55 / 0.43.
- Kopf (Zieldose im Schieber, ungesehen): 0.01 / **0.25** — nur Blau (0.78 von 72; grün 0, gelb 0); s21 0.06 / 0.10.
  Fehlalarm 0 / 0.
- Tor B auf s18 + s21 + s22: Abstandsfehler 0.75–1.05 m −4.9 / +3.2 cm, `B_fa_core` 0.021 / 0.018, Umschaltpunkt
  Bild für Bild 0.95 / 0.82, Peilung B 3.8–4.0° / 2.4–5.6°.

**Vergleich mit der Vorhersage.** 4 von 4. 1: +0.11. 2: |+3.2| ≤ |−4.9| (je Falte einzeln gleichauf: 7.9 / 1.8 gegen
5.1 / 4.6). 3: 0.018 ≤ 0.041. 4: 0.25 ≥ −0.04.

**Schluss.**
- Nach der Regel wird das Endmodell auf `sim_s1_v6` trainiert (Job 20261210-055638, `v14s6`, lernt alles bis s22) und
  geht statt `v14` an ProveNet.
- Achtung für den Heimweg: Der Umschaltpunkt von Tor B liegt bei den `v14s6`-Falten bei 0.82 (liest B zu weit), bei
  den `v14`-Falten 0.95; der Abstandsfehler hat das Vorzeichen gewechselt. Das prüfe ich am Endmodell vor der Übergabe.
- Der Kopf bleibt für Grün und Gelb blind auf neuen Läufen; das Farb-Gate (Pixel-Bit nur bei Kopf-p ≥ 0.2) bleibt
  nötig und kann für Grün / Gelb nicht greifen, solange der Kopf dort ~0 meldet.

Nachtrag 2026-12-10 (Endmodell, ohne Vorhersage, alles gesehen): `v14s6` (Job 20261210-055638) auf s1–s15: B-Umschaltpunkt 0.89
(`v14` 0.91, `v12a` 0.92), `B_fa_core` 0.001, Peilung B 0.9°; auf s18 + s21 + s22: Umschaltpunkt 0.89 (`v14` 0.88),
Fehler +−0.2 cm; A0.40 Bild für Bild 0.36 / 0.31 (`v14` 0.41 / 0.42). Sim-Test `vis_acc` 0.950 (`v14` 0.956,
`v12a` 0.9545). Der zu frühe Umschaltpunkt der Falten (0.82) zeigt sich am Endmodell nicht; dafür liest es Tor A
später als nah. Übergabe an ProveNet mit Bitte um Sim-Check zuerst.

**Belege.** Jobs oben; Gewichte `hexa_percept_v14s6_f*_s0.pt`; Vorhersage 2ed6502.

## 2026-12-10 — HexaPush: `v14` live (ProveNet d01–d04) und Nachmessung auf diesen Bildern (ohne Vorhersage)

**Frage.** Was leisten `v12a`, `v14` und `v14s6` auf den 22 Live-Läufen, die ProveNet mit `v14` gefahren hat (von keinem
Netz gelernt)?

**Gemacht.** ProveNet (ACC-Notizen 2026-12-10): d01–d03 `v14` + Kopf `v14`, Ziel grün / blau / gelb ohne Gate
(Pixel v2.5), rot mit Gate 0.2; d04 mit Pixel-Zielfarbe v2.6. Export `real_overhead_v7.npz` (v6 + d01–d04, 16 531
Bilder); Zählung wie im `v14`-Eintrag. Kontrolle ohne Vorhersage.

**Ergebnis.**
- Live laut ProveNet: 22 Läufe, d01–d03 12 von 16 richtig gefangen, 3 Fehlfänge (alle Pixel v2.5 ohne Gate bei Ziel
  gelb / grün), 1 verfehlt; d04 mit v2.6 4 richtig, 0 Fehlfänge, eine fremde Dose im Schieber richtig abgewiesen.
  Heimweg Median 8.3 cm (d01 / d02).
- Nachmessung (Trefferquote / Fehlalarm; `v12a` / `v14` / `v14s6`):
  - Rot 0.96 / 0.97 / 0.97.
  - Grün 0.14 / 0.31 / 0.37, Fehlalarm 0.04 / 0.19 / 0.06.
  - Blau 0.40 / 0.78 / 0.85.
  - Gelb 0.27 / 0.47 / 0.62, Fehlalarm 0.05 / 0.11 / 0.14.
  - Schieber-Kopf auf Zieldose im Schieber (121 Bilder): 0 / 0.12 / 0.29, Fehlalarm 0 / 0 / 0.
  - Tor B: Umschaltpunkt 0.92 / 0.92 / 0.80, Abstandsfehler 0.75–1.05 m −0.4 / +0.4 / +8.7 cm,
    `B_fa_core` 0.015 / 0.014 / 0.010.
  - Tor A: Umschaltpunkt 0.38 / 0.37 / 0.37.

**Schluss.**
- `v14` findet Blau und Gelb live deutlich besser als `v12a`, bei gleichem Tor-B-Lesen; das deckt sich mit ProveNets
  Fangquote. Grün bleibt schwach, und `v14` meldet Grün oft, wo keins ist (0.19).
- `v14s6` liest Farben und Kopf noch besser, aber Tor B auf neuen Läufen wieder zu weit (Umschaltpunkt 0.80, +8.7 cm):
  derselbe Fehler wie bei seinen Falten. Am Endmodell auf gesehenen Daten (0.89) war er nicht sichtbar; die Messung
  auf gesehenen Daten hat ihn verdeckt. Tor A ist auf diesen Läufen bei allen drei gleich (0.37–0.38); der frühere
  Unterschied (0.31–0.36 gegen 0.41) zeigt sich hier nicht.
- Der Kopf generalisiert weiter schlecht (0.12 bzw. 0.29). Als nächste Daten bei ProveNet erbeten: Scans Grün gegen
  Gelb und Schieber-Lagen je Farbe mit Negativen davor (Vielfalt statt Menge).

**Belege.** Episoden HexaPush `live_fsm_live_task*_17968883xx … 17968990xx` (Stempel im Export-Skript, Reihen d01–d04).

## 2026-12-10 — HexaPush: `v15` mit Standbild-Scans (Grün gegen Gelb, Dose im / am Schieber)

**Frage.** Bringen gezielte Standbild-Scans dem Encoder die Verwechslung Grün / Gelb und dem Schieber-Kopf die Dose im
Schieber so bei, dass es auf neuen Live-Läufen wirkt?

> - **Vorhersage (2026-12-10) — HexaPush `v15`: Standbild-Scans Grün gegen Gelb und Dose im / am Schieber.** ProveNet
> hat 36 Scans mit Überkopf-Wahrheit aufgenommen (Lampe an): `scan_gy` gy01–gy08 (Grün und Gelb nebeneinander, 0.25–0.63 m,
> Kopf −22.5 / 0 / +22.5), `scan_cp` je Farbe ~9 Lagen (drin / halb / vor dem Schieber × links / Mitte / rechts, Kopf
> oben und unten). Unzuverlässig, maskiert: cp_y01 (alles), Gelb in gy02 (Lampen-Fleck). Export `real_overhead_v8.npz`.
> Rezept `v14` (Sim v5, alle echten Läufe bis s22) plus Scans, 10-fach wiederholt (`--ov-rep`, sonst ~2 % der
> echten Bilder). `v15` lernt alle Scans; Falten `v15_fA` / `v15_fB` lernen nur die geraden / ungeraden Scan-Nummern
> und testen die anderen. Test für alle: d01–d04 (22 Live-Läufe mit `v14`, von keinem Netz gelernt). Gesehen vorher:
> die d01–d04-Zahlen von `v12a` / `v14` / `v14s6` (Eintrag davor) und ProveNets Pixel-Treffer auf den Scans.
> 1. Grün auf d01–d04: Trefferquote `v15` ≥ `v14` + 0.10 (0.31), Grün-Fehlalarm ≤ 0.10 (`v14` 0.19).
> 2. Gelb auf d01–d04: `v15` ≥ `v14` + 0.05 (0.47).
> 3. Kopf auf d01–d04 (Zieldose im Schieber): `v15` ≥ 0.30 (`v14` 0.12), Fehlalarm ≤ 0.01.
> 4. Tor B auf d01–d04 nicht schlechter: Umschaltpunkt 0.88–0.95, |Abstandsfehler 0.75–1.05 m| ≤ 2 cm.
> 5. Falten auf ihren ungesehenen Scans: Kopf trifft „drin / halb“ zu ≥ 0.6, meldet „vor“ zu ≤ 0.2.
> Entscheidung: Halten 1, 3 und 4, geht `v15` (nachtrainiert mit d01–d04) an ProveNet.

**Gemacht.** Jobs 20261210-165753 (`v15`), -165754 (`v15_fA`, lernt gerade Scan-Nummern), -165755 (`v15_fB`, ungerade),
Commit ce35617. Bewertung auf `real_overhead_v9.npz` (= v8 plus ProveNets spätere Scans cp_h01–h09: zwei Dosen
hintereinander, Blickrichtung ±Y statt +X; von keinem Netz gelernt, zusätzlicher Test, ohne Vorhersage). Zählung wie
im `v14`-Eintrag; Kopf auf Scans je Farbe: „drin“ = Überkopf sagt im Schieber, „vor“ = Dose gültig, nicht im Schieber.

**Ergebnis.**
- d01–d04 (`v14` / `v15` / Falten fA, fB): Grün 0.31 / 0.29 / 0.33, 0.30, Grün-Fehlalarm 0.19 / 0.16 / 0.13, 0.16;
  Gelb 0.47 / **0.20** / 0.54, 0.59; Blau 0.78 / 0.78 / 0.78, 0.81; Kopf 0.12 / 0.15 / 0.22, 0.19 (Fehlalarm 0);
  Tor B Umschaltpunkt 0.92 / 0.92, Abstandsfehler +0.4 / −0.2 cm, `B_fa_core` 0.014 / 0.012.
- Falten auf ihren ungesehenen Scans (+X): Kopf „drin“ grün 1.00 / 0.91, blau 1.00 / 0.81, gelb 0.88 / 1.00; „vor“
  fälschlich als drin grün 0.29 / 0.09, blau 0.55 / 0.33, gelb 0.50 / 0.39. Grün-gegen-Gelb-Scans: Grün 0.72 / 0.88,
  Gelb 0.75 / 0.95. (`v14` auf allen +X-Scans: Kopf drin grün 0.04, blau 0.28, gelb 0.09.)
- cp_h (±Y, ungesehen): Kopf drin grün 0 / 0, blau 0.25 / 0.38, gelb 0.12 / 0 (`v14` / `v15`).

**Vergleich mit der Vorhersage.** 1 von 5.
1. **nein** — Grün 0.29 (Soll ≥ 0.41), Fehlalarm 0.16 (Soll ≤ 0.10).
2. **nein** — Gelb fällt auf 0.20 (die Falten mit halb so vielen Scans 0.54 / 0.59; Streuung zwischen Trainings oder
   Schaden durch die Scans, mit einem Seed nicht zu trennen).
3. **nein** — Kopf 0.15 (Soll ≥ 0.30).
4. **ja** — Tor B unverändert.
5. **nein** — „drin / halb“ ≥ 0.6 hält (0.81–1.00), „vor“ ≤ 0.2 nicht (0.09–0.55).

**Schluss.**
- Die Scans lernt der Encoder innerhalb ihrer eigenen Aufnahme-Art (andere Lagen, gleiche Blickrichtung +X: Kopf trifft
  0.8–1.0). Auf andere Blickrichtung (cp_h, ±Y) und auf echte Fahrten (d01–d04) überträgt sich das nicht. Die Scans
  sind zu gleichförmig (eine Richtung, eine Lampe), das Netz lernt die Aufnahme, nicht die Dose.
- „Dose vor dem Schieber“ und „Dose im Schieber“ trennt der Kopf schlecht (bis 0.55 falsch); die Pixel-Regel v2.6 mit
  Zielfarbe (ProveNet, live 0 Fehlfänge in d04) ist dafür zur Zeit der bessere Weg.
- Nach der Regel geht `v15` nicht an ProveNet; `v14` bleibt das Live-Netz. Den Schieber-Kopf weiter mit echten Bildern
  zu trainieren, lohnt nach drei Versuchen (`v13`, `v14`, `v15`) nicht ohne neue Idee. Kandidaten: Kopf auf einem
  festen Bildausschnitt statt auf dem Latent; oder viele Blickrichtungen und Lichter in wenigen Scans.
- Gelb 0.20 gegen 0.54–0.59 zeigt, dass einzelne Trainings live um ±0.2 streuen können; Vergleiche mit einem Seed sind
  bei den Dosenfarben unsicher.

**Belege.** Jobs oben; Gewichte `hexa_percept_v15*_s0.pt`; Export-Commits ce35617, 0871a04.

## 2026-12-10 — Korrektur zu `v15`: cp_h-Scans mit Kopf unten real −14.89°, nicht −9.93° (ohne Vorhersage)

**Frage.** Verändert die falsch geloggte Kopfneigung der cp_h-Scans den Befund „keine Übertragung auf ±Y“?

**Gemacht.** ProveNet (ACC 2026-12-10): Der Pi-Server läuft seit 18:30 mit Up_Down_Min 165 (RaspClaws cc1931d);
„Kopf unten“ ist seitdem real −14.89°, geloggt wird der Befehl −9.93°. Betroffen: cp_h01–h09 (Bilder 6–11) und alle
späteren Läufe; frühere Scans und d01–d04 sind richtig. Export korrigiert (6ece398, `TILT_FIX`), cp_h nach Neigung
getrennt gewertet.

**Ergebnis.** Kopf „drin“ auf cp_h mit Kopf oben (Neigung 0, richtig gelabelt): Grün 0 / 10, Gelb 0 / 7 für `v14`,
`v15` und beide Falten; Blau 0.44–0.67 (9). Mit Kopf unten: 0–0.22.

**Vergleich mit der Vorhersage.** Keine (Kontrolle).

**Schluss.** Der Befund im `v15`-Eintrag bleibt: Auch ohne Neigungs-Fehler überträgt sich der Kopf nicht auf die
andere Blickrichtung. Der dortige Satz, cp_h unterscheide sich nur in Blickrichtung und Licht, ist für die Bilder mit
Kopf unten falsch; dort kommt die tiefere Neigung hinzu. Live mit −14.89° liegt außerhalb dessen, was der Encoder kennt
(echt und Sim bis ca. −10°); ProveNet ist gebeten, für `v14` bei −9.93° zu bleiben.

**Belege.** Commit 6ece398; ACC-Nachricht von ProveNet 2026-12-10.

## 2026-12-11 — HexaPush v16: Entfernungs-Kopf und farbunabhängige Dosen

**Frage.** Liest ein eigener Entfernungs-Kopf ferne Dosen und Tore live richtig, ohne die Farben zu verschlechtern? Und
findet ein farbunabhängiger Kopf die Spieldosen?

**Gemacht.**
- Neuer Kopf `Rg` in `netresearch/hexa_percept.py`, getrennt im Checkpoint. `code_v0` bleibt, `hexa_percept` im
  Policy-Server gibt `dist_cls`, `dist_geo`, `any_p`, `any_d` zusätzlich aus.
- Neu `--init`: einen fertigen Encoder einfrieren und nur den Kopf lernen.
- Live-Export `real_overhead_v10` mit d05–d08. Sim `s1_v7_*` mit schmalen gelben Gummiringen.
- Vier Encoder, Rezept `v14`, dazu d01–d06 im Live-Training:
  - `v16a`: v7-Sim + Kopf;
  - `v16b`: v5-Sim + Kopf;
  - `v16c`: v5-Sim ohne Kopf, Kontrolle;
  - `v16d`: `v16c` eingefroren + Kopf.
- Test auf d07+d08 (3981 Bilder, ungesehen) mit `scripts/hexa_range_eval.py`.

**Ergebnis.** d07+d08, Dosen = Median-Fehler der Entfernung und Median je GT-Band:

| Encoder | Dosen Fehler pos / cls / geo (m) | Dosen 0,8–1,0 cls | Dosen 1,0–1,3 cls | Tore 1,0–1,3 cls | Grün rec / FA | Gelb rec / FA | Fächer rec / FA |
|---|---|---|---|---|---|---|---|
| `v14` | 0,146 / – / – | (pos 0,45) | (pos 0,58) | (pos 0,98) | 0,17 / 0,09 | 0,57 / 0,26 | – |
| `v16a` | 0,047 / 0,025 / 0,027 | 0,79 | 0,90 | 1,10 | 0,84 / 0,07 | 0,76 / 0,14 | 0,39 / 0,03 |
| `v16b` | 0,057 / 0,028 / 0,033 | 0,82 | 0,90 | 1,09 | 0,64 / 0,16 | 0,75 / 0,16 | 0,44 / 0,04 |
| `v16c` | 0,075 / – / – | (pos 0,62) | (pos 0,09) | (pos 1,02) | 0,91 / 0,07 | 0,72 / 0,08 | – |
| `v16d` | 0,075 / 0,032 / 0,033 | 0,79 | 0,78 | 1,02 | 0,91 / 0,07 | 0,72 / 0,08 | 0,10 / 0,02 |

- Rot und Blau liegen bei allen `v16*` bei 0,89–0,98 / ≤ 0,01; die Tore bei ≥ 0,98 / ≤ 0,013.
- Die Fächer treffen ferne Dosen (1,0–1,6 m: 0,87 bei `v16a/b`), nahe kaum (0,2–0,6 m: 0,35–0,44).
- Nachgesehen, ohne Vorhersage: ProveNets d09-Lauf `task1_1797012305` (neue Deckenkalibrierung), Tor B 0,19–0,25 m
  vor der Rumpfmitte. Alle drei Köpfe lesen beim Heranfahren 0,7–0,9 m. Im Stand liest `v16a` 0,25–0,5,
  `v16b` 0,4–0,6, `v16d` 0,6–0,8.

**Vergleich mit der Vorhersage.**

> - **HexaPush v16: Entfernungs-Kopf und farbunabhängige Dosen (Vorhersage, 2026-12-11, vor dem Lauf):**
>   - Anlass: ProveNet hat live gemessen, dass `v14` ferne Dosen viel zu nah liest (GT 1,0 m → 0,59 m) und Tore über
>     0,9 m bei ~0,97 m sättigen. Grün und Gelb melden oft falsch. Nutzer will eine Dosen-Erkennung ohne Farbe.
>   - Neu: eigener Kopf `Rg` (wie der Schieber-Kopf getrennt im Checkpoint, `code_v0` bleibt). Er sieht das Latent und
>     die räumlichen CNN-Merkmale. Je Objekt: Entfernung als Verteilung über 20 Log-Stufen (0,08–2,0 m) und Höhenwinkel
>     des Fußpunkts → Entfernung über die Kamerageometrie (0,045 / 0,14 m, Neigung −7,5°). Farbunabhängig: 12
>     Peilungs-Fächer zu 6° über ±36°, je Fach „Spieldose da“ und ihre Entfernung.
>   - Daten: neue Sim `s1_v7_*` (HexaPush 6b743bb, schmale gelbe Gummiringe statt breiter Zufallsbänder, sonst wie
>     `s1_v6_*`); Live-Export `real_overhead_v10` (dazu d05–d08). Training auf den v14-Serien plus d01–d06.
>     Zurückgehalten: d07 + d08 (20 Läufe, 3981 Bilder). Messung: `scripts/hexa_range_eval.py`.
>   - Läufe: `v16a` = v7-Sim + Kopf, `v16b` = v5-Sim (Rezept `v14`) + Kopf, `v16c` = v5-Sim ohne Kopf (Kontrolle, ohne
>     Vorhersage). Sonst Rezept `v14` (40 000 Updates, `--ov-n 6 --ov-w 0.3`, Schieber-Kopf).
>   - Gesehen vor der Vorhersage: `v14` auf d07+d08 (Dosen-Median pos 0,8–1,0 m: 0,45, 1,0–1,3 m: 0,58; Tore 1,0–1,3 m:
>     0,98; Grün rec 0,17, Gelb Fehlalarm 0,26); ein Probelauf mit 60 Updates (nur Technik).
>   - Erwartet (d07+d08, `v16b`):
>     1. Dosen 0,8–1,0 m: Median der Stufen-Entfernung `cls` ≥ 0,70 m; 1,0–1,3 m ≥ 0,80 m.
>     2. Tore 1,0–1,3 m: Median `cls` ≥ 1,05 m.
>     3. Dosen: `cls` hat einen kleineren Median-Fehler als `geo`, und `cls` einen kleineren als `pos` von `v14`.
>     4. Farbunabhängige Fächer: Treffer ≥ 0,60 bei Fehlalarm ≤ 0,05; bei 0,6–1,0 m Treffer ≥ 0,50.
>     5. Gummiring-Daten `v16a` gegen `v16b`: Grün-Treffer und Gelb-Fehlalarm unterscheiden sich um < 0,10.
>   - Nachtrag vor `v16d` (2026-12-11 abends): Gesehen habe ich `v16b` und `v16c` auf d07+d08. `v16c` (ohne Kopf) hat
>     die besseren Farben (Grün 0,91 / FA 0,07 gegen 0,64 / 0,16). Neuer Lauf `v16d`: Encoder `v16c` eingefroren
>     (`--init v16c`), nur der Kopf lernt, sonst wie `v16b`. Farben und Positionen sind damit per Bau die von `v16c`.
>     Erwartet: 6. Dosen `cls` 0,8–1,0 m Median ≥ 0,75 und Median-Fehler `cls` ≤ 0,035 m (etwas schlechter als `v16b`
>     mit 0,028, weil die Merkmale nicht mitlernen); 7. Treffer der farbunabhängigen Fächer weiter < 0,60.

- 1. Ja (0,82 / 0,90). 2. Ja (1,09). 3. Ja (0,028 < 0,033 und < 0,146).
- 4. Nein: 0,44 bei FA 0,042, bei 0,6–1,0 m nur 0,40.
- 5. Nein: Grün 0,84 gegen 0,64 (Unterschied 0,20); Gelb-FA 0,14 gegen 0,16.
- 6. Ja (0,79 und 0,032). 7. Ja (0,10).
- Zusammen 3 von 5 aus der ersten Vorhersage und 2 von 2 aus dem Nachtrag.

**Schluss.**
- Die Stauchung der Entfernung ist behoben. Die Stufen-Entfernung halbiert den Fehler des Positionskopfs, und die Tore
  sättigen nicht mehr.
- Den größten Teil des Gewinns gegen `v14` bringen schon die Live-Läufe d01–d06 im Training (`v16c`: 0,146 → 0,075).
- Ob der mitlernende Kopf die Farben stört, bleibt offen. `v16b` war schlechter als `v16c`, `v16a` (auch mit Kopf)
  nicht. Das passt eher zu Streuung zwischen Trainings (schon bei v15 ±0,2 gesehen) als zu einer Wirkung des Kopfs.
  Gemessen mit nur einem Seed.
- Der farbunabhängige Kopf ist in dieser Form zu schwach für nahe Dosen. Auf dem eingefrorenen Encoder (`v16d`)
  lernt er fast nichts. Das Latent von `v16c` trägt die Information für „Dose irgendwo“ ohne Farbe kaum.
- Neues Problem: sehr nahe Tore (< 0,35 m) werden beim Heranfahren viel zu weit gelesen. Dazu gibt es im Test
  nur 53 Bilder.
- Empfehlung live: `v16a` (beste Entfernung, Farben nahe `v16c`, Gelb-FA 0,14). `v16d`, wenn die Farben wichtiger
  sind.

**Belege.** NetResearch 94c7009, ca52f6a; HexaPush 6b743bb. Jobs 20261211-124802-gen_v7_babble, -125335-gen_v7_expert,
-125331/-125333/-125337 (`v16b`/`c`/`a`), -170022 (`v16d`). `results/hexa_range_eval.jsonl`. ProveNet ACC 2026-12-11
(Messung `v14`, Replay `v16b`, d09).

## 2026-12-12 — HexaPush v17: Anfahrtsdaten d11/d12 im Training

**Frage.** Helfen ProveNets gezielte Anfahrtsläufe (Tore nah und fern, Gelb und Grün) dem Encoder beim Lesen der
Entfernung und beim Erkennen der Farben?

**Gemacht.**
- `scripts/hexa_overhead_export.py --approach` erzeugt `real_overhead_v11`: v10 plus d09, d10, d11 (Tore, 20 Läufe) und
  d12 (Gelb/Grün, 13 Läufe).
- Dosen, die bekannt nicht auf dem Tisch stehen, zählen als sicheres „nicht im Bild“. Die Position dieser Dosen geht nicht
  in den Verlust ein (neue Maske `pm` in `load_overhead`).
- Der dt-Filter (150 ms) lässt von d11 1851 und von d12 954 der 1282 Bilder übrig. ProveNet hat den Zeitversatz danach
  behoben (HexaPush 5cd02ea); das gilt nur für künftige Aufnahmen.
- v17a ist das Rezept von v16a mit den neuen Daten. v17b ist wie v17a, aber mit `--ov-rep d11:3,d12:3 --ov-n 8`.
  Beide laufen 40k Updates mit Seed 0.
- Ausgewertet mit `scripts/hexa_range_eval.py` auf d07+d08, d10 und `T_app`. `T_app` sind sechs zurückgehaltene
  Anfahrtsläufe; die nahen Tore stammen fast nur aus d11.

**Ergebnis** (cls-Auslese, mae = Median des Absolutfehlers in m, Recall / Fehlalarm der Sichtbarkeit):

| | v16a | v17a | v17b |
|---|---|---|---|
| d07+d08 Dosen / Tore mae | 0,025 / 0,021 | 0,025 / 0,023 | 0,034 / 0,021 |
| d07+d08 Gelb rec / FA | 0,76 / 0,136 | 0,77 / 0,073 | 0,52 / 0,109 |
| d07+d08 Grün rec / FA | 0,84 / 0,069 | 0,88 / 0,044 | 0,83 / 0,079 |
| d07+d08 any rec / FA | 0,39 / 0,032 | 0,57 / 0,031 | 0,49 / 0,031 |
| d10 Dosen / Tore mae | 0,037 / 0,043 | 0,024 / 0,020 | 0,028 / 0,013 |
| d10 Gelb rec / FA | 0,27 / 0,061 | 0,74 / 0,010 | 0,67 / 0,008 |
| d10 Grün rec / FA | 0,86 / 0,144 | 0,94 / 0,125 | 0,93 / 0,103 |
| d10 any rec / FA | 0,48 / 0,028 | 0,47 / 0,026 | 0,49 / 0,026 |
| `T_app` Tore mae | 0,048 | 0,029 | 0,027 |
| `T_app` Tore GT 0,2–0,4: p10/p50/p90 | 0,26/0,36/0,42 | 0,25/0,35/0,41 | 0,25/0,34/0,42 |
| `T_app` Tore GT 1,0–1,3: p50 (n=43) | 0,97 | 1,05 | 1,04 |

Auf der Sim-Testmenge bleibt v17a nahe bei v16a: Dosen-mae_cls 0,026, Tore 0,036.

**Vergleich mit der Vorhersage.**
> - **Vorhersage v17 (2026-12-12, vor dem Lauf):** Gleiches Rezept wie v16a. Neu dazu kommen in `real_overhead_v11`
>   d09 sowie ProveNets Anfahrtsläufe d11 (Tore, keine Dosen) und d12 (Gelb/Grün, Rot/Blau vom Tisch). Dosen, die
>   bekannt nicht auf dem Tisch stehen, gelten als sicheres „nicht im Bild“, ohne Positionsverlust.
>   - Ausgehalten werden d10 (ungesehen) und d07+d08 wie bisher. Dazu kommt `T_app`: die Anfahrtsläufe d11
>     A_near_r, B_near_l, A_obl_r, B_far_mid sowie d12 S2_g_diag und S3_y_far.
>   - Vorher gesehen: Auf dem d09-Lauf `task1_1797012305` lasen alle Netze nahe Tore (GT 0,19–0,25 m) im Anfahren als
>     0,7–0,9 m. Auf d10 meldete ProveNet live 8/8 und ferne Tore (GT 0,8–1,0) flach bei 0,90–0,95. Die
>     Zahlen von v16a auf d10 und `T_app` habe ich noch nicht gerechnet.
>   - v17a: wie v16a, ov-runs + d09 + d11/d12 ohne `T_app`.
>   - v17b: wie v17a, zusätzlich `--ov-rep d11:3,d12:3 --ov-n 8`.
>   1. `T_app`, Tore GT 0,2–0,4 m (cls): Der Median von v16a liegt über 0,5 m. Der Median von v17a liegt unter 0,40 m,
>      und der Tor-mae_cls auf `T_app` halbiert sich gegenüber v16a.
>   2. `T_app`, Tore GT 1,0–1,3 m (cls): Der Median von v16a liegt unter 1,0 m, der von v17a bei mindestens 1,05 m.
>   3. d07+d08: Der Dosen-mae_cls von v17a ist höchstens 0,030 (v16a 0,025). Der Tor-mae_cls ist höchstens um 0,01
>      schlechter als bei v16a.
>   4. d10: Der Gelb-Recall von v17a liegt mindestens 0,05 über v16a, der Grün-Recall höchstens 0,03 darunter.
>   5. d10, farbfreie Bins: Der any-Recall von v17a liegt mindestens 0,05 über v16a.
>   6. v17b gegen v17a: Auf `T_app` ist der Tor-mae_cls kleiner, auf d07+d08 ist der Dosen-mae_cls höchstens
>      0,005 schlechter.

1. Verfehlt. Die Annahme war schon falsch: v16a liest nahe Tore auf `T_app` im Median bei 0,36 m, nicht über 0,5 m.
   v17a liegt mit 0,35 m zwar unter 0,40 m, aber der Tor-mae sinkt nur um 40 % (0,048 → 0,029), nicht um die Hälfte.
2. Getroffen, knapp: v16a 0,97, v17a 1,05 (n=43).
3. Getroffen: Dosen 0,025 (Grenze 0,030), Tore 0,023 (+0,002).
4. Getroffen, deutlich: Gelb auf d10 0,27 → 0,74, Fehlalarm 0,061 → 0,010; Grün 0,86 → 0,94.
5. Verfehlt: any-Recall auf d10 0,48 → 0,47. Auf d07+d08 steigt er aber von 0,39 auf 0,57.
6. Verfehlt: Der Tor-mae ist kleiner (0,027 gegen 0,029), aber die Dosen auf d07+d08 werden um 0,009 schlechter
   (erlaubt waren 0,005). Gelb fällt dort auf 0,52.

Insgesamt 3 von 6 Treffern.

**Schluss.**
- v17a ist der neue Live-Kandidat. Auf dem ungesehenen d10 halbiert er die Entfernungsfehler (Tore 0,043 → 0,020 m),
  Gelb wird zum ersten Mal auch auf neuen Läufen zuverlässig erkannt, und auf d07+d08 verliert er nichts.
- Dreifaches Gewicht auf die Anfahrten (v17b) lohnt nicht: Es kostet Gelb und die Dosen-Entfernung auf den alten
  Serien.
- Das Live-Problem „nahe Tore als 0,7–0,9 m gelesen“ (d09) zeigt sich offline nicht, solange das Tor laut Geometrie
  im Bild ist. Vermutlich stammt es aus Bildern, in denen das nahe Tor nur teilweise oder gar nicht im Bild ist; diese
  Bilder bekommen im Training keinen Entfernungsverlust. Der nächste Schritt ist, live darauf zu achten, ob v17a das
  zeigt.
- Einschränkung: nur ein Seed.

**Belege.** NetResearch 0c0321a (Export, `pm`-Maske, Vorhersage). Jobs `20261212-120142-hexa_percept_v17a`, `-v17b`.
`results/hexa_range_eval.jsonl` (letzte 9 Zeilen).

## 2026-12-12 — v17a live (d13–d15): Gelb im Tageslicht, ferne Tore unter anderem Licht (ohne Vorhersage)

**Frage.** Warum fängt v17a live bei Gelb falsche Dosen, und warum ist der Heimweg in d15 schlechter als mit v16a in
d10 (Median 12,9 statt ~3 cm)?

**Gemacht.**
- ProveNets Läufe offline mit v16a und v17a nachgerechnet, mit der Deckenkamera als Wahrheit:
  - d14: task6_1797085718, task7_1797087189, task2_1797085529, task3_1797087015;
  - d10 und d15: alle Heimweg-Bilder.
- Verglichen mit den Fächern 0,4 / 0,6 / 0,9 m von `code_h0`.
- d13 und d14 liefen ohne `--pixel-target-color` (Korrektur von ProveNet). Beide falschen Fänge kamen aus
  Pixel-Stimmen, nicht aus dem Kopf.

**Ergebnis.**
- Gelb gegen Grün in der Sonne verwechseln beide Netze gleich: Mit Grün im Bild und ohne Gelb liegt p_gelb bei v16a
  bei 0,50–0,62 und bei v17a bei 0,45–0,74. Gelb erkannt in task3: v16a 2/41, v17a 26/41. Blau wird nicht für Gelb
  gehalten.
- task7: Gelb wird richtig gesehen, aber die Querlage ist 5–10 cm zu mittig gelesen. Gelb wandert rechts aus dem Bild,
  Blau steht mittig. Die Merkhilfe führte Gelb weiter; ProveNet hat das mit der clash-Regel behoben (HexaPush 2e1cf0c).
- Heimweg, Tor GT 1,1–1,5 m, Median dist_cls (Anteil richtiges Fach):

| | d10 v16a | d10 v17a | d15 v16a | d15 v17a |
|---|---|---|---|---|
| Tor 1,1–1,5 m | 1,10 (1,00) | 1,13 (1,00) | 1,05 (0,97) | **0,89 (0,42)** |
| alle Tor-Fächer | 0,936 | 0,962 | 0,905 | 0,852 |

**Schluss.**
- Unter dem d15-Licht (Tageslicht ohne direkte Sonne) hat v17a wieder ein Plateau bei ~0,89 m für ferne Tore. Das
  erklärt den überschießenden Heimweg in Lauf 1. Der Gewinn von v17a auf d10 überträgt sich nicht auf anderes
  Licht; v16a ist dort robuster.
- Die Heim-FSM ist nicht schuld.
- Empfehlung an ProveNet: live zurück auf v16a.
- Nächster Kandidat ist ein v17c mit d13–d15 als Lichtvielfalt. Er braucht die Zustimmung des Nutzers, weil d13–d15
  dann kein Test mehr sind.

**Belege.** HexaPush-Episoden `live_fsm_live_task*_17970[5-9]*`, Analyse-Skripte nur im Scratchpad. ACC-Antworten an
ProveNet vom 2026-12-12.

## 2026-12-12 — HexaPush v17c/d: Lichtvielfalt aus den Live-Serien d13–d18

**Frage.** Macht Training auf den Live-Serien mit wechselndem Licht (d13–d18) den Encoder robust genug, dass er v16a
live ablösen kann?

**Gemacht.**
- Export `real_overhead_v12` (d13–d19) für das Training. Zur Auswertung kommt `real_overhead_v13` dazu, mit d20 und
  d21 (v16a mit ProveNets Dosen-Wächter, Licht wie d19). d20 und d21 sind zusätzliche Tests ohne Vorhersage.
- v17c ist v17a plus d13–d18. v17d ist wie v17c mit `--ov-n 10`. Beide 40k Updates, Seed 0.
- Ausgewertet mit `hexa_range_eval` und mit den Fächern von `code_h0` in den Heimweg-Phasen (Tor im Bild, GT gegen
  dist_cls).

**Ergebnis** (cls, mae in m, Recall / Fehlalarm):

| | v16a | v17a | v17c | v17d |
|---|---|---|---|---|
| d10 Tore mae / Gelb / Grün | 0,043 / 0,27 / 0,86 | 0,020 / 0,74 / 0,94 | 0,018 / 0,92 / 0,90 | 0,022 / 0,76 / 0,92 |
| d10 Fehlalarm Gelb / Grün | 0,061 / 0,144 | 0,010 / 0,125 | 0,013 / 0,005 | 0,073 / 0,062 |
| d19 Tore mae / Gelb / Grün | 0,044 / 0,22 / 0,95 | 0,024 / 0,51 / 0,97 | 0,022 / 0,91 / 0,98 | 0,028 / 0,91 / 0,97 |
| d19 Fehlalarm Gelb / Grün | 0,093 / 0,29 | 0,045 / 0,013 | 0,038 / 0,010 | 0,030 / 0,011 |
| d19 Tore GT 1,0–1,3 p50 | 1,05 | 1,08 | 1,12 | 1,13 |
| Heim-Fächer d10 / d19 (alle) | 0,936 / 0,936 | 0,962 / 0,960 | 0,968 / 0,959 | 0,972 / 0,964 |
| Heim-Fächer fern 1,1–1,5 d10 / d19 | 1,00 / 0,91 | 1,00 / 0,99 | 1,00 / 0,99 | 1,00 / 1,00 |
| d20+d21 Tore mae / Gelb / Grün | 0,039 / 0,30 / 0,94 | 0,029 / 0,76 / 0,91 | 0,023 / 0,88 / **0,65** | 0,025 / 0,97 / **0,59** |
| d07+d08 Dosen mae / Gelb | 0,025 / 0,76 | 0,025 / 0,77 | 0,028 / 0,58 | 0,029 / 0,77 |

- Grün-Recall nach Abstand auf d21: v16a ist bei 0,4–0,7 m mit 0,99 richtig und bei über 0,7 m mit 0,81. v17c
  kommt dort nur auf 0,34 bzw. 0,14 und hält Grün für Gelb (p_gelb > 0,5 in 55 % bzw. 91 % der Bilder). Auf d19
  und d20 tritt das nicht auf (v17c Grün 0,98–1,00 bei 0,4–0,7 m).
- Die mittlere Bildfarbe von d21 unterscheidet sich nicht auffällig von d19 und d20.

**Vergleich mit der Vorhersage.**
> - **Vorhersage v17c/d (2026-12-12, vor dem Lauf):** Rezept v17a, Export `real_overhead_v12`. Neu im Training sind die
>   Live-Serien d13–d18 (Lichtvielfalt).
>   - Licht der neuen Serien: d13/d14 Sonne; d15–d17 Lampe teilweise abgeklebt und Aufstellung gespiegelt; d18 Lampe
>     voll hell. Korrektur zum Eintrag „v17a live (d13–d15)“: d15 lief bei Lampenlicht, nicht bei Tageslicht.
>   - Ungesehene Tests: d10, d19 (8 Läufe v16a, d10-Aufstellung, Lampe angepasst), `T_app` und d07+d08.
>   - v17c: wie v17a plus d13–d18.
>   - v17d: wie v17c mit `--ov-n 10`.
>   - Vorher gesehen: ProveNets d19-Kurzbilanz (v16a: Gelb 0/2, Kopf-p_gelb dabei 0,05–0,37; Heim Median 7,5 cm) und
>     meine d15-Heimweg-Analyse. Die Zahlen von v16a auf d19 habe ich nicht gerechnet.
>   1. d19, Tore GT 1,0–1,3 m (cls): Der Median von v17c liegt bei mindestens 1,0 m und höchstens 0,03 unter v16a.
>   2. d19: Der Tor-mae_cls von v17c ist höchstens so groß wie der von v16a.
>   3. d19: Der Gelb-Recall von v17c ist mindestens so hoch wie bei v16a; die Fehlalarme für Gelb und Grün sind
>      höchstens so hoch wie bei v16a.
>   4. d10: v17c hält den Gewinn von v17a, also Tor-mae_cls höchstens 0,025 und Gelb-Recall mindestens 0,65.
>   5. ProveNets Live-Kriterium (auf d10 und d19 bei Tor-Fächern und Gelb/Grün mindestens v16a) erfüllt v17c.
>   6. v17d gegen v17c: Der Gelb-Recall auf d19 ist höher, und der Dosen-mae_cls auf d07+d08 ist höchstens 0,005
>      schlechter.

1. Getroffen: v17c 1,12 (v16a 1,05).
2. Getroffen: 0,022 gegen 0,044.
3. Getroffen: Gelb 0,91 gegen 0,22, Fehlalarm Gelb 0,038 gegen 0,093, Grün 0,010 gegen 0,29.
4. Getroffen: Tore 0,018, Gelb 0,92.
5. Getroffen: Auf d10 und d19 liegen Heim-Fächer, ferne Tore und Gelb/Grün bei v17c mindestens auf dem Niveau von v16a.
6. Verfehlt: Gelb auf d19 0,906 gegen 0,907.

Insgesamt 5 von 6 Treffern.

**Schluss.**
- Lichtvielfalt hilft deutlich. Auf zwei ungesehenen Serien hat v17c die Entfernungsfehler von v16a halbiert, erkennt
  Gelb zu 91 % statt 22–27 % und hat kaum noch Fehlalarme bei Grün.
- Die vorher festgelegte Live-Bedingung ist erfüllt. Die Zusatz-Serie d21 zeigt aber eine neue Schwäche: v17c hält
  Grün ab 0,4 m für Gelb. Bei einer Gelb-Aufgabe kann das zu einem falschen Ziel führen.
- Die Ursache ist offen. Möglich ist eine kleine Lichtänderung innerhalb der Serie, die d19 und d20 nicht hatten.
- v17d bringt gegenüber v17c nichts Klares.
- Einschränkung: nur ein Seed.

**Belege.** NetResearch b112224 (Export v12, Vorhersage) und dieser Commit (Export v13 mit d20/d21). Jobs
`20261212-202237-hexa_percept_v17c`, `-v17d`. `results/hexa_range_eval.jsonl` (letzte 20 Zeilen).

## 2026-12-12 — v17c auf d21: Grün→Gelb hängt an der Dosen-Position (ohne Vorhersage)

**Frage.** Warum hält v17c auf d21 Grün ab 0,4 m für Gelb, auf d19 und d20 aber nicht?

**Gemacht.**
- Alle d19–d21-Bilder mit Grün im Bild und über 0,4 m mit v17c nachgerechnet.
- Gruppiert nach Lauf, nach der Grün-Position laut Deckenkamera (`cans_abs`) und nach der Blickrichtung vom Roboter
  zur Dose.
- Laut ProveNet waren Licht und Lampe in d19–d21 gleich. Vor d21 hat der Nutzer nur Blau zurückgestellt.

**Ergebnis.**

| Serie | Grün steht bei | Blickrichtung | v17c Grün-Recall |
|---|---|---|---|
| d19 | (+0,54, −0,13) | −2 … −27° (Richtung +x) | 0,98 (n=579) |
| d20 | (+0,40, −0,27…−0,33) | −17 … −32° | 0,97 (n=346) |
| d21 | (−0,49…−0,52, −0,15…−0,18) | −163 … −174° (Richtung −x) | **0,30** (n=412) |

In d21 sind alle Läufe schlecht (0,0–0,43). Nur Lauf 1 erreicht 0,83, mit 6 Bildern.

**Schluss.**
- Vermutlich hat v17c eine Abkürzung gelernt. In d15–d18 stand Gelb fest bei (−0,49, +0,19) und Blau bei
  (−0,46, −0,16), über Tausende Trainingsbilder. „Dose am Tor-A-Ende vor diesem Hintergrund“ wurde so zu „Gelb“.
- Steht Grün auf diesem Platz, liest v17c es als Gelb. v16a kannte d15–d18 nicht und hat das Problem nicht.
- Ein Test nur in der d10-Aufstellung findet diesen Fehler nicht.
- Bei ProveNet angefragt: Aufstellungen, in denen die Farben über die Plätze getauscht werden (lateinisches Quadrat),
  als Test für v17c und als Training für ein nächstes Netz. v17c bleibt bis dahin offline.

**Belege.** `real_overhead_v13` (d19–d21), Analyse-Skript nur im Scratchpad, ACC an ProveNet vom 2026-12-12.

## 2026-12-13 — Schieber-Kopf für Gelb nachtrainiert (ohne Vorhersage)

**Frage.** Auftrag des Nutzers über ProveNet: Kann der gelernte Schieber-Kopf (op `hexa_cip`) „Gelb im Schieber“ so
sicher melden, dass das Gelb-Pixel-Bit an ihn gekoppelt werden kann? Gefordert sind mindestens 18 von 20 echten Fängen,
während der Fehlfang `task6_1797191009` (Dose ~30 cm voraus) abgelehnt wird.

**Gemacht.**
- Neues Werkzeug `scripts/hexa_cip_tune.py`. Der Encoder bleibt eingefroren; neu gelernt wird nur der lineare
  Schieber-Kopf auf dem Latent, mit einem L2-Zug zum alten Kopf.
- Daten: alle live_fsm-Episoden ab s5 (210 Episoden, ~35k Bilder). Labels sind `gt_can_in_pusher` von der
  Deckenkamera. Gelb-Positive (324 Bilder) und harte Negative wiegen ×4. Harte Negative sind Bilder mit Pixel-Bit,
  in denen Gelb vertraut, nicht im Schieber und mehr als 0,22 m entfernt ist (196 Bilder).
- Prüfung: 5-fache Kreuzvalidierung über die Gelb-Episoden (Task 6/7). Ein Fang-Ereignis ist eine Episode, in der
  Gelb im Schieber ist und das Pixel-Bit gesetzt ist (21 Ereignisse). Es gilt als gehalten, wenn p an mindestens
  einem dieser Bilder die Schwelle erreicht.

**Ergebnis** (Ereignisse gehalten von 21 / Bild-Recall / Fehlalarm auf harten Negativen):

| Kopf | 0,1 | 0,2 | 0,3 | 0,5 |
|---|---|---|---|---|
| v14 alt (live) | 14 / 0,47 / 0,21 | 13 / 0,43 / 0,13 | 13 / 0,40 / 0,10 | 11 / 0,35 / 0,05 |
| v16a alt | 18 / 0,83 / 0,06 | 18 / 0,78 / 0,05 | 16 / 0,75 / 0,05 | 15 / 0,70 / 0,04 |
| v16a neu (CV) | 20 / 0,90 / 0,09 | 20 / 0,88 / 0,06 | 20 / 0,87 / 0,05 | 19 / 0,80 / 0,03 |
| v17c alt | 19 / 0,86 / 0,04 | 19 / 0,83 / 0,02 | 19 / 0,82 / 0,01 | 19 / 0,72 / 0,00 |
| v17c neu (CV) | 21 / 0,92 / 0,09 | 21 / 0,90 / 0,05 | 19 / 0,86 / 0,03 | 19 / 0,84 / 0,01 |

- Fehlfang 1797191009: p_gelb ≤ 0,006 bei allen Köpfen; er wird also bei jeder Schwelle abgelehnt.
- Rot, Grün und Blau bleiben auf den Gelb-Episoden bei v16a und v17c auf dem alten Stand: Recall 0,78–0,98,
  Fehlalarm ≤ 0,3 %.
- Gespeichert als `hexa_percept_v16acy` und `hexa_percept_v17ccy`. Das sind Kopien des Encoders mit neuem
  Schieber-Kopf, nur als `--cip-encoder` gedacht.

**Schluss.**
- Das Hauptproblem war der alte v14-Kopf. Schon der unveränderte Kopf von v16a hält 18 von 21 Fängen; nachtrainiert
  sind es 20 von 21 (v16acy, Schwelle 0,2–0,3) bzw. 21 von 21 (v17ccy, Schwelle 0,2).
- Empfehlung: `--cip-encoder v16acy` mit Schwelle 0,2–0,3. Das ist derselbe Encoder wie live, ohne die
  Positions-Abkürzung von v17c.
- Einschränkung: Die Ereignisse sind episodenweise ausgehalten. Die Schwelle ist aber auf denselben 21 Ereignissen
  gewählt; ProveNets Replay ist die unabhängige Prüfung.

**Belege.** `scripts/hexa_cip_tune.py`, `results/hexa_cip_tune.jsonl`.

## 2026-12-14 — HexaPush v17e/f/g und Schieber-Kopf v16acz auf den Live-Läufen vom 13.12.

**Frage.** ProveNet hat (als Nutzer-Auftrag) 36 Live-Läufe vom 13.12. geliefert: Dosen frei gestellt, je Block
R/G/B/Y, ab f04 auch an Bande und Tor. Hilft das Mittrainieren dem Encoder auf **neuen** Aufbauten? Fängt ein
nachtrainierter Schieber-Kopf Gelb schneller, ohne den Fehlfang 1797191009?

**Gemacht.** Export `real_overhead_v14` (43318 Frames; e01, f01–f09 neu). Encoder mit dem Rezept von v17c, je ein
Seed: v17e (ohne f06, f09), v17g (ohne f06, f07, f09), v17f (alles). Auswertung auf den zurückgehaltenen Blöcken
mit `scripts/hexa_block_eval.py` (neu) und `scripts/hexa_range_eval.py`. Schieber-Kopf: `scripts/hexa_cip_tune.py`
mit Block-CV (f01–f09 je eine Falte, der Rest in 4 Falten) und Nachspielen der Live-Abstimmung (Stimme = Pixel-Bit
und p ≥ 0,1 oder p ≥ 0,5, gefangen bei 3 von 8; offene Schleife über die geloggten Bilder).

Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - HexaPush v17e/f und Schieber-Kopf auf den 36 Live-Läufen vom 13.12. (Nutzer-Auftrag über ProveNet, Nachtlauf).
>   Export `real_overhead_v14` mit e01 (9 Einzelläufe) und den Blöcken f01–f09 (je R/G/B/Y, Dosen frei gestellt, ab
>   f04 auch an Bande und Tor). v17e = Rezept v17c + d10/d19/d20/d21/e01/f01–f05/f07/f08; zurückgehalten f06 (mit dem
>   Grün→Gelb-Fehler task2_1797193615) und f09 (Bande/Tor). v17f = v17e + f06 + f09, nur für live.
>   Vorher gesehen: nur die Export-Zeilen (Labelanteile je Lauf) und für 1797195995 die Kopf-Werte von v16acy
>   (p Gelb 0,30 / 0,39 / 0,03 / 0,02 in den ersten vier GT-Schieber-Frames, geloggt = offline).
>   **Vorhersage vor dem Lauf (2026-12-13):** auf f06+f09 (1) Ziele: v17e mae ≤ 0,03 m, v16a ≥ 0,04 m. (2) Gelb-Recall
>   v17e ≥ 0,85, v16a ≤ 0,40. (3) Grün-Fehlalarm v17e ≤ v17c; in task2_1797193615 meldet v16a in ≥ 30 % der Frames mit
>   Gelb im Bild und Grün außerhalb Grün, v17e in ≤ 10 %. (4) Dosen nah an Bande/Tor (|y| > 0,25 oder |x| > 0,5) im
>   Bild: Recall v17e ≥ v16a + 0,10. (5) v17e und v17c liegen bei Zielen und Gelb höchstens 0,03 auseinander.
>   (6) Heim-Bins (code_h0) v17e ≥ 0,95.
>   Schieber-Kopf (nur Kopf, Encoder v16a fest, CV nach Blöcken über alle Gelb-Läufe ab s5, Abstimmung wie live:
>   Stimme = Pixel-Bit und p ≥ 0,1 oder p ≥ 0,5, 3 von 8): (7) v16acy hat auf den GT-Schieber-Frames der Gelb-Läufe
>   f04–f09 p ≥ 0,1 in höchstens 40 %; der neue Kopf in mindestens 60 %. (8) Der neue Kopf fängt im Nachspielen
>   mindestens 2 Gelb-Läufe mehr als v16acy und 1797191009 bleibt abgelehnt.
>   Nachtrag vor v17g (2026-12-13, 22:20): ProveNet hat die Lauf-Nummern verwechselt. Laut Deckenkamera fing
>   task2_1797193615 Grün richtig (Grün bei x = +0,41). Der Grün→Gelb-Fall ist task2_1797194980 (f07: Grün
>   (−0,62; −0,17) vor Tor A, Gelb (0,55; −0,08) vor Tor B, Fang gescheitert), der Gelb-Fehlschlag vor Tor A ist
>   task6_1797193735 (f06). v17e läuft schon mit f07 im Training, daher zusätzlich v17g = v17e ohne f07 (zurück:
>   f06, f07, f09). Vorher gesehen: v16a und v17c auf f06+f09 (`scripts/hexa_block_eval.py`), Bild für Bild
>   task2_1797193615 und die Zusammenfassungen aller 36 Läufe (Dosen im Schieber laut GT). Nicht gesehen: irgendein
>   Wert auf f07. Vorhersage (3) gilt damit für task2_1797194980 statt 1797193615, mit v17g statt v17e: v16a meldet
>   dort in ≥ 30 % der Frames mit Gelb im Bild und Grün außerhalb Grün, v17g in ≤ 10 %.

**Ergebnis — Encoder, f06+f09 (592 Frames, keiner der Encoder hat sie gesehen außer v17f):**

| Encoder | Gelb rec / FA | Grün rec / FA | Ziel-mae (pos / cls) | Dosen an Bande/Tor rec | frei rec | Heim-Bins |
|---|---|---|---|---|---|---|
| v16a | 0,50 / 0,06 | 0,94 / 0,11 | 0,075 / 0,051 | 0,72 | 0,92 | 0,81 |
| v17c | 0,60 / 0,09 | 0,94 / 0,04 | 0,052 / 0,037 | 0,78 | 0,92 | 0,86 |
| v17e | 0,54 / 0,07 | 0,91 / 0,06 | 0,048 / 0,033 | 0,74 | 0,93 | 0,93 |
| v17g | 0,50 / 0,07 | 0,91 / 0,04 | 0,046 / 0,034 | 0,74 | 0,94 | 0,91 |
| v17f (gesehen) | 0,81 / 0,01 | 0,97 / 0,02 | – | 0,88 | 0,97 | 0,93 |

f07 (Grün vor Tor A, Gelb vor Tor B; nur v16a, v17c, v17g haben ihn nicht gesehen): Grün-Recall v16a 0,60,
v17c 0,12, v17g 0,21; Gelb-Fehlalarm 0,09 / 0,33 / 0,26. Grün gemeldet, wo nur Gelb im Bild ist, in
task2_1797194980: v16a 0,33, v17c 0,15, v17g 0,13 (48 Frames).

Bild für Bild (gesehen vor dem Nachtrag zur Vorhersage, nur v16a / v17c): In task6_1797193735 steht Gelb ab
Schritt 56 hinter dem Roboter; beide Encoder melden ein Gelb 0,7–0,85 m voraus, bei (0,45; −0,05) neben der
grünen Dose vor Tor B. Der Gelb-Fehlschlag vor Tor A ist also auch eine Grün→Gelb-Verwechslung auf Distanz,
spiegelbildlich zu 194980. In Schritt 44–55 stand Gelb 0,15–0,20 m vor dem Roboter bei −30° Peilung; beide
Encoder sahen es dort nicht.

**Ergebnis — Schieber-Kopf (Encoder v16a fest, Start v16acy, 236 Episoden, Gelb-Läufe 61):**

| Kopf | GT-Schieber-Frames f04–f09 mit p ≥ 0,1 | Nachspielen: Fang ok / zu früh / falsch | f04–f09 ok | 1797191009 |
|---|---|---|---|---|
| v16acy (live) | 0,18 | 19 / 1 / 3 | 1 von 4 | abgelehnt |
| CV yw 4, l2 1e-3 | 0,87 | 20 / 1 / 3 | 3 von 4 | abgelehnt |
| CV yw 8, l2 1e-4 | 0,94 | 20 / 1 / 7 | 4 von 4 | abgelehnt |
| **CV yw 6, l2 3e-4 → v16acz** | 0,92 | **22 / 1 / 3** | **4 von 4** | abgelehnt |

Nachspielen mit v16acy trifft den Live-Ablauf: 1797195995 fängt dort bei Schritt 39, live nach Schritt 40. Mit
v16acz fängt derselbe Lauf bei Schritt 34 (GT im Schieber ab 31). 1797192565 / 192991 fangen bei 93 / 57 statt
nie / 94. Rot, Grün, Blau bleiben auf den Gelb-Läufen gleich (Recall bei 0,5 R 0,95, G 0,86, B 0,80).

**Vergleich mit der Vorhersage.** (1) nein: v17e Ziel-mae 0,033 (cls) bzw. 0,048 (pos), nicht ≤ 0,03; v16a ≥ 0,04
stimmt. (2) nein: v17e Gelb 0,54, v16a 0,50. (3) nein: Grün-FA v17e 0,06 > v17c 0,04; in 194980 v16a 0,33 (≥ 0,30
stimmt), v17g 0,13 (nicht ≤ 0,10). (4) nein: Bande/Tor 0,74 gegen 0,72. (5) nein: Ziele gleich, Gelb 0,05
auseinander. (6) nein: Heim-Bins 0,93. (7) ja: 0,18 → 0,92. (8) ja: +3 Fänge, 1797191009 abgelehnt.
**2 von 8.**

**Schluss.** Die neuen Läufe helfen dem Encoder auf neuen Aufbauten kaum: Gelb bleibt bei 0,5, Bande/Tor bei
0,74. Was v17f dort zeigt, ist Auswendiglernen der gesehenen Aufbauten. Besser werden Ziele (Fehlalarme ~0,01)
und Heim-Bins (0,81 → 0,91–0,93). Die Positions-Abkürzung aus d21 bleibt: Grün am Tor-A-Ende wird von v17c/g
kaum gesehen und als Gelb gelesen (f07). v16a ist dort besser, verwechselt aber auf Distanz in beide Richtungen.
Für den Encoder fehlen nicht mehr Läufe, sondern Aufbauten, in denen jede Farbe an jedem Ort steht
(Lateinisches Quadrat, wie mit ProveNet besprochen). Der Schieber-Kopf dagegen wird klar besser: v16acz
behält 4 von 4 neuen Gelb-Fängen ohne zusätzlichen Fehlfang. Einschränkungen: ein Seed, Nachspielen in offener
Schleife, nur 6 neue Gelb-Läufe.

**Belege.** `results/hexa_block_eval.jsonl`, `results/hexa_range_eval.jsonl`, `results/hexa_cip_tune.jsonl`
(Zeilen mit `"blocks": true`); Encoder und Kopf `hexa_percept_v17e/f/g_s0.pt`, `hexa_percept_v16acz_s0.pt`
in der Ablage; Jobs 20261213-221408 / 221409 / 221624.

## 2026-12-14 — Gelb im Schieber: v16acz im Lateinischen Quadrat, Farbkopf, Pixel-Regel

**Frage.** Warum stimmt der Schieber-Kopf v16acz live im Quadrat (q01–q04) so selten für Gelb, obwohl Block-CV
und Nachspielen gut aussahen? Hilft ein Kopf, der nur Farbe sieht?

**Gemacht.** `scripts/hexa_cip_color.py` (neu): logistische Regression auf 42 Farbmerkmalen der unteren Fovea
(Farbton-Anteile in 12 Fächern, Grauanteil, Helligkeit; drei Bildbereiche), Gelb ×4 auf Positiven und harten
Negativen, trainiert auf allen Live-Läufen ab s5 außer q01–q04, geprüft auf q01–q04 (1131 Frames, 95 mit Gelb im
Schieber laut GT). Ohne Vorhersage dazu: Nachspielen von ProveNets `--capture-pixel-strong N` (Fang ohne
Kopf-Gate bei N von 8 Pixel-Treffern) mit v16acz-Gate 0,1, 65 Gelb-Läufe.

Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - Gelb-Schieber-Kopf live schwach (ProveNet, Quadrat Q1–Q3: v16acz stimmt 1/79, 6/81, in Q3 nur 2 von 56
>   GT-Schieber-Schritten mit p ≥ 0,1). Gesehen: in task6_1797230995 geloggt = offline (kein Übertragungsfehler) und
>   die Bilder: Gelb füllt unten die Fovea, Hintergrund Ecke mit Regal. Vermutung: der lineare Kopf auf dem Latent
>   hängt am Hintergrund; die Block-CV über f01–f09 war zu optimistisch, weil die f-Blöcke denselben Tag und Raum
>   teilen. Test: ein Farbmerkmal-Kopf (logistische Regression auf Farbhistogrammen der unteren Fovea-Hälfte, kein
>   Encoder), trainiert auf allen Live-Läufen ab s5 außer q01–q04, geprüft auf q01–q04.
>   **Vorhersage vor dem Lauf (2026-12-14):** (5) v16acz hat auf den GT-Schieber-Frames für Gelb in q01–q04 p ≥ 0,1
>   in höchstens 30 %. (6) Der Farbkopf erreicht dort p ≥ 0,5 in mindestens 70 %, bei einem Fehlalarm auf harten
>   Negativen (Pixel-Bit an, Gelb > 0,22 m) nicht über dem von v16acz bei 0,1. (7) Im Nachspielen (Stimme = Pixel-Bit
>   und Farbkopf ≥ 0,5, 3 von 8) fängt er die drei Q-Gelb-Läufe mit Gelb im Schieber (Q1–Q3) je höchstens 3 Schritte
>   nach dem ersten GT-Schieber-Schritt, und 1797191009 bleibt abgelehnt.

**Ergebnis.** Auf q01–q04, Anteil GT-Schieber-Frames über der Schwelle / Fehlalarm auf harten Negativen:

| Kopf | p ≥ 0,1 | p ≥ 0,5 | harte Negative bei 0,1 / 0,5 |
|---|---|---|---|
| v16acz | 0,26 | 0,12 | 0,04 / 0,00 |
| Farbkopf | 0,94 | 0,80 | 0,26 / 0,21 |

Auf seinen eigenen Trainingsläufen erkennt der Farbkopf Gelb nur zu 0,24 (bei 0,5); im Quadrat ist alles gelber
und heller. Nachspielen mit Farbkopf-Gate 0,5: Q1 und Q2 falsch gefangen (Schritt 21 bzw. 4, Gelb weit weg), Q3
bei Schritt 39 (GT ab 35).

Pixel-Regel (ohne Vorhersage), Fänge ok / zu früh / falsch auf 65 Gelb-Läufen: aus 23 / 1 / 3; N = 8: 24 / 1 / 4
(Q3 gefangen bei 45, neu falsch 1796843037); N = 7: 23 / 1 / 5 (Q2 falsch); N ≤ 6: 7 und mehr falsch (Q1, Q2, Q4).
1797191009 bleibt in allen Fällen abgelehnt.

Q4 Gelb am Tor-A-Ende (task6_1797231854, nicht vorhergesagt, Bild für Bild): v16a sieht Gelb nur in Schritt 19
(p 0,80 bei 0,6 m), danach trotz GT im Bild meist p < 0,2; ab Schritt 67 meldet es ein Gelb geradeaus (p bis 0,98
bei ~0,7 m), während Gelb seitlich hinten steht. v17f (hat das Quadrat nie gesehen) sieht Gelb in Schritt 19–45
durchgehend (p 0,76–1,0) und kein Phantom.

**Vergleich mit der Vorhersage.** (5) ja: 0,26. (6) nein: Recall 0,80 erreicht, aber Fehlalarm 0,21 statt ≤ 0,04.
(7) nein: falsche Fänge in Q1 und Q2, Q3 erst 4 Schritte nach GT. **1 von 3.**

**Schluss.** Die Block-CV über f01–f09 (92 %) war für den Schieber-Kopf viel zu optimistisch: die f-Blöcke teilen
Tag, Raum und Licht, das Quadrat nicht. Der lineare Kopf auf dem Latent hängt am Hintergrund; reine Farbe hängt
am Licht. Beides trennt „Gelb im Schieber“ nicht robust von „Gelb 20–40 cm voraus“. Für live bleibt die
Kombination Kopf-Gate 0,1 plus Pixel 8 von 8 die beste der geprüften Regeln. Ein besserer Kopf braucht Aufbauten
mit wechselndem Hintergrund im Training und eine Prüfung auf einem ganz neuen Tag.

**Belege.** `results/hexa_cip_color.jsonl`; Nachspielen der Pixel-Regel mit einem Scratch-Skript nach der Regel in
`HexaPush/robot/live_fsm.py` (Zahlen oben).

## 2026-12-14 — HexaPush v17h/i aus dem Lateinischen Quadrat

**Frage.** Hilft das Lateinische Quadrat (jede Farbe einmal an jedem Ort) dem Encoder auf ungesehenen Aufbauten,
vor allem gegen die Positions-Abkürzung „am Tor-A-Ende steht Gelb“? Und taugt `v17h` (alle Daten) für live?

**Gemacht.** Worker-Jobs `v17i` (Rezept v17f + q01 + q02, zurückgehalten q03 + q04) und `v17h` (v17f + q01–q04),
Export `real_overhead_v15`. Geprüft mit `scripts/hexa_block_eval.py --encoders v16a v17f v17i v17h --series
q03,q04` (650 Frames). v17h hat q03/q04 im Training, seine Zeilen sind keine Prüfung. Den gemeinsam trainierten
Schieber-Kopf von v17i habe ich nicht geprüft.

Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - HexaPush v17h/i aus dem Lateinischen Quadrat (ProveNet, Nutzer-Freigabe 2026-12-14): Export `real_overhead_v15`
>   mit q01–q04 (je R/G/B/Y; jede Farbe einmal am Tor-A-Ende, Tor-B-Ende und an beiden Seiten). v17i = Rezept v17f
>   + q01 + q02, zurückgehalten q03 + q04 (Q3: Gelb am Tor-B-Ende, Grün an der Seite −y; Q4: Gelb am Tor-A-Ende,
>   Grün an der Seite +y). v17h = v17f + q01–q04, nur für live. Vorher gesehen: Export-Zeilen der 16 Läufe,
>   ProveNets Meldung (R/G/B 12/12, Gelb 2/4, Q4-Gelb am Tor-A-Ende nie näher als 0,43 m) und in q03 Bilder und
>   Schieber-Kopf-Werte von task6_1797230995; keine Encoder-Ausgabe auf q01–q04.
>   **Vorhersage vor dem Lauf (2026-12-14):** auf q03+q04 (1) Gelb-Recall v17i ≥ v16a + 0,10, und v17f
>   (kein Quadrat gesehen) ≤ 0,60. (2) Grün gemeldet, wo nur Gelb im Bild ist: v17i ≤ v16a. (3) Dosen an Bande/Tor:
>   Recall v17i ≥ v17f + 0,05. (4) Heim-Bins v17i ≥ 0,90.

**Ergebnis.** q03 + q04, Sichtbarkeit Recall / Fehlalarm:

| Encoder | Gelb | Grün | Blau | Tor A | Tor B | Grün statt Gelb | Bande/Tor rec | Heim-Bins | Tor-Fehler |
|---|---|---|---|---|---|---|---|---|---|
| v16a | 0,56 / 0,08 | 0,96 / 0,10 | 0,83 / 0,03 | 0,82 / 0,17 | 0,76 / 0,12 | 0,15 | 0,80 | 0,68 | 0,111 |
| v17f | 0,57 / 0,03 | 0,97 / 0,18 | 0,76 / 0,01 | 0,87 / 0,01 | 0,88 / 0,07 | 0,32 | 0,78 | 0,88 | 0,087 |
| v17i | 0,53 / 0,02 | 0,97 / 0,02 | 0,76 / 0,01 | 0,85 / 0,09 | 0,90 / 0,06 | 0,04 | 0,77 | 0,87 | 0,107 |
| v17h (gesehen) | 0,93 / 0,00 | 0,97 / 0,01 | 0,93 / 0,01 | 1,00 / 0,01 | 0,97 / 0,01 | 0,02 | 0,94 | 0,94 | 0,094 |

„Grün statt Gelb“ = Anteil der Frames mit nur Gelb im Bild, in denen Grün gemeldet wird (175 Frames). Bei v17f
kommt es fast ganz aus task6_1797230995 (0,72); v17i 0,03 dort. In q04 meldet v17i nie Grün statt Gelb (v16a 0,13–0,41).

**Vergleich mit der Vorhersage.** (1) nein: v17i 0,53 gegen v16a 0,56 (v17f ≤ 0,60 stimmt). (2) ja: 0,04 gegen
0,15. (3) nein: 0,77 gegen 0,78. (4) nein: 0,87. **1 von 4.**

**Schluss.** Zwei Quadrat-Läufe im Training heben den Gelb-Recall auf neuen Aufbauten nicht; Gelb bleibt bei
etwa 0,55 für alle ungesehenen Encoder. Sie brechen aber die Positions-Abkürzung: Grün-Fehlalarm 0,10 → 0,02,
Grün statt Gelb 0,15 → 0,04, Tor-A-Fehlalarm 0,17 → 0,09, Heim-Bins 0,68 → 0,87. v17i ist auf q03/q04 in keinem
Maß deutlich schlechter als v16a außer Blau (0,76 gegen 0,83) und Gelb (−0,03). Für live daher `v17h` als
Encoder vertretbar; der Gewinn liegt bei weniger Phantomen, nicht bei mehr Gelb. Gelb braucht mehr echte
Aufbauten mit Gelb an wechselnden Orten und Hintergründen.

**Belege.** `results/hexa_block_eval.jsonl` (4 Zeilen q03,q04); Jobs `20261214-080845-hexa_percept_v17i`,
`20261214-080846-hexa_percept_v17h`; Encoder auf dem Share `hexa_percept_v17{h,i}_s0.pt`.

## 2026-12-14 — HexaPush live h1: Gelb als Grün gefangen (task2_1797243551), ohne Vorhersage

**Frage.** Warum fuhr der Roboter live mit `v17h` + Schieber-Kopf `v16acz` im Grün-Lauf task2_1797243551 zu Gelb
(+0,31, −0,22) statt zu Grün (−0,57, −0,06) am Tor-A-Ende und fing es als Grün (ProveNet, Serie h1)?

**Gemacht.** Offline nachgespielt mit v17h, v16a, v17f auf den geloggten Bildern; GT aus der Überkopf-Kamera.
Ohne Vorhersage (Diagnose eines Einzelfalls).

**Ergebnis.** Grün war in der ganzen Fangphase nie im Bild. Schritt 8–14 meldet v17h ein Phantom-Grün (p 0,7–0,96)
bei etwa 0,6 m geradeaus neben der echten roten Dose (Rot richtig); v16a meldet dort ein Phantom-Gelb. Rot kommt in
Schritt 25–33 in den Schieber und wird zu Recht nicht gefangen. In Schritt 58–63 steht Gelb 0,25–0,31 m voraus,
Blick Richtung Tor-A-Ende: alle drei Encoder lesen es als Grün (v17h p bis 0,98, v16a 0,93–0,99, v17f 0,64–0,99),
Gelb-p meist unter 0,3. Ab Schritt 64 ist Gelb im Schieber; das grüne Pixel-Bit feuert in 64, 70, 71 (3 von 8)
und löst den Fang aus. Der Schieber-Kopf v16acz sagt in Schritt 55–71 Grün ≤ 0,03 und Gelb bis 0,99.

**Schluss.** Kein v17h-eigener Fehler: v16a hätte Gelb aus der Nähe ebenso für Grün gehalten. Die Prüfung
„Grün statt Gelb“ auf q03/q04 hat diese Nahsicht vor dem Tor-A-Ende offenbar nicht abgedeckt (nicht
nachgezählt). Ein Kopf-Gate 0,1 auch für Grün hätte diesen Fehlfang verhindert; ProveNet prüft das im
Nachspielen auf Verlust echter Grün-Fänge. Gebraucht werden Live-Läufe mit Gelb nah vor dem Tor-A-Ende und Grün
nah vor dem Tor-B-Ende.

**Belege.** Scratch-Skript im Scratchpad (Werte oben); Lauf `HexaPush/data/episodes/live_fsm/live_fsm_live_task2_1797243551.npz`.

## 2026-12-14 — HexaPush h1–h9: Encoder v17j/k und Schieber-Kopf mit Nah-Negativen

**Frage.** Helfen die 30 Live-Läufe h1–h9 (v17h + v16acz) dem Encoder bei Gelb nah am Tor-A-Ende, und verhindern
harte Nah-Negative (Dose 0,15–0,40 m voraus, nicht im Schieber) Frühfänge des Schieber-Kopfs, ohne Fänge zu kosten?

**Gemacht.** Export `real_overhead_v16` (46552 Bilder). Worker: `v17k` (v17h-Rezept + h01–h06) und `v17j` (+ h01–h09).
`hexa_block_eval.py --encoders v16a v17h v17k v17j --series h07,h08,h09` (789 Bilder; v17h hat keine h-Serie
gesehen, v17j alle). Kopf: `hexa_cip_tune.py --bases v16acz v17h --yw 6 --l2 3e-4 --cols 1 3 --block-prefix f,q,h`
mit und ohne `--near-neg` (284 Episoden, jede Serie f/q/h eine Falte), Nachspielen mit der Live-Regel ab h7
(Stimme = Pixel-Bit und p ≥ 0,1, Fang bei 3 von 8 oder Pixel 8 von 8). Ohne Vorhersage dazu: die eigenen Köpfe von
v16acz, v17h und v17k auf h07–h09 (Scratch-Skript). Die nachgerechneten Kopf-Werte stimmen mit den live
geloggten `learned_cip_p` überein (geprüft an 1797244180 und 1797252751).

Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - HexaPush Trainingsauftrag h1–h9 (ProveNet, Nutzer 2026-12-14): 30 Live-Läufe mit v17h + v16acz (Gate 0,1 für
>   Grün und Gelb, Pixel 8 von 8, ab h7 Kopf nur mit Pixel-Bit), Export `real_overhead_v16`. Gelb 3/7; Schwachstellen
>   Gelb nah am Tor-A-Ende (h3, h7 nie gefangen) und Frühfänge mit der Dose 16–26 cm voraus (h4 Kopf allein, h9 Pixel
>   + Kopf, h6 Grün Kopf allein). (a) Encoder: `v17k` = Rezept v17h + h01–h06, zurückgehalten h07–h09 (Gelb am
>   Tor-A-Ende h07/h08, am Tor-B-Ende h09); `v17j` = v17h + h01–h09, nur für live. (b) Schieber-Kopf:
>   `hexa_cip_tune.py --cols 1 3 --near-neg --block-prefix f,q,h` (jede Serie f/q/h eine Falte; harte Negative auch
>   jedes Bild mit der Dose 0,15–0,40 m voraus und nicht im Schieber), Basen v16acz und v17h, jeweils mit und ohne
>   `--near-neg`; Nachspielen mit der Live-Regel ab h7. Vorher gesehen: nur ProveNets Meldungen zu h1–h9 und mein
>   Nachspielen von task2_1797243551 (Eintrag oben); keine Encoder- oder Kopf-Ausgabe auf h2–h9. Hinweis: h4 247718
>   (Kopf allein) blockt die Regel ab h7 schon mit dem alten Kopf.
>   **Vorhersage vor dem Lauf (2026-12-14):** (1) Gelb-Recall auf h07–h09: v17k höchstens 0,05 über v17h (die
>   h-Läufe helfen dem Encoder kaum, wie f und q). (2) Grün statt Gelb auf h07–h09: v17k ≤ 0,05. (3) Mit
>   `--near-neg` hat der Gelb-Kopf (Basis v16acz, Block-CV) im Nachspielen mit der Live-Regel auf allen Gelb-Läufen
>   mindestens 2 falsche + frühe Fänge weniger als v16acz, und h9 252751 wird nicht mehr früh gefangen. (4) Das
>   kostet höchstens 2 richtige Gelb-Fänge. (5) Basis v17h: Anteil GT-Schieber-Bilder mit Gelb-p ≥ 0,1 (Block-CV)
>   mindestens 0,10 über Basis v16acz. (6) Grün: h6 249917 wird mit `--near-neg` nicht gefangen, richtige Grün-Fänge
>   höchstens 2 weniger als mit v16acz.

**Ergebnis.** Encoder auf h07–h09, Recall / Fehlalarm:

| Encoder | Gelb | Grün | Tor A | Grün statt Gelb | Bande/Tor rec | Heim-Bins | Tor-Fehler |
|---|---|---|---|---|---|---|---|
| v16a | 0,58 / 0,17 | 0,82 / 0,12 | 0,88 / 0,02 | 0,23 | 0,78 | 0,74 | 0,140 |
| v17h | 0,68 / 0,07 | 0,84 / 0,07 | 0,96 / 0,00 | 0,08 | 0,83 | 0,87 | 0,115 |
| v17k | 0,68 / 0,03 | 0,88 / 0,06 | 0,95 / 0,00 | 0,13 | 0,84 | 0,86 | 0,098 |
| v17j (gesehen) | 0,90 / 0,01 | 0,92 / 0,02 | 1,00 / 0,00 | 0,02 | 0,93 | 0,94 | 0,082 |

Schieber-Kopf, Block-CV, Nachspielen auf 72 Gelb-Episoden (36 mit Gelb im Schieber), Fänge ok / früh / falsch;
„alt“ = gespeicherter Kopf (hat f und q zum Teil gesehen, h nicht):

| Basis | GT-Bilder Gelb p ≥ 0,1 (CV) | Gelb alt | Gelb CV ohne Nah-Neg. | Gelb CV mit Nah-Neg. | Grün alt / CV mit Nah-Neg. |
|---|---|---|---|---|---|
| v16acz | 0,65 / 0,60 mit Nah-Neg. | 16 / 2 / 1 | 17 / 3 / 2 | 12 / 2 / 2 | 41 / 42 ok, 0–1 falsch |
| v17h | 0,78 / 0,76 mit Nah-Neg. | 16 / 2 / 1 | 16 / 2 / 1 | 15 / 2 / 1 | 41 / 40 ok, 0 falsch |

Auf den h-Serien fangen die Köpfe mit Nah-Negativen kein Gelb mehr (v16acz alt 2, v17h alt 1). Die Episoden enden
beim Live-Fang, die ok-Zahlen sind daher Untergrenzen. h4 247718 und h6 249917 (Kopf allein) blockt die Live-Regel
ab h7 schon mit dem alten Kopf. h9 252751: GT zeigt Gelb ab Schritt 15 im Schieber (r 0,18 m, nach dem Fang in
Schritt 14 und dem Nudge); das Nachspielen zählt den Fang mit v16acz daher als ok, v17h und alle Nah-Neg.-Köpfe
fangen dort nicht. Eigene Köpfe auf h07–h09 (ohne Vorhersage): Anteil p ≥ 0,1 bei Gelb 0,15–0,40 m voraus und
nicht im Schieber: v16acz 0,105, v17h 0,039, v17k 0,013 (76 Bilder); Gelb gefangen: v16acz h9 (Grenzfall), v17h h8,
v17k keinen; Grün 3/3 bei allen.

**Vergleich mit der Vorhersage.** (1) ja: v17k 0,68 = v17h 0,68. (2) nein: 0,13 (v17h 0,08). (3) nein: 4 statt 3
frühe + falsche; h9 ja nicht gefangen. (4) nein: 4 Fänge weniger. (5) ja: 0,76 gegen 0,60. (6) ja: h6 nicht
gefangen (auch nicht mit dem alten Kopf), Grün 42 gegen 41. **3 von 6.**

**Schluss.** Die h-Läufe helfen dem Encoder auf zurückgehaltenen Serien nicht messbar (Gelb 0,68 wie v17h); v17h
selbst ist auf den neuen Aufbauten klar besser als v16a (Gelb 0,58 → 0,68, Grün statt Gelb 0,23 → 0,08). Harte
Nah-Negative kosten echte Gelb-Fänge, weil „Gelb 15–25 cm voraus“ und „Gelb gerade im Schieber“ im Latent kaum zu
trennen sind; nicht übernehmen. Der eigene Kopf von v17h meldet Gelb aus der Nähe seltener (0,04 gegen 0,11) und
generalisiert besser (0,78 gegen 0,65), fängt aber auf den h-Serien nicht mehr. Empfehlung: Encoder v17h oder v17j
(kein Beleg für einen Unterschied), Kopf v16acz oder v17h als A/B-Serie; Regel ab h7 behalten. Gelb nah am
Tor-A-Ende bleibt ein Wahrnehmungsproblem (Gelb-Recall 0,68).

**Belege.** `results/hexa_block_eval.jsonl` (4 Zeilen h07,h08,h09), `results/hexa_cip_tune.jsonl` (4 Zeilen
cols [1, 3]); Jobs `20261214-143834-hexa_percept_v17k`, `20261214-143835-hexa_percept_v17j`.

## 2026-12-15 — HexaPush Gelb-Peilung am Tor-A-Ende: v17l/v17m auf zurückgehaltenen ab03, k04, ta01

**Frage.** ProveNets Nachmittagsläufe (2026-12-14) zeigten Gelb am Tor-A-Ende als Schwachstelle: in ab3 überschießt
der Roboter, in ta1 sieht er Gelb nie. Hilft Training mit den neuen Serien der Gelb-Peilung und dem Gelb-Recall dort,
und hilft ein größerer Live-Anteil je Schritt (`--ov-n 12` statt 6)?

**Gemacht.** Export `real_overhead_v17` (48529 Bilder). `v17l` = Rezept v17j + ab01, ab02, k01–k03; `v17m` = wie
v17l mit `--ov-n 12`. Zurückgehalten ab03, k04, ta01 (875 Bilder; Gelb nur am Tor-A-Ende, in ta01 auch R/G/B dort).
Gemessen mit `scripts/hexa_bearing_eval.py` (Peilfehler gegen die Deckenkamera, nur Bilder mit Dose im Bild und
vom Encoder erkannt, p > 0,5) und `scripts/hexa_block_eval.py` (Recall / Fehlalarm). Vorhersage vor dem Lauf
(wörtlich aus „Laufend / offen“):

> - HexaPush Gelb-Peilung am Tor-A-Ende (ProveNet, Nutzer gibt Nachttraining frei 2026-12-14): Export
>   `real_overhead_v17` mit ab01–ab03, k01–k04 (ProveNets f1–f4), ta01. Vorher gesehen (ohne Vorhersage gemessen,
>   `scripts/hexa_bearing_eval.py`, alle acht neuen Serien, keiner der Encoder hat sie gesehen): v17h peilt Gelb
>   schlechter als R/G/B (Median |Fehler| 9,8° gegen 4,8/5,9/7,0°, Anteil > 15° 0,28 gegen 0,05/0,12/0,19), Blau am
>   Tor-A-Ende hat +13° Versatz; v17j Gelb 7,8°, > 15° 0,23; in ab3 (1797273600, Schritt 63–66) hält v17h Gelb bei
>   −3 bis −11°, während die GT-Peilung −2 → +22° läuft, v17j folgt (−8, 5, 8, 26). Plan: zurückgehalten ab03, k04,
>   ta01 (Gelb ganz am Tor-A-Ende, in ta01 auch R/G/B dort); `v17l` = Rezept v17j + ab01, ab02, k01–k03; `v17m` = wie
>   v17l mit `--ov-n 12` statt 6 (doppelt so viele Live-Bilder je Schritt); danach `v17n`/`v17o` = dieselben mit allen
>   acht Serien, nur für live. Die Trainingsserien sind nach Aufstellung gemischt: Gelb am Tor-A-Ende (ab02, k01, k02)
>   und am Tor-B-Ende (ab01, k03), R/G/B am Tor-A-Ende in k03 und den älteren Serien.
>   **Vorhersage vor dem Lauf (2026-12-14):** auf ab03 + k04 + ta01: (1) Gelb-Peilung v17l: Median |Fehler| höchstens
>   1,5° besser oder schlechter als v17j (die neuen Serien helfen kaum). (2) v17m: Gelb-Recall mindestens 0,05 über
>   v17l. (3) Gelb-Fehlalarm (Gelb gemeldet, nicht im Bild) bei v17l und v17m ≤ 0,03. (4) Gelb 0,4–0,7 m am
>   Tor-A-Ende: Sektor richtig bei v17m ≥ 0,80.

**Ergebnis.** Gelb auf ab03 + k04 + ta01:

| Encoder | Recall | Fehlalarm | Median \|Fehler\| | Anteil > 15° | Sektor richtig | 0,4–0,7 m Tor A: \|Fehler\| / Sektor |
|---|---|---|---|---|---|---|
| v17h | 0,68 | 0,021 | 11,0° | 0,39 | 0,74 | 9,2° / 0,66 |
| v17j | 0,60 | 0,021 | 9,4° | 0,22 | 0,71 | 9,1° / 0,72 |
| v17l | 0,55 | 0,023 | 8,1° | 0,16 | 0,78 | 8,1° / 0,88 |
| v17m | 0,66 | 0,029 | 8,7° | 0,24 | 0,71 | 7,0° / 0,71 |

Die anderen Farben, Median |Fehler| (Anteil > 15°): Rot v17h 4,8° (0,04), v17l 4,7° (0,05), v17m 4,9° (0,07); Grün
7,0° (0,16), 3,4° (0,08), 4,9° (0,13); Blau 7,6° (0,25), 8,2° (0,23), 9,3° (0,35). Blau 0,4–0,7 m am Tor-A-Ende
(68 Bilder) bleibt bei allen zu weit links (+11 bis +16°), v17m dort am schlechtesten (Sektor 0,44 gegen v17h 0,55,
v17l 0,65). Grün statt Gelb: v17h 0,01, v17j 0,00, v17l 0,04, v17m 0,02 (117 Bilder). Tor-Fehler 0,111 / 0,101 /
0,091 / 0,097 m. In ab3 (1797273600, ohne Vorhersage) Schritt 63–66, GT −2, 6, 14, 22°: v17h −7, −9, −3, −11;
v17j −8, 5, 8, 26 (in 66 nur p 0,17); v17l −19, 13, 17, 21; v17m −4, −1, 12, 8.

**Vergleich mit der Vorhersage.** (1) ja: v17l 8,1° gegen v17j 9,4° (1,3° besser, knapp innerhalb). (2) ja: 0,66
gegen 0,55. (3) ja: 0,023 und 0,029. (4) nein: v17m 0,71 (v17l 0,88). **3 von 4.**

**Schluss.** Die neuen Serien verbessern die Gelb-Peilung auf ungesehenen Aufbauten etwas (v17l: Anteil > 15° 0,39
→ 0,16 gegenüber v17h, Sektor in 0,4–0,7 m am Tor A 0,66 → 0,88; ab3 wird richtig verfolgt), kosten aber
Gelb-Recall (0,68 → 0,55). Mehr Live-Bilder je Schritt (v17m) holen den Recall zurück (0,66), die Peilung liegt
dazwischen, Blau am Tor A wird schlechter. Kein Kandidat ist überall besser; alles ein Seed, die Gelb-Zellen haben
nur 40–90 Bilder aus drei Serien. Blau am Tor-A-Ende hat einen festen Versatz, den keiner der Encoder behebt
(Hintergrund am Tor A?). Für live: `v17n` (Rezept v17l mit allen acht Serien) für die Peilung, `v17o` (Rezept v17m)
falls Gelb dort zu selten gesehen wird; beide nicht ehrlich prüfbar, Entscheidung als A/B-Serie live.

**Belege.** `results/hexa_bearing_eval.jsonl` und `results/hexa_block_eval.jsonl` (je 4 Zeilen ab03,k04,ta01); Jobs
`20261214-225057-hexa_percept_v17l`, `20261214-225058-hexa_percept_v17m`.

## 2026-12-15 — HexaPush Gelb-Fehlalarm auf dem Nachbartisch hinter Tor A: v17p

**Frage.** In der A/B-Serie n1 (v17n) / o1 (v17o) fängt der Roboter Gelb am Tor-A-Ende nicht: die Kamera meldet
Gelb nah voraus, wo nur helles gelbes Holz hinter Tor A ist (zuerst als Möbel gemeldet; laut Nutzer ein etwas
erhöhter Nachbartisch neben dem Spieltisch). Mit abgedeckter Ecke (c1) gefangen. Verschwindet der Fehlalarm, wenn
diese Bilder als normale Negative („Gelb nicht im Bild“, von der Deckenkamera beschriftet) ins Training gehen, ohne
dass Gelb aus der Nähe verloren geht?

**Gemacht.** Export `real_overhead_v18` (49633 Bilder) mit j01, n01, o01, c01. `v17p` = Rezept v17n + n01, c01;
zurückgehalten j01 (Gelb nah, gleiche Aufstellung) und o01 (Fehlalarm). ProveNets ausgewählte Schritte geprüft:
Gelb laut GT nicht im Bild in n1 20 von 21, o1 45 von 45, alle vertrauenswürdig. Messung `scripts/hexa_cabinet_fa.py`
(Fehlalarm), Scratch-Skript `bear1.py` (Gelb nah, ungefiltert), `scripts/hexa_block_eval.py` (j01, o01).
Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - HexaPush Gelb-Fehlalarm auf dem hellen Holzmöbel hinter Tor A (ProveNet, Nutzer-Auftrag 2026-12-15): A/B n1
>   (v17n) / o1 (v17o) fangen Gelb am Tor-A-Ende nicht, die Kamera meldet Gelb nah, wo nur das Möbel ist; mit
>   abgedecktem Möbel (c1) gefangen. Export `real_overhead_v18` mit j01, n01, o01, c01 (die Möbel-Bilder sind dort
>   vertrauenswürdige Negative „Gelb nicht im Bild“, kein eigener Verlust). `v17p` = Rezept v17n + n01, c01,
>   zurückgehalten j01 und o01; `v17q` = + alle vier, nur für live. Vorher gesehen (ohne Vorhersage,
>   `scratchpad/moeb.py`): Gelb p > 0,5 auf den vertrauenswürdigen Gelb-Negativen des Gelb-Laufs von o01 (109 Bilder)
>   v16a 0,68, v17h 0,33, v17j 0,25, v17k 0,60, v17l 0,37, v17m 0,13, v17n 0,33, v17o 0,48; auf ProveNets 45
>   ausgewählten Möbel-Schritten von o1 v17n 0,44 (die Auswahl stammt vom Live-Netz v17o, daher dort 1,00); auf dem
>   Gelb-Lauf von j01 Gelb unter 0,35 m erkannt (40 Bilder, ungefiltert) v17n 28.
>   **Vorhersage vor dem Lauf (2026-12-15):** (1) v17p Gelb-Fehlalarm auf den 109 Gelb-Negativen von o01 ≤ 0,15
>   (v17n 0,33). (2) Auf den 45 Möbel-Schritten von o1 ≤ 0,20 (v17n 0,44). (3) Gelb unter 0,35 m auf dem
>   j01-Gelb-Lauf mindestens 25 von 40 (v17n 28; die Negative kosten kaum Recall). (4) Recall Rot/Grün/Blau auf j01 +
>   o01 je höchstens 0,03 unter v17n.

**Ergebnis.** Gelb p > 0,5 auf Bildern ohne Gelb und Gelb-Recall auf dem Gelb-Lauf von j01, v17n → v17p:

| Messung | v17n | v17p |
|---|---|---|
| o01 Gelb-Lauf, 109 Gelb-Negative (zurückgehalten) | 0,33 | 0,01 |
| o1, ProveNets 45 Tisch-Schritte (zurückgehalten) | 0,44 | 0,02 |
| n01 Gelb-Lauf, 110 Gelb-Negative (gesehen) | 0,19 | 0,00 |
| j01 Gelb < 0,35 m erkannt (40 Bilder) | 28 | 28 |
| j01 Gelb 0,35–0,7 m erkannt (17 Bilder) | 6 | 13 |

Auf j01 + o01 (Block-Auswertung) Recall / Fehlalarm: Gelb 0,68 / 0,094 → 0,79 / 0,027; Rot 0,93 → 0,95, Grün 0,91
→ 0,91, Blau 0,80 → 0,79; Tor A 0,99 → 0,96, Tor-Fehler 0,087 → 0,080 m, Heim-Bins 0,86 → 0,92.

**Vergleich mit der Vorhersage.** (1) ja: 0,01. (2) ja: 0,02. (3) ja: 28 von 40. (4) ja: Rot +0,01, Grün 0,00,
Blau −0,01. **4 von 4.**

**Schluss.** Der Fehlalarm war ein Hintergrund, den das Training nie als „kein Gelb“ gesehen hatte; ein Lauf mit
diesem Hintergrund genügt, um ihn auf einem anderen Lauf derselben Aufstellung abzustellen, und Gelb wird dort eher
besser erkannt. Einschränkung: o01 ist dieselbe Aufstellung und derselbe Tisch wie n01 (anderer Lauf, anderes Netz
live); ob andere helle Holzflächen ebenso Gelb auslösen, ist nicht geprüft. Für live `v17q` (alle vier Serien).

**Belege.** `results/hexa_block_eval.jsonl` (2 Zeilen j01,o01); `scripts/hexa_cabinet_fa.py`; Job
`20261215-153307-hexa_percept_v17p`.

## 2026-12-15 — HexaPush Gelb nah an der +y-Bande: Entfernungs-Kopf liest richtig, v17r

**Frage.** Fehlfang vq2 task6_1797353435 (v17q): Gelb 7 cm vor der +y-Bande, der Code meldet dist 0 ab GT 0,24 m,
der Roboter hält, die Pixel-Regel fängt, die Dose ist nie im Schieber. ProveNet (Nutzer-Auftrag) bat, den
Entfernungs-Kopf so nachzutrainieren, dass dist 0 erst unter etwa 0,18 m GT kommt. Liest der Kopf an der Bande zu
nah, und ändern die neuen Serien daran etwas?

**Gemacht.** Neues Skript `scripts/hexa_range_wall_eval.py` (Entfernung aus dem Kopf, dist_cls, gegen die
Deckenkamera; je Farbe × Bande/frei × GT-Bin; Übereinstimmung des Code-v0-Bins). Export `real_overhead_v19` mit
vq01 (ProveNets q1) und vq02. `v17r` = Rezept v17q + vq01, zurückgehalten vq02; `v17s` = + beide, für live. Auf das
Ziel „dist 0 unter 0,18 m“ wurde nicht trainiert (es verlangt falsche Entfernungs-Labels). Vorhersage vor dem Lauf
(wörtlich aus „Laufend / offen“):

> - HexaPush Gelb nah an der +y-Bande „zu früh nah“ (ProveNet, Nutzer-Auftrag 2026-12-15): Fehlfang vq2
>   task6_1797353435 (v17q), Gelb 7 cm vor der +y-Bande; Code-Entfernung dist 0 ab GT 0,24 m, Roboter hält, Pixel-Regel
>   (8 von 8, maxdist 1) fängt, Dose nie im Schieber. Export `real_overhead_v19` mit vq01 (ProveNets q1) und vq02.
>   Vorher gesehen (ohne Vorhersage): Schritt für Schritt auf diesem Lauf liest der Entfernungs-Kopf (dist_cls) Gelb
>   auf 1–2 cm genau (GT 0,24 → v17q 0,23–0,24, v17h 0,22–0,24); dist 0 heißt im Code v0 r − 0,085 < 0,15, also
>   r < 0,235 m – der Code meldet „nah“ genau dort, wo die Dose ist. `scripts/hexa_range_wall_eval.py` auf vq01 + vq02
>   (von keinem Netz gesehen): Median |Fehler| je Farbe 0,8–2,8 cm, an der Bande wie frei; Gelb v17q leicht zu nah
>   (Median −1,6 cm, 0,3–0,7 m −3,5 bis −3,8 cm), Bin zu nah 0,11 (v17h 0,12). Das gewünschte Ziel „dist 0 erst unter
>   0,18 m GT“ ist mit richtigen Labels nicht erreichbar (es verlangt eine andere Bin-Grenze im Code oder in der FSM),
>   ich trainiere den Kopf nicht auf falsche Entfernungen. Trotzdem neue Netze mit den Daten: `v17r` = Rezept v17q +
>   vq01, zurückgehalten vq02; `v17s` = + beide, für live.
>   **Vorhersage vor dem Lauf (2026-12-15):** auf vq02: (1) Gelb dist_cls Median |Fehler| unter 0,45 m bei v17r
>   höchstens 1 cm besser oder schlechter als v17q. (2) Im Gelb-Lauf task6_1797353435 erreicht v17r Code-dist 0 (aus
>   dist_cls) zuerst bei GT r ≥ 0,22 m (wie v17q, also nicht erst bei 0,18 m). (3) Gelb-Fehlalarm auf vq02 ≤ 0,03
>   für v17r. (4) Recall Rot/Grün/Blau auf vq02 je höchstens 0,03 unter v17q.

**Ergebnis.** Auf vq02 (v17q hat es nie gesehen, v17r auch nicht), Entfernung dist_cls, Median |Fehler| / Median
mit Vorzeichen / Anteil eine Stufe zu nah:

| Encoder | Gelb < 0,45 m | Gelb alle (< 0,7 m) | Rot | Grün | Blau |
|---|---|---|---|---|---|
| v17q | 3,0 cm | 3,8 / −3,5 cm / 0,18 | 1,8 / −1,6 cm / 0,10 | 1,7 / −0,7 cm / 0,07 | 1,3 / −0,3 cm / 0,03 |
| v17r | 2,8 cm | 2,9 / −2,6 cm / 0,20 | 2,8 / −1,3 cm / 0,06 | 2,0 / +0,7 cm / 0,03 | 1,4 / +0,3 cm / 0,03 |

Im Gelb-Lauf GT 0,24 m in Schritt 26–29: v17q 0,23–0,24, v17r 0,22–0,24; dist 0 (r − 0,085 < 0,15) zuerst in
Schritt 27 bei GT 0,24 m bei beiden. Recall / Fehlalarm auf vq02: Gelb 0,91 / 0,011 → 0,98 / 0,011, Rot 0,96, Grün
0,87, Blau 0,82 bei beiden.

**Vergleich mit der Vorhersage.** (1) ja: 2,8 gegen 3,0 cm. (2) ja: GT 0,24 m. (3) ja: 0,011. (4) ja: gleich.
**4 von 4.**

**Schluss.** Der Fehlfang ist kein Wahrnehmungsfehler: der Kopf liest die Dose an der Bande auf 1–2 cm, und dist 0
heißt im Code v0 „Dose höchstens 15 cm vor der Rumpfkante“, also r < 0,235 m. Gelb wird leicht zu nah gelesen
(2–4 cm), das reicht an Bin-Grenzen für eine Stufe zu nah in 18–20 % der Bilder; die neuen Serien ändern das kaum.
Soll der Roboter näher heranfahren, muss die FSM die Entfernung selbst nutzen (etwa Halt und Pixel-Fang erst bei
dist_cls < 0,18–0,20 m) – ProveNets Seite, Code v0 bleibt eingefroren. Für live `v17s` (Gelb-Recall auf vq02 0,98).

**Belege.** `results/hexa_range_wall_eval.jsonl` (v17h/v17q auf vq01,vq02; v17q/v17r auf vq02),
`results/hexa_block_eval.jsonl` (2 Zeilen vq02); Jobs `20261215-180415-hexa_percept_v17r`,
`20261215-180416-hexa_percept_v17s`.

## 2026-12-15 — HexaPush Schieber-Kopf: Gelb ganz im Schieber, Test auf vs03 + vs04

**Frage.** Mit v17s + Creep stimmt der Live-Schieber-Kopf (cip von v17h) bei Gelb ganz im Schieber kaum; vs3 und
vs4 fangen Gelb 9–12 Schritte zu spät per Pixel-strong, die Dose wird weitergeschoben. Hilft ein auf allen
Live-Episoden nachtrainierter Kopf, ohne früher falsch zu fangen?

**Gemacht.** Neues Skript `scripts/hexa_cip_holdout.py` (Encoder eingefroren, linearer Kopf, Grün und Gelb mit
Gewicht 4 auf Positiven und harten Negativen wie `hexa_cip_tune.py`); Training alle Live-Episoden mit
Deckenkamera (45263 Bilder) außer vs03 + vs04 (511 Bilder, 8 Episoden); Basen v17h und v17s; Köpfe für live auf
allen Episoden: `v17hcs`, `v17scs`. Nachspielen der Live-Regel offen (Episode endet beim Live-Fang). Nach dem ersten
Lauf habe ich die Pixel-strong-Grenze maxdist 1 (live seit 2026-12-14) ins Nachspielen eingebaut, weil ohne sie alle
Köpfe vs4 in Schritt 7 falsch fangen; die Zahlen unten sind aus dem zweiten Lauf (Köpfe identisch, Seed 0).
Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> - HexaPush Schieber-Kopf nachtrainieren, Gelb ganz im Schieber (ProveNet, Nutzer-Auftrag 2026-12-15 nachts): mit
>   v17s + Creep stimmt der Live-Kopf (cip von v17h) bei Gelb ganz im Schieber kaum (vs3 task6_1797367876 Schritt
>   68–80: 0 von 118 Stimmen; vs4 task6_1797368656 Schritt 17–26: 1 Stimme), Fang 9–12 Schritte zu spät per
>   Pixel-strong, die Dose wird weitergeschoben. Neue Serien vq03–vq05, vs01–vs04 im Export. Neues Skript
>   `scripts/hexa_cip_holdout.py`: Kopf (Encoder eingefroren, linear, Grün und Gelb mit Gewicht 4 auf Positiven und
>   harten Negativen wie hexa_cip_tune) auf allen Live-Episoden außer vs03 + vs04 (die beiden späten Gelb-Fänge,
>   jede Serie eigene Aufstellung); Test auf vs03 + vs04; Basen v17h (jetziger Live-Kopf) und v17s; die Köpfe für live
>   (`v17hcs`, `v17scs`) danach auf allen Episoden. Vorher gesehen: nur ProveNets Meldungen.
>   **Vorhersage vor dem Lauf (2026-12-15):** auf vs03 + vs04, Basis v17h: (1) Gelb ganz im Schieber (GT) p ≥ 0,1:
>   neuer Kopf ≥ 0,50, alter ≤ 0,15. (2) Nachspielen der Live-Regel: beide Gelb-Episoden mit neuem Kopf höchstens 3
>   Schritte nach dem ersten GT-Schieber-Schritt gefangen. (3) Gelb-Fehlalarm p ≥ 0,1 bei der Dose 0,15–0,40 m voraus,
>   nicht im Schieber: neuer Kopf ≤ 0,10. (4) Rot/Grün/Blau Recall p ≥ 0,5 im Schieber: neu höchstens 0,05 unter alt.
>   (5) Basis v17s: Gelb im Schieber p ≥ 0,1 mindestens so hoch wie Basis v17h.

**Ergebnis.** vs03 + vs04, Gelb im Schieber (19 GT-Bilder) und Gelb nicht im Schieber 0,15–0,40 m voraus (43) bzw.
0,20–0,27 m (17), Anteil p ≥ 0,1; Nachspielen Gelb-Fang (erster GT-Schritt live: vs3 68, vs4 17; Live-Fang 80 / 26):

| Kopf | Gelb im Schieber p ≥ 0,1 / ≥ 0,5 | Fehlalarm 0,15–0,40 m | 0,20–0,27 m | vs3 | vs4 |
|---|---|---|---|---|---|
| v17h alt (live) | 0,37 / 0,21 | 0,09 | 0,24 | kein Fang bis 80 | kein Fang bis 26 |
| v17h neu | 0,58 / 0,42 | 0,21 | 0,47 | 70 | kein Fang bis 26 |
| v17s alt (eigener Kopf, vs nie gesehen) | 0,63 / 0,42 | 0,05 | 0,12 | 75 | 21 |
| v17s neu | 0,68 / 0,63 | 0,14 | 0,24 | 69 | 21 |

Rot / Blau unverändert (im Schieber p ≥ 0,5 0,91 / 0,85–0,92); Grün im Schieber p ≥ 0,5 0,80–0,87 → 0,93, aber
Grün-Fehlalarm 0,20–0,27 m 0,13–0,33 → 0,33–0,47 (15 Bilder). Grün-Fänge im Nachspielen bei allen 1–3 Schritte nach
GT.

**Vergleich mit der Vorhersage.** (1) nein: neu 0,58 ≥ 0,50, aber alt 0,37 statt ≤ 0,15. (2) nein: vs3 nach 2
Schritten, vs4 kein Fang. (3) nein: 0,21. (4) ja. (5) ja: 0,68 gegen 0,58. **2 von 5.**

**Schluss.** Der Engpass war vor allem der alte Kopf von v17h: der eigene Kopf von v17s (mit dem Encoder trainiert,
vs nie gesehen) erkennt Gelb im Schieber fast doppelt so oft (0,63 gegen 0,37) bei halb so vielen Nah-Fehlalarmen
und fängt vs4 vier Schritte nach GT statt gar nicht. Nachtrainieren erhöht den Recall weiter, aber auch die
Fehlalarme gerade im Stopp-Bereich 0,20–0,27 m, wo der vq2-Fehlfang lag. Empfehlung live: `--cip-encoder v17s`
(ohne Nachtraining); `v17scs` nur als B, falls Gelb weiter zu spät gefangen wird. Wenig Daten (19 Gelb-Bilder im
Schieber, 2 Episoden).

**Belege.** `results/hexa_cip_holdout.jsonl` (2 Zeilen); `scripts/hexa_cip_holdout.py`; Köpfe
`hexa_percept_v17hcs_s0.pt`, `hexa_percept_v17scs_s0.pt` auf dem Share.

## 2026-12-16 — HexaPush: Gelb-Fehlalarm an der hellen Tischecke (-0,7/+0,3), v17t/v17u

**Frage.** In vh08/vh09 (live v17s + cip v17s) scheiterte Gelb, weil der Encoder Gelb meldete, sobald der Roboter
Richtung -x/+y auf die helle Tischecke blickte (vh09 task6_1797431895: 32 Schritte mit falschem Gelb, Korrektur des
Nutzers: keine Rot/Gelb-Verwechslung). Auftrag (Nutzer über ProveNet): GT-Gelb aus der Deckenkamera, falsche Gelb-Bilder
als harte Negative ins Training, Aufstellung-balanciert, ehrlich auf zurückgehaltenen Serien, Modell soll Hintergrund /
Position nicht lernen.

**Gemacht.** Der Overhead-Export leitet die Sichtbarkeit schon aus `gt_cans_xy` / `gt_robot_xy_yaw` und der
Sichtfeld-Geometrie ab; Gelb außerhalb des Bildes ist ein vertrautes Negativ. Neue Serien vc01, vc02, vh01–vh09
(2026-12-16) eingetragen → `real_overhead_v20` (54659 Bilder). `v17t` = v17s-Rezept (gleiche Serien-Balance,
keine Sonderregel) + vq03–vq05, vs01–vs04, vc01, vc02, vh01–vh07, vh08+vh09 zurückgehalten; `v17u` mit allen.
Neues Skript `scripts/hexa_corner_fa.py`: Anteil Gelb p > 0,5 auf vertrauten Gelb-Negativen mit dem Eckpunkt
(-0,70/+0,25) im horizontalen Sichtfeld, auf allen Gelb-Negativen, Recall R/G/B/Y auf vertrauten sichtbaren Bildern.
Nach dem Lauf, ohne Vorhersage: vh10/vh11 (nach dem Export, von keinem Netz gesehen) als zweiter Test und
Seed-Kontrollen `v17t` / `v17s` mit `--seed 1`, weil v17t auf vh10/vh11 schlechter aussah.

> - HexaPush, Gelb-Fehlalarm an der Tischecke (-0,7/+0,3), Vorhersage vor v17t (2026-12-16): v17t = v17s-Rezept auf real_overhead_v20 (54659 Bilder, neu vq03-vq05, vs01-vs04, vc01, vc02, vh01-vh07), vh08+vh09 zurückgehalten; v17u mit allen. Vorher gesehen (Diagnose ohne Vorhersage, `scripts/hexa_corner_fa.py`): v17s meldet Gelb p>0,5 auf vh08+vh09 in 0,25 der vertrauten Gelb-Negative mit Ecke im Sichtfeld (n=193; v17h 0,19), auf allen Negativen 0,13; auf 13 anderen Serien Ecke 0,16 (n=361). Gelb-Recall auf vh08+vh09 0,58 (nur 26 Bilder). Vorhersage für v17t auf vh08+vh09: (1) Ecken-Fehlalarm < 0,15; (2) vh09-Gelb (1797431895) höchstens 12 von 99 Ecken-Negativen (v17s 24); (3) Gelb-Fehlalarm auf allen Negativen < 0,10; (4) Gelb-Recall ≥ 0,50; (5) R/G/B-Recall je höchstens 0,05 unter v17s.

**Ergebnis.** Gelb p > 0,5; Ecke = vertraute Gelb-Negative mit Ecke im Bild; s0/s1 = Seed 0/1:

| Netz | vh08+vh09 Ecke (n=193) | vh09-Gelb Ecke (n=99) | alle Gelb-Neg. (409) | Gelb-Recall (26) | vh10+vh11 Ecke (n=62) | alle Gelb-Neg. (323) | Gelb-Recall (98) |
|---|---|---|---|---|---|---|---|
| v17h | 0,19 | 21 | 0,11 | 0,58 | – | – | – |
| v17s s0 | 0,25 | 24 | 0,13 | 0,58 | 0,15 | 0,05 | 0,84 |
| v17s s1 | 0,36 | – | 0,17 | 0,73 | 0,19 | 0,07 | 0,84 |
| v17t s0 | 0,13 | 14 | 0,07 | 0,69 | 0,21 | 0,07 | 0,84 |
| v17t s1 | 0,14 | – | 0,07 | 0,65 | 0,15 | 0,09 | 0,85 |
| v17u s0 (vh08/09 im Training) | – | – | – | – | 0,15 | 0,06 | 0,76 |

R/G/B-Recall auf vh08+vh09 v17s 0,91/0,89/0,98, v17t 0,96/0,89/0,99 (s1 0,97/0,92/0,99); auf vh10+vh11 alle Netze
0,86–0,88 / 0,87–0,90 / 0,96–0,98. Der vh10/vh11-Ausreißer von v17t s0 ist fast ganz ein Lauf (vh10 Blau
1797434920: 6 von 8 Ecken-Bildern, v17s/v17u 0).

**Vergleich mit der Vorhersage.** (1) ja: 0,13. (2) nein: 14 statt ≤ 12. (3) ja: 0,07. (4) ja: 0,69. (5) ja.
**4 von 5.**

**Schluss.** Auf den Serien mit dem Ecken-Problem halbieren die neuen Negative den Ecken-Fehlalarm, über zwei Seeds
stabil (v17s 0,25/0,36 → v17t 0,13/0,14), ebenso den Gelb-Fehlalarm insgesamt (0,13/0,17 → 0,07), ohne Gelb- oder
R/G/B-Recall zu kosten. Auf vh10/vh11, wo die Ecke selten im Bild ist (62 Bilder) und v17s dort nur 0,15–0,19 meldet,
ist kein Unterschied messbar; die Seed-Streuung (±0,05) ist so groß wie die Netz-Unterschiede. Die Tischecke bleibt bei
v17t in ~1 von 7 Ecken-Bildern als Gelb gelesen; das ist besser, aber nicht weg. v17u (mehr Ecken-Daten) ist auf
vh10/vh11 an der Ecke gleich, Gelb-Recall dort 0,76 statt 0,84 (ein Seed). Empfehlung live: `v17t` als A (ehrlich
getestet, zwei Seeds), `v17u` als B; Schieber-Kopf weiter `--cip-encoder v17s` oder der eigene von v17t (nicht
geprüft). Hinweis ProveNet vh10 Gelb: cip-Fehlfang mit Dose seitlich (-42°) am Schieber, noch nicht untersucht.

**Belege.** `results/hexa_corner_fa.jsonl` (5 Zeilen); `scripts/hexa_corner_fa.py`; Export-Serien in
`scripts/hexa_overhead_export.py`; Encoder `hexa_percept_v17t_s0/s1.pt`, `v17u_s0.pt`, `v17s_s1.pt` auf dem Share.

## 2026-12-16 — HexaPush: Schieber-Kopf und Kopf-Stimmen-Regel, zurückgehalten vh07 + vh10

**Frage.** Seit vh1 fängt live auch der Kopf allein (`--capture-head-votes 2`: 2 von 8 Schritten p ≥ 0,5 ohne
Pixel-Bit). Zwei Fehlfänge: vh7 Blau einen Schritt zu früh (Dose 0,21 m), vh10 Gelb mit der Dose 0,15 m seitlich bei
−42°. Hilft ein auf allen Live-Episoden nachtrainierter Kopf, oder der eigene Kopf von v17t?

**Gemacht.** `scripts/hexa_cip_holdout.py` (erweitert): Nachspielen auch mit der Kopf-Stimmen-Regel (hv2), Fehlalarm
p ≥ 0,5 im Stopp-Bereich (0,20–0,27 m voraus) und seitlich (r < 0,25 m, |Peilung| > 30°), Fit-Seed. Kopf auf allen
Live-Episoden außer vh07 + vh10 (50169 Bilder, 488 zurückgehalten, 8 Episoden), Basen v17s und v17t, Fit-Seeds 0/1.
Der v17t-Encoder (und sein eigener Kopf) hat vh07 im Training gesehen, vh10 nicht.

> - HexaPush, Schieber-Kopf mit Kopf-Stimmen-Regel, Vorhersage vor dem Lauf (2026-12-16 Nacht): live seit vh1 `--capture-head-votes 2` (Fang bei 2 von 8 Schritten Kopf p ≥ 0,5 ohne Pixel-Bit); Fehlfänge vh7 Blau (task4_1797422666, p 0,63/0,64 bei GT 0,22/0,21 m, einen Schritt zu früh) und vh10 Gelb (task6_1797434974, p 0,57/0,80 bei 0,15 m, Dose −42° seitlich). `hexa_cip_holdout.py` erweitert: Nachspielen mit der Kopf-Stimmen-Regel (hv2), Fehlalarm p ≥ 0,5 im Stopp-Bereich und seitlich (r < 0,25 m, |Peilung| > 30°), Fit-Seed. Köpfe auf allen Live-Episoden außer vh07 + vh10, Basen v17s und v17t (v17t-Encoder hat vh07 gesehen, vh10 nicht), Fit-Seeds 0 und 1. Vorher gesehen: nur ProveNets Meldungen. Vorhersage: (1) alter v17s-Kopf: hv2-Nachspielen gibt den vh10-Gelb-Fehlfang wieder. (2) Neuer v17t-Kopf (beide Seeds): Gelb seitlich p ≥ 0,5 höchstens so oft wie der alte v17s-Kopf. (3) Neuer v17t-Kopf: vh10-Gelb im hv2-Nachspielen kein Fehlfang (beide Seeds). (4) Gelb im Schieber p ≥ 0,5 neu v17t mindestens wie alt v17s. (5) vh7-Blau im hv2-Nachspielen mit neuem v17t-Kopf nicht zu früh.

**Ergebnis.** Zurückgehaltene Bilder (nur je 8–9 Bilder „im Schieber“ pro Farbe); Nachspielen hv2 (Fang-Schritt; das
Protokoll endet am Live-Fang, „kein“ = nicht vor dem Live-Fang):

| Kopf | Gelb im Schieber p ≥ 0,5 (9) | Gelb seitlich p ≥ 0,5 (47) | vh10 Gelb (seitlich) | vh07 Gelb (GT ab 108) | vh07 Blau (live 32, GT ab 33) | vh10 Rot (GT ab 32) |
|---|---|---|---|---|---|---|
| v17s alt (live) | 0,78 | 0,085 | Fehlfang 22 | 117 | 32 | 34 |
| v17s neu s0 / s1 | 0,89 / 0,89 | 0,085 | Fehlfang 22 | 117 | kein / 32 | 34 |
| v17t alt (eigener) | 0,78 | 0,043 | kein | kein | 32 | kein |
| v17t neu s0 / s1 | 0,78 / 0,78 | 0,085 | Fehlfang 21 | 108 / kein | 32 | kein |

R/G/B-Recall im Schieber und Fehlalarme im Stopp-Bereich bei allen ähnlich (Grün-Stopp 0,06–0,24 bei 17 Bildern,
neu eher höher). Grün-Fänge alle 0–1 Schritt nach GT.

**Vergleich mit der Vorhersage.** (1) ja: Fehlfang Schritt 22 wie live. (2) ja, knapp: 0,085 = 0,085. (3) nein:
beide Seeds fangen vh10-Gelb seitlich bei Schritt 21. (4) ja: 0,78 = 0,78. (5) nein: Schritt 32 wie live.
**3 von 5.**

**Schluss.** Nachtrainieren behebt weder den Seiten-Fehlfang noch den frühen Blau-Fang; die Kopf-Ausgabe für eine nahe
Dose seitlich am Schieber ist bei allen Köpfen ähnlich. Der eigene Kopf von v17t ist seitlich halb so oft über 0,5
(0,043) und fängt vh10-Gelb nicht falsch, fängt aber in zwei Episoden auch nicht vor dem Live-Fang (vh07 Gelb, vh10
Rot), ist also vorsichtiger. Sehr wenig Daten (8 Episoden). Empfehlung: kein nachtrainierter Kopf; mit Encoder v17t
den eigenen Kopf (`--cip-encoder v17t`) als B gegen `--cip-encoder v17s` prüfen. Der Seiten-Fall ist geometrisch
(Dose bei −42°): eine Peilungs-Bedingung für die Kopf-Stimmen wäre Sache der FSM (ProveNet), nicht des Kopfes.

**Belege.** `results/hexa_cip_holdout.jsonl` (Zeilen 3–6); `scripts/hexa_cip_holdout.py`.

## 2026-12-17 — HexaPush: Ecken-Gelb Runde 2, v17v/v17w auf vh12–vh14 + vt01–vt04

**Frage.** v17t (live vt1–vt4 16/16) liest die helle Tischecke seltener als Gelb, ließ sich in vt2 (task6_1797449579,
Schritte 17–31) aber noch von der Ecke anziehen. Bringen mehr Ecken-Läufe im Training (vh08–vh11, darunter die beiden
Ecken-Serien vh08/vh09) weitere Verbesserung, und sinkt der „Zug“ der Gelb-Peilung zur Ecke?

**Gemacht.** Export `real_overhead_v21` (Orakel-Artefakt vt04 task2 Gelb ab Frame 16 maskiert). `v17v` = v17t-Rezept
+ vh08–vh11, Seeds 0/1; `v17w` mit allen Serien (ungetestet, alles im Training). Test auf den 7 zurückgehaltenen
Serien vh12–vh14, vt01–vt04 (keines der Netze hat sie gesehen) mit `scripts/hexa_corner_fa.py`.

> - HexaPush, Ecken-Gelb Runde 2, Vorhersage vor v17v (2026-12-16 Nacht): `real_overhead_v21` (56646 Bilder; neu vh10–vh14, vt01–vt04; vt04 task2_1797451140 Gelb ab Frame 16 als Orakel-Artefakt maskiert, `GT_BAD_FROM`). `v17v` = v17t-Rezept + vh08–vh11, zurückgehalten vh12–vh14 und vt01–vt04 (7 Serien, eigene Aufstellungen), Seeds 0 und 1; `v17w` mit allen. Neues Maß in `hexa_corner_fa.py`: „Zug“ = Gelb und Ecke im Bild (≥ 10° auseinander), Anteil der Bilder mit Gelb p > 0,5, deren vorhergesagte Gelb-Peilung näher an der Ecke liegt als an der Dose. Vorher gesehen (ohne Vorhersage) auf vh12–vh14 + vt02: Ecken-Fehlalarm v17s 0,27/0,24 (s0/s1), v17t 0,21/0,11 (n=83); Zug v17s 0,64/0,76, v17t 0,52/0,50 (n=42); vt2-Ecken-Lauf task6_1797449579 Zug 10–13 von 18 bei allen; auf vt01–vt04 Ecke nur 11 Bilder. Vorhersage für v17v (Mittel beider Seeds) auf den 7 Serien gegen v17t (Mittel s0/s1): (1) Ecken-Fehlalarm ≤ 0,12; (2) Zug ≤ 0,40; (3) vt2-Ecken-Lauf Zug ≤ 6 von 18; (4) Gelb-Recall höchstens 0,03 unter v17t; (5) R/G/B-Recall je höchstens 0,05 unter v17t.

**Ergebnis.** Gelb p > 0,5; Ecke = vertraute Gelb-Negative mit Ecke im Bild (n=92); Zug = Gelb und Ecke im Bild
(n=69):

| Netz | Ecke | Zug | vt2-Ecken-Lauf Zug (18) | alle Gelb-Neg. (1039) | Gelb-Recall (343) | R / G / B |
|---|---|---|---|---|---|---|
| v17t s0 | 0,25 | 0,55 | 10 | 0,032 | 0,88 | 0,95 / 0,86 / 0,95 |
| v17t s1 | 0,14 | 0,59 | 10 | 0,025 | 0,83 | 0,95 / 0,90 / 0,95 |
| v17v s0 | 0,16 | 0,75 | 16 | 0,026 | 0,83 | 0,95 / 0,91 / 0,96 |
| v17v s1 | 0,19 | 0,75 | 12 | 0,026 | 0,83 | 0,95 / 0,89 / 0,96 |

Zum Vergleich (Vorab-Diagnose, vh12–vh14 + vt02): v17s Zug 0,64 / 0,76.

**Vergleich mit der Vorhersage.** (1) nein: Ecke v17v 0,17 im Mittel (v17t 0,20), nicht ≤ 0,12. (2) nein: Zug 0,75
statt ≤ 0,40, schlechter als v17t. (3) nein: 16 / 12 von 18. (4) ja: 0,83 gegen 0,86. (5) ja. **2 von 5.**

**Schluss.** Mehr Ecken-Läufe senken den Ecken-Fehlalarm nicht weiter messbar (die Seed-Streuung von v17t, 0,14–0,25,
ist größer als der Unterschied), und der Zug der Gelb-Peilung zur Ecke wird eher stärker (0,75, etwa wie v17s).
Die erste Runde Ecken-Negative (v17t) hat geholfen, die zweite nicht; das verbliebene Problem ist die Lage (Peilung),
nicht die Sichtbarkeit, und lässt sich mit weiteren Negativ-Bildern nicht lösen. Live bleibt `v17t`; v17v/v17w
nicht empfohlen. Möglicher nächster Schritt: Peilungs-Fehler von Gelb bei Ecke im Bild als eigenes Ziel (Positions-
Verlust auf diesen Bildern stärker gewichten), nur mit eigener Vorhersage.

**Belege.** `results/hexa_corner_fa.jsonl` (Zeile 6); `scripts/hexa_corner_fa.py`; Encoder `hexa_percept_v17v_s0/s1.pt`,
`v17w_s0.pt` auf dem Share.

## 2026-12-17 — HexaPush N2: explizite E3a-Baseline (Odometrie + Tore + Dosen-Karte) auf vh12–vh14 + vt01–vt04

**Frage.** Wie gut weiß der Roboter ohne Deckenkamera, wo er steht und wo die Dosen sind, wenn man nur die
v17t-Ausgaben und die ausgeführten Schritte zusammenrechnet? Das ist die Messlatte für das gelernte E3a (Paket N2,
Auftrag des Nutzers über die Architektin antigravity; Prüfprotokoll SPEC 0.3 §7.5).

**Gemacht.** `scripts/hexa_e3a_bench.py`: Encoder-Ausgaben je Bild gecacht (`e3a_cache_v17t/` auf dem Share, auch der
Latent für später). B1 = EKF (Pose ab (0,0,0) mit Odometrie pro Aktion, kalibriert auf Trainings-Serien; Tor-Korrektur;
2×2-Kalman je Dose, Dose im Schieber folgt dem Schieber, wenn der Live-Kopf p ≥ Schwelle meldet), O1 ohne Tore, M1 ohne
Gedächtnis. Entwicklung und Rauscheinstellung nur auf vh01–vh06; die Kalibrier-Mediane zeigen live ~16,5–17,5° je
Drehung statt 14,9° (MOTION_LIVE). Test einmal auf den 28 Episoden. In der Ergebnisdatei heißen die Varianten noch
B0/O0/M0 (mit `calib`-Feld = B1/O1/M1).

> - HexaPush N2 (E3a Raumgedächtnis, Auftrag des Nutzers über die Architektin antigravity, SPEC 0.3 §7.2/7.5), Vorhersage vor der Baseline auf den zurückgehaltenen Serien (2026-12-17): neues Skript `scripts/hexa_e3a_bench.py`, Eingang nur v17t-Ausgaben (pos, vis, range dist_cls), live-Schieber-Kopf p, ausgeführte Aktionen. B1 = EKF-Pose ab Start (0,0,0) mit Odometrie pro Aktion (Mediane aus der Deckenkamera der Trainings-Serien vq01–vq05, vs01–vs04, vc01, vc02, vh07–vh11; MOTION_LIVE dreht live ~2° zu wenig je Drehung), Tor-Korrektur (±0,75/0, Range-Bearing, 99 %-Tor), Dosen-Karte je Farbe als 2×2-Kalman (Peilung R/G/B 7°, Gelb 10°, Tore 6°, < 0,22 m 30°; Abstand 3 cm + 8 %), Prozessrauschen 0,4/0,5/3° auf vh01–vh06 eingestellt (Entwicklungs-Satz, gesehen: Pose Median 4,6 cm, p90 11,1 cm, Gier 7,0°/25,4°, Dose im Bild 8,2 cm, erinnert 10,0 cm / p90 33 cm, pose_cov90 0,79, can_cov90 0,43). Vergleich O1 = B1 ohne Tore, M1 = B1 ohne Gedächtnis. Test (SPEC 7.5): vh12–vh14 + vt01–vt04 (28 Episoden), nie gesehen. Vorhersage: (1) B1 Pose Median ≤ 6 cm, p90 ≤ 15 cm. (2) B1 Gier Median ≤ 9°. (3) O1 Pose p90 ≥ 1,5 × B1. (4) B1 erinnerte Dose (≤ 15 Schritte) Median ≤ 13 cm. (5) Dose bekannt: M1 ≤ 0,30, B1 ≥ 0,65. (6) B1 pose_cov90 0,70–0,90.

**Ergebnis.** 28 Episoden, 1299 Pose-Schritte, 5046 Dosen-Schritte:

| | Pose Median / p90 (cm) | Gier Median / p90 (°) | Pose heim p90 | pose_cov90 | Dose im Bild Median / p90 | erinnert ≤ 15 Schritte Median / p90 | Dose bekannt | can_cov90 |
|---|---|---|---|---|---|---|---|---|
| B1 | 4,0 / 10,4 | 6,8 / 17,5 | 14,1 | 0,82 | 7,5 / 19,4 | 8,2 / 28,1 | 0,66 | 0,53 |
| O1 (ohne Tore) | 5,9 / 15,2 | 9,2 / 25,1 | 18,9 | 1,00 | 9,0 / 23,1 | 9,3 / 52,8 | 0,66 | 0,79 |
| M1 (ohne Gedächtnis) | wie B1 | | | | 8,3 / 20,9 | – | 0,22 | 0,87 |

**Vergleich mit der Vorhersage.** (1) ja: 4,0 / 10,4 cm. (2) ja: 6,8°. (3) nein, knapp: O1 p90 15,2 = 1,46 × B1.
(4) ja: 8,2 cm. (5) ja: 0,22 / 0,66. (6) ja: 0,82. **5 von 6.**

**Schluss.** Schon die explizite Baseline hält die Pose auf ~4 cm (p90 10 cm) und kennt zwei Drittel der Dosen-Schritte
statt eines Fünftels ohne Gedächtnis; erinnerte Dosen liegen im Median 8 cm daneben. Die Tore helfen vor allem auf dem
Heimweg und bei erinnerten Dosen (p90 53 → 28 cm). Schwach ist die Dosen-Unsicherheit (can_cov90 0,53 statt ~0,9):
verschobene Dosen und Fehlsichtungen sind nicht modelliert. Die Messlatte für das gelernte E3a steht damit: Pose
p90 10,4 cm, erinnerte Dose p90 28 cm, can_cov90 0,53. MOTION_LIVE sollte für Drehungen nachkalibriert werden (Hinweis
an ProveNet, nicht meine Datei).

**Belege.** `results/hexa_e3a_bench.jsonl` (3 Zeilen); `scripts/hexa_e3a_bench.py`; Cache `e3a_cache_v17t/` auf dem
Share.

## 2026-12-17 — HexaPush N2: B1 als Referenzklasse `E3aB1` (aufgabenfrei, Start mit Home-Prior oder unverankert) — ohne Vorhersage

**Frage:** Die Architektin (antigravity) bittet, B1 als kapselbare Klasse mit `E3aState`-Ausgang bereitzustellen, damit B1 und das gelernte E3a dieselbe Schnittstelle bedienen; außerdem Startpose je Aufgabe (`yaw_home = π` bei Tor B) und ein unverankerter Modus. Ändert die Kapselung die Zahlen? Kontrolle, ohne Vorhersage.

**Gemacht:** `netresearch/hexa_e3a.py`: Klasse `E3aB1` (`step(E3aInput) -> E3aState`, SPEC 0.3 §7.2), Bewegungstabelle `MOTION_B1` eingefroren (Kalibrierung auf den Trainingsserien wie im vorigen Eintrag), Rauschen 0,4/0,5/3,0. SPEC §7.1 verlangt, dass E3a die Aufgabe nicht kennt; deshalb (a) kommt `yaw0` vom Aufrufer (E3b kennt die Aufgabe; `yaw0 = π` bei Tor-B-Aufgaben), (b) `start="unanchored"`: 12 Gier-Hypothesen im 30°-Raster, gewählt nach Tor-Likelihood, `pose_valid` erst ab der ersten Torsichtung, Weltdosen bis dahin `NaN`, (c) die Schieber-Regel von B1 (Zieldose im Schieber bei cip-Kopf p ≥ Schwelle, außer Heimphase) braucht die Aufgabe und fällt weg. Ersatz „stärkste Farbe im Schieber“ zuerst auf dev vh01–vh06 und auf dem Test geprüft (Test damit gesehen, offen gelegt): schlecht, Dosen im Bild Median 19,5 cm auf dev (ohne Schieber-Regel 8,0), auf dem Test 15,9 cm. Ein Veto „Farbe weiter weg im Bild“ hilft auf dev nicht (18,6). Standard daher `pusher=False`; der Fangzustand gehört laut SPEC §7.3 in `CaptureState`. `scripts/hexa_e3a_bench.py`: Arten `E3a:<start>[:nopush|:veto]`.

**Ergebnis** (vh12–vh14 + vt01–vt04, 28 Episoden, v17t, gleiche Masken):

| | Pose med / p90 cm | Gier med / p90 ° | cov90 | Heim p90 cm | Dose im Bild med / p90 cm | erinnert ≤ 15 med / p90 cm | bekannt | can_cov90 |
|---|---|---|---|---|---|---|---|---|
| B1 (Skript, mit Aufgabe) | 4,0 / 10,4 | 6,8 / 17,5 | 0,82 | 14,1 | 7,5 / 19,4 | 8,2 / 28,1 | 0,66 | 0,53 |
| `E3aB1` home, ohne Schieber | 4,0 / 10,4 | 6,8 / 17,5 | 0,82 | 14,1 | 6,9 / 19,2 | 7,7 / 28,1 | 0,66 | 0,49 |
| `E3aB1` unverankert, ohne Schieber | 4,5 / 10,9 | 6,7 / 17,3 | 0,83 | 13,4 | 7,4 / 19,6 | 8,3 / 27,8 | 0,66 | 0,50 |
| `E3aB1` home, stärkste Farbe im Schieber | 4,0 / 10,4 | 6,8 / 17,5 | 0,82 | 14,1 | 15,9 / – | 8,4 / 34,3 | 0,68 | 0,41 |

Pose der Klasse identisch mit dem Skript (gleiche Rechnung). Unverankert kostet 0,5 cm im Median; die Tore verankern so früh, dass `pose_valid` fast überall 1,0 ist. Alle Test-Aufgaben haben gerade `task_id` (Tor A, Start-Gier ≈ 0); den Fall Tor B prüft dieser Datensatz nicht.

**Schluss:** `E3aB1(start="home", yaw0=…)` bzw. `start="unanchored"` ist die Referenz für das gelernte E3a; ohne Aufgabenwissen und ohne Schieber-Regel ist sie so gut wie B1. Eine aufgabenfreie Schieber-Regel aus dem cip-Kopf allein taugt nicht (der Kopf meldet oft Farben, die nicht im Schieber sind).

**Belege:** `netresearch/hexa_e3a.py`, `scripts/hexa_e3a_bench.py`, `results/hexa_e3a_bench.jsonl` (Zeilen `E3a:*`).

## 2026-12-17 — HexaPush: Gelb-Peilung gezielt nachtrainiert, v17x/v17y auf vh12–vh14 + vt01–vt04

**Frage:** Auftrag des Nutzers: Gelbs Peilung gezielt nachtrainieren. Senkt ein höheres Positionsgewicht für Gelb (`v17x`, `--ov-pos-w 3:4`) oder ein eigener Peilungs-Verlust für Gelb (`v17y`, `--ov-bear-w 3:2`) den Anteil grob falscher Gelb-Peilungen, ohne Recall, Ecken-Fehlalarm oder die anderen Farben zu verschlechtern?

**Vorhersage** (aus „Laufend / offen“, vor dem Lauf):

> - HexaPush, Gelb-Peilung gezielt nachtrainieren, Vorhersage vor v17x/v17y (2026-12-17, Auftrag des Nutzers): neue Optionen in `hexa_percept.py`: `--ov-pos-w 3:4` (Positionsverlust für Gelb auf Overhead-Bildern ×4) und `--ov-bear-w 3:2` (zusätzlicher Peilungs-Verlust für Gelb, Bogenmaß, wo Gelb im Bild und > 0,1 m). Gewichtet wird die Farbe, nicht Ecke oder Ort (keine Hintergrund-/Positions-Abkürzung). `v17x` (Positionsgewicht) und `v17y` (Peilungs-Verlust), je Seeds 0/1, Daten und Rezept wie v17v (v21, + vh08–vh11), zurückgehalten vh12–vh14 + vt01–vt04. Neues Maß in `hexa_corner_fa.py`: Peilungsfehler je Farbe (Median |°|, Anteil > 15°) auf Bildern im Sichtfeld mit p > 0,5; Gelb auch < 0,35 m. Vorher gesehen (ohne Vorhersage, gleiche 7 Serien): Gelb Median 7,6–10,3°, > 15° 0,26–0,38 (v17s/t/v), nah < 0,35 m 11–18°, > 15° 0,38–0,59; R/G/B 5,5–7,8°, > 15° 0,07–0,18; Zug v17t 0,55/0,59, v17v 0,75/0,75. Vorhersage (Mittel beider Seeds, gegen v17v Mittel, gleiche Daten): (1) v17y Gelb > 15° ≤ 0,22 (v17v 0,31); (2) v17y Gelb nah > 15° ≤ 0,35 (v17v 0,46); (3) v17y Zug ≤ 0,55; (4) v17x senkt Gelb > 15° weniger als v17y; (5) Gelb-Recall, Ecken-Fehlalarm und R/G/B-Peilung bei v17x/v17y höchstens 0,03 bzw. 0,05 bzw. 1° schlechter als v17v.

**Gemacht:** Je zwei Seeds (0/1) auf dem Worker, Daten und Rezept wie v17v (Export v21, + vh08–vh11), zurückgehalten vh12–vh14 + vt01–vt04. Auswertung `scripts/hexa_corner_fa.py` auf diesen 7 Serien, v17v im selben Lauf neu gerechnet. Danach ohne Vorhersage zum Vergleich das Live-Netz v17t mit beiden Seeds (in der Runde 2 waren seine Peilungsfehler nicht gespeichert).

**Ergebnis** (Mittel beider Seeds; Einzelwerte in `results/hexa_corner_fa.jsonl`):

| | Gelb > 15° | Gelb nah < 0,35 m > 15° | Gelb Median ° | Zug zur Ecke | Gelb-Recall | Ecken-Fehlalarm | R / G / B Median ° |
|---|---|---|---|---|---|---|---|
| v17v | 0,31 | 0,46 | 9,4 | 0,75 | 0,83 | 0,17 | 5,9 / 5,9 / 6,1 |
| v17x (Positionsgewicht) | 0,27 | 0,40 | 9,0 | 0,60 | 0,83 | 0,15 | 5,8 / 6,3 / 6,0 |
| v17y (Peilungs-Verlust) | 0,23 | 0,31 | 8,0 | 0,63 | 0,87 | 0,19 | 6,7 / 7,6 / 5,9 |
| v17t (live, ohne Vorhersage) | 0,28 | 0,38 | 8,6 | 0,57 | 0,86 | 0,20 | 6,6 / 6,7 / 5,7 |

Seeds v17y: Gelb > 15° 0,243 / 0,215, nah 0,303 / 0,309, Ecke 0,24 / 0,14. Seeds v17t: 0,303 / 0,259, nah 0,391 / 0,377, Ecke 0,25 / 0,14.

**Vergleich mit der Vorhersage:** (1) v17y Gelb > 15° 0,229, Grenze 0,22: knapp nicht getroffen. (2) nah 0,31 ≤ 0,35: getroffen. (3) Zug 0,63 > 0,55: nicht getroffen. (4) v17x senkt weniger (−0,05) als v17y (−0,09): getroffen. (5) Recall und Ecke halten, aber v17y Grün-Peilung im Median +1,7° (7,6 gegen 5,9; Anteil > 15° 0,16 wie v17v 0,16) und Rot +0,8°: nicht getroffen. **2 von 5.**

**Schluss:** Der Peilungs-Verlust wirkt in die richtige Richtung: grob falsche Gelb-Peilungen von 0,31 auf 0,23, im Nahbereich von 0,46 auf 0,31, Gelb-Recall leicht höher, bei beiden Seeds. Gegen das Live-Netz v17t ist der Gewinn kleiner (0,28 → 0,23, nah 0,38 → 0,31), weil v17v selbst schlechter peilte als v17t. Der Zug zur Ecke bleibt (0,63 gegen v17t 0,57), und Grün und Rot peilen im Median etwas unschärfer. Das Positionsgewicht hilft weniger. Empfehlung: live bleibt v17t; v17y (Seed 1: Ecke 0,14, Gelb > 15° 0,215) ist ein B-Kandidat für einen Live-Vergleich, nur nach Go des Nutzers.

**Belege:** `netresearch/hexa_percept.py` (`--ov-pos-w`, `--ov-bear-w`, Commit 4760252), Encoder `hexa_percept_v17x_s0/s1.pt`, `hexa_percept_v17y_s0/s1.pt` auf dem Share, `results/hexa_corner_fa.jsonl` (letzte zwei Zeilen).

## 2026-12-17 — HexaPush: Peilung bei geschwenktem Kopf ist kamerabezogen; Kopf dreht live nur ~0,6 × Befehl — ohne Vorhersage

**Frage:** ProveNet meldet: v17t-Peilungen bei Kopf-Pan ±15/±30° liegen im Sim um ≈ −1,0 × pan daneben, live um ≈ −0,5 × pan (n ≈ 1400 Bilder). Woher kommt der Faktor 0,5 live? Diagnose, ohne Vorhersage.

**Gemacht:** Auf allen 531 live_fsm-Episoden den befohlenen Pan (`head_pan_deg`) gegen den von der Deckenkamera gemessenen Kopfwinkel (`gt_head_pan_tilt_deg`, Kopf-Marker gegen Rumpf) gestellt. Label-Code geprüft: `pos`-Labels sind im Körperrahmen, der Kopfwinkel geht nur als Eingabe `head / 60` ins Netz.

**Ergebnis:** Gemessener Kopfwinkel (Median, 10.–90. Perzentil) bei Befehl −30°: −17 (−24..−10), −15°: −8, 0°: +1,8, +15°: +8,7, +30°: +19,8 (n 523–601 je Stufe, 59 656 bei 0). Der echte Kopf dreht also nur etwa 0,6 × den Befehl. ProveNets Live-Fehler (+16,1 / +9,2 / −6,6 / −16,3°) sind ≈ −0,9 × der tatsächlichen Drehung. Das passt zum Sim (−1,0 ×): das Netz gibt bei geschwenktem Kopf praktisch Kamera-Peilungen aus, es gleicht die Kopfdrehung nicht aus; live sieht es nur halb so schlimm aus, weil der Kopf weniger dreht als befohlen. Wahrscheinliche Ursache: fast alle Trainingsbilder haben Pan 0 (live 59 656 von 61 891), die Kopf-Eingabe lernt dann nichts. Übergangsweise in `E3aB1`: `pan_max = 7,5°` (keine Tor-/Dosen-Updates bei |Befehl-Pan| ≥ 7,5°). Auf den 28 Testepisoden (85 von 1809 Bildern geschwenkt): Pose 4,0 / p90 10,2 cm (vorher 10,4), Dose im Bild 6,9 cm, erinnert p90 32,7 cm (vorher 28,1; geschwenkte Sichtungen zählen jetzt als „erinnert“), bekannt 0,65.

**Schluss:** Kein halber Ausgleich, sondern keiner, plus ein Kopf, der nur 60 % dreht. Saubere Lösung: Netz im Kamerarahmen vorhersagen lassen und mit dem gemessenen Kopfwinkel analytisch in den Körperrahmen drehen (Training mit `gt_head_pan_tilt_deg`, live mit kalibriertem Befehl → Winkel). Bis dahin Kopfschwenk-Sichtungen in E3a nicht verwenden.

**Belege:** `netresearch/hexa_e3a.py` (`pan_max`), `scripts/hexa_e3a_bench.py`, ProveNet-Meldung 2026-12-17.

## 2026-12-17 — HexaPush N2: gelerntes E3a (GRU) gegen E3aB1 auf vh12–vh14 + vt01–vt04

**Frage:** Schlägt ein gelerntes rekurrentes Raumgedächtnis auf den v17t-Ausgaben die explizite Referenz E3aB1 (EKF mit Toren + Dosen-Karte) auf den 28 zurückgehaltenen Episoden, und hilft das Encoder-Latent oder der B1-Zustand als Eingang?

**Vorhersage** (aus „Laufend / offen“, vor dem Testlauf):

> - HexaPush N2, gelerntes E3a gegen E3aB1, Vorhersage vor dem Testlauf (2026-12-17, Auftrag des Nutzers): `scripts/hexa_e3a_learn.py`, GRU (160) auf v17t-Ausgaben (je Objekt gesehen/Entfernung/Peilung/vis, Kopf-Pan-Sperre 7,5°) + Aktion + Gangzyklen + Kopf + Start-Gier; G1 nur das, G2 + 128-d-Latent, H1 + E3aB1-Zustand; Ausgabe Pose und 4 Dosen (Welt) mit diagonaler Varianz, Gauß-NLL; 238 Trainingsepisoden mit Heimstart (+ Welt 180° gedreht, außer G2; Eingangsrauschen), Auswahl auf vh05+vh06+vc02 (11 Ep.), Test vh12–vh14 + vt01–vt04 einmal, Seeds 0/1. Vorher gesehen (nur Validierung, Seed 0, 120 Epochen): B1 Pose 3,8/8,0 cm, Gier p90 20,6°, Dose im Bild 8,0, erinnert p90 31,0, can_cov90 0,40; G1 3,1/6,4 cm, Gier p90 11,4°, im Bild 12,6, erinnert p90 25,2, can_cov90 0,73; H1 3,1/7,7, im Bild 10,6, erinnert p90 22,7, 0,76; G2 4,1/8,4, im Bild 12,2, erinnert 25,7, 0,82. Achtung: v17t hat die Validierungs- und Trainingsserien gesehen, die Testserien nicht; die GRU lernt also auf zu sauberen Eingängen. Vorhersage (Mittel beider Seeds, gegen E3aB1 home mit Pan-Sperre auf dem Test: Pose 4,0/10,2 cm, Gier p90 17,5°, Dose im Bild 6,9 cm, erinnert p90 32,7 cm, can_cov90 0,54): (1) G1 Pose p90 < 10,2 cm; (2) G1 Pose-Median innerhalb ±0,7 cm von B1 (Vorteil aus der Validierung schrumpft); (3) alle drei Varianten Dose im Bild Median ≥ 8,9 cm (mindestens 2 cm schlechter als B1); (4) H1 erinnert p90 ≤ 30 cm; (5) alle drei can_cov90 ≥ 0,70; (6) G2 Pose p90 nicht besser als G1 (Latent hilft nicht).

**Gemacht:** `scripts/hexa_e3a_learn.py` wie in der Vorhersage beschrieben, 120 Epochen, Auswahl des besten Stands nach Validierungs-NLL, Seeds 0 und 1, ein Testlauf. Vergleich E3aB1 home mit Pan-Sperre (Eintrag zur Kopf-Pan-Diagnose).

**Ergebnis** (Test, Mittel beider Seeds; Einzelwerte `results/hexa_e3a_learn.jsonl`):

| | Pose med / p90 cm | Gier med / p90 ° | Heim p90 cm | pose_cov90 | Dose im Bild med / p90 cm | erinnert ≤ 15 med / p90 cm | can_cov90 |
|---|---|---|---|---|---|---|---|
| E3aB1 | 4,0 / 10,2 | 6,9 / 17,5 | 14,1 | 0,83 | 6,9 / 19,5 | 7,4 / 32,7 | 0,54 |
| G1 | 4,2 / 7,5 | 4,5 / 11,8 | 7,7 | 0,74 | 11,9 / 25,2 | 12,6 / 28,0 | 0,71 |
| H1 (+ B1-Zustand) | 3,2 / 6,5 | 4,6 / 12,1 | 7,3 | 0,82 | 10,9 / 24,6 | 11,5 / 32,3 | 0,78 |
| G2 (+ Latent) | 4,2 / 8,5 | 4,9 / 13,8 | 9,1 | 0,78 | 18,4 / 36,1 | 20,3 / 40,2 | 0,57 |

Seeds H1 Pose p90 6,4 / 6,7, Dose im Bild 11,8 / 10,0; G1 Pose-Median 3,5 / 4,8 (Seed-Streuung groß). Dose bekannt überall 0,66 (gleiche Regel).

**Vergleich mit der Vorhersage:** (1) G1 Pose p90 7,5 < 10,2: getroffen. (2) G1 Median 4,2 innerhalb ±0,7 von 4,0: getroffen. (3) Dose im Bild ≥ 8,9 bei allen (11,9 / 10,9 / 18,4): getroffen. (4) H1 erinnert p90 32,3 > 30: nicht getroffen. (5) can_cov90 ≥ 0,70: G1 0,71, H1 0,78, aber G2 0,57: nicht getroffen. (6) G2 Pose p90 8,5 nicht besser als G1 7,5: getroffen. **4 von 6.**

**Schluss:** Für die **Pose** schlägt das Lernen die explizite Rechnung klar in den Ausreißern: H1 p90 6,5 statt 10,2 cm, Gier p90 12 statt 17,5°, Heimphase p90 7,3 statt 14,1 cm, Kovarianz gleich gut kalibriert (0,82). Für die **Dosen** ist es schlechter: eine gerade gesehene Dose liegt 11 statt 7 cm daneben; die GRU mittelt die direkte Messung zu stark weg. Erinnerte Dosen in den Ausreißern ungefähr gleich (28–32 cm), Unsicherheit ehrlicher (0,71–0,78 statt 0,54). Das Latent schadet (G2 überall schlechter): v17t kennt die Trainingsepisoden, das Latent verleitet die GRU zum Auswendiglernen. Naheliegender nächster Schritt: Pose aus H1, Dosen-Karte explizit (Kalman wie B1, aber mit der H1-Pose und ihrer Kovarianz); das ist eine eigene Studie mit Vorhersage.

**Belege:** `scripts/hexa_e3a_learn.py`, `results/hexa_e3a_learn.jsonl`, Commit der Vorhersage 6bad407.

## 2026-12-17 — HexaPush N2: Hybrid E3aH1 (gelernte Pose + explizite Dosen-Karte), aufrecht und 180° gedreht

**Frage:** Bekommt man beides, die gelernte Pose von H1 und die genauen Dosen der expliziten Karte, wenn man die Karte mit der H1-Pose füttert? Und hält das gelernte Netz, wenn die Welt um 180° gedreht ist (Start Richtung Tor B)?

**Vorhersage** (aus „Laufend / offen“, vor dem Testlauf):

> - HexaPush N2, Hybrid E3aH1 (H1-Pose + explizite Dosen-Karte), Vorhersage vor dem Testlauf (2026-12-17, Auftrag des Nutzers, auf Wunsch der Architektin): Klasse `E3aH1` in `netresearch/hexa_e3a.py` (gleicher Vertrag `step(E3aInput) -> E3aState`): Pose + diagonale Kovarianz aus der H1-GRU, Dosen per 2×2-Kalman wie E3aB1, aber mit H1-Pose und -Kovarianz. H1 neu trainiert (Seeds 0/1, gleiche Einstellungen, Gewichte auf dem Share), Gewichte nach Validierungs-NLL gewählt. Test: 28 Episoden, aufrecht und um 180° gedreht (Tore getauscht, yaw0 = π), dazu E3aB1 und reines H1. Vorher gesehen: nur die Testzahlen des vorigen Eintrags (H1 rein, aufrecht). Vorhersage: (1) E3aH1 Dose im Bild Median ≤ 8,0 cm (H1 rein 10,9, B1 6,9); (2) E3aH1 erinnert p90 ≤ 30 cm (B1 32,7); (3) E3aH1 can_cov90 ≤ 0,60 (explizite Karte bleibt zu sicher wie B1 0,54); (4) E3aB1 gedreht = aufrecht (Pose-Median ±0,1 cm); (5) H1 und E3aH1 gedreht Pose-Median höchstens 1 cm schlechter als aufrecht; (6) E3aH1 Pose p90 ≤ 7,0 cm.

**Gemacht:** H1 mit Seeds 0/1 neu trainiert (gleiche Zahlen wie im vorigen Eintrag, das Training ist reproduzierbar), Gewichte `e3a_h1_v17t_s0/s1.pt` auf dem Share; gewählt s1 (Validierungs-NLL −10,88 gegen −10,82). `scripts/hexa_e3a_learn.py --hybrid`: die Klassen E3aB1 und E3aH1 werden mit den rohen Encoder-Ausgaben gefahren; gedreht = Tor-Kennungen getauscht, yaw0 = π, Wahrheit um 180° gedreht.

**Ergebnis** (Test 28 Episoden, ein Gewichtssatz):

| | gedreht | Pose med / p90 cm | Gier p90 ° | Heim p90 cm | pose_cov90 | Dose im Bild med / p90 cm | erinnert ≤ 15 med / p90 cm | can_cov90 |
|---|---|---|---|---|---|---|---|---|
| E3aB1 | nein | 4,0 / 10,2 | 17,5 | 13,3 | 0,83 | 6,9 / 19,5 | 7,4 / 32,7 | 0,54 |
| H1 rein | nein | 3,3 / 6,7 | 12,9 | 7,8 | 0,84 | 10,0 / 24,0 | 10,4 / 32,5 | 0,84 |
| **E3aH1** | nein | 3,3 / 6,7 | 12,9 | 7,8 | 0,84 | **6,3 / 16,7** | **6,0 / 27,7** | 0,55 |
| E3aB1 | ja | 4,0 / 10,2 | 17,5 | 13,3 | 0,83 | 6,9 / 19,5 | 7,4 / 32,7 | 0,54 |
| H1 rein | ja | 3,8 / 7,6 | 13,8 | 8,8 | 0,78 | 12,3 / 27,1 | 13,3 / 33,3 | 0,75 |
| **E3aH1** | ja | 3,8 / 7,6 | 13,8 | 8,8 | 0,78 | 5,7 / 17,6 | 6,9 / 30,4 | 0,54 |

Die Pose der Klasse E3aH1 ist identisch mit dem reinen H1 aus dem Trainingsskript (Kontrolle, dass Klasse und Training dieselben Eingänge bauen).

**Vergleich mit der Vorhersage:** (1) Dose im Bild 6,3 ≤ 8,0: getroffen. (2) erinnert p90 27,7 ≤ 30: getroffen. (3) can_cov90 0,55 ≤ 0,60: getroffen. (4) E3aB1 gedreht identisch: getroffen. (5) gedreht Pose-Median +0,5 cm ≤ 1: getroffen. (6) Pose p90 6,7 ≤ 7,0: getroffen. **6 von 6.**

**Schluss:** E3aH1 ist in allen Lage- und Dosenmaßen besser als E3aB1: Pose p90 6,7 statt 10,2 cm, Heim p90 7,8 statt 13,3 cm, Dose im Bild 6,3 statt 6,9 cm, erinnerte Dosen p90 27,7 statt 32,7 cm. Gedreht (Start zu Tor B, im Test sonst nicht vorhanden) verliert H1 etwas (p90 7,6 cm), bleibt aber klar vor E3aB1. Offen: die Dosen-Kovarianz der expliziten Karte ist weiter zu klein (0,55 statt 0,9; verschobene Dosen fehlen im Modell), und die Gewichte gelten nur für den Heimstart und für v17t. Empfehlung an die Planer-Ebene: E3aH1 als E3a für Heimstarts, E3aB1(start="unanchored") für alles andere.

**Belege:** `netresearch/hexa_e3a.py` (`E3aH1`, `make_state`, `h1_features`), `scripts/hexa_e3a_learn.py --hybrid`, `results/hexa_e3a_learn.jsonl` (Zeilen mit `rot180`), Gewichte auf dem Share, Vorhersage-Commit 8811818.

## 2026-12-17 — HexaPush: y-Versatz im Heimweg vs1–vs3 kommt vom Start außerhalb der Heimlage — ohne Vorhersage

**Frage:** ProveNet meldet für die Live-Serien vs1–vs3 (12 Episoden mit `--home-stack`) einen +y-Versatz der Pose von ~10 cm, beim live mitgelaufenen PoseFilter und offline auch bei E3aH1. Woher? Diagnose, ohne Vorhersage.

**Gemacht:** E3aB1 (home), E3aB1 (unverankert) und E3aH1 offline auf den 12 Episoden (Stempel 1797526464–1797534213), yaw0 nach Aufgabe; Median dx/dy gegen die Deckenkamera je Phase; Start-Pose der Wahrheit und Aktionen der Heimphase angesehen.

**Ergebnis:** Die Episoden starten nicht in der Heimlage, sondern dort, wo die vorige geendet hat: Start-y −0,12 bis −0,22 m in 6 von 12 Episoden, einmal x +0,58 m und Gier 54°, einmal Gier 133° statt 180°. Jeder Filter mit Heim-Prior (0, 0, yaw0) beginnt dann mit genau diesem Fehler; Torsichtungen holen ihn nur teilweise heraus (Tore in der Heimphase nur in 6–59 % der Bilder gesehen). Der Heim-Regler fährt dann auf die *geschätzte* Heimlage, so dass der Roboter wieder bei y ≈ −0,13 m endet und die nächste Episode mit demselben Fehler beginnt. In den beiden Episoden mit sauberem Start (1797526464, 1797533220) Heimphase dy: E3aB1 +8,6 / +12,3 cm, E3aH1 +2,3 / +6,5 cm. Der unverankerte Modus hilft kaum, weil er nur die Gier offen lässt, nicht die Position. Die Heimphasen bestehen überwiegend aus Drehungen (TURN_LEFT 11–45 je Episode, ARC_LEFT, kaum ARC_RIGHT), kein Kopfschwenk, Zyklen immer 1.

**Schluss:** Der Versatz ist überwiegend eine Kette über die Episoden (falscher Start-Prior), nicht Modell- oder Aufbauverschiebung. In sauber gestarteten Episoden ist E3aH1 besser als E3aB1, ein Rest-+y bleibt. Abhilfe: Start-Prior aus dem Endzustand der vorigen Episode (mit vergrößerter Kovarianz) oder physisch neu in die Heimlage stellen; E3aH1 ist nur auf Heimstarts trainiert.

**Belege:** Diagnoseskript im Scratchpad (nicht committet), Episoden `HexaPush/data/episodes/live_fsm`, ProveNet-Meldung 2026-12-17.

## 2026-12-18 — HexaPush N2: Ausreißer-Gate in der Dosen-Karte von E3aH1

**Frage:** Verhindert ein Mahalanobis-Gate mit Umzug nach n Verwerfungen die Phantom-Dosen (Live vo1: Blau als Grün gelesen, Grün 50 cm in die Tischmitte gezogen), ohne die Karte sonst zu verschlechtern?

**Vorhersage** (aus „Laufend / offen“, vor dem Testlauf):

> - HexaPush N2, Ausreißer-Gate in der Dosen-Karte, Vorhersage vor dem Testlauf (2026-12-18, Hinweis der Architektin nach Live vo1: eine Blau→Grün-Verwechslung zog Grün 50 cm in die Tischmitte): `_EKF.can_update` mit `can_gate=(χ², n)`: Sichtung, die nicht zur gemerkten Dose passt (Mahalanobis über S + C > χ²), wird verworfen; nach n Verwerfungen in Folge springt die Dose an den neuen Ort (verschoben). Bei E3aH1 nur in der Ausgabe-Karte, der B1-Zustand für die GRU bleibt wie im Training. Auf der Validierung (vh05+vh06+vc02, 11 Ep., aufrecht/gedreht) gesehen: E3aB1 mit Gate schlechter (erinnert p90 31 → 45–50 cm, die driftende Pose lässt echte Sichtungen als Ausreißer erscheinen), E3aH1 mit (9,21; 3) besser (erinnert p90 25,0 → 21,7 / gedreht 28,6 → 21,9 cm, im Bild p90 15,0 → 13,5, Median gleich), (9,21; 2) und (13,8; 2) schwächer. Gewählt: E3aH1 mit (9,21; 3), E3aB1 ohne Gate. Vorhersage (Test 28 Ep., Gewichte s1, gegen E3aH1 ohne Gate): (1) erinnert p90 aufrecht ≤ 25,7 cm (ohne 27,7); (2) gedreht ≤ 28,4 cm (ohne 30,4); (3) Dose im Bild Median aufrecht innerhalb ±0,5 cm von 6,3; (4) can_cov90 aufrecht ≥ 0,58 (ohne 0,55); (5) Pose unverändert (gleiche Zahlen).

**Gemacht:** E3aH1 (Gewichte s1) mit und ohne `can_gate=(9,21; 3)` auf den 28 Testepisoden, aufrecht und gedreht. Danach ohne Vorhersage auf den zwei Live-Episoden vo1 (1797589336, 1797589617; neuer Planer-Stack, Hindernis von Hand auf den Heimweg gestellt).

**Ergebnis:**

| | gedreht | Pose med / p90 cm | Dose im Bild med / p90 cm | erinnert ≤ 15 med / p90 cm | can_cov90 |
|---|---|---|---|---|---|
| ohne Gate | nein | 3,3 / 6,7 | 6,3 / 16,7 | 6,0 / 27,7 | 0,55 |
| mit Gate | nein | 3,3 / 6,7 | 6,0 / 14,2 | 5,9 / **21,7** | 0,58 |
| ohne Gate | ja | 3,8 / 7,6 | 5,7 / 17,6 | 6,9 / 30,4 | 0,54 |
| mit Gate | ja | 3,8 / 7,6 | 5,5 / 14,4 | 6,0 / **23,9** | 0,57 |
| vo1 ohne Gate (ohne Vorhersage) | nein | 10,2 / 26,0 | 12,0 | 10,1 / 38,8 | 0,08 |
| vo1 mit Gate (ohne Vorhersage) | nein | 10,2 / 26,0 | 11,9 | 13,1 / **82,8** | 0,15 |

**Vergleich mit der Vorhersage:** (1) 21,7 ≤ 25,7: getroffen. (2) 23,9 ≤ 28,4: getroffen. (3) 6,0 innerhalb ±0,5 von 6,3: getroffen. (4) 0,58 ≥ 0,58: getroffen (knapp). (5) Pose gleich: getroffen. **5 von 5.**

**Schluss:** Auf den Testepisoden (Fang-Automat, Pose gut) schneidet das Gate die Ausreißer der erinnerten Dosen um ein Fünftel ab. Auf vo1 ist die H1-Pose selbst schlecht (Median 10, p90 26 cm): die Planer-Stack-Bahnen (Umwege, Sweeps, Banden-Stopps) liegen außerhalb dessen, worauf H1 trainiert ist, und dann verwirft das Gate richtige Sichtungen, die erinnerten Dosen werden viel schlechter (p90 39 → 83 cm). Das Gate bleibt deshalb Option (`can_gate`, Standard aus); es hilft nur, wenn die Pose stimmt. Der eigentliche Engpass für den Planer-Stack ist die H1-Pose auf Stack-Bahnen → H1 auf Stack-Episoden (Sim sim_s1_v7 + live) nachtrainieren.

**Belege:** `netresearch/hexa_e3a.py` (`can_gate`), Diagnoseskripte im Scratchpad, Vorhersage-Commit 3c09fe1.

## 2026-12-18 — HexaPush N2: H2 (gelernte Pose auch auf Planer-Stack-Bahnen) gegen H1 und E3aB1

**Frage:** Die H1-Pose versagt auf den Bahnen des neuen Planer-Stacks (Umwege, Sweeps, Banden-Stopps; vo1 10/26 cm). Hilft Nachtrainieren mit Stack-Episoden aus sim_s1_v7 und live, ohne die alten Fang-Bahnen zu verlieren?

**Vorhersage** (aus „Laufend / offen“, vor dem Testlauf):

> - HexaPush N2, H2 = H1 nachtrainiert auf Planer-Stack-Bahnen, Vorhersage vor dem Testlauf (2026-12-18, Datensätze von der Architektin: 300 sim_s1_v7-full_trip-Episoden mit Trainings-Optik ohne real_lab, Seeds 101–115, und 22 Live-`--home-stack`-Episoden mit Overhead): `hexa_e3a_learn.py --stack`, gleiche Architektur und Einstellungen wie H1, Training = alte 241 Heimstart-Episoden (3 mehr als zuvor, weil die Start-Gier jetzt nach Aufgabe geprüft wird) + Sim-Seeds 101–112 (240) + live vs1–vs3 mit Heimstart (3), je aufrecht/gedreht ×2 Rauschziehungen; Validierung alte 11 + Sim-Seeds 113–115 (60); Seeds 0/1, gewählt s0 (Val-NLL −9,68 gegen −9,64). Test: alte 28, live vh1+vp1 (8 Ep., nie im Training), vo1 (2 Ep., Hindernis von Hand) getrennt. Vorher gesehen: Validierung (Pose med/p90): alt B1 3,8/8,0, H1 3,6/8,1, H2 3,6/7,5; Sim B1 5,9/15,5, H1 7,1/17,9, H2 4,8/11,3 cm; Dosen im Bild alt H1 5,3 / H2 6,2, Sim 8,3 / 5,7 cm; auf vo1 H1 (E3aH1) schon gesehen: Pose 10,2/26,0 cm. Vorhersage (E3aH1 mit H2 gegen E3aH1 mit H1 bzw. E3aB1): (1) live vh1+vp1 Pose p90 H2 mindestens 20 % kleiner als H1; (2) live vh1+vp1 Pose-Median H2 ≤ E3aB1; (3) vo1 Pose-Median H2 ≤ 8,0 cm; (4) alte 28 Pose p90 H2 ≤ 7,5 cm (H1 6,7); (5) alte 28 Dose im Bild Median H2 ≤ 7,0 cm; (6) live vh1+vp1 Heim p90 H2 < E3aB1.

**Gemacht:** wie in der Vorhersage; Auswertung `hexa_e3a_learn.py --stack --test --weights e3a_h2_v17t_s0.pt` (E3aB1, E3aH1 mit H1-s1, E3aH1 mit H2-s0, jeweils ohne Gate).

**Ergebnis:**

| Testmenge | | Pose med / p90 cm | Gier p90 ° | Heim p90 cm | pose_cov90 | Dose im Bild med cm | erinnert p90 cm | can_cov90 |
|---|---|---|---|---|---|---|---|---|
| live vh1+vp1 (8) | E3aB1 | 7,3 / 13,4 | 20,3 | 14,5 | 0,88 | 6,3 | 13,6 | 0,61 |
| | E3aH1 (H1) | 4,5 / 13,4 | 17,2 | 15,8 | 0,62 | 6,0 | 10,2 | 0,55 |
| | **E3aH1 (H2)** | 5,0 / **7,8** | 14,6 | **8,8** | 0,91 | 6,2 | 10,5 | 0,60 |
| vo1 (2, Hindernis) | E3aB1 | 10,8 / 39,9 | 42,1 | 42,2 | 0,61 | 13,2 | 36,7 | 0,08 |
| | E3aH1 (H1) | 10,2 / 26,0 | 22,9 | 27,3 | 0,35 | 12,0 | 38,8 | 0,08 |
| | E3aH1 (H2) | 8,0 / 34,1 | 24,4 | 36,0 | 0,57 | 14,1 | 37,1 | 0,25 |
| alte 28 | E3aB1 | 4,0 / 10,2 | 17,5 | 13,3 | 0,83 | 6,9 | 32,7 | 0,54 |
| | E3aH1 (H1) | 3,3 / 6,7 | 12,9 | 7,8 | 0,84 | 6,3 | 27,7 | 0,55 |
| | E3aH1 (H2) | 3,9 / 6,9 | 12,7 | 8,0 | 0,94 | 5,8 | 31,0 | 0,60 |
| alte 28 gedreht | E3aH1 (H1) | 3,8 / 7,6 | 13,8 | 8,8 | 0,78 | 5,7 | 30,4 | 0,54 |
| | E3aH1 (H2) | 3,8 / 7,0 | 13,2 | 7,7 | 0,92 | 6,3 | 33,5 | 0,59 |

**Vergleich mit der Vorhersage:** (1) live p90 7,8 statt 13,4 (−42 %): getroffen. (2) live Median 5,0 ≤ E3aB1 7,3: getroffen. (3) vo1 Median 8,03 > 8,0: knapp nicht getroffen. (4) alte 28 p90 6,9 ≤ 7,5: getroffen. (5) alte 28 Dose im Bild 5,8 ≤ 7,0: getroffen. (6) live Heim p90 8,8 < 14,5: getroffen. **5 von 6.**

**Schluss:** Auf den echten Stack-Läufen vh1+vp1 halbiert H2 die Pose-Ausreißer gegenüber H1 und E3aB1 (p90 7,8 statt 13,4 cm, Heimphase 8,8 statt 14,5–15,8 cm), und die Pose-Kovarianz ist jetzt gut kalibriert (0,91–0,94 statt 0,62). Auf den alten Fang-Bahnen bleibt H2 fast so gut wie H1 (p90 6,9 statt 6,7; Median 3,9 statt 3,3 cm). vo1 (Hindernis von Hand, Sweeps über 245 Schritte) bleibt schwer: Median besser, p90 schlechter als H1 (34 statt 26 cm). Erinnerte Dosen in den Ausreißern nicht besser. Empfehlung: E3aH1 mit H2 (`e3a_h2_v17t_s0.pt`) für den Planer-Stack.

**Belege:** `scripts/hexa_e3a_learn.py --stack`, `results/hexa_e3a_learn.jsonl` (Zeilen mit `set`), Gewichte `e3a_h2_v17t_s0/s1.pt` auf dem Share, Vorhersage-Commit 5367b70.

## 2026-12-18 — HexaPush N2: Gier-Varianz von E3aH1 leicht zu klein — ohne Vorhersage

**Frage:** Die Architektin meldet aus sim_s1_v7 `--real-eval` full_trip (Seed 7: 40 Ep., Seed 11: 20 Ep.): H2 schätzt die Position am besten (e3a_end 4,5 / 5,2 cm), auf Seed 11 sind aber 9 von 13 Ausfällen reine Winkelausfälle (Endgier 18–24° bei geschätzt 5–12°), und E3b löst nie einen Extra-Blick aus, weil die Gier-Kovarianz eng bleibt. Ist die Gier-Varianz zu klein? Diagnose, ohne Vorhersage.

**Gemacht:** z = |Gierfehler| / σ_Gier auf der Validierung (alt 11 Ep., Sim-Seeds 113–115 60 Ep.), Anteil z ≤ 1,645 (Soll 0,90), gesamt und Heimphase.

**Ergebnis:** H1-s1: Gier-cov90 alt 0,85 (Heim 0,81), Sim 0,77 (0,78); nötiger Varianzfaktor 1,4–2,0. H2-s0: alt 0,89 (Heim 0,85), Sim 0,88 (0,88); Faktor 1,1–1,6. Gierfehler H2 Median/p90 alt 5,2/16,2°, Sim 7,2/22,0° (Heimphase Median 8,5°).

**Schluss:** H2 ist bei der Gier nur leicht zu sicher; der größere Teil des Problems ist die Gier-Genauigkeit selbst (Sim-Heimphase ~8,5° Median). Neu: Option `yaw_var_scale` in `E3aH1` / `E3aServer` / policy_server (`e3a_yaw_var_scale`), Empfehlung 1,5 für H2 (Heimphase der Validierung); Standard 1,0, damit nichts Bestehendes sich ändert. Für die Endausrichtung hilft eher ein Tor-Blick in E3b als die Kovarianz allein.

**Belege:** `netresearch/hexa_e3a.py`, `scripts/policy_server.py`, Diagnoseskript im Scratchpad, Meldung der Architektin 2026-12-18.

## 2026-12-18 — HexaPush N2: H3 (+ Schiebe-/Mehrdosen-Bahnen aus der Sim) gegen H2

**Frage:** Hält die gelernte Pose auf langen Schiebewegen mit Dose im Schieber besser, wenn H2 zusätzlich mit 180 sim_s1_v7-Schiebe-/Mehrdosen-Episoden trainiert wird?

**Vorhersage** (aus „Laufend / offen“, vor dem Testlauf):

> - HexaPush N2, H3 = H2-Rezept + Schiebe-/Mehrdosen-Bahnen, Vorhersage vor dem Testlauf (2026-12-18, Auftrag des Nutzers über die Architektin vor dem ersten Live-push_goal; Daten der Architektin: 180 sim_s1_v7-Episoden push_goal/collect_center/push_corners, Seeds 201–209, bis 220 Schritte): `hexa_e3a_learn.py --stack --push --tag h3`, Training wie H2 + Push-Seeds 201–207, Validierung wie H2 + Push-Seeds 208–209; Seeds 0/1, gewählt s1 (Val-NLL −8,49 gegen −8,31). Test (nie im Training): alte 28, live vh1+vp1, neu vh2+vf1, vo1, dazu die erste Live-push_goal-Serie vg1 (4 Ep., gefahren mit H2; laut Architektin Lauf 4 mit 16–18 cm x-Drift). Vorher gesehen (Validierung, Pose med/p90 cm): alt H2 3,6/7,5, H3 3,8/7,0; Sim full_trip H2 4,8/11,3, H3 5,5/11,2; Sim Push H2 7,5/18,7, H3 6,5/18,0, B1 6,8/23,4; pose_cov90 Push H2 0,59, H3 0,78; Gier-Varianzfaktor für 90 % bei H3 0,7 / 1,13 / 1,22 (alt / full / Push), bei H2 1,12 / 1,17 / 2,39. Auswertung mit yaw_var_scale 1,2 für H2 und H3. Vorhersage: (1) vg1 Pose p90 H3 mindestens 15 % kleiner als H2; (2) vg1 Pose-Median H3 < H2; (3) vh2+vf1 Pose p90 H3 innerhalb ±1,5 cm von H2; (4) alte 28 Pose p90 H3 ≤ 7,5 cm; (5) vg1 pose_cov90 H3 ≥ H2; (6) vh1+vp1 Pose p90 H3 ≤ 9,0 cm (H2 7,8).

**Gemacht:** wie in der Vorhersage; `hexa_e3a_learn.py --stack --push --test --weights e3a_h3_v17t_s1.pt --compare e3a_h2_v17t_s0.pt --yvs 1.2` (E3aH1 ohne Gate; H1 alt mit yvs 1,0).

**Ergebnis** (Pose med / p90 cm, Heim p90 cm, pose_cov90):

| Testmenge | E3aB1 | H1 | H2 | H3 |
|---|---|---|---|---|
| vg1 Live-push_goal (4) | 8,6 / 19,6, 22,4, 0,60 | 11,5 / 23,7, 15,1, 0,20 | **8,2 / 17,5**, 13,0, 0,55 | 9,6 / 17,9, 15,7, 0,51 |
| vh2+vf1 neu (8) | 5,8 / 13,1, 14,6, 0,63 | 6,6 / 12,8, 13,9, 0,42 | 6,1 / 11,4, 13,1, 0,70 | 7,0 / 11,5, 12,6, 0,69 |
| vh1+vp1 (8) | 7,3 / 13,4, 14,5, 0,88 | 4,5 / 13,4, 15,8, 0,62 | **5,0 / 7,8**, 8,8, 0,92 | 5,6 / 9,5, 10,2, 0,78 |
| vo1 (2) | 10,8 / 39,9 | 10,2 / 26,0 | 8,0 / 34,1 | 8,6 / 26,3 |
| alte 28 | 4,0 / 10,2 | 3,3 / 6,7 | 3,9 / 6,9 | 3,8 / 7,2 |

Erinnerte Dosen p90 auf vh2+vf1 und vg1 bei allen ~80–102 cm: geschobene Dosen bewegt die stationäre Karte nicht mit (die Architektin führt die getragene Dose inzwischen in HexaPush `RemotePose.set_carried()` mit).

**Vergleich mit der Vorhersage:** (1) vg1 p90 17,9 gegen 17,5, nicht kleiner: nicht getroffen. (2) vg1 Median 9,6 > 8,2: nicht getroffen. (3) vh2+vf1 p90 11,5 gegen 11,4: getroffen. (4) alte 28 p90 7,2 ≤ 7,5: getroffen. (5) vg1 pose_cov90 0,51 < 0,55: nicht getroffen. (6) vh1+vp1 p90 9,5 > 9,0: nicht getroffen. **2 von 6.**

**Schluss:** Die Sim-Schiebebahnen helfen live nicht; H3 ist überall gleich oder etwas schlechter als H2 (auf der Sim-Push-Validierung war es noch leicht besser, 6,5/18,0 gegen 7,5/18,7). Auf dem echten Schieben (vg1) liegt jede Variante 8–12 cm im Median daneben; die Sim bildet das echte Schieben (Gang mit Last, Rutschen) offenbar nicht genau genug ab. H2-s0 bleibt Standard. Nächster Hebel: echte Schiebe-Episoden mit Overhead sammeln (vg1 + weitere) und damit trainieren, oder die Bewegungstabelle für „Vorwärts mit Dose im Schieber“ eigens aus echten Daten messen.

**Belege:** `scripts/hexa_e3a_learn.py`, `results/hexa_e3a_learn.jsonl`, Gewichte `e3a_h3_v17t_s0/s1.pt` auf dem Share, Vorhersage-Commit 2fcc12e.

## 2026-12-19 — HexaPush N2: echte Schiebe-Episoden (H4a/H4b) und Bewegungstabelle nach der Geradeauslauf-Kalibrierung

**Frage:** Wird die gelernte Pose auf echten Schiebeläufen besser, wenn H2 mit echten Läufen nach der RaspClaws-Kalibrierung nachtrainiert wird (H4a), zusätzlich mit neu gemessener Bewegungstabelle im E3aB1-Eingang (H4b)? Hilft die neue Tabelle E3aB1 allein?

**Vorhersage** (aus „Laufend / offen“, vor Training und Test):

> - HexaPush N2, echte Schiebe-Episoden + Bewegungstabelle nach der Geradeauslauf-Kalibrierung, Vorhersage vor Training und Test (2026-12-19, Auftrag des Nutzers über die Architektin: 13 echte Schiebeläufe vg1–vg3 + vc1 auf dem Share). Vorher gesehen (nur Overhead-Wahrheit, keine Modellzahlen auf vg2/vg3/vc1): `scripts/hexa_push_motion.py` – FORWARD dreht seit vf1 im Median 0° pro Schritt statt −1,8 bis −3,9° (vs1–vh2), ARC_L +4,2 bis +5,1° statt +1,4 bis +2,5°; MOTION_B1 hat FORWARD −2,05°. Stall an der Bande: FORWARD mit Roboter nahe Bande (|y| > 0,25 oder |x| > 0,6) bewegt sich in 50–64 % der Schritte < 1 cm, ARC dort 64–98 %; ARC mit Dose im Schieber im Freien in vg/vc 51 % (frühere Läufe 0 %). Tabelle v2 aus vf1+vg1+vg2 (Train): FORWARD 3,15 cm / +0,1°, ARC_L 1,9 cm / +3,65°, ARC_R 2,0 cm / −6,1°. Aufbau (`hexa_e3a_learn.py --stack --live2`): Training H2-Rezept + live vh2, vf1, vg1, vg2 (Nach-Kalibrierungs-Episoden 6× überabgetastet); Test vg3+vc1 (5 Schiebeläufe), vh1+vp1, vo1, alte 28. H4a: Eingang E3aB1 überall mit MOTION_B1. H4b: Eingang E3aB1 für Nach-Kalibrierungs-Episoden mit Tabelle v2. Seeds 0/1, Wahl nach Val-NLL, Auswertung yvs 1,5 gegen H2-s0 (yvs 1,5). Vorhersage auf vg3+vc1 (Pose p90): (1) E3aB1 mit Tabelle v2 < E3aB1 mit MOTION_B1; (2) H4b mindestens 15 % kleiner als H2; (3) H4a < H2; (4) H4b ≤ H4a; (5) vh1+vp1 Pose p90 H4b ≤ 9,0 cm (H2 7,8); (6) alte 28 Pose p90 H4b ≤ 7,5 cm. Die Phantomfahrt bei Stillstand an der Bande wird keine der Varianten beheben (kein Eingang, der Stillstand anzeigt).

**Gemacht:** wie in der Vorhersage. `hexa_e3a_learn.py --stack --live2 --oversample 6 [--motion2] --seeds 0 1 --test --compare e3a_h2_v17t_s0.pt --yvs 1.5`; gewählt H4a-s1 (Val-NLL −9,61), H4b-s0 (−9,66). Beide Läufe parallel; die Warteschleife wurde wegen Speichermangel beendet, die Trainings liefen durch.

**Ergebnis** (Pose med / p90 cm, Gier p90 °):

| Testmenge | E3aB1 | E3aB1 Tabelle v2 | H2 | H4a | H4b |
|---|---|---|---|---|---|
| vg3+vc1 Schieben (5) | 11,1 / 68,1, 143° | 11,9 / 51,9, 156° | 10,1 / 47,8, 124° | **8,6 / 36,4**, 114° | 8,0 / 39,5, 93° |
| vh1+vp1 (8, vor Kalibrierung) | 7,3 / 13,4 | 7,3 / 13,4 | **5,0 / 7,8** | 4,4 / 11,7 | 5,2 / 10,0 |
| vo1 (2) | 10,8 / 39,9 | 10,8 / 39,9 | 8,0 / 34,1 | 6,8 / 34,5 | 7,0 / 32,0 |
| alte 28 | 4,0 / 10,2 | 4,0 / 10,2 | 3,9 / 6,9 | 3,6 / 7,3 | 4,2 / 7,9 |

Je Episode auf vg3+vc1, Diagnose ohne Vorhersage (Pose med / p90 cm, H2 → H4a → H4b): vc1 9,0/14,5 → 4,9/9,2 → 6,9/11,7; vg3 690043 8,9/12,9 → 10,0/15,6 → 9,9/13,3; vg3 690659 6,7/10,8 → 5,5/7,9 → 3,6/6,3; vg3 690441 (Stillstand an der Bande, Phantomfahrt) 27/75 → 20/51 → 32/63; vg3 689419 (Gier-Kipper an der Bande) 27/48 → 24/42 → 13/39. Das p90 der Menge kommt fast nur aus den zwei Bandenläufen.

**Vergleich mit der Vorhersage:** (1) E3aB1 Tabelle v2 51,9 < 68,1: getroffen. (2) H4b 39,5 gegen H2 47,8 = −17 %: getroffen. (3) H4a 36,4 < 47,8: getroffen. (4) H4b 39,5 > H4a 36,4: nicht getroffen. (5) vh1+vp1 H4b 10,0 > 9,0: nicht getroffen. (6) alte 28 H4b 7,9 > 7,5: nicht getroffen. **3 von 6.**

**Schluss:** Echte Schiebe-Episoden helfen auf echten Schiebeläufen (H4a p90 −24 %, Median −15 % gegen H2), die Sim-Schiebebahnen (H3) taten das nicht. Die neue Tabelle im Eingang bringt dem Netz nichts Sicheres dazu (H4b je Episode mal besser, mal schlechter). Der Preis: auf den Läufen vor der Kalibrierung (vh1+vp1) wird H4a schlechter (p90 11,7 gegen 7,8). Für künftige Läufe zählt die Nach-Kalibrierungs-Menge, aber die hat nur 5 Episoden, und das Ergebnis hängt an zwei Bandenläufen mit 40–75 cm Fehler in allen Varianten. H2-s0 bleibt Standard; H4a ist Kandidat für einen Live-A/B (nur Gewichte, `e3a_weights`). Die Phantomfahrt bei Stillstand an der Bande löst keine Variante; das braucht ein Signal für Stillstand oder Planer-Schutz (Architektin, HexaPush e6f8df5).

**Belege:** `scripts/hexa_push_motion.py`, `results/hexa_push_motion.json`, `scripts/hexa_e3a_learn.py` (`--live2 --oversample --motion2`), `results/hexa_e3a_learn.jsonl`, Gewichte `e3a_h4a_v17t_s0/s1.pt`, `e3a_h4b_v17t_s0/s1.pt` auf dem Share, Vorhersage-Commit 884c3c1.

## 2026-12-19 — HexaPush: Encoder im Kamerarahmen (v18c) gegen Kopfschwenk-Fehler

**Frage:** Verschwindet der Peilungsfehler bei geschwenktem Kopf (v17t/v17v ≈ −1 × Pan), wenn das Netz keinen Pan-Eingang mehr bekommt, im Kamerarahmen vorhersagt und die Lagen analytisch mit dem tatsächlichen Pan gedreht werden? Kostet das etwas bei Kopf geradeaus?

**Vorhersage** (aus „Laufend / offen“, vor dem Test):

> - HexaPush, Encoder im Kamerarahmen (v18c), Vorhersage vor dem Test (2026-12-19, Auftrag des Nutzers): `hexa_percept.py --cam-frame` – das Netz bekommt keinen Pan-Winkel mehr, sein Positionskopf sagt Lagen relativ zum Kopf, `pos_out` dreht sie analytisch mit dem tatsächlichen Pan in den Körperrahmen (Sim: Kopf dreht 1:1; Live-Overhead-Bilder: Befehl → tatsächlicher Pan über `pan_actual`, gemessen auf 56 000 live_fsm-Bildern: −30 → −18,6, −15 → −9,4, +15 → +7,0, +30 → +18,4°; jenseits ±30° Steigung 0,61). Rezept und Daten wie v17v (Export v21 + vh08–vh11), Seeds 0/1 auf dem Worker. Test: ProveNets Pan-Scans ps1–ps3 (784 Bilder, Pan −45..+45°, in keinem Training), neues Skript `scripts/hexa_pan_eval.py`; dazu `hexa_corner_fa.py` auf vh12–vh14 + vt01–vt04. Vorher gesehen (ohne Vorhersage): v17t ignoriert seinen Pan-Eingang auch im Sim (Peilungsfehler −1,0 × Pan bei 50 % geschwenkten Sim-Trainingsbildern); auf den Scans (Mittel v17v s0/s1): Steigung Peilungsfehler gegen tatsächlichen Pan −0,90, geschwenkt Peilung Median 20,2°, Anteil > 15° 0,62, Position 16,1 cm, Recall 0,71; Pan 0 Peilung 7,6°, Position 8,6 cm (v17t ähnlich: −0,95, 20,6°, 0,64, 16,9 cm). Vorhersage (Mittel beider Seeds, live mit `pan_actual`): (1) |Steigung| ≤ 0,25; (2) geschwenkt Peilung Median ≤ 10°; (3) geschwenkt Anteil > 15° ≤ 0,30; (4) geschwenkt Position Median ≤ 12 cm; (5) Pan 0 Peilung Median innerhalb ±1,5° von v17v; (6) vh12–vt04: Peilung R/G/B/Gelb Median höchstens +1° über v17v und Recall je Farbe höchstens 0,03 darunter; (7) mit dem gemessenen statt dem abgebildeten Pan (Diagnose) Peilung geschwenkt kleiner als (2).

**Gemacht:** wie in der Vorhersage. Zwei Worker-Jobs (Commit dfe164f, je 60 min, 40 000 Updates), dann `scripts/hexa_pan_eval.py --tags v17t v17t@1 v17v v17v@1 v18c v18c@1` und `scripts/hexa_corner_fa.py --series vh12,vh13,vh14,vt01,vt02,vt03,vt04 --tags v17v v17v@1 v18c v18c@1`.

**Ergebnis** Schwenk-Scans ps1–ps3 (784 Bilder; geschwenkt = |Pan| 15–45°, 425 Bilder; Peilung med / Anteil > 15° / Position med / Recall):

| Encoder | Steigung | geschwenkt | Pan 0 | |Pan| 45 |
|---|---|---|---|---|
| v17v s0 | −0,94 | 20,1° / 0,61 / 16,0 cm / 0,71 | 7,0° / 7,7 cm | 30,4° / 24,5 cm |
| v17v s1 | −0,87 | 20,4° / 0,62 / 16,1 cm / 0,70 | 8,2° / 9,4 cm | 30,1° / 22,8 cm |
| v18c s0 (Abbildung) | −0,11 | **7,3° / 0,22 / 10,0 cm** / 0,72 | 6,6° / 7,9 cm | 8,7° / 9,7 cm |
| v18c s1 (Abbildung) | −0,04 | 8,4° / 0,25 / **9,0 cm / 0,76** | 6,5° / 8,2 cm | 9,2° / 9,7 cm |
| v18c s0 (gemessener Pan) | +0,08 | 8,1° / 0,26 / 9,9 cm | 7,8° | 9,7° |
| v18c s1 (gemessener Pan) | +0,16 | 9,3° / 0,27 / 9,6 cm | 7,2° | 9,2° |

vh12–vt04 (corner_fa, Peilung med R/G/B/Y; Recall R/G/B/Y; Fehlalarm gesamt / Ecke; Pull): v17v s0 6,2/6,1/6,7/9,0; 0,95/0,91/0,96/0,83; 0,026 / 0,16; 0,75 — v17v s1 5,6/5,7/5,5/9,8; 0,95/0,89/0,96/0,83; 0,026 / 0,19; 0,75 — v18c s0 4,4/4,8/5,5/8,6; 0,96/0,90/0,95/0,85; 0,028 / 0,21; 0,66 — v18c s1 5,4/5,5/6,5/10,7; 0,95/0,89/0,95/0,88; 0,019 / 0,13; 0,80.

**Vergleich mit der Vorhersage** (Mittel der Seeds): (1) Steigung −0,07: getroffen. (2) geschwenkt Peilung 7,9°: getroffen. (3) Anteil > 15° 0,24: getroffen. (4) Position 9,5 cm: getroffen. (5) Pan 0 Peilung 6,6° gegen 7,6° (−1,0°): getroffen. (6) vh12–vt04 Peilung R 4,9 / G 5,2 / B 6,0 / Y 9,7 gegen 5,9 / 5,9 / 6,1 / 9,4 (Y +0,25°), Recall R +0,00 / G −0,01 / B −0,01 / Y +0,03: getroffen. (7) gemessener Pan geschwenkt 8,7° > Abbildung 7,9°: nicht getroffen. **6 von 7.**

**Schluss:** Der Kopfschwenk-Fehler ist im Wesentlichen weg: geschwenkt fällt die Peilung von 20° auf 8° und die Position von 16 auf 9,5 cm. Bei 45° bleibt der Fehler unter 10° statt 30°, und die Steigung gegen den Pan liegt nahe 0. Bei Kopf geradeaus ist v18c nicht schlechter, eher etwas besser. Auf den Ecken- und Testläufen vh12–vt04 halten Recall und Fehlalarm. Seed 0 hat dort weniger Pull (0,66), Seed 1 mehr (0,80) und weniger Ecken-Fehlalarm (0,13). Die gemessene Kopfmarker-Lage ist pro Bild offenbar unruhiger als die aus Medianen gefittete Abbildung Befehl → Pan; für live reicht die Abbildung. Empfehlung: v18c-s1 (höchster Recall geschwenkt, wenigster Fehlalarm). Für den Live-Einsatz muss E3aH (H2/H4a, auf v17t-Merkmalen) auf v18c nachtrainiert werden; die E3a-Pan-Sperre (pan_max 7,5°) kann danach gelockert werden.

**Belege:** `netresearch/hexa_percept.py` (`--cam-frame`, `pan_actual`, `live_head`), `netresearch/hexa_code.py` (`Reader(pan_map="live"|"sim")`), `scripts/hexa_pan_eval.py`, `results/hexa_pan_eval.jsonl`, `results/hexa_corner_fa.jsonl`, Gewichte `hexa_percept_v18c_s0/s1.pt` auf dem Share, Vorhersage-Commit b2806cf.

## 2026-12-19 — HexaPush N2: E3aH auf dem Kamerarahmen-Encoder (H5 = H4a-Rezept auf v18c-s1)

**Frage:** Wird die gelernte Pose besser, wenn E3aH mit dem H4a-Rezept auf den Ausgaben des Kamerarahmen-Encoders v18c-s1 statt v17t trainiert wird? Neu als Testmenge: ProveNets Live-A/B va1/vb1/vb2 (12 Läufe).

**Vorhersage** (aus „Laufend / offen“, vor Training und Test):

> - HexaPush N2, E3aH auf dem Kamerarahmen-Encoder (H5 = H4a-Rezept auf v18c-s1), Vorhersage vor Training und Test (2026-12-19, Auftrag des Nutzers): `hexa_e3a_learn.py --enc v18c@1 --stack --live2 --oversample 6 --seeds 0 1 --test --yvs 1.5 --tag h5 --compare e3a_h4a_v17t_s1.pt --compare-enc v17t`; Live-Bilder mit `pan_actual` in den Cache, Pan-Sperre 7,5° wie bisher. Neue Testmenge `live_ab` = ProveNets Live-A/B va1/vb1/vb2 (12 Läufe, nicht im Training). Vorher gesehen (ohne Vorhersage): Kopf schwenkt in den Daten kaum (Sim-Train 0 %, Live-Train 1,3 %, A/B 0 % der Bilder mit |Pan| ≥ 7,5°) – deshalb keine Variante mit gelockerter Sperre; v18c bei Pan 0 auf den Scans 6,6 statt 7,6° Peilung, corner_fa R/G etwa 1° besser; ProveNets A/B-Meldung: E3a-Fehler dxy med Arm B (H4a-s1) 10/6/8/10 cm, Arm A (H2-s0) 7/13/9/11 cm; H4a-s1 (v17t) früher: vg3+vc1 8,6 / 36,4 cm, vh1+vp1 4,4 / 11,7, alte 28 3,6 / 7,3, Val-NLL −9,61; E3aB1 auf v17t vg3+vc1 11,1 / 68,1. Vorhersage: (1) vg3+vc1 Pose p90 H5 ≤ 40 cm (höchstens +10 % über H4a); (2) live_ab Pose Median H5 ≤ H4a; (3) vh1+vp1 Pose p90 H5 ≤ 11,7; (4) alte 28 Pose p90 H5 ≤ 7,8; (5) live_ab Dosenfehler im Blick (Median) H5 < H4a; (6) Val-NLL des gewählten H5-Seeds ≤ −9,61; (7) E3aB1 auf v18c vg3+vc1 Pose p90 ≤ 68,1.

**Gemacht:** wie in der Vorhersage (Commit aa7da44, lokal, beide Seeds nacheinander); gewählt H5-s0 (Val-NLL −9,37; s1 −9,07). Danach Diagnose ohne Vorhersage: `scripts/hexa_e3a_meas.py` – rohe Encoder-Sichtungen (vis > 0,5, |Pan| < 7,5°) gegen die Overhead-Wahrheit.

**Ergebnis** (Pose med / p90 cm, Gier p90 °; Dosen im Blick med cm):

| Testmenge | E3aB1 v17t | E3aB1 v18c | H4a-s1 (v17t) | H5-s0 (v18c) |
|---|---|---|---|---|
| vg3+vc1 Schieben (5) | 11,1 / 68,1 | 19,1 / 77,6 | **8,6 / 36,4**, 114°; 19,0 | 10,7 / 45,5, 127°; 20,4 |
| live_ab va1/vb1/vb2 (12) | 12,5 / 47,8 | 13,6 / 44,9 | **9,7 / 21,0**, 48°; 14,4 | 12,3 / 26,6, 58°; 16,3 |
| vh1+vp1 (8) | 7,3 / 13,4 | 7,6 / 15,5 | 4,4 / 11,7 | 4,5 / 11,4 |
| vo1 (2) | 10,8 / 39,9 | 17,3 / 44,9 | 6,8 / 34,5 | 11,8 / 33,2 |
| alte 28 (gedreht) | 4,0 / 10,2 | 4,2 / 9,4 | 3,6 / 7,3 (3,9 / 7,9) | 5,5 / 9,5 (4,5 / 8,2) |

Diagnose (rohe Sichtungen bei Kopf geradeaus, Peilung |Fehler| Median, v17t → v18c-s1): vg3+vc1 7,4 → 8,4°, live_ab 7,0 → 7,7°, vh1+vp1 5,1 → 6,4°; Entfernung gleich (Median 1,6–2,2 cm). Der Kopf schwenkt in diesen Läufen nicht, der Vorteil von v18c (geschwenkt 8 statt 20°) kommt nicht zum Tragen; bei Kopf geradeaus peilt v18c-s1 auf den Schiebeläufen etwa 1° schlechter als v17t (auf den Scans und vh12–vt04 war es gegen v17v etwa 1° besser).

**Vergleich mit der Vorhersage:** (1) vg3+vc1 p90 45,5 > 40: nicht getroffen. (2) live_ab Median 12,3 > 9,7: nicht getroffen. (3) vh1+vp1 p90 11,4 ≤ 11,7: getroffen. (4) alte 28 p90 9,5 > 7,8: nicht getroffen. (5) live_ab Dosen im Blick 16,3 > 14,4: nicht getroffen. (6) Val-NLL −9,37 > −9,61: nicht getroffen. (7) E3aB1 v18c 77,6 > 68,1: nicht getroffen. **1 von 7.**

**Schluss:** Auf heutigen Läufen ohne Kopfschwenk bringt v18c der Lageschätzung nichts; sie wird schlechter (live_ab p90 26,6 gegen 21,0 cm), weil v18c-s1 geradeaus etwas ungenauer peilt als v17t und E3aB1/H davon abhängen. H4a-s1 auf v17t bleibt der Live-Kandidat. v18c lohnt sich erst, wenn der Planer den Kopf benutzt (HexaPush 5845019 `--stack-look-head`); dann E3aH auf v18c mit Schiebe-Episoden mit Kopfblicken und gelockerter Pan-Sperre nachtrainieren. Nebenbefund: die Sim-Stapel e3a_stack_sim_v7(_push) sind Spezifikation sim_s1_v7 mit Kopf-Verstärkung 0,60–0,68 (HexaPush d43759d); der E3a-Cache bildet den Pan für Kamerarahmen-Encoder jetzt überall mit `pan_actual` ab (hier ohne Wirkung, 0 % geschwenkte Bilder). Die Encoder-Trainingsdaten s1_v7_babble/expert (11.12.) drehen 1:1 – v18c ist davon nicht betroffen.

**Belege:** `scripts/hexa_e3a_learn.py` (`--compare-enc`, `live_ab`), `scripts/hexa_e3a_meas.py`, `results/hexa_e3a_learn.jsonl`, `results/hexa_e3a_meas.jsonl`, Gewichte `e3a_h5_v18c@1_s0/s1.pt` auf dem Share, Vorhersage-Commit aa7da44.

## 2026-12-20 — HexaPush N2: H6 = E3aH auf v18c-s1 mit Kopfblick-/Schlupf-Sim und gelockerter Pan-Sperre

**Frage:** Hilft der neue Sim-Datensatz mit Kopfblicken und realem Schiebe-/Banden-Schlupf (HexaPush 73f81d7) der gelernten Pose auf v18c-s1 – auch auf echten Schiebeläufen ohne Kopfschwenk?

**Vorhersage** (aus „Laufend / offen“, vor Training und Test):

> - HexaPush N2, H6 = E3aH auf v18c-s1 mit Kopfblick-/Schlupf-Sim (HexaPush 73f81d7, e3a_stack_sim_v7_headlook: 120 Eps push_cross, 9,1 % geschwenkt, Schiebe-/Banden-Schlupf aus hexa_push_motion; 301–305 Train, 306 Val) und Pan-Sperre 65°, Vorhersage vor Training und Test (2026-12-20, Auftrag der Architektin mit Nutzer-Go): `hexa_e3a_learn.py --enc v18c@1 --stack --live2 --headlook --oversample 6 --pan-max 65 --seeds 0 1 --test --yvs 1.5 --tag h6 --compare e3a_h4a_v17t_s1.pt --compare-enc v17t`; danach H6all (`--live-all`, alle Live-Schiebeläufe im Training, kein Live-Schiebe-Test, nur für den Einsatz). Vorher gesehen: alles aus dem H5-Eintrag (H5 live_ab 12,3 / 26,6, vg3+vc1 10,7 / 45,5, alte 28 5,5 / 9,5; H4a-s1 9,7 / 21,0, 8,6 / 36,4, 3,6 / 7,3); Datensatz-Kennzahlen aus dem Manifest; antigravitys Rauchtest in der Sim (headlook senkt E3aB1-Fehler push_goal 9,2 → 7,8 cm). Vorhersage: (1) live_ab Pose p90 H6 > 21,0 (H4a bleibt live vorn, Kopf schwenkt dort nicht); (2) live_ab Pose p90 H6 ≤ 26,6 (H5); (3) vg3+vc1 Pose p90 H6 ≤ 45,5 (H5); (4) alte 28 Pose p90 H6 ≤ 9,5 (H5).

**Gemacht:** wie in der Vorhersage (Commit 84f9e48, lokal). H6: 2640 Trainingsfolgen, gewählt H6-s1 (Val-NLL −8,39; s0 −8,14; die Val-Menge enthält jetzt 20 Kopfblick-Episoden, mit H4a/H5 nicht vergleichbar). H6all (`--live-all`, 16 weitere Live-Schiebeläufe im Training): gewählt s0 (−8,22). Alle Gewichte tragen `pan_max` 65 im state_dict (geprüft: E3aH1 und das innere E3aB1 lesen 65).

**Ergebnis** (Pose med / p90 cm, Gier p90 °; Dosen im Blick med cm):

| Testmenge | H4a-s1 (v17t) | H5-s0 (v18c) | H6-s1 (v18c) |
|---|---|---|---|
| vg3+vc1 Schieben (5) | **8,6** / 36,4, 114°; 19,0 | 10,7 / 45,5, 127° | 10,0 / **25,1**, 97°; 19,8 |
| live_ab va1/vb1/vb2 (12) | **9,7** / 21,0, 48°; 14,4 | 12,3 / 26,6, 58° | 9,8 / **19,0**, 53°; 15,0 |
| vh1+vp1 (8) | **4,4 / 11,7** | 4,5 / 11,4 | 7,0 / 12,5 |
| vo1 (2) | 6,8 / 34,5 | 11,8 / 33,2 | 8,7 / **22,2** |
| alte 28 (gedreht) | **3,6 / 7,3** (3,9 / 7,9) | 5,5 / 9,5 | 4,3 / 8,6 (3,8 / 8,3) |

E3aB1 mit Pan-Sperre 65 statt 7,5 auf den Live-Mengen gleich (live_ab identisch, Kopf schwenkt dort nicht).

**Vergleich mit der Vorhersage:** (1) live_ab p90 19,0 > 21,0: nicht getroffen (H6 ist dort leicht besser). (2) 19,0 ≤ 26,6: getroffen. (3) vg3+vc1 25,1 ≤ 45,5: getroffen. (4) alte 28 8,6 ≤ 9,5: getroffen. **3 von 4.**

**Schluss:** Anders als die Sim-Schiebebahnen in H3 überträgt sich dieser Sim-Datensatz: auf echten Schiebeläufen sinkt das p90 deutlich (vg3+vc1 25,1 gegen 36,4 cm, live_ab 19,0 gegen 21,0, Gier-p90 97 gegen 114°), vermutlich durch das Schlupfmodell an Dose und Bande – die Ausreißer kommen aus Bandenläufen. Der Median bleibt gleich oder etwas schlechter, und auf den ruhigen Läufen ohne Schieben (vh1+vp1, alte 28) ist H4a genauer. Weil H6 auf v18c läuft, darf es mit Kopfblicken (Pan-Sperre 65°) Dosen auch bei geschwenktem Kopf eintragen – das ist live noch ungetestet. Kandidat für den nächsten Live-A/B: H6all-s0 (für den Einsatz, alle Live-Schiebeläufe im Training) gegen H4a-s1, mit und ohne Kopfblicke; vorher antigravitys Sim-Prüfung.

**Belege:** `scripts/hexa_e3a_learn.py` (`--headlook`, `--live-all`), `results/hexa_e3a_learn.jsonl`, Gewichte `e3a_h6_v18c@1_s0/s1.pt`, `e3a_h6all_v18c@1_s0/s1.pt` auf dem Share, Vorhersage-Commit 84f9e48.

## 2026-12-20 — HexaPush N2: erste echte Läufe mit Kopfblicken (vh6) – H4a-s1 gegen H6/H6all offline

**Frage:** Wie schlagen sich die gelernten Posen auf den ersten echten Schiebeläufen mit Kopfblicken, die in keinem Training waren – insgesamt und in den Schritten mit geschwenktem Kopf, in denen H6/H6all (Pan-Sperre 65°) Dosen eintragen, H4a (7,5°) aber nicht?

**Vorhersage** (aus „Laufend / offen“, vor der Auswertung):

> - HexaPush N2, erste echte Läufe mit Kopfblicken (vh6, ProveNet 2026-12-20: v18c@1 + H6all-s0 + `--stack-look-head`, 4 Läufe, 799 Schritte, 6,4 % mit |Pan| ≥ 7,5°), Offline-Vergleich und H7all, Vorhersage vor der Auswertung (2026-12-20, Auftrag der Architektin mit Nutzer-Go): `scripts/hexa_e3a_series_eval.py --series vh6` – H4a-s1 (v17t, Pan-Sperre 7,5), H6-s1 und H6all-s0 (v18c@1, Sperre 65), E3aB1 auf beiden Encodern; Teilmengen geschwenkt / geradeaus; vh6 war in keinem Training. Danach H7all = H6all-Rezept + vh6 im Training (Einsatzgewichte, kein Test). Vorher gesehen: ProveNets Meldung (H6all-s0 gepoolt dxy med/p90 9,1 / 21,8 cm, Gier 12 / 59°, L1 Gier-Kipper bis 158°); antigravity: 0 von 5 Mittel-Schiebe-Blicken mit Dosenverlust. Vorhersage: (1) alle Schritte Pose p90 H6all-s0 ≤ H4a-s1; (2) geschwenkte Schritte Pose p90 H6all-s0 ≤ H4a-s1; (3) geschwenkte Schritte erinnerte Dosen Median H6all-s0 < H4a-s1; (4) H6-s1 und H6all-s0 alle Schritte Pose p90 höchstens 15 % auseinander.

**Gemacht:** wie in der Vorhersage (Commit 9feb425), alle Modelle offline auf denselben aufgezeichneten Beobachtungen von vh6 (gefahren wurde live mit H6all-s0). Geschwenkt mit gültiger Overhead-Wahrheit sind nur 45 Schritte, 34 davon aus Lauf 2 (1797766985).

**Ergebnis** (Pose med / p90 cm, Gier med / p90 °; erinnerte Dosen med cm):

| vh6 (4 Läufe) | H4a-s1 (v17t) | H6-s1 (v18c) | H6all-s0 (v18c) | E3aB1 v17t | E3aB1 v18c |
|---|---|---|---|---|---|
| alle Schritte (677) | 10,7 / 30,8, 11 / 119°; 24,2 | 10,0 / 24,3, 15 / 84°; 21,6 | **9,1 / 22,1**, 12 / 60°; 25,0 | 16,2 / 71,2 | 18,0 / 62,4 |
| geschwenkt (45) | 14,1 / 28,1, 11 / 20°; 33,7 | 9,0 / 24,1, 28 / 85°; 20,7 | 12,7 / **17,1**, 34 / 79°; 34,3 | 58,6 / 74,8 | 47,4 / 65,9 |
| geradeaus (632) | 10,6 / 30,7 | 10,0 / 24,3 | 9,1 / 22,9 | 13,8 / 70,3 | 14,7 / 61,9 |

Diagnose ohne Vorhersage: In Lauf 2 liegt die Gier von H6all im Median bei 34° (geschwenkt) und 20° (geradeaus) daneben, bei H4a bei 10° und 8°; in den übrigen Läufen ist H6all bei der Gier gleich oder besser (Lauf 1 geradeaus 15° gegen 60°, H4a kippt dort). Dosen im Blick bei geschwenktem Kopf: H6all 36,7 cm Median gegen 24,7 cm geradeaus – Sichtungen mit falscher Gier landen falsch in der Karte. Die gelernten Modelle haben auf vh6 eine schlechtere Dosenkarte als E3aB1 (Dosen im Blick 22–26 gegen 17–20 cm).

**Vergleich mit der Vorhersage:** (1) alle Schritte p90 22,1 ≤ 30,8: getroffen. (2) geschwenkt p90 17,1 ≤ 28,1: getroffen. (3) geschwenkt erinnerte Dosen 34,3 nicht < 33,7: nicht getroffen. (4) H6-s1 24,3 gegen H6all-s0 22,1 (10 %): getroffen. **3 von 4.**

**Schluss:** Auf echten Läufen mit Kopfblicken ist die Pose von H6all im Ganzen besser als H4a (p90 22 gegen 31 cm, Gier-p90 60 gegen 119°); die Kopfblicke selbst kosten die Pose nichts, das Pan-Sperren-Lockern ist auf echter Hardware nicht schädlich für die Lage. Für die Dosenkarte bringt es noch nichts: geschwenkte Sichtungen werden mit der Gier des Modells eingetragen, und die ist in Lauf 2 schlecht. Nur 45 geschwenkte Schritte, fast alle aus einem Lauf – kein belastbarer Nachweis. Nächste Hebel: Dosen-Eintrag bei geschwenktem Kopf nur bei kleiner Gier-Varianz; die Dosenkarte der gelernten Modelle gegen E3aB1 prüfen (auf vh6 schlechter). H7all (mit vh6 im Training) wird als Einsatzgewicht gebaut.

**Belege:** `scripts/hexa_e3a_series_eval.py`, `results/hexa_e3a_series_eval.jsonl`, Vorhersage-Commit 9feb425.

## 2026-12-20 — HexaPush N2: vh7 offline, Unterintegration beim Schieben

**Frage:** Auf der zweiten echten Kopfblick-Serie vh7 (ProveNet, gefahren mit H7all-s0 und HexaPush 2d3fae3; sauber nur L1 1797788159 und L4 1797789045, L2 Kabelhänger und L3 Fehlstart ausgeschlossen): Wie schlagen sich H7all-s0, H6all-s0, H6-s1, H4a-s1 und E3aB1? Ist die in L4 gemeldete Unterintegration beim Schieben (t=80..96, 16× Bogen beim Schieben) eine Eigenheit von H7all (durch vh6 im Training) oder älter?

**Vorhersage** (vor der Auswertung, Commit f46fa35):
> HexaPush N2, vh7 offline (zweite Kopfblick-Serie, ProveNet 2026-12-20 mit H7all-s0 + HexaPush 2d3fae3; sauber nur L1 1797788159 und L4 1797789045), Vorhersage vor der Auswertung (2026-12-20, Auftrag der Architektin mit Nutzer-Go): `hexa_e3a_series_eval.py --series vh7` – H4a-s1, H6-s1, H6all-s0, H7all-s0, E3aB1 (v18c@1); vh7 war in keinem Training; dazu L4 t=80..96 (16× ARC_LEFT beim Schieben) Weg in x je Modell gegen GT. Vorher gesehen: ProveNets Meldung (H7all-s0 L1 dxy 7,4/19,3 cm, Gier-Kipper ab t≈195; L4 dxy 31,5/55,3 cm, E3a x bleibt beim Schieben bei −0,19..−0,10 während GT 0,01→0,40), antigravitys Meldung (L4 t=80..96 GT +35 cm, H7all +9 cm; Vermutung Stillstands-Prior aus contact_slip-Sim + vh6). Vorhersage: (1) alle Schritte Pose p90 H7all-s0 höchstens 10 % von H6all-s0 entfernt; (2) H6all-s0 und H7all-s0 Pose p90 < H4a-s1; (3) L4 t=80..96: alle vier gelernten Modelle integrieren < 50 % des GT-Wegs in x (Unterintegration nicht H7all-eigen); (4) E3aB1 ebenfalls < 50 %.

**Gemacht:** `scripts/hexa_e3a_series_eval.py --series vh7` mit allen sechs Modellen (E3aB1 auf v18c@1 und auf v17t); vh7 war in keinem Training. `scripts/hexa_e3a_vh7_window.py`: Fehler je Lauf und in L4 der Weg in x von t=80 bis 96 gegen die Wahrheit von oben. Ohne Vorhersage als Diagnose: `scripts/hexa_e3a_arc_stats.py`, Vorwärtsschritt je Bogen-Aktion und Anteil Stillstand (< 0,5 cm) in den Sim-Stapeln und Live-Serien.

**Ergebnis:** 370 Pose-Schritte, 43 mit geschwenktem Kopf. Pose Median / p90 cm, alle Schritte:

| Modell | alle | L1 | L4 | L4 t=80..96 Weg in x (GT +35 cm) | Gier p90 |
|---|---|---|---|---|---|
| H4a-s1 (v17t) | 17,2 / **29,4** | 18,4 / 28,2 | 16,2 / 39,4 | 23,3 cm = 67 % | 108° |
| H6-s1 | 16,2 / 56,9 | 10,7 / 32,5 | 40,5 / 67,9 | 17,5 cm = 50 % | 137° |
| H6all-s0 | 13,6 / 49,0 | 9,9 / 17,1 | 30,0 / 57,6 | 9,7 cm = 28 % | 47° |
| H7all-s0 | 14,2 / 45,6 | **7,4** / 19,3 | 31,5 / 55,3 | 9,4 cm = 27 % | 84° |
| E3aB1 v18c@1 | 14,3 / 42,5 | 34,7 / 45,1 | 10,2 / 21,5 | 31,2 cm = 89 % | 130° |
| E3aB1 v17t | 14,7 / 36,4 | 23,9 / 41,6 | 12,0 / 17,8 | 31,1 cm = 89 % | 126° |

Die H7all-Zahlen je Lauf decken sich mit ProveNets Live-Meldung (L1 7,4 / 19,3, L4 31,5 / 55,3). In L4 bleibt E3aB1 von t=80 bis 136 bei 6 / 7 cm, H6all und H7all bei 47 / 60 und 43 / 56 cm. Diagnose Bogen links, Vorwärtsschritt Median und Stillstandsanteil: Sim-Kopfblick-Stapel (contact_slip) 1,6 cm / 25 %, alter Sim-Schiebestapel 2,3 cm / 3 %, Live-Trainingsserien vf1..vg2 2,1 cm / 10 %, Live va1/vb1/vb2/vg3/vc1 (bei H6all/H7all mit 6-fach-Gewicht im Training) 1,6 cm / 27 %, vh6 2,0 cm / 5 %, vh7 L4 t=80..96 2,2 cm / 0 %.

**Vergleich mit der Vorhersage:** (1) getroffen: H7all-s0 p90 45,6 gegen H6all-s0 49,0 cm, 7 % auseinander. (2) verfehlt: H4a-s1 hat mit 29,4 cm das kleinste p90 aller Modelle; H6all/H7all sind im Median besser, in L4 aber viel schlechter. (3) verfehlt: H6all-s0 und H7all-s0 integrieren nur 27–28 %, H6-s1 50 %, H4a-s1 aber 67 %. (4) verfehlt: E3aB1 integriert 89 %. 1 von 4.

**Schluss:** Die Unterintegration beim Schieben ist nicht durch vh6 in H7all entstanden; H6all-s0 hat sie genauso (28 %). Sie wächst mit dem Rezept: H4a (ohne Kopfblick-Sim) 67 %, H6-s1 (mit Kopfblick-Sim, contact_slip) 50 %, H6all/H7all (dazu die Live-Schiebeläufe va1/vb1/vb2/vg3/vc1 mit 6-fach-Gewicht) 27–28 %. Beide Zusätze haben beim Bogen links rund ein Viertel Stillstandsschritte, vh6 und vh7 nur 0–12 %. Vermutung, nicht geprüft: Die gelernten Modelle haben „Bogen beim Schieben = oft Stillstand“ gelernt und folgen dem stärker als dem Bild. E3aB1 mit festen Schrittweiten folgt in L4 der Wahrheit, verliert aber L1. Auf zwei Läufen ist kein Modell klar vorn; die gelernte Pose ist im Median besser, hat aber beim Schieben grobe Ausreißer.

**Belege:** `results/hexa_e3a_series_eval.jsonl` (series vh7), `results/hexa_e3a_vh7_diag.txt`, `scripts/hexa_e3a_series_eval.py`, `scripts/hexa_e3a_vh7_window.py`, `scripts/hexa_e3a_arc_stats.py`; vh7 jetzt in `LIVE_LOOK` / `POST_CAL` von `scripts/hexa_e3a_learn.py` (Training nur mit `--live-all`).

## 2026-12-20 — HexaPush N2: H8, weniger Stillstand im Training

**Frage:** Zählt das gelernte E3a beim Schieben mehr vom echten Weg mit, wenn man im Training die Schritte ausdünnt, in denen der Roboter trotz Laufbefehl feststeckt? Die vh7-Auswertung (ae169e6) hatte vermutet, dass H6all/H7all „Bogen beim Schieben = Stillstand“ gelernt haben.

**Vorhersage** (vor dem Lauf, Commit 03bcefe):
> HexaPush N2, H8 (weniger Stillstand im Training), Vorhersage vor dem Lauf (2026-12-20, Auftrag der Architektin mit Nutzer-Go): H7all-Rezept (v18c@1, Kopfblick-Sim, alle Live-Schiebeläufe 6-fach, pan_max 65), aber in den Trainingskopien wird jeder Lauf-Schritt, bei dem der Roboter laut Wahrheit < 0,5 cm in Befehlsrichtung vorankam, mit Wahrscheinlichkeit 0,5 herausgeschnitten (`--stall-keep 0.5`; Stillstand Kopfblick-Sim 12 → ~6 %, vg3 23 → ~12 %, etwa wie vh6/vh7 5–10 %). Test-Variante H8 mit vh7 draußen (`--hold-out vh7`, sonst gleiche 379 Episoden wie H7all), Seeds 0/1, Wahl nach val NLL; Vergleich mit H7all-s0 auf vh7 (series_eval + L4-Fenster) und auf live_ab va1/vb1/vb2 (dort ist es nur Passung, beide trainierten darauf). Einsatzgewichte H8all mit vh7. Vorher gesehen: die vh7-Auswertung (ae169e6). Vorhersage: (1) vh7 L4 t=80..96: H8 zählt ≥ 50 % des GT-Wegs (H7all-s0 27 %); (2) vh7 alle Schritte Pose p90 H8 < H7all-s0 (45,6 cm); (3) vh7 L1 Pose-Median H8 ≤ 10 cm (H7all-s0 7,4); (4) live_ab Pose p90 H8 höchstens 15 % über H7all-s0.

**Gemacht:** `hexa_e3a_learn.py --enc v18c@1 --stack --live2 --headlook --live-all --oversample 6 --pan-max 65 --stall-keep 0.5 --hold-out vh7 --seeds 0 1 --yvs 1.5 --tag h8`; gleiche 379 Episoden wie H7all. Stillstand = Lauf-Aktion (vor, zurück, Bogen) mit < 0,5 cm Vorankommen in Befehlsrichtung laut Wahrheit von oben; Anteil vorher Kopfblick-Sim 12 %, vg3 23 %, vg2 19 %, vb1/vb2 12–13 %, vh6 5 %, vh7 10 %. Gewählt nach val NLL: s1 (−8,47; s0 −8,29; H7all-s0 −8,28). Vergleich mit `hexa_e3a_series_eval.py` auf vh7 und va1/vb1/vb2 und mit `hexa_e3a_vh7_window.py`.

**Ergebnis:** Pose Median / p90 cm.

| | H7all-s0 | H8-s1 (gewählt) | H8-s0 |
|---|---|---|---|
| vh7 alle Schritte | 14,2 / 45,6 | 12,5 / 40,5 | 13,5 / 36,4 |
| vh7 L1 | 7,4 / 19,3 | 8,6 / 33,7 | 10,2 / 33,0 |
| vh7 L4 | 31,5 / 55,3 | 21,6 / 49,0 | 25,1 / 41,7 |
| L4 t=80..96 Weg in x (GT +35 cm) | 9,4 cm = 27 % | 13,2 cm = 38 % | 12,4 cm = 35 % |
| vh7 Gier p90 | 84° | 124° | 108° |
| va1/vb1/vb2 (Passung) | 3,2 / 7,4 | 4,0 / 11,2 | 4,8 / 11,7 |

**Vergleich mit der Vorhersage:** (1) verfehlt: H8-s1 zählt 38 %, nicht ≥ 50 %. (2) getroffen: p90 40,5 < 45,6 cm. (3) getroffen: L1-Median 8,6 ≤ 10 cm. (4) verfehlt: auf va1/vb1/vb2 p90 11,2 gegen 7,4 cm, 51 % schlechter. 2 von 4.

**Schluss:** Weniger Stillstand im Training hilft beim Schiebebogen nur wenig (27 → 35–38 %) und ist weit von E3aB1 (89 %) und H4a (67 %) entfernt. Dafür passt H8 schlechter auf die Läufe, in denen der Roboter tatsächlich an der Bande hängt, und L1 bekommt grobe Ausreißer (p90 34 statt 19 cm). Der Stillstand-Anteil der Trainingsdaten ist also höchstens ein kleiner Teil der Ursache; die Vermutung aus der vh7-Auswertung trägt nicht. H8 ist kein klarer Fortschritt gegenüber H7all. Offene Ursache: warum die gelernten Modelle beim Schieben dem Bild bzw. dem Laufbefehl weniger folgen als E3aB1 mit festen Schrittweiten.

**Belege:** `results/hexa_e3a_learn.jsonl` (tag h8), `results/hexa_e3a_series_eval.jsonl` (H8-s0/-s1, H7all-s0 auf vh7 und va1/vb1/vb2), `results/hexa_e3a_vh7_diag.txt` (Abschnitt H8), `scripts/hexa_e3a_learn.py` (`--stall-keep`, `--hold-out`).

## 2026-12-21 — HexaPush: E3a-Rauschmodell für das RL-Schiebe-Env (ohne Vorhersage)

**Frage:** Wie sehen die Fehler der Lageschätzung, der Dosenkarte und des Dose-im-Schieber-Signals auf echten Läufen aus? Daraus soll antigravitys schnelles State-Env (HexaPush `sim/rl_push_env.py`, `E3aNoiseParams.from_json`) sein Rauschen nehmen, damit eine dort gelernte Schiebe-Policy mit dem echten E3a zurechtkommt. Messung, keine Hypothese, daher ohne Vorhersage.

**Gemacht:** `scripts/hexa_e3a_noise_fit.py`. Pose: die Lage, die der Planer live benutzt hat (`stack_pose_xy_yaw`), gegen die Wahrheit von oben; AR(1) je Achse (ρ gepoolt, Innovation robust, Sprünge = Innovation > 5 robuste SD; ρ auf 0,995 gekappt, dann SD so, dass die stationäre Streuung der gemessenen gleicht). Bogen-Skala: geschätzter Schritt auf den wahren projiziert. Dosenkarte: E3aH1 offline auf denselben Läufen, „gesehen“ gegen das geometrische Sichtfeld. Dose im Schieber: gelernter cip der Zieldose gegen `gt_can_in_pusher`. Zwei Sätze: nominal = vh8 + vh9s (8 Läufe, gefahren mit H8all-s1, nicht in dessen Training), stress = vh6 + vh7 (6 Läufe, ältere Gewichte mit Gier-Kippern; Dosenkarte mit H7all-s0, vh6 war in dessen Training).

**Ergebnis:**

| | nominal | stress |
|---|---|---|
| Pose Median / p90 | 7,9 / 17,8 cm | 9,6 / 36,8 cm |
| Gier Median / p90 | 8,0 / 23° | 12,1 / 64,5° |
| Pose AR ρ / Schritt-SD | 0,995 / 0,78 cm (stationär 7,8 cm je Achse) | 0,995 (gekappt, roh 1,001) / 1,39 cm |
| Gier AR ρ / Schritt-SD | 0,94 / 4,1° | 0,66 / 8,9° |
| Sprünge Pose / Gier je Schritt | 0 / 0,3 % (SD 25°) | 0,9 % (4 cm) / 6,7 % (130°) |
| Bogen-Skala (Schieben / frei) | 0,80 / 0,78 (SD ~0,3) | 0,74 / 0,74 |
| Dose in Sicht, Fehler je Achse (robuste SD) | 13,6 cm | 10,5 cm |
| Dose im Sichtfeld nicht gesehen / außerhalb gesehen | 29 % / 2,6 % | 25 % / 1,9 % |
| erinnerte Dose, Fehler über Alter | 18–23 cm, wächst nicht | 8–12 cm |
| Dose im Schieber verpasst (R / G / B / Y) | 18 / 52 / 35 / **82 %** | 19 / 18 / 31 / **86 %** |
| Dose im Schieber fälschlich gemeldet | 3,2 % | 3,6 % |

**Schluss:** Mit H8all-s1 ist der Lagefehler live ein langsamer, zur Mitte zurückkehrender Drift (ρ 0,995, etwa 8 cm Streuung je Achse), ohne Positionssprünge; die Gier hat selten Sprünge. Im Bogen zählt die Live-Lage etwa 80 % des Wegs, beim Schieben wie frei; die starke Unterintegration aus vh7 L4 ist in vh8/vh9s nicht mehr zu sehen. Die Dosenkarte ist der grobere Teil (13,6 cm je Achse in Sicht, 29 % Aussetzer). Neuer Befund: Das gelernte Dose-im-Schieber-Signal erkennt Gelb fast nie (82–86 % verpasst), Rot meist (18 %). Das gehört ins Rauschmodell und ist ein Wahrnehmungsfehler, der unabhängig vom RL behoben werden sollte. Vorbehalt: 8 bzw. 6 Läufe, `gt_can_in_pusher` ist ein Overhead-Label.

**Belege:** `results/e3a_noise_v1.json` (auch auf dem Share `data/hexapush/e3a_noise_v1.json`), `scripts/hexa_e3a_noise_fit.py`.

## 2026-12-21 — HexaPush RL: Lehrer im State-Env, Rauschmodell v2 (ohne Vorhersage)

**Frage:** Bevor Behaviour Cloning startet: Wie gut liefert der Skript-Lehrer (E3b + E2 + E1, wie in HexaPush `tools/export_rl_bc.py`) in antigravitys State-Env (HexaPush f2c911f, push_cross, Rauschmodell v1)? Diagnose, daher ohne Vorhersage.

**Gemacht:** `netresearch/hexa_rl.py` (neu: Lehrer-Export, BC, PPO, Auswertung auf den festen Szenen 7 und 11, je mit und ohne Rutschen gepaart). Lehrer auf 2×5 Szenen je Regime, 400 Schritte; dann Rauschanteile einzeln abgeschaltet. Dazu `scripts/hexa_e3a_noise_fit.py` um das Rauschen der einzelnen Sichtung erweitert (rohe Encoder-Sichtung gegen die Wahrheit von oben, vh8 + vh9s, |Pan| < 7,5°) → `results/e3a_noise_v2.json`.

**Ergebnis:** Lehrer geliefert (≤ 35 cm), n = 20 (bzw. 40 bei der letzten Reihe):

| Rauschen | geliefert | Abstand Dose–Tor Median |
|---|---|---|
| clean | 85 % | 24 cm |
| nominal v1 | 15 % | 116 cm |
| v1 ohne cip-Rauschen | 15 % | 109 cm |
| v1 ohne Lage-Rauschen | 30 % | 104 cm |
| v1 ohne Dosen-Rauschen | 75 % | 23 cm |
| v1, Dosen-Sichtung 3,3 / 6 / 9 cm (n = 40) | 58 / 48 / 33 % | 31 / 49 / 103 cm |

Rohe Sichtung (nominal): Entfernung 3,4 cm SD (Bias +0,7 cm), Peilung 7,4° SD im Kern, aber 26 % Ausreißer > 15° (RMS 70°), mediane Sichtweite 0,26 m; isotrop gleichwertig 3,3 cm.

**Schluss:** Das Env war zu hart, und zwar durch meine Feldbenennung: `can_in_view_sd_m` = 13,6 cm aus v1 ist der Weltfehler gesehener Dosen in der E3a-Karte, der den Lagefehler schon enthält; das Env setzt ihn als Rauschen jeder einzelnen Sichtung an und zählt den Lagefehler doppelt. Der Lehrer liefert damit nur 15 % statt etwa 40 % wie in der Pixel-Sim mit echtem E3a. v2 gibt das Sichtungsrauschen getrennt an (Entfernung, Peilung, Ausreißer) und führt den Kartenfehler nur noch als Prüfziel. Der Lehrer reagiert empfindlich auf diesen einen Wert (58 % bei 3,3 cm, 33 % bei 9 cm); das Env sollte so kalibriert werden, dass sein Kartenfehler den 13,6 cm je Achse und die Lehrer-Lieferquote der Pixel-Sim entspricht, bevor BC-Daten erzeugt werden.

**Belege:** `results/e3a_noise_v2.json` (auch auf dem Share), `scripts/hexa_e3a_noise_fit.py`, `netresearch/hexa_rl.py`; Lehrer-Läufe nur in der Konsole (n klein, Diagnose).

## 2026-12-21 — RL-Schiebe-Skill: Lehrer → BC → PPO in der kalibrierten State-Sim

**Frage:** Lernt eine kleine Policy (MLP 2×128, obs_v1 mit 36 Werten, 7 Aktionen, E0-Maske) im kalibrierten State-Env (HexaPush 073a223, Rauschmodell `e3a_noise_v2.json`) erst durch Nachahmen (BC) und dann durch PPO das Schieben besser als der handgeschriebene Lehrer, ohne mehr fremde Dosen herumzuschieben?

**Vorhersage** (vor dem Lauf, Commit ba310c1):

> HexaPush RL-Schiebe-Skill BC → PPO, Vorhersage vor dem Lauf (2026-12-21, Auftrag der Architektin mit Nutzer-Go): State-Env HexaPush 073a223 (kalibriert auf `e3a_noise_v2.json` nominal, push_cross), `netresearch/hexa_rl.py`. Lehrer-Export 2000 Episoden (max 400 Schritte, Slip-Anteil 0,7), BC (MLP 2×128 tanh, CE mit E0-Maske + Wertkopf), dann PPO A (lokal, nominal, 2 M Schritte, KL-Anker an BC 0,5 → 0 über die halbe Laufzeit) und PPO B (Worker, wie A, aber 30 % Episoden mit stress-Rauschen). Auswertung gierig auf Szenen 7 und 11, je 30 Episoden mit und ohne Slip (n = 120 gepaart), dazu der Lehrer auf denselben 120. Vorher gesehen: Lehrer im Env n = 40: 60 % geliefert; antigravity n = 60: 43 %. Vorhersage: (1) BC liefert höchstens 15 Prozentpunkte weniger als der Lehrer; (2) PPO A liefert ≥ 10 Prozentpunkte mehr als der Lehrer; (3) PPO A in_goal > Lehrer; (4) PPO B auf nominal höchstens 5 Prozentpunkte von PPO A entfernt; (5) PPO A Fremddosen-Verschiebung Median ≤ Lehrer + 3 cm.

**Gemacht:**
- Lehrer-Export auf dem Worker-PC: 2000 Episoden, 650 674 Schritte, 48,7 % geliefert.
- BC lokal: Validierung CE 0,937, Treffer 0,663.
- PPO A lokal: nominal, 390 Updates, 212,6 min. Gespeichert ist das beste Zwischen-Eval, Update 350, als `ppo_a.pt`.
- PPO B auf dem Worker: 30 % stress-Episoden, 372 Updates, 60 min. Der letzte Stand ist auch der beste, `ppo_b.pt`.
- Auswertung gierig auf denselben 120 Episoden: Szenen 7 und 11, je 30 mit und ohne Slip, 400 Schritte.
- Der Lehrer wurde erst nach der Vorhersage auf diesen 120 Episoden gemessen.
- Nachgeschoben ohne Vorhersage: alle vier Policies auch mit dem stress-Profil (vh6+vh7-Fit), Worker-Jobs.

**Ergebnis** (n = 120; Median über Episoden):

| nominal | geliefert | in_goal | Zielabstand | Fremddosen | falsch gegriffen | gegriffen |
|---|---|---|---|---|---|---|
| Lehrer | 55 % | 35 % | 28,1 cm | 8,1 cm | 23 % | 80 % |
| BC bc_v1 | 69 % | 46 % | 16,6 cm | 14,2 cm | 44 % | – |
| PPO A (Update 350) | 95 % | 83 % | 13,3 cm | 11,7 cm | 29 % | 100 % |
| PPO A (Update 390, letzter Stand) | 92,5 % | 83 % | 13,3 cm | 10,3 cm | 28 % | 100 % |
| PPO B (Update 372) | 96,7 % | 82 % | 13,4 cm | 15,0 cm | 34 % | 100 % |

| stress (ohne Vorhersage) | geliefert | in_goal | Zielabstand | Fremddosen | falsch gegriffen | gegriffen |
|---|---|---|---|---|---|---|
| Lehrer | 18 % | 10 % | 104,9 cm | 10,6 cm | 34 % | 73 % |
| BC bc_v1 | 31 % | 18 % | 64,9 cm | 17,0 cm | 48 % | 87 % |
| PPO A | 95 % | 87,5 % | 13,2 cm | 13,4 cm | 31 % | 100 % |
| PPO B | 92 % | 83 % | 13,3 cm | 17,6 cm | 38 % | 100 % |

PPO A stieg in den Zwischen-Evals stetig: 72,5 / 78 / 84 / 85 / 94 / 92 / 95 / 92,5 % geliefert, bei den Updates 50 bis 390. Die Fremddosen-Mediane schwanken dabei zwischen 10 und 22 cm. Der Lehrer wird vom E0-Schutz im Mittel 5,3-mal pro Episode blockiert (stress); die maskierten Policies 0-mal.

**Vergleich mit der Vorhersage:** 4 von 5 getroffen.
- (1) Treffer: BC liegt sogar 14 Prozentpunkte über dem Lehrer.
- (2) Treffer: PPO A 95 % gegen 55 %.
- (3) Treffer: in_goal 83 % gegen 35 %.
- (4) Treffer: B 96,7 % gegen A 95 %, Abstand 1,7 Prozentpunkte.
- (5) Knapp daneben: Fremddosen-Median 11,7 cm gegen die Grenze 8,1 + 3 = 11,1 cm. Der letzte Stand (Update 390, 10,3 cm) läge darunter. Gewertet wird aber der gespeicherte Checkpoint, und der Median schwankt zwischen den Evals um ±5 cm.

Dass BC den Lehrer übertrifft, hatte ich nicht erwartet. Vermutlich mittelt das Netz einzelne Fehlentscheidungen des Lehrers unter Rauschen weg.

**Schluss:**
- Im State-Env ist PPO ab BC klar besser als der Lehrer, mit fast 40 Prozentpunkten mehr geliefert.
- Die Robustheit überrascht: PPO A hat nie stress gesehen und hält trotzdem 95 %, während Lehrer und BC auf 18 / 31 % fallen. Die geübte Policy fängt verrutschte Dosen offenbar selbst wieder ein, statt einem Plan zu folgen.
- Das stress-Training von B bringt nominal nichts und kostet Fremddosen: B schiebt mehr herum als A (15 / 17,6 gegen 11,7 / 13,4 cm).
- Offene Schwäche aller gelernten Policies: Sie schieben fremde Dosen mehr herum als der Lehrer, und sie greifen in 29–38 % der Episoden zwischendurch die falsche Dose. Die Belohnung bestraft das offenbar zu schwach.
- Einschränkungen:
  - Das ist nur das State-Env. Die 1:1-Pixel-Abnahme (`sim_obstacle.py`, antigravity) und erst recht live stehen aus.
  - Die Auswahl von A unter 8 Zwischen-Evals auf derselben Eval-Menge hebt A leicht. Der letzte Stand liegt 2,5 Prozentpunkte darunter.
- Einsatzkandidat für die Pixel-Abnahme: `ppo_a.pt`; `ppo_b.pt` als Vergleich.

**Belege:**
- Zeilen: `results/hexa_rl.jsonl` (Export, Lehrer-Eval, BC, Zwischen-Evals, stress-Evals) und `results/hexa_rl_episodes.jsonl` (Lehrer je Episode).
- Checkpoints auf dem Share: `data/hexapush/rl/{bc_v1,ppo_a,ppo_b}.pt`, mit Zwischenständen `_u<N>.pt`.
- Code: `netresearch/hexa_rl.py`.
- Worker-Jobs: `20261221-164822-rl_ppo_b`, `rl_evst_*`.

## 2026-12-21 — RL-Schiebe-Skill PPO C: schärfere Strafen für fremde Dosen und falsches Greifen

**Frage:** Drücken stärkere Strafen das Verschieben fremder Dosen und das falsche Greifen der PPO-Policy, ohne das Abliefern zu kosten? Anlass war antigravitys Pixel-Abnahme: Dort verschob B fremde Dosen im Median 18,9 cm weit und griff in 37,5 % der Episoden die falsche Dose.

**Vorhersage** (vor dem Lauf, Commit cb00cc0):

> HexaPush RL PPO C (schärfere Fremddosen-/Falschgriff-Strafe), Vorhersage vor dem Lauf (2026-12-21, Auftrag der Architektin mit Nutzer-Go): wie PPO B (bc_v1-Start, 2 M Schritte, 30 % stress, Worker), aber HexaPush 39db73c: foreign_move_penalty −4 → −15 pro m, wrong_capture_penalty −0,5 → −1,5 pro Schritt, in_goal enger (≤ 11 cm statt ≤ 14 cm). Vergleich im State-Env auf 39db73c, n = 120 gleiche Episoden nominal, gegen PPO B und den Lehrer, die beide erst nach dieser Vorhersage auf 39db73c neu gemessen werden. Vorher gesehen: alle Zahlen auf 073a223 (LOGBUCH-Eintrag davor) und antigravitys Pixel-Abnahme (B 70 % geliefert, Fremddosen-Median 18,9 cm, falsch gegriffen 37,5 %; Skript 40 % / 7,5 cm / 20,8 %). Vorhersage: (1) C Fremddosen-Median mindestens 4 cm unter B; (2) C falsch gegriffen mindestens 10 Prozentpunkte unter B; (3) C geliefert höchstens 5 Prozentpunkte unter B; (4) C in_goal höchstens 5 Prozentpunkte unter B; (5) C Fremddosen-Median ≤ Lehrer + 3 cm.

**Gemacht:**
- PPO C auf dem Worker-PC, Job `20261221-210550-rl_ppo_c`, 61,5 min.
- Einstellungen wie B, aber auf HexaPush 39db73c.
- Gespeichert ist das beste Zwischen-Eval: Update 300 von 372, `ppo_c.pt`.
- Lehrer, A und B erst nach der Vorhersage lokal auf 39db73c neu gemessen.
- C ebenfalls lokal gemessen, auf denselben 120 Episoden.
- Für alle Policies gibt es Zeilen je Episode, mit gepaarten Vorzeichentests.
- Stress-Profil ohne Vorhersage.

**Ergebnis** (n = 120 gepaart, HexaPush 39db73c, lokal):

| nominal | geliefert | in_goal | Zielabstand | Fremddosen | falsch gegriffen |
|---|---|---|---|---|---|
| Lehrer | 55 % | 34 % | 28,1 cm | 8,2 cm | 23 % |
| PPO A | 95 % | 82,5 % | 11,8 cm | 12,4 cm | 29 % |
| PPO B | 95,8 % | 81,7 % | 11,6 cm | 16,5 cm | 36 % |
| **PPO C** | **82,5 %** | **78,3 %** | 12,4 cm | **8,3 cm** | **19 %** |

| stress (ohne Vorhersage) | geliefert | in_goal | Fremddosen | falsch gegriffen |
|---|---|---|---|---|
| Lehrer | 17,5 % | 7,5 % | 10,1 cm | 42 % |
| PPO A | 92,5 % | 76 % | 13,8 cm | 32,5 % |
| PPO B | 94 % | 73 % | 16,1 cm | 38 % |
| **PPO C** | **63 %** | **54 %** | 9,0 cm | 25 % |

Gepaart nominal, C gegen B:
- geliefert: 2 gewonnen, 18 verloren, p = 0,0004;
- in_goal: 16 zu 20, p = 0,62;
- falsch gegriffen: C 14-mal allein, B 34-mal allein, p = 0,006;
- Fremddosen: C 74-mal kleiner, 36-mal größer, p = 0,0004.

C gegen den Lehrer: Fremddosen 52 zu 61, p = 0,45, also gleichauf.

Unter stress verliert C gegen B beim Abliefern 3 zu 40, p < 10⁻⁸.

In den Zwischen-Evals schwankt C stark:
- geliefert 69–87 %,
- Fremddosen-Median 4,3–18,1 cm,
- Update 372, der letzte Stand: 76 % geliefert, 4,3 cm.

Das Zwischen-Eval auf dem Worker ergab für Update 300 84 % / 5,6 cm / 17 %. Die lokale Messung desselben Checkpoints weicht davon etwas ab: Die Episoden sind empfindlich gegen kleine Gleitkomma-Unterschiede zwischen den Rechnern.

**Vergleich mit der Vorhersage:** 4 von 5 getroffen.
- (1) Treffer: 8,3 gegen 16,5 cm.
- (2) Treffer: 19 gegen 36 %.
- (3) Daneben: 82,5 statt mindestens 90,8 % geliefert, 13 Prozentpunkte unter B.
- (4) Treffer: 78,3 gegen 81,7 %.
- (5) Treffer: 8,3 cm gegen die Grenze 11,2 cm.

**Schluss:**
- Die Strafen wirken: C schiebt fremde Dosen nur noch so viel wie der Lehrer und greift halb so oft falsch wie B.
- Der Preis ist ein vorsichtigerer Schieber: 13 Prozentpunkte weniger geliefert. in_goal bleibt fast gleich, also verliert C vor allem Episoden, die B nur knapp „geliefert“ hat.
- Unter stress fällt C stark ab (63 gegen 94 %). Mit hoher Strafe für fremde Dosen und unsicherer Karte bricht C offenbar eher ab oder fährt Umwege, statt zu schieben. Die Robustheit von A und B war also zum Teil ein Ergebnis der rücksichtslosen Strategie.
- Das Training ist mit den neuen Gewichten unruhig. Ein Lauf mit einem Seed ist hier keine sichere Grundlage.
- Nächster Schritt: ein Zwischenwert (etwa −8 / −1,0) und 2–3 Seeds. Der Worker ist frei.
- Die Pixel-Abnahme von C macht antigravity.

**Belege:**
- `results/hexa_rl.jsonl`: C-Zwischen-Evals vom Worker, lokale Evals auf 39db73c.
- `results/hexa_rl_episodes.jsonl`: die letzten 120 Zeilen je (Policy, Rauschen) sind 39db73c.
- Checkpoints: Share `data/hexapush/rl/ppo_c.pt` und `ppo_c_u<N>.pt`.

## 2026-12-22 — RL-Schiebe-Skill PPO D: Strafen-Zwischenwert mit 3 Seeds

**Frage:** Liegt mit den Strafen −8 pro m für fremde Dosen und −1,0 pro Schritt für falsches Greifen ein Punkt zwischen B und C? Gesucht ist eine Policy, die fast so oft liefert wie B, aber deutlich weniger Fremddosen schiebt. Und ist das über mehrere Seeds stabil?

**Vorhersage** (vor dem Lauf, Commit b3129b0):

> HexaPush RL PPO D (Strafen-Zwischenwert, 3 Seeds), Vorhersage vor dem Lauf (2026-12-21, Auftrag der Architektin, Nutzer-Go für die PPO-Reihe): wie C (bc_v1-Start, 2 M Schritte, 30 % stress, HexaPush 39db73c gepinnt), aber per Override foreign_move_penalty −8 und wrong_capture_penalty −1,0 (C: −15 / −1,5; B: −4 / −0,5); Seeds 0, 1, 2 auf dem Worker; je Seed der gespeicherte beste Checkpoint, lokal auf 39db73c gemessen (n = 120 gepaart, wie im C-Eintrag). Vorher gesehen: alle State-Env-Zahlen von Lehrer, A, B, C auf 39db73c und antigravitys Pixel-Abnahme von C (47,5 % geliefert, Fremddosen 10,9 cm, falsch gegriffen 23 %) und B mit Release-Fix (78 %). Vorhersage, gemittelt über die 3 Seeds: (1) Fremddosen-Median ≤ 13 cm; (2) falsch gegriffen ≤ 30 %; (3) geliefert nominal ≥ 90 %; (4) geliefert unter stress ≥ 80 %; (5) Spanne der Lieferquote nominal über die Seeds ≤ 10 Prozentpunkte.

**Gemacht:**
- Drei PPO-Läufe auf dem Worker-PC, Seeds 0, 1, 2, je etwa 62 min.
- HexaPush 39db73c, gepinnt; die Strafen über das neue `hexa_rl --reward`.
- Gespeichert ist je Seed das beste Zwischen-Eval: Update 200, 350 und 372.
- Lokal auf denselben 120 Episoden gemessen, nominal und stress, je Episode gepaart gegen B und C; die Zeilen von B und C stammen aus dem C-Eintrag.

**Ergebnis** (n = 120, HexaPush 39db73c):

| nominal | geliefert | in_goal | falsch gegriffen | Fremddosen |
|---|---|---|---|---|
| Lehrer | 55 % | 34 % | 23 % | 8,2 cm |
| PPO B (−4 / −0,5) | 95,8 % | 81,7 % | 36 % | 16,5 cm |
| PPO C (−15 / −1,5) | 82,5 % | 78,3 % | 19 % | 8,3 cm |
| PPO D s0 | 90,8 % | 80,8 % | 32 % | 12,9 cm |
| PPO D s1 | 90,8 % | 82,5 % | 28 % | 11,8 cm |
| **PPO D s2** | **95,0 %** | **80,8 %** | **23 %** | **10,7 cm** |
| D Mittel | 92,2 % | 81,4 % | 27,8 % | 11,8 cm |

| stress (Teil der Vorhersage) | geliefert | in_goal | falsch gegriffen | Fremddosen |
|---|---|---|---|---|
| PPO B | 94 % | 73 % | 38 % | 16,1 cm |
| PPO C | 63 % | 54 % | 25 % | 9,0 cm |
| PPO D s0 / s1 / s2 | 63 / 78 / 86 % | 56 / 71 / 78 % | 38 / 23 / 26 % | 11,1 / 8,4 / 8,4 cm |
| D Mittel | 75,8 % | 68,3 % | 28,9 % | 9,3 cm |

Gepaart, nominal, gegen B:
- Fremddosen bei allen drei Seeds kleiner (p = 0,025 / 0,0009 / 0,0004);
- geliefert ohne signifikanten Verlust (5:11, 2:8, 4:5).

s2 gegen B:
- nominal falsch gegriffen 15:30, p = 0,036;
- stress geliefert 5:15, p = 0,04;
- stress Fremddosen 8,4 gegen 16,1 cm.

s2 gegen C, stress: geliefert 34:7, p < 10⁻⁴.

**Vergleich mit der Vorhersage:** 4 von 5 getroffen.
- (1) Treffer: 11,8 cm.
- (2) Treffer: 27,8 %.
- (3) Treffer: 92,2 %.
- (4) Daneben: Unter stress liefert D im Mittel 75,8 % statt mindestens 80 %. Getragen wird das von Seed 0 mit 63 %, Seed 2 liegt bei 86 %.
- (5) Treffer: Die Spanne nominal ist 4,2 Prozentpunkte.

Unter stress ist die Seed-Spanne mit 22,5 Prozentpunkten groß; dazu hatte ich nichts vorhergesagt.

**Schluss:**
- Der Zwischenwert ist der bessere Kompromiss. Nominal liefert D so viel wie B, schiebt aber 4–6 cm weniger fremde Dosen und greift seltener falsch.
- Die Robustheit unter stress hängt stark vom Seed ab. Seed 0 ist so ängstlich wie C, Seed 2 fast so robust wie B.
- Damit ist die Seed-Wahl Teil des Ergebnisses. Eine einzelne Zahl je Strafwert wäre irreführend gewesen.
- Kandidat für die Pixel-Abnahme: `ppo_d_s2.pt`.
  - Nominal: 95 % / 23 % / 10,7 cm.
  - Stress: 86 % / 8,4 cm.
- Einschränkung: s2 wurde unter drei Seeds auf derselben Eval-Menge ausgewählt. Die Pixel-Abnahme ist die unabhängige Prüfung.

**Belege:**
- `results/hexa_rl.jsonl`: Zwischen-Evals vom Worker, lokale Evals.
- `results/hexa_rl_episodes.jsonl`: je Episode.
- Share: `data/hexapush/rl/ppo_d_s{0,1,2}.pt`.
- Worker-Jobs: `20261221-22493x-rl_ppo_d_s*`.
- Code: `netresearch/hexa_rl.py` (`--reward`).

## 2026-12-22 — E3a-Rauschmodell v3: live statt Pixel-Sim als Maßstab

**Frage:** antigravity hat gemessen, dass das State-Env (v2) bei Fremddosen 2–4× zahmer ist als die Pixel-Sim. Aber welche der beiden liegt näher an der Wirklichkeit? Und reproduziert ein Rauschmodell, das an den Live-Kartenfehlern kalibriert ist, die Pixel-Rangfolge der Policies?

**Vorhersage** (vor der Messung, Commit a4038e3):

> HexaPush E3a-Rauschmodell v3 gegen live (statt gegen die Pixel-Sim), Vorhersage vor der Messung (2026-12-22, Anlass: antigravitys Messung `e3a_foreign_noise_pixel.json`, State v2 bei Fremddosen 2–4× zu zahm gegen Pixel): neue Messung `scripts/hexa_e3a_map_metrics.py` mit derselben Metrik-Implementierung (HexaPush bc2fece `_record_step`) auf live vh8 + vh9s + vh10 (H8all-s1-Replay, Decke als Wahrheit); danach v3 an live anpassen und im State-Env prüfen. Vorher gesehen: antigravitys Datei (Gier med/p90 State v2 7,8/18°, Pixel 16,5/72–91°; Fremddosen err_body p90 32 / 73 cm; ghost_body 17 / 34–41 %) und meine Diagnose der Live-Lage (stack_pose, 11 Episoden ab 17.12.: Lage 7,3/17,1 cm, Gier 9,3/35°). Vorhersage: (1) live Fremddosen err_body p90 liegt zwischen State v2 und Pixel (32–73 cm); (2) live ghost_body > 25 cm zwischen 17 und 34 %; (3) live Gier p90 im Replay zwischen 18 und 72°; (4) State v3 (mit ppo_b, 240 Schritte) trifft live err_body p90, ghost_body, jump_body > 10 cm und Gier p90 je auf ±25 %; (5) im State-Env v3 (240 Schritte, n = 120) liefert B ≥ D s2 ≥ C wie in der Pixel-Abnahme.

**Gemacht:**
- `scripts/hexa_e3a_map_metrics.py`: H8all-s1-Replay (v18c@1) auf live vh8 + vh9s + vh10 (10 Episoden), Decke als Wahrheit. Die Metriken kommen aus derselben Implementierung wie bei antigravity (HexaPush bc2fece, `_record_step`).
- `scripts/hexa_e3a_noise_v3.py`: v2 nominal bleibt, denn Lage und Gier passen schon (s. u.). Neu angepasst wird nur das Sichtungsrauschen der Dosen:
  - Gitter über Entfernungs-SD, Peilungs-SD und Ausreißeranteil, 36 Kandidaten;
  - gemessen mit `measure_state_env` (ppo_b, 240 Schritte, 32 Episoden);
  - Verlust = Summe der quadrierten Log-Verhältnisse von 6 Fremddosen-Zielen.
- Bestes v3: Entfernungs-SD 0,11 m, Peilungs-SD 36°, Ausreißeranteil 0,45. Abgelegt als `e3a_noise_v3.json` (Share und `results/`).
- Danach Lehrer, B, D s2 und C im State-Env mit 240 Schritten wie die Pixel-Abnahme, n = 120 gepaart, je mit v3 und v2.

**Ergebnis** (Fremddosen, Median / p90):

| | State v2 (ppo_d_s2) | Pixel-Sim B | **live** | State v3 (ppo_b) |
|---|---|---|---|---|
| Lage | 7,2 / 13,6 cm | 9,5 / 28,2 cm | **7,2 / 15,3 cm** | wie v2 |
| Gier | 7,8 / 18° | 16,5 / 72° | **7,7 / 21,7°** | – / 18,7° |
| err_body in Sicht | 4,6 / 12,3 cm | 8,5 / 23 cm | **12,6 / 36,8 cm** | 14,4 / 36,1 cm |
| err_body gesamt | 9,9 / 31,7 cm | 16,7 / 73,8 cm | **21,2 / 57,4 cm** | 20,0 / 51,6 cm |
| ghost_body > 25 cm | 17 % | 34 % | **41 %** | 40 % |
| jump_body > 10 cm | 8,6 % | 17,6 % | **14,6 %** | 15,0 % |

| geliefert (240 Schritte, n = 120) | State v2 | State v3 | Pixel (antigravity, 39db73c) | live |
|---|---|---|---|---|
| Lehrer / Skript | 39 % | 7,5 % | 40 % | etwa 5 von 12 (vh6–vh9s, lange Starts) |
| PPO B | 96 % | 53 % | 78 % | 1 von 2 (vh10) |
| PPO D s2 | 88 % | 37 % | 58 % | – |
| PPO C | 76 % | 29 % | 48 % | – |

**Vergleich mit der Vorhersage:** 4 von 5 getroffen.
- (1) Treffer: live err_body p90 57 cm.
- (2) Daneben: live ghost_body 41 % liegt über der Pixel-Sim.
- (3) Treffer: Gier-p90 21,7°, knapp über 18°.
- (4) Treffer, aber großteils in der Stichprobe angepasst: err_body p90 −10 %, ghost −3 %, jump +3 %, Gier −14 %.
- (5) Treffer: B > D s2 > C in v3.

**Schluss:**
- Lage und Gier sind in der Pixel-Sim viel schlechter als live; das State-Env v2 trifft sie. H8all-s1 läuft auf Sim-Pixeln schlechter als auf echten Bildern.
- Die Dosenkarte des gelernten E3a ist live dagegen noch schlechter als in der Pixel-Sim. Schon gesehene Dosen liegen im Median 12,6 cm daneben, obwohl die rohen Encoder-Sichtungen nur etwa 3,3 cm streuen.
- Die Karte ist damit der eigentliche Schwachpunkt von E3a. Das ist ein Arbeitsauftrag für E3a selbst, nicht nur fürs Rauschmodell.
- v3 trifft die Live-Kartenmetriken und die Pixel-Rangfolge. Es ist aber viel zu hart: Der Lehrer liefert nur 7,5 % gegen etwa 40 % live und in Pixeln.
- Unabhängiges, großes Sichtungsrauschen in jedem Schritt (Peilungs-SD 36°) ist also die falsche Form. Live ist der Kartenfehler vermutlich eher ein beständiger Versatz je Dose, mit dem ein Planer leben kann.
- v3 ist deshalb **kein Trainings-Default**. Das Training bleibt auf v2.
- Nächster Schritt: v4 mit korreliertem Kartenfehler je Dose. Das ist ein AR(1)-Versatz, der beim Wiedererfassen neu gezogen wird; es braucht neue Parameter in `E3aNoiseParams`, mit Default 0, also HexaPush-Code.
  - Angepasst wird gegen die Live-Kartenmetriken und zugleich gegen die Live-Lieferquote des Skripts.
- Einschränkungen:
  - Live sind es nur 10 Episoden.
  - Die Lieferquoten live und State stammen aus verschiedenen Aufstellungen.

**Belege:**
- `results/e3a_map_metrics_live.json`, `results/e3a_noise_v3_fit.jsonl` (Gitter), `results/e3a_noise_v3.json`.
- `results/hexa_rl_v3.jsonl` und `results/hexa_rl_episodes_v3.jsonl` (v3 / v2, je 240 Schritte).
- Code: `scripts/hexa_e3a_map_metrics.py`, `scripts/hexa_e3a_noise_v3.py`.
- `hexa_rl` schreibt jetzt `noise_file` in jede Zeile.

## 2026-12-22 — HexaPush Schieber-Kopf v17s: Gelb im Schieber nachtrainiert, zeitlich ehrlicher Test

**Frage.** Live vh10 L1 (task6_1797926367) hatte Gelb 100 Schritte im Schieber, der Live-Kopf (v17s, eigener Kopf)
stimmte nur in 17 % mit p ≥ 0,1. Hilft ein auf allen älteren Live-Episoden nachtrainierter linearer Kopf auf den
jüngsten Episoden, ohne im Stopp-Bereich falsch zu fangen?

**Gemacht.** `scripts/hexa_cip_holdout.py` mit neuem `--holdout-from 1797840622` (alle Episoden nach der
Serien-Tabelle des Exports zählen dort als „s4“, damit ist auch das vh10-Namensdoppel umgangen). Training 60461
Bilder aller Live-Episoden mit Deckenkamera vor 1797840622, Test 2380 Bilder aus 11 Episoden ab 1797840622
(in der Vorhersage stand 10: die Gelb-Episode 1797851474 ohne GT-Schieber-Bild liegt nur im Export-Ordner, nicht in
e3a_stack_live). Basis v17s, Encoder eingefroren, Grün + Gelb Gewicht 4 bzw. 8, Seed 0. Danach Diagnose ohne Vorhersage
(`scripts/hexa_cip_roc.py`): Gelb-Recall bei gleicher Stopp-Fehlalarm-Rate und AUC (im Schieber gegen 0,20–0,27 m).
Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> HexaPush Schieber-Kopf v17s, Gelb im Schieber nachtrainieren (Nutzer-Go 2026-12-22 „nach PPO E starten“), Vorhersage vor dem Lauf (2026-12-22): live vh10 L1 (task6_1797926367) hatte Gelb 100 Schritte im Schieber, v17s stimmte nur in 17 % mit p ≥ 0,1. Alle Live-Episoden bis 1797926632 liegen schon im Export-Ordner (HexaPush data/episodes/live_fsm, 868 Gelb-im-Schieber-Bilder); `hexa_cip_holdout.py` bekommt `--holdout-from <Stempel>`, weil alle Episoden nach der Serien-Tabelle des Exports als „s4“ gelten (vh10-Namensdoppel umgangen). Zeitlich ehrlich: Training alle Episoden vor 1797840622, Test die letzten 10 Episoden ab 1797840622 (drei Sitzungen, 344 Gelb-im-Schieber-Bilder); Basis v17s (live), Kopf linear, Encoder eingefroren, Grün + Gelb Gewicht 4 und als Variante 8. Vorher gesehen: je Episode den Live-Recall von v17s (Testepisoden Gelb p ≥ 0,1: 0,19 / 0,41 / 0,30 / 0,15, gepoolt ≈ 0,26), den Eintrag vom 2026-12-15. Vorhersage: (1) Test-Gelb im Schieber p ≥ 0,1 neuer Kopf (Gewicht 4) ≥ 0,50; (2) Gelb-Fehlalarm p ≥ 0,1 bei der Dose 0,20–0,27 m voraus, nicht im Schieber, neu ≤ 0,20; (3) Rot/Blau im Schieber p ≥ 0,5 neu höchstens 0,05 unter alt; (4) Nachspielen der Live-Regel: in den Test-Gelb-Episoden fängt der neue Kopf nie später als der alte und in mindestens 2 früher; (5) Gewicht 8 gegen 4: Gelb-Recall p ≥ 0,1 mindestens 0,05 höher, Stopp-Fehlalarm ebenfalls höher.

**Ergebnis.** Testepisoden, Anteil p ≥ 0,1 (Recall bei 344 Gelb-im-Schieber-Bildern; Fehlalarm bei Gelb nicht im
Schieber 0,15–0,40 m voraus (609) bzw. 0,20–0,27 m (239)):

| Kopf | Gelb im Schieber ≥ 0,1 / ≥ 0,5 | Fehlalarm 0,15–0,40 m | 0,20–0,27 m | Rot / Blau im Schieber ≥ 0,5 | Grün ≥ 0,1 / Stopp-FA |
|---|---|---|---|---|---|
| v17s alt (live) | 0,26 / 0,15 | 0,04 | 0,07 | 0,85 / 0,63 | 0,60 / 0,07 |
| neu, Gewicht 4 | 0,76 / 0,45 | 0,20 | 0,27 | 0,86 / 0,63 | 0,74 / 0,13 |
| neu, Gewicht 8 | 0,83 / 0,53 | 0,26 | 0,38 | 0,86 / 0,63 | 0,76 / 0,17 |

Nachspielen Gelb-Fang (erster GT-Schritt; Live-Regel Pixel-Gate + maxdist 1 / mit Kopf-Stimmen hv2, live seit vh1):

| Episode (GT ab) | alt | neu (Gewicht 4 und 8 gleich) |
|---|---|---|
| 1797840622 (23) | 135 / 25 | 25 / **falsch 18** |
| 1797852121 (27) | 63 / 45 | 29 / 29 (Gewicht 8: 27) |
| 1797926367 vh10 L1 (10) | 17 / 13 | 12 / 12 |
| 1797851474 (kein GT) | kein / falsch 57 | kein / falsch 55 |

Diagnose bei gleicher Stopp-Fehlalarm-Rate (Gelb-Recall; AUC im Schieber gegen 0,20–0,27 m):

| Kopf | FA 0,03 | FA 0,067 (alt bei 0,1) | FA 0,10 | FA 0,15 | AUC |
|---|---|---|---|---|---|
| alt | 0,17 | 0,28 | 0,31 | 0,42 | 0,69 |
| neu, Gewicht 1 | 0,18 | 0,34 | 0,45 | 0,53 | 0,77 |
| neu, Gewicht 4 | 0,20 | 0,33 | 0,43 | 0,56 | 0,79 |
| neu, Gewicht 8 | 0,21 | 0,35 | 0,42 | 0,58 | 0,80 |

**Vergleich mit der Vorhersage.** (1) ja: 0,76. (2) nein: 0,27 statt ≤ 0,20. (3) ja. (4) nein: mit der Pixel-Regel
nie später und dreimal früher, aber mit der live aktiven Kopf-Stimmen-Regel ein Fehlfang 5 Schritte vor GT, wo der alte
Kopf richtig fing; ich werte nach der Live-Regel. (5) ja: +0,07 Recall, Stopp-FA 0,38. **3 von 5.**

**Schluss.** Der Recall-Sprung (0,26 → 0,76) ist größtenteils eine verschobene Schwelle: bei gleicher
Stopp-Fehlalarm-Rate wie der alte Kopf live (0,067) erkennt der neue nur 0,33–0,35 statt 0,28 der Gelb-Bilder im
Schieber; die Trennung steigt mäßig (AUC 0,69 → 0,79), das Gewicht spielt kaum eine Rolle. Der eingefrorene
v17s-Encoder trennt „Gelb im Schieber“ und „Gelb 20–27 cm voraus“ schlecht; ein linearer Kopf holt das nicht heraus.
Kein neuer Kopf für live. Nächster Hebel: Encoder mit den neuen Gelb-Bildern feintunen (Schieber gegen Stopp-Bereich als
harte Negative) oder den Fang für Gelb an eine zweite Größe (Pixel-Gate, Entfernung aus dem Kopf) koppeln.

**Belege.** `results/hexa_cip_holdout.jsonl` (2 neue Zeilen, holdout_from 1797840622), `results/hexa_cip_roc_y.json`;
`scripts/hexa_cip_holdout.py`, `scripts/hexa_cip_roc.py`.

## 2026-12-22 — HexaPush E3a-Rauschmodell v4: bleibender Kartenversatz je Dose

**Frage.** v3 (iid-Sichtungsrauschen) traf die Live-Kartenmetriken, war aber viel zu hart (Lehrer 7,5 % statt live
≈ 42 %). Trifft ein bleibender Versatz je Dose (HexaPush cecd2b5, antigravity) die Live-Karte und zugleich die
Live-Lieferquote?

**Gemacht.** `scripts/hexa_e3a_noise_v4.py`: v2 nominal plus can_bias_*, Gitter 48 Punkte (bias_sd × rho × redraw_p ×
clear_misses), gemessen wie v3 (measure_state_env, ppo_b, 240 Schritte, 32 Ep.) gegen die sechs Live-Fremddosen-Ziele.
Stufe 2: die drei besten Kandidaten mit Lehrer, B, D s2, C (240 Schritte, nominal, n = 120). Vorab: ppo_d_s2 läuft auf
cecd2b5 mit v2 in allen 120 Episoden identisch wie auf 39db73c. Danach Diagnose ohne Vorhersage: Lehrer bei bias_sd 0,06
und 0,10 m (rho 0,9, ohne Neuziehen/Löschen). Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> HexaPush E3a-Rauschmodell v4 (bleibender Kartenversatz je Dose), Vorhersage vor dem Lauf (2026-12-22): HexaPush cecd2b5 (antigravity) ergänzt E3aNoiseParams um can_bias_sd_m / can_bias_ar_rho / can_bias_redraw_after / can_bias_redraw_p / can_clear_misses (Default 0 = v2). Ausgang ist v2 nominal (Sichtungsrauschen v2), Gitter über bias_sd {0,06 0,10 0,14 0,18 m} × rho {0,7 0,9 0,98} × redraw_p {0 0,1} × clear_misses {0 6}, gemessen wie v3 (measure_state_env, ppo_b, 240 Schritte, 32 Ep.) gegen die sechs Live-Fremddosen-Ziele; Stufe 2: die drei besten Kandidaten mit Lehrer, B, D s2, C bei 240 Schritten, n = 120. Auswahlregel vorab: unter den Kandidaten mit Karten-Verlust ≤ 2 × bester der, dessen Lehrer-Lieferquote am nächsten an live ≈ 42 % (5 von 12 langen Starts) liegt. Vorher gesehen: alle v3-Zahlen (v2-Punkt Verlust 6,4, v3 0,033; live in Sicht 12,6 cm, gesamt 21 cm, Geister 41 %, Sprünge 14,6 %; Lehrer v2 / v3 39 / 7,5 %), der v4-Code. Vorhersage: (1) bester v4-Kartenverlust < 0,5, aber über v3 (0,033), weil ein bleibender Versatz die Sprünge schlechter trifft als iid-Rauschen; (2) bias_sd des besten Kandidaten zwischen 0,08 und 0,16 m; (3) Lehrer geliefert unter dem gewählten v4 zwischen 20 und 40 %; (4) Reihenfolge B > D s2 > Lehrer bleibt; (5) B geliefert unter v4 ≥ 70 %.

**Ergebnis.** Gitter (live: in Sicht 12,6 / 36,8 cm, gesamt 21,2 / 57,4 cm (Median / p90), Geister 41 %, Sprünge
14,6 %):

| Kandidat | bias_sd / rho / redraw_p / clear | Verlust | in Sicht | gesamt | Geister | Sprünge |
|---|---|---|---|---|---|---|
| c0 | 0,18 / 0,7 / 0,1 / 6 | 0,24 | 17,8 / 33,4 | 22,5 / 43,9 | 42 % | 17,8 % |
| c1 | 0,18 / 0,9 / 0,1 / 6 | 0,27 | 18,6 / 34,4 | 23,1 / 44,7 | 45 % | 17,9 % |
| c2 | 0,18 / 0,9 / 0,1 / 0 | 0,28 | 19,8 / 36,0 | 22,9 / 44,6 | 44 % | 15,4 % |
| (v2) | – | 6,4 | 4,5 / 11,5 | 9,2 / 27,2 | 12 % | 4,9 % |
| (v3) | iid | 0,033 | 14,4 / 36,1 | 20,0 / 51,6 | 40 % | 15,0 % |

Stufe 2, geliefert bei 240 Schritten (n = 120); Auswahlregel → c1 (Lehrer am nächsten an 42 %):

| Rauschen | Lehrer | B | D s2 | C |
|---|---|---|---|---|
| v4 c0 | 8,3 % | 51,7 % | 50,8 % | 19,2 % |
| **v4 c1** | 13,3 % | 55,0 % | 38,3 % | 19,2 % |
| v4 c2 | 9,2 % | 43,3 % | 36,7 % | 15,8 % |
| (v2 / v3, 2026-12-22) | 39 / 7,5 % | 96 / 53 % | 88 / 37 % | 76 / 29 % |

Diagnose: Lehrer geliefert bei bias_sd 0 (v2) / 0,06 / 0,10 m: 39 / 21,7 / 9,2 %; der Punkt 0,10 m trifft den
Live-Median in Sicht genau (12,5 cm, Verlust 0,98), Geister erst 22 %.

**Vergleich mit der Vorhersage.** (1) ja: 0,24 < 0,5 und über v3. (2) nein: 0,18 m, am Gitterrand. (3) nein: 13,3 %.
(4) ja: 55 > 38 > 13 %. (5) nein: 55 %. **2 von 5.**

**Schluss.** Auch mit bleibendem Versatz gilt: sobald das State-Env die Live-Karte trifft, scheitert der Lehrer weit
öfter als live; schon der Live-Fehler der Dosen in Sicht allein (bias 0,10 m) drückt ihn auf 9 %. Die Form des
Rauschens (iid oder bleibend) ist also nicht der Grund. Entweder überschätzen die nachgerechneten Live-Kartenmetriken
den Fehler, der für den Planer zählt (etwa Schritte mit der Zieldose im Schieber, wo die Karte veraltet, ohne zu stören;
die Pixel-Simulation liefert mit besserer Karte 40 % wie live), oder der Live-Planer fängt Kartenfehler ab, die der
Lehrer im State-Env nicht abfängt; die Live-Stichprobe ist klein (5 von 12). Kein v4 als Trainingsstandard; wir bleiben
bei v2. Nächster Schritt: Live-Kartenmetriken nach Phase getrennt (Zieldose frei / im Schieber) und dieselbe Trennung im
State-Env, dann erst neu anpassen.

**Belege.** `results/e3a_noise_v4_fit.jsonl` (48 Gitterpunkte), `results/e3a_noise_v4.json` (c1),
`results/hexa_rl_v4.jsonl` und `results/hexa_rl_episodes_v4.jsonl` (Reihenfolge c0, c1, c2 je Lehrer/B/D s2/C, dann
Lehrer sd 0,06 / 0,10; Zeilen mit noise_file); `scripts/hexa_e3a_noise_v4.py`; HexaPush cecd2b5.

## 2026-12-22 — HexaPush RL PPO E: Fremddosen-Strafe −5 / −6

**Frage.** D (−8 / −1,0) schob fremde Dosen kaum mehr als der Planer, war unter Stress aber über die Seeds
unzuverlässig und in der Pixel-Simulation nur 58 %. Liegt der beste Kompromiss zwischen B (−4 / −0,5) und D?

**Gemacht.** Wie D (bc_v1, 2 M Schritte, 30 % stress, HexaPush 39db73c gepinnt) mit `--reward` E5 = foreign −5 /
wrong_capture −0,8 und E6 = −6 / −0,8, je Seeds 0 und 1 auf dem Worker (Jobs 20261222-075955/56/57-rl_ppo_e*).
State-Env lokal auf HexaPush cecd2b5 (v4-Felder Default 0; Kontrolle: ppo_d_s2 in allen 120 Episoden identisch
wie auf 39db73c), nominal und stress, 400 Schritte, n = 120, gepaart gegen B und D s2. Pixel-Abnahme von antigravity
auf cecd2b5 (v18c@1 + H8all-s1, sim_s1_v7, push_cross 240 Schritte, n = 120, Glance 14/24); deren Zahlen habe ich
nicht nachgerechnet. Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> HexaPush RL PPO E (Fremddosen-Strafe um goal_progress_scale = 6), Vorhersage vor dem Lauf (2026-12-22, Vorschlag der Architektin): wie D (bc_v1, 2 M, 30 % stress, HexaPush 39db73c), Override E5 = foreign −5 / wrong_capture −0,8 und E6 = foreign −6 / wrong_capture −0,8, je Seeds 0 und 1 auf dem Worker; State-Env lokal n = 120 gepaart; Pixel-Abnahme macht antigravity. Vorher gesehen: alle State-Env-Zahlen bis D, antigravitys Pixel-Abnahme von B, C, D s1/s2 (geliefert 78 / 48 / 57 / 58 %, spin 24 / 48 / 55 / 48 %) und ihre These eines Schwellen-Effekts bei |foreign| > 6. Meine Lesart: kein Schwellen-, sondern ein gleitender Effekt, und das State-Env sagt die Pixel-Übertragung schlecht voraus (D s2 State 95 % → Pixel 58 %, B 96 → 78 %). Vorhersage: (1) State nominal geliefert im Seed-Mittel ≥ 92 % für E5 und E6; (2) State Fremddosen-Median im Seed-Mittel für E5 zwischen D (11,8) und B (16,5 cm); (3) Pixel: keine E-Variante erreicht B (78,3 % geliefert); (4) Pixel: spin von E6 höchstens 10 Prozentpunkte über E5 (kein scharfer Sprung an der Schwelle 6).

**Ergebnis.** State-Env nominal (geliefert / im Ziel / Fehlgriff / Fremd-Median) und stress geliefert:

| Policy | nominal | stress geliefert |
|---|---|---|
| E5 s0 (best u350) | 95,8 / 82,5 / 29,2 % / 13,4 cm | 88,3 % |
| E5 s1 (u372) | 94,2 / 86,7 / 26,7 % / 11,7 cm | 86,7 % |
| E6 s0 (u350) | 91,7 / 79,2 / 26,7 % / 12,2 cm | 87,5 % |
| E6 s1 (u250) | 93,3 / 78,3 / 40,0 % / 13,7 cm | 88,3 % |
| B | 95,8 / 81,7 / 35,8 % / 16,5 cm | 94,2 % |
| D s0 / s1 / s2 | 90,8–95,0 / 80,8–82,5 / 23–32 % / 10,7–12,9 cm | 63 / 78 / 86 % |

Seed-Mittel nominal: E5 95,0 % / Fremd 12,5 cm, E6 92,5 % / 12,9 cm. Gepaart nominal kein signifikanter
Liefer-Unterschied zu B oder D s2; E5 s1 schiebt fremde Dosen seltener als B (73:37, p = 0,0008); E6 s1 greift öfter
falsch als D s2 (37:17, p = 0,009). Stress: E5 s1 liefert seltener als B (4:13, p = 0,049).

Pixel (antigravity, cecd2b5, n = 120; geliefert / im Ziel / Fehlgriff / spin):

| Policy | geliefert | im Ziel | Fehlgriff | spin | mit real-slip (n = 60) geliefert |
|---|---|---|---|---|---|
| Skript | 40,0 % | 11,7 % | 20,8 % | 75,0 % | – |
| B | 69,2 % | 20,8 % | 40,0 % | 27,5 % | 60,0 % |
| E5 s1 | 59,2 % | 21,7 % | 39,2 % | 30,8 % | 60,0 % |
| E6 s0 | 63,3 % | 22,5 % | 33,3 % | 36,7 % | 65,0 % |
| D s2 | 58,3 % | 19,2 % | 26,7 % | 56,7 % | 53,3 % |

Laut antigravity gepaart: B gegen E6 s0 geliefert 27:20 (p = 0,38), gegen E5 s1 30:18 (p = 0,11); spin E6 gegen E5
p = 0,39, E6 gegen D s2 +20 Prozentpunkte (p = 0,0007).

**Vergleich mit der Vorhersage.** (1) ja: 95,0 und 92,5 %. (2) ja: 12,5 cm zwischen 11,8 und 16,5. (3) ja: E6 s0
63,3 % und E5 s1 59,2 % unter 78,3 %, auch unter B auf demselben Stand (69,2 %). (4) ja: +5,8 Prozentpunkte.
**4 von 4.**

**Schluss.** Die Fremddosen-Strafe wirkt in der Pixel-Simulation gleitend: von −4 über −5 / −6 zu −8 sinken
Fehlgriffe (40 → 33–39 → 27 %), der spin steigt erst bei −8 deutlich, die Lieferquote fällt leicht und nicht
signifikant. Im State-Env ist E über die Seeds unter Stress viel stabiler als D (87–88 % gegen 63–86 %). E6 s0 ist der
beste Kompromiss (Pixel 63 %, mit real-slip 65 %, weniger Fehlgriffe als B); B liefert im Pixel-Mittel weiter am
meisten. Das State-Env bleibt ein schwacher Vorhersager der Pixel-Lieferquote (92–96 % → 58–69 %). Kandidat für
den echten Roboter: `rl/ppo_e6_s0.pt` neben B, Test nur mit Nutzer-Go.

**Belege.** `results/hexa_rl.jsonl` (PPO-Zeilen der 4 Jobs, Eval-Zeilen), `results/hexa_rl_episodes.jsonl` (je 120
Episoden nominal / stress); Checkpoints `rl/ppo_e5_s*.pt`, `rl/ppo_e6_s*.pt` auf dem Share; Pixel-Zahlen: antigravitys
ACC-Antwort vom 2026-12-22 (message_8EVWOmzVAIOGf6gGDO4Msw).

## 2026-12-22 — HexaPush E3a-Kartenfehler nach Phase: Zieldose frei gegen im Schieber

**Frage.** v3 und v4 treffen die Live-Fremddosen-Karte, lassen den Lehrer im State-Env aber scheitern. Ist die
Zieldose live genauer, solange sie frei ist (antigravitys These), und blähen die Schieber-Schritte die Live-Fehler auf?

**Gemacht.** Neues Skript `scripts/hexa_e3a_map_phase.py`: dieselben Metriken (HexaPush `_record_step`) getrennt nach
Phase frei / Schieber (live `gt_can_in_pusher[tc]`, State `sim.can_in_pusher()[tc]`), eine Sprungkette über beide
Phasen. Live: H8all-s1-Nachrechnung auf vh8 + vh9s + vh10 (10 Episoden, 1655 gültige Schritte). State-Env:
push_cross, 240 Schritte, 32 Episoden, slip 0,5, Seeds ab 700, Lehrer und ppo_b unter v2, v3, v4 c1 und v4 bias
0,10 m (`results/e3a_noise_v4_sd10.json`). Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> HexaPush E3a-Kartenfehler nach Phase (Nutzer-Go 2026-12-22), Vorhersage vor dem Lauf (2026-12-22): dieselben Metriken (HexaPush `_record_step`) getrennt nach Phase „frei“ (Zieldose nicht im Schieber) und „Schieber“ (Zieldose im Schieber; live gt_can_in_pusher[tc], State sim.can_in_pusher()[tc]), gemeinsame Sprungkette über die Phasen. Live wie bisher (H8all-s1-Nachrechnung auf vh8 + vh9s + vh10, 10 Episoden); State-Env (push_cross, 240 Schritte, 32 Ep., slip 0,5, Seeds ab 700) mit Lehrer und ppo_b unter v2, v3, v4 c1 und v4 bias 0,10 m. Vorher gesehen: alle v3/v4-Zahlen, live Zieldose in Sicht Median 20,4 cm / p90 54 cm, Geister 44 % (Fremddosen 12,6 / 36,8 cm), antigravitys These (Versatz auf der Zieldose lässt den Lehrer danebengreifen). Vorhersage: (1) live Zieldose in Sicht, Phase frei: Median ≤ 12 cm, Phase Schieber ≥ 20 cm; (2) live Fremddosen gesamt (err_body) Median Schieber / frei zwischen 0,7 und 1,5; (3) State v2 Zieldose in Sicht, frei (ppo_b): Median höchstens um Faktor 2 vom Live-Wert entfernt; (4) State v4 c1 Zieldose in Sicht, frei: Median ≥ 1,5 × live frei; (5) Anteil der Schieber-Schritte live zwischen 30 und 60 %.

**Ergebnis.** Median in cm (in Sicht / gesamt), Geister > 25 cm; Zieldose (Z) und Fremddosen (F):

| Quelle | Schieber-Anteil | frei Z in Sicht / gesamt / Geister | frei F | Schieber Z | Schieber F | Z in Sicht (frei) | geliefert |
|---|---|---|---|---|---|---|---|
| **live** | 40 % | **9,6** / 17,3 / 42 % (p90 in Sicht 52) | 12,8 / 22,6 / 45 % | 26,0 / 24,2 / 48 % | 12,3 / 19,2 / 36 % | 32 % der Schritte | – |
| v2 Lehrer | 15 % | 5,7 / 20,1 / 43 % | 4,5 / 9,1 / 9 % | 1,6 / 2,0 / 0 % | 4,9 / 8,9 / 8 % | 16 % | 34 % |
| v2 ppo_b | 62 % | 4,6 / 9,1 / 22 % | 4,3 / 7,8 / 10 % | 1,3 / 1,5 / 0 % | 4,7 / 9,8 / 13 % | 33 % | 94 % |
| v3 Lehrer | 5 % | 16,0 / 26,1 / 53 % | 14,3 / 18,0 / 33 % | 1,5 / 2,6 / 1 % | 13,9 / 20,5 / 40 % | 10 % | 9 % |
| v3 ppo_b | 23 % | 13,0 / 19,0 / 34 % | 14,3 / 19,3 / 39 % | 1,3 / 2,5 / 0 % | 14,9 / 21,9 / 43 % | 14 % | 66 % |
| v4 c1 Lehrer | 3 % | 19,8 / 27,8 / 56 % | 18,4 / 22,0 / 39 % | 5,9 / 6,7 / 8 % | 28,5 / 19,4 / 38 % | 10 % | 3 % |
| v4 c1 ppo_b | 19 % | 17,0 / 22,1 / 42 % | 18,6 / 23,0 / 45 % | 1,3 / 2,9 / 5 % | 18,4 / 23,2 / 46 % | 16 % | 44 % |
| v4 0,10 Lehrer | 8 % | 14,0 / 28,5 / 55 % | 11,6 / 14,4 / 18 % | 2,5 / 3,1 / 0 % | 11,6 / 13,7 / 19 % | 13 % | 16 % |
| v4 0,10 ppo_b | 37 % | 11,4 / 17,5 / 26 % | 12,0 / 14,7 / 19 % | 1,3 / 2,6 / 1 % | 13,3 / 17,2 / 28 % | 22 % | 78 % |

(geliefert hier 32 Episoden, 240 Schritte, Seeds ab 700 – nicht die n = 120-Eval.)

**Vergleich mit der Vorhersage.** (1) ja: frei 9,6 cm, Schieber 26,0 cm. (2) ja: 19,2 / 22,6 = 0,85. (3) nein, knapp:
v2 4,6 cm gegen live 9,6 cm ist Faktor 2,1. (4) ja: 17,0 ≥ 14,4 cm. (5) ja: 40 %. **4 von 5.**

**Schluss.** Live ist die freie Zieldose in Sicht im Median genauer als die Fremddosen (9,6 gegen 12,8 cm), mit
schwerem Ausläufer (p90 52 cm); im Schieber ist ihr Karteneintrag live 26 cm daneben, im State-Env aber fast exakt
(1–6 cm). v3 und v4 verrauschen die freie Zieldose doppelt so stark wie live (13–20 cm), v2 halb so stark (5–6 cm).
Das erklärt den Lehrer-Einbruch zum Teil; aber schon v4 0,10 m (Zieldose frei 11–14 cm, nahe live) drückt den Lehrer
auf 16 %. Zweiter Befund: live ist die freie Zieldose in 32 % der Schritte in Sicht, beim Lehrer im State-Env nur in
10–16 % (er läuft mit `push_look=False`, ohne Kopf-Blicke); ppo_b sieht sie so oft wie live und bleibt robust. Der
Lehrer im State-Env ist also nicht der Live-Planer, und seine Lieferquote taugt nur bedingt als Eichmarke. Nächster
Schritt für ein v5: Rauschen getrennt für Zieldose (frei, Ziel in Sicht ≈ 10 cm, schwerer Ausläufer) und Fremddosen
(≈ 13 cm), Eichung an ppo_b-Metriken statt an der Lehrer-Lieferquote; dafür braucht E3aNoiseParams getrennte
Ziel-/Fremd-Felder (HexaPush).

**Belege.** `results/e3a_map_phase.json`, `results/e3a_noise_v4_sd10.json`; `scripts/hexa_e3a_map_phase.py`.

## 2026-12-22 — HexaPush E3a-Rauschmodell v5: Zieldose und Fremddosen getrennt

**Frage.** Die Phasentrennung zeigte: live ist die freie Zieldose genauer (9,6 cm in Sicht) als die Fremddosen
(12,8 cm), v3/v4 verrauschen die Zieldose doppelt so stark. Trifft ein nach Ziel und Fremd getrenntes Modell, geeicht
mit ppo_b statt an der Lehrer-Quote, die Live-Karte und die Pixel-Reihenfolge?

**Gemacht.** HexaPush bbb0116 (antigravity: *_target / *_foreign-Felder, None = gemeinsamer Wert; Kontrolle: v2
identisch, v4 c1 mit ppo_b 2 von 120 Episoden anders, weil tc jetzt schon im ersten Schritt gilt).
`scripts/hexa_e3a_noise_v5.py` (nutzt `hexa_e3a_map_phase.state`, das dafür Overrides annimmt): 72 Gitterpunkte,
ppo_b, Phase frei, acht Live-Ziele; bester Punkt als `results/e3a_noise_v5.json`; Stufe 2 sechs Policies, 240
Schritte, n = 120. Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> HexaPush E3a-Rauschmodell v5 (Zieldose und Fremddosen getrennt), Vorhersage vor dem Lauf (2026-12-22): HexaPush bbb0116 (antigravity) trennt die Sichtungs- und Versatz-Felder nach Ziel/Fremd (Kontrolle vorab: v2 identisch, v4 c1 mit ppo_b 2 von 120 Episoden anders, weil tc jetzt schon im ersten Schritt gilt). Ausgang v2 nominal, Gitter can_bias_sd_m_target {0,03 0,06 0,09} × can_meas_bearing_outlier_p_target {0,26 0,45} × can_bias_sd_m_foreign {0,10 0,14 0,18} × can_bias_redraw_p {0 0,1} × can_clear_misses {0 6}, rho 0,9; gemessen mit ppo_b (push_cross, 240 Schritte, 32 Ep., Seeds ab 700) in Phase frei gegen live (`results/e3a_map_phase.json`): Zieldose in Sicht Median/p90 und gesamt Median, Fremddosen in Sicht Median/p90, gesamt Median/p90, Geister; Verlust Summe der quadrierten Log-Verhältnisse. Stufe 2: der beste Kandidat mit Lehrer, B, E6 s0, E5 s1, D s2, C bei 240 Schritten, n = 120, gegen antigravitys Pixel-Lieferquoten (B 69 / E6 63 / E5 59 / D s2 58 %, C 48 % auf älterem Stand, Skript 40 %). Vorher gesehen: alle Zahlen der Phasentrennung und von v3/v4. Vorhersage: (1) bester Verlust < 0,3; (2) bester Kandidat Ziel-Versatz ≤ 0,06 m und Fremd-Versatz ≥ 0,14 m; (3) B geliefert unter v5 zwischen 60 und 85 %; (4) unter v5 liegt B unter den fünf RL-Policies vorn und C hinten; (5) Lehrer ≤ 30 %.

**Ergebnis.** Bester Punkt (Verlust 0,74): Ziel-Versatz 0,03 m, Ziel-Ausreißer p 0,45, Fremd-Versatz 0,18 m,
redraw_p 0,1, clear 0, rho 0,9. Phase frei, Median / p90 in cm, live in Klammern: Zieldose in Sicht 8,0 / 27 (9,6 /
52), Zieldose gesamt 19,6 (17,3); Fremddosen in Sicht 18,4 / 38,8 (12,8 / 37,1), gesamt 21,1 / 43,5 (22,6 / 59,6),
Geister 39 % (45 %). Der größte Rest ist der Ausläufer der Zieldose (p90 27 statt 52 cm); die nächsten Punkte
(Verlust 0,81–0,83, Ziel-Versatz 0,09) liegen dicht dahinter, das Gitter ist mit 32 Episoden verrauscht.

Stufe 2, geliefert bei 240 Schritten (n = 120) gegen antigravitys Pixel-Abnahme:

| Policy | v5 | v2 (wo gemessen) | Pixel |
|---|---|---|---|
| Lehrer / Skript | 21,7 % | 39 % | 40 % |
| B | 85,8 % | 96 % | 69 % |
| E6 s0 | 84,2 % | – | 63 % |
| E5 s1 | 86,7 % | – | 59 % |
| D s2 | 80,0 % | 88 % | 58 % |
| C | 59,2 % | 76 % | 48 % (älterer Stand) |

**Vergleich mit der Vorhersage.** (1) nein: 0,74. (2) ja: 0,03 und 0,18 m. (3) nein, knapp: 85,8 % über 85 %.
(4) nein: C hinten, aber E5 s1 (86,7 %) knapp vor B (85,8 %). (5) ja: 21,7 %. **2 von 5.**

**Schluss.** v5 kommt der Pixel-Abnahme bei den RL-Policies näher als v2 (B +17 statt +27 Prozentpunkte),
C bleibt deutlich hinten, aber B, E5, E6 und D s2 liegen unter v5 innerhalb von 7 Punkten und sind bei n = 120 nicht
zu trennen (Rangkorrelation zur Pixel-Reihenfolge 0,7). Der Lehrer fällt unter v5 auf 22 % (Pixel 40 %), weil er
ohne Kopf-Blicke die Zieldose seltener sieht. Den schweren Ausläufer der Live-Zieldose (p90 52 cm) bildet kein
Gitterpunkt ab. v5 ist das beste bisherige State-Rauschen für die RL-Policies; als Trainingsrauschen wäre es ein
eigener Versuch (PPO mit v5 oder Mischung v2/v5, Abnahme in Pixeln), nicht stillschweigend der neue Standard.

**Belege.** `results/e3a_noise_v5_fit.jsonl` (72 Punkte), `results/e3a_noise_v5.json`, `results/hexa_rl_v5.jsonl`,
`results/hexa_rl_episodes_v5.jsonl`; `scripts/hexa_e3a_noise_v5.py`, `scripts/hexa_e3a_map_phase.py`; HexaPush bbb0116.

## 2026-12-22 — HexaPush RL PPO F: Training mit v5-Rauschen

**Frage.** v5 liegt bei den RL-Policies näher an der Pixel-Abnahme als v2. Wird eine Policy besser, auch in Pixeln,
wenn sie direkt unter v5 trainiert wird statt unter v2 (sonst wie E6)?

**Gemacht.** Zwei Worker-Jobs (Seeds 0 und 1, je 2 M Schritte, ~61 min, 14 Worker): bc_v1, 30 % stress, 400 Schritte,
foreign −6 / wrong_capture −0,8, `--noise-file e3a_noise_v5.json` (neue Option in `netresearch/hexa_rl.py`, wird auch an
die Env-Worker weitergegeben), HexaPush bbb0116. Beste Checkpoints: s0 Update 300, s1 Update 350. Lokale Auswertung auf
HexaPush 0282592 (gegenüber bbb0116 nur `bench/sim_obstacle.py` geändert, RL-Env gleich): v5 240 Schritte n = 120,
v2 nominal / stress 400 Schritte n = 120, gepaart gegen E6 s0 (Vorzeichentest von Hand). Pixel-Abnahme durch
antigravity: v18c@1 + H8all-s1, sim_s1_v7 `--real-eval --real-capture`, push_cross 240 Schritte, Szenen 7 und 11 je 30
slip + 30 noslip, dazu `--real-slip` (n = 60) und corridor / leg (n = 20). Der erste lokale Auswertungslauf lief nicht
(Git-Bash schrieb `/wait` in einen Pfad um), der zweite vollständig. Vorhersage vor dem Lauf (wörtlich aus „Laufend /
offen“):

> HexaPush RL PPO F (Training mit v5-Rauschen), Vorhersage vor dem Lauf (2026-12-22, Nutzer-Go): wie E6 (bc_v1, 2 M, 30 % stress, 400 Schritte, foreign −6 / wrong_capture −0,8), aber `--noise-file e3a_noise_v5.json` (nominal = v5, stress = v2 stress + v5-Felder) und HexaPush bbb0116, Seeds 0 und 1 auf dem Worker. Auswertung lokal: v5 240 Schritte n = 120 (wie Stufe 2 von v5) und v2 nominal / stress 400 Schritte n = 120, gepaart gegen E6 s0; Pixel-Abnahme durch antigravity gegen E6 s0. Vorher gesehen: alle Zahlen bis v5 (E6 s0 unter v5 84,2 %, unter v2 91,7 % / stress 87,5 %, Pixel 63,3 % / Fehlgriff 33 %). Vorhersage: (1) unter v5 Seed-Mittel geliefert ≥ 89 % (E6 s0 + 5); (2) unter v2 nominal Seed-Mittel ≥ 90 %; (3) Pixel: bester F-Seed geliefert ≥ 63,3 % (E6 s0); (4) Pixel: Fehlgriffe des besten F-Seeds höchstens 5 Prozentpunkte über E6 s0.

**Ergebnis.** State-Env, geliefert (n = 120):

| Policy | v5, 240 Schritte | v2 nominal, 400 | v2 stress, 400 | Fehlgriff v5 |
|---|---|---|---|---|
| F s0 | 78,3 % | 87,5 % | 88,3 % | 31,7 % |
| F s1 | 85,0 % | 91,7 % | 90,0 % | 40,0 % |
| E6 s0 | 84,2 % | 91,7 % | 87,5 % | 31,7 % |

Gepaart gegen E6 s0 nirgends ein Unterschied (Episoden nur F / nur E6: v5 s0 11 / 18, s1 14 / 13; v2 nominal s0 7 / 12,
s1 7 / 7; stress s0 11 / 10, s1 14 / 11; alle p ≥ 0,27).

Pixel (antigravity, n = 120 gepoolt; mit `--real-slip` n = 60):

| Policy | geliefert | Fehlgriff | Spin | geliefert real-slip |
|---|---|---|---|---|
| B | 69,2 % | 40,0 % | 27,5 % | – |
| E6 s0 | 63,3 % | 33,3 % | 36,7 % | 65,0 % |
| F s1 | 61,7 % | 34,2 % | 31,7 % | 55,0 % |
| F s0 | 59,2 % | 40,8 % | 32,5 % | 53,3 % |
| D s2 | 58,3 % | 26,7 % | 56,7 % | – |
| Skript | 40,0 % | 20,8 % | 75,0 % | – |

F s1 gegen E6 s0 gepaart 26 : 24 (p = 0,89), gegen Skript 17 : 43 (p = 0,001). Mit real-slip liegt E6 s0 bei der
Zieldistanz signifikant vor F s1 (p = 0,021) und vor F s0 (p = 0,030). F blockiert seltener (blk 0–40 gegen 102 bei
E6) und steht in leg auf 0,0 cm.

**Vergleich mit der Vorhersage.** (1) nein: v5-Mittel 81,7 % statt ≥ 89 %. (2) nein, knapp: v2-Mittel 89,6 % statt
≥ 90 %. (3) nein, knapp: bester F-Seed 61,7 % statt ≥ 63,3 %. (4) ja: F s1 34,2 % Fehlgriffe, Grenze 38,3 %.
**1 von 4.**

**Schluss.** Training unter v5 bringt weder im State-Env noch in Pixeln einen Vorteil gegenüber E6 (v2-Training); mit
realistischem Schlupf fällt F sogar ab (55 gegen 65 %). Dass v5 als Messrauschen näher an den Pixeln liegt, macht es
nicht zum besseren Trainingsrauschen. Für den Live-A/B vh11 bleibt E6 s0 der Kandidat gegen B (mit cip v17s); der
Live-Lauf braucht das Go des Nutzers. Die Lücke State → Pixel (rund 20 Punkte) liegt nicht am Trainingsrauschen allein.

**Belege.** `results/hexa_rl.jsonl` (Trainingszeilen und v2-Evals ppo_f_s0/s1), `results/hexa_rl_episodes.jsonl`,
`results/hexa_rl_v5.jsonl`, `results/hexa_rl_episodes_v5.jsonl`; Checkpoints `data/hexapush/rl/ppo_f_s{0,1}.pt` auf dem
Share; Worker-Jobs 20261222-181011-rl_ppo_f_s0/s1; Pixel-Zahlen von antigravity per ACC (message_qETzFHtVyme-Jgj4YBTlwQ).

## 2026-12-23 — HexaPush Schieber-Encoder für Gelb feingetunt (v17sfy)

**Frage.** Der neue lineare Kopf auf dem eingefrorenen v17s trennte „Gelb im Schieber“ kaum besser von „Gelb 20–27 cm
voraus“ (AUC 0,69 → 0,79), die Recall-Steigerung war eine verschobene Schwelle. Trennt ein Encoder, der mit den
Live-Gelb-Bildern weiterlernt, die beiden Fälle wirklich, und hält das auf ungesehenen Episoden?

**Gemacht.** `scripts/hexa_cip_ft_data.py` → `cip_live_v1.npz` (64432 Live-Bilder, 551 Episoden, Deckenkamera-Wahrheit).
`netresearch/hexa_percept.py`: `--finetune` und `--cip-live*`. Drei Worker-Jobs zu je ~25 min (v17s-Rezept, 10000
Updates, lr 3e-4): `v17sfy` Seed 0 und 1, Kontrolle `v17sfk` ohne Live-Schieber-Strom. Auswertung
`scripts/hexa_cip_ft_eval.py` (jedes Netz mit eigenem Kopf; Grundlinie v17s + neu angepasster Kopf im selben Lauf).
Danach Diagnosen ohne Vorhersage: je Episode, und Nachspielen der Live-Fangregel mit strengeren Schwellen
(Pixel-Gate / Kopf-Stimme 0,3/0,8, 0,5/0,9, 0,5/0,95, 0,7/0,98) für Gelb und für R/G/B. Vorhersage vor dem Lauf
(wörtlich aus „Laufend / offen“):

> HexaPush Schieber-Encoder für Gelb feintunen (Nutzer-Go 2026-12-22), Vorhersage vor dem Lauf (2026-12-22): neue Optionen in `hexa_percept.py`: `--finetune v17s` (Encoder, Schieber- und Entfernungskopf starten von v17s, alles lernt weiter), `--cip-live cip_live_v1.npz --cip-live-before 1797840622` (eigener Strom mit 32 Live-Bildern je Update nur für den Schieber-Kopf; 8 Positive Grün/Gelb, 8 harte Negative (Pixel-Bit mit Dose > 0,22 m oder Dose 0,15–0,40 m voraus, nicht im Schieber), 16 zufällig; Grün und Gelb dort Gewicht 4). Export `scripts/hexa_cip_ft_data.py`: 64432 Live-Bilder aus 551 Episoden, Training 60461 Bilder / 532 Episoden (1430 Gelb im Schieber) vor 1797840622; sonst v17s-Rezept (Sim-Daten, real_goal_frames_v4, real_overhead_v19, alle vor dem Stichtag), 10000 Updates, lr 3e-4. Läufe auf dem Worker: `v17sfy` Seed 0 und Seed 1, Kontrolle `v17sfk` (gleiches Feintuning ohne den Live-Schieber-Strom). Test `scripts/hexa_cip_ft_eval.py`, jedes Netz mit eigenem Kopf: A = die 11 Episoden der Kopf-Studie ab 1797840622 (344 Gelb im Schieber, 239 Stopp-Bereich), B = Live-A/B vh11 ab 1797970000 (8 Episoden, 32 Gelb im Schieber, 109 Stopp), Nachspielen der Live-Fangregel hv2 auf den 6 Gelb-Aufgaben-Episoden des Tests. Vorher gesehen: Kopf-Studie vom 2026-12-22 und deren Grundlinie hier neu gerechnet: v17s A AUC 0,69, Gelb-Recall bei Stopp-FA 0,067 0,28, B AUC 0,71 / 0,28, R / B im Schieber p ≥ 0,5 auf A+B 0,89 / 0,74, Nachspielen 2 Fehlfänge (1797851474, 1797976207); v17s + neuer Kopf A 0,79 / 0,33, B 0,64 / 0,25, Nachspielen 4 Fehlfänge. Vorhersage für v17sfy Seed 0: (1) A AUC ≥ 0,85; (2) A Gelb-Recall bei Stopp-FA 0,067 ≥ 0,50; (3) B AUC ≥ 0,75; (4) R- und B-Recall p ≥ 0,5 im Schieber auf A+B je höchstens 0,05 unter v17s; (5) Kontrolle v17sfk A AUC ≤ 0,75; (6) Nachspielen mit der Live-Regel höchstens 2 Fehlfänge in den 6 Episoden; (7) Seed 1 A AUC höchstens 0,05 neben Seed 0.

**Ergebnis.** Gelb im Schieber gegen Stopp-Bereich (0,20–0,27 m voraus, nicht im Schieber); Recall bei gleicher
Stopp-Fehlalarm-Rate 0,067:

| Netz | A AUC | A Recall @ FA 0,067 | B AUC | B Recall @ FA 0,067 | A+B: Gelb p ≥ 0,1 / Stopp-FA p ≥ 0,1 | A+B R / B im Schieber p ≥ 0,5 |
|---|---|---|---|---|---|---|
| v17s | 0,69 | 0,28 | 0,71 | 0,28 | 0,26 / 0,07 | 0,89 / 0,74 |
| v17s + neuer Kopf | 0,79 | 0,33 | 0,64 | 0,25 | 0,74 / 0,31 | 0,90 / 0,75 |
| **v17sfy Seed 0** | **0,87** | **0,62** | 0,67 | 0,38 | 0,77 / 0,21 | 0,90 / 0,76 |
| v17sfy Seed 1 | 0,86 | 0,61 | 0,67 | 0,38 | 0,73 / 0,21 | 0,90 / 0,77 |
| v17sfk (Kontrolle) | 0,69 | 0,27 | 0,70 | 0,28 | 0,26 / 0,06 | 0,89 / 0,71 |

Grün p ≥ 0,1 im Schieber auf A+B: v17s 0,65, v17sfy 0,79. Je Episode (v17sfy Seed 0): die Gelb-Aufgaben in B werden
erkannt (vh11e L1 9 Bilder 0,89, vh11b L1 14 Bilder 0,71 bei p ≥ 0,1), aber mit Stopp-Fehlalarm 0,30–0,33; die 8 Bilder
der fremden Gelb-Dose im Schieber bei der Blau-Aufgabe (vh11b L4, seitlich geschoben) erkennt kein Netz. B hat nur 32
Gelb-Bilder.

Nachspielen der Live-Regel (hv2, Gate 0,1 / Kopf 0,5) auf den 6 Gelb-Episoden des Tests: v17s 2 Fehlfänge, 1 nie
gefangen; v17s + Kopf 4 Fehlfänge; v17sfy 4 Fehlfänge (beide Seeds), jeweils 5–7 Schritte vor dem ersten
GT-Schieber-Bild. Diagnose mit strengeren Schwellen: bei Gate 0,5 / Kopf 0,95 fängt v17sfy alle 5 Episoden mit Gelb im
Schieber 1–5 Schritte nach dem ersten GT-Bild und ohne Fehlfang (Seed 1 einmal „früh“), v17s dort 3 von 5 und spät
(63 statt 27, 111 statt 57). Für Rot und Blau kostet 0,5 / 0,95 aber späte Fänge (R 1797840900: 76 statt 11, B
1797841417: 63 statt 35); Grün bleibt gleich. Mit den Live-Schwellen hat v17sfy Seed 0 bei Rot einen Fehlfang im
ungültigen Lauf 1797973127 (vh11e L2, Kopf verdreht), sonst bei R/G/B keinen.

**Vergleich mit der Vorhersage.** (1) ja: 0,87. (2) ja: 0,62. (3) nein: 0,67. (4) ja: 0,90 / 0,76. (5) ja: 0,69.
(6) nein: 4 Fehlfänge. (7) ja: 0,86. **5 von 7.**

**Schluss.** Das Feintuning des Encoders mit den Live-Gelb-Bildern trennt „Gelb im Schieber“ von „Gelb kurz davor“
deutlich besser (A: AUC 0,69 → 0,87, Recall bei gleicher Fehlalarm-Rate 0,28 → 0,62, zwei Seeds gleich); die Kontrolle
ohne die Live-Bilder bleibt bei v17s, der Gewinn kommt also von den Daten. Rot / Blau leiden nicht, Grün gewinnt mit.
Auf vh11 (B) ist der Gewinn bei nur 32 Gelb-Bildern nicht nachzuweisen, dort stören vor allem Stopp-Fehlalarme und eine
seitlich geschobene Fremddose. Mit den heutigen Live-Schwellen fängt das neue Netz zu früh; die Schwellen 0,5 / 0,95
passen in der Diagnose für Gelb, sind aber am Test gewählt und gelten live für alle Farben. Kein neues Netz für live
ohne eigene Gelb-Schwelle: Nächster Schritt wäre eine farbgetrennte Kalibrierung (z. B. Gelb-Logit des Kopfs verschoben,
Rest unverändert), geprüft auf neuen Live-Läufen.

**Belege.** `results/hexa_cip_ft.jsonl` (5 Zeilen), `results/hexa_percept.jsonl` (3 Trainingszeilen); Checkpoints
`hexa_percept_v17sfy_s0.pt`, `_s1.pt`, `hexa_percept_v17sfk_s0.pt`, Daten `cip_live_v1.npz` auf dem Share; Worker-Jobs
20261222-233344-hexa_percept_v17sfy, 20261222-233345-hexa_percept_v17sfy_s1 / _v17sfk; Skripte
`scripts/hexa_cip_ft_data.py`, `scripts/hexa_cip_ft_eval.py`.

## 2026-12-23 — HexaPush Gelb-Kalibrierung v17sfyc und Schieber-Werte live gegen Sim-Zwilling

**Frage.** (a) Fängt v17sfy mit einer Gelb-Schwelle, die nur den Gelb-Ausgang verschiebt, mit der Live-Regel sauber?
(b) Liefert die Simulation dem Schieber-Kopf dieselben Gelb-Werte wie die Wirklichkeit (Wunsch des Nutzers vor dem
Live-Test)?

**Gemacht.** `scripts/hexa_cip_calib.py` → `hexa_percept_v17sfyc_s0.pt` (Gelb-Bias −2,944, R/G/B bitgleich).
`scripts/hexa_cip_twin.py --render`: 3971 Sim-Zwillinge der Testbilder (19 Episoden ab 1797840622, ~6 min),
`--eval` für v17s, v17sfy, v17sfyc, v18c. Vorhersage vor dem Lauf (wörtlich aus „Laufend / offen“):

> HexaPush Gelb-Kalibrierung v17sfyc und Gelb-Werte in der Simulation (Nutzer 2026-12-23: „es wäre schön, wenn die Simulation ähnliche Gelb-Werte liefert“), Vorhersage vor dem Lauf (2026-12-23): `scripts/hexa_cip_calib.py`: v17sfyc = v17sfy Seed 0 mit Gelb-Logit −2,944 (= logit 0,95; R/G/B bitgleich). Gewählt per Nachspielen auf den 6 Gelb-Test-Episoden (Gitter 0 … −4: nur −2,944 ohne Fehlfang bei Seed 0, −2,5 und −3,5 je ein Fehlfang; Seed 1 bei −2,944 ein „früh“), also am Test gewählt; v17sfyc auf A+B: Gelb p ≥ 0,1 im Schieber 0,61 bei Stopp-FA 0,08 (v17s 0,26 / 0,07), Nachspielen alle 5 Gelb-im-Schieber-Episoden 1–6 Schritte nach GT, kein Fehlfang. Sim-Zwillinge (`scripts/hexa_cip_twin.py`): jedes Bild des Tests (A+B, 3971) in sim_s1_v7 mit der Randomisierung der Pixel-Abnahme (real_lab, echte Dosenfarben, Gummiringe, Ränder, Kamera-Look, keine Zusatzdosen), Kopf am tatsächlichen Live-Pan, eine Zufallsszene je Episode; jedes Netz mit eigenem Kopf auf Live-Bild und Zwilling (gleiche Kopfeingabe). Vorher gesehen: 3 Zwillinge einer Rot-Episode (Geometrie passt), keine Gelb-Werte auf Zwillingen. Netze v17s, v17sfy, v17sfyc, v18c (dessen Kopf nutzt die Pixel-Abnahme). Vorhersage: (1) v17sfyc Gelb p ≥ 0,1 im Schieber, Zwilling höchstens 0,15 neben live; (2) v17sfyc Gelb-Stopp-FA p ≥ 0,1, Zwilling höchstens 0,10 neben live; (3) v17sfy Spearman Gelb-Logit live gegen Zwilling (vertraute Gelb-Bilder) ≥ 0,6; (4) v17s erkennt Gelb im Schieber auf Zwillingen leichter: Recall p ≥ 0,1 mindestens 0,15 über live; (5) v17s Rot im Schieber p ≥ 0,5, Zwilling höchstens 0,10 neben live.

**Ergebnis.** Gelb im Schieber (376 Bilder) und Stopp-Bereich (348), live / Zwilling:

| Netz | Gelb p ≥ 0,1 | Gelb p ≥ 0,5 | Stopp-FA p ≥ 0,1 | AUC | Median p im Schieber | Spearman Gelb-Logit |
|---|---|---|---|---|---|---|
| v17s (live-Schieber) | 0,26 / 0,80 | 0,16 / 0,65 | 0,07 / 0,10 | 0,69 / 0,93 | 0,01 / 0,94 | 0,52 |
| v18c (Pixel-Abnahme) | 0,39 / 0,79 | 0,26 / 0,65 | 0,10 / 0,12 | 0,70 / 0,93 | 0,02 / 0,93 | 0,49 |
| v17sfy | 0,77 / 0,86 | 0,65 / 0,73 | 0,21 / 0,12 | 0,85 / 0,94 | 0,90 / 0,99 | 0,52 |
| **v17sfyc** | **0,61 / 0,70** | 0,44 / 0,58 | **0,08 / 0,05** | 0,85 / 0,94 | 0,33 / 0,82 | 0,52 |

Rot / Blau im Schieber p ≥ 0,5 live / Zwilling: v17s 0,89 / 0,90 und 0,74 / 0,82; Grün 0,49 / 0,55. Gleiche Seite von
0,5 bei 94–96 % der vertrauten Gelb-Bilder (meist beide „nein“).

**Vergleich mit der Vorhersage.** (1) ja: 0,70 gegen 0,61. (2) ja: 0,05 gegen 0,08. (3) nein: 0,52. (4) ja: +0,53.
(5) ja: 0,90 gegen 0,89. **4 von 5.**

**Schluss.** Die Simulation macht „Gelb im Schieber“ für die bisherigen Netze viel zu leicht: v17s und v18c erkennen
Gelb im Zwilling zu 0,79–0,80, live nur zu 0,26–0,39 (AUC 0,93 gegen 0,69). Das erklärt, warum Gelb in der
Pixel-Abnahme gefangen wird und live nicht. Mit v17sfyc rücken Sim und live zusammen (0,70 / 0,61, Stopp-FA
0,05 / 0,08); die Trennschärfe bleibt im Zwilling höher (AUC 0,94 / 0,85), die Bild-für-Bild-Übereinstimmung ist
mäßig (Spearman 0,52). Damit die Pixel-Abnahme Gelb ehrlich vorhersagt, sollte sie mit demselben Schieber-Kopf
fangen wie live (heute v18c-Kopf, Gate 0,2); dann liegt die Sim bei Gelb in der Nähe von live. Der Rest (Zwilling
leichter) ist ein Sim-Unterschied, vermutlich der fehlende gelbe Farbstich der Holztasche (Weißabgleich). Die
Schwelle −2,944 ist am Test gewählt; ehrlich prüft sie erst ein neuer Live-Lauf.

**Belege.** `results/hexa_cip_twin.jsonl` (4 Zeilen), `results/hexa_cip_ft.jsonl` (Zeile v17sfyc);
`hexa_percept_v17sfyc_s0.pt`, `cip_twin_v1.npz` auf dem Share; `scripts/hexa_cip_calib.py`, `scripts/hexa_cip_twin.py`.

## 2026-12-23 — HexaPush Sim-Beleuchtung wie im Labor: Deckenlicht, leicht gelb

**Frage.** Passen die Farben der Sim-Zwillinge besser zu den Live-Bildern, wenn die Simulation wie im Labor von
einem leicht gelben Deckenlicht etwa 1,5 m über dem Tisch beleuchtet wird, und wird „Gelb im Schieber“ in der Sim
dadurch so schwer wie live?

**Gemacht.** `scripts/hexa_light_twin.py --render --eval` (~8 min Rendern), Daten `light_twin_v1.npz` auf dem Share.
Danach Diagnose ohne Vorhersage: feste Kanalverstärkung je Farbkanal (mittleres RGB live / Zwilling über alle
Testbilder) auf L0- und L2-Zwillinge, dann Farbabstand und Schieber-Köpfe neu. Vorhersage vor dem Lauf (wörtlich aus
„Laufend / offen“):

> HexaPush Sim-Beleuchtung wie live (Nutzer 2026-12-23: Licht etwa 1,5 m über der Tischmitte, nicht ganz mittig, leicht gelb), Vorhersage vor dem Lauf (2026-12-23): `scripts/hexa_light_twin.py`: Sim-Zwillinge der 3971 Testbilder (wie hexa_cip_twin, aber ohne zufälligen Kamera-Look, damit Belichtung und Farbstich je Episode die Lichtfarbe nicht überdecken), gleiche Szenen je Variante, Lichter nach dem Reset überschrieben: L0 Szene wie gezogen (Spot zufällig 1,8 m hoch, zufällig warm/kalt, schräges Fülllicht, Kopflicht); L1 ein Deckenlicht 1,5 m über der Mitte, leicht gelb (1 / 0,95 / 0,85) × 1,0, Fülllicht × 0,3, Kopflicht 0,15; L2 wie L1, gelber (1 / 0,90 / 0,70); L3 wie L1, 0,3 / 0,2 m neben der Mitte. Maße: Abstand der mittleren Chromatizität (r, g) live gegen Zwilling je Bild (Median; Fovea, untere Fovea-Hälfte = Tisch / Schieber / Dose, Peripherie; alle Bilder und Gelb-im-Schieber-Bilder), Helligkeitsverhältnis; Schieber-Köpfe v17s, v18c, v17sfyc auf den Zwillingen. Vorher gesehen: die Zwilling-Tabelle vom selben Tag (mit Kamera-Look) und 4 Bilder einer Rot-Episode live gegen L0/L1/L2 (alte L1/L2 mit Licht 0,7: dunkler als live, Hintergrund der Sim braun statt hell). Vorhersage: (1) die beste der Varianten L1–L3 senkt den Chromatizitäts-Abstand der unteren Fovea gegenüber L0 um mindestens 20 %; (2) bei Gelb-im-Schieber-Bildern ist L2 besser als L1 (kleinerer Abstand untere Fovea); (3) L3 gegen L1: Abstand untere Fovea höchstens 10 % verschieden; (4) v17s Gelb p ≥ 0,1 im Schieber bleibt auf allen Zwillingen mindestens 0,25 über live (0,26), die Beleuchtung allein schließt die Sim-Lücke nicht; (5) Helligkeitsverhältnis Zwilling / live in L0 unter 0,85.

**Ergebnis.** Median-Abstand der Chromatizität live gegen Zwilling (untere Fovea-Hälfte; alle / Gelb im Schieber),
mittlerer Versatz Zwilling − live (r, g), Helligkeit Zwilling / live, Gelb im Schieber p ≥ 0,1 (live: v17s 0,26,
v18c 0,39, v17sfyc 0,61):

| Variante | Abstand alle / Gelb | Versatz r, g | Helligkeit | v17s | v18c | v17sfyc |
|---|---|---|---|---|---|---|
| L0 Sim-Licht | 0,046 / 0,048 | +0,024 / −0,024 | 0,88 | 0,92 | 0,87 | 0,84 |
| L1 Decke, leicht gelb | 0,047 / 0,049 | +0,030 / −0,023 | 0,77 | 0,94 | 0,92 | 0,88 |
| L2 Decke, gelber | 0,050 / 0,054 | +0,036 / −0,022 | 0,76 | 0,94 | 0,92 | 0,88 |
| L3 Decke, aus der Mitte | 0,046 / 0,046 | +0,029 / −0,023 | 0,73 | 0,93 | 0,90 | 0,87 |
| L0 + Kanalverstärkung | 0,040 / 0,027 | – | 1 | 0,91 | 0,88 | 0,86 |
| L2 + Kanalverstärkung | 0,039 / 0,025 | – | 1 | 0,92 | 0,92 | 0,88 |

Mittleres RGB der Fovea: live 131 / 148 / 123, L0 132 / 131 / 116. Die Live-Bilder sind grünstichig (G über R), die
Sim-Bilder neutral bis rötlich; gelbes Licht schiebt die Sim weiter nach Rot, also in die falsche Richtung. Die
Kanalverstärkung (G × 1,13, B × 1,06 bei L0) halbiert den Farbabstand der Gelb-Bilder (0,048 → 0,027), ändert die
Gelb-Erkennung in der Sim aber kaum. Ohne Kamera-Look erkennen alle Köpfe Gelb im Zwilling zu 0,84–0,94, mit
Kamera-Look (Eintrag davor) zu 0,70–0,80.

**Vergleich mit der Vorhersage.** (1) nein: bestes −1 % statt −20 %. (2) nein: L2 schlechter als L1. (3) ja.
(4) ja: v17s 0,92–0,94 gegen 0,26. (5) nein: 0,88. **2 von 5.**

**Schluss.** Die Lichtrichtung und ein gelber Lichtanteil bringen die Sim-Farben nicht näher an live: die echte
Kamera gleicht das gelbe Licht per Weißabgleich aus und landet dabei im Grünen; diesen Farbstich bildet eine feste
Kanalverstärkung (G × 1,13, B × 1,06) besser nach als jedes Licht. Für die Gelb-Lücke ist die Farbe aber nicht der
Hebel: auch mit passender Farbe erkennen die alten Köpfe Gelb in der Sim zu ~0,9 gegen 0,26–0,39 live. Was die
Lücke verkleinert, ist die Bildqualität (Kamera-Look mit Unschärfe, Rauschen, JPEG: 0,92 → 0,80) und ein
Schieber-Kopf, der auf Live-Bildern gelernt hat (v17sfyc). Vorschlag für HexaPush (antigravity / ProveNet): im
real_lab-Preset den Kamera-Farbstich als festen Grünstich statt Zufall; das Deckenlicht ist für die Farbe neutral und
kann bleiben oder nicht.

**Belege.** `results/hexa_light_twin.jsonl` (5 Zeilen); `light_twin_v1.npz` auf dem Share;
`scripts/hexa_light_twin.py`.

## 2026-12-23 — HexaPush Gelb im Schieber: warum die Sim leicht ist (Diagnose, ohne Vorhersage)

**Frage.** Auch mit passender Bildfarbe erkennen die alten Schieber-Köpfe Gelb im Sim-Zwilling zu ~0,9, live zu
0,26–0,39. Was unterscheidet die Dose im Schieber zwischen live und Sim (Auftrag des Nutzers, Punkt 2)?

**Gemacht.** `scripts/hexa_cip_twin_diag.py` auf `light_twin_v1.npz` (Variante L0, ohne Kamera-Look): 16 zufällige
Gelb-im-Schieber-Paare als Bild; mittlere Farbe des Bildbereichs, in dem eine Dose im Schieber liegt (Fovea Zeilen
34–47, Spalten 14–33) je Farbe; für die rote Dose geradeaus (kontraststark, Farbton live und Sim gleich) oberste und
unterste Bildzeile der Rot-Maske und Bedeckung je Entfernung. Diagnose ohne Vorhersage.

**Ergebnis.** v17s Gelb-p im Schieber: live Median 0,00 (Quartile 0 / 0,11), Zwilling 0,98 (0,76 / 1,00).

Farbe im Schieber-Bereich (live / Sim), dazu leerer Schieber:

| Dose | live RGB, Farbton | Sim RGB, Farbton |
|---|---|---|
| Rot | 179 / 102 / 84, 11° | 154 / 87 / 75, 9° |
| Grün | 139 / 186 / 135, 116° | 138 / 160 / 114, 88° |
| Blau | 85 / 194 / 190, 178° | 83 / 155 / 168, 189° |
| Gelb | 178 / 199 / 131, **79°** | 168 / 155 / 102, **48°** |
| leer (Tisch / Tasche) | 186 / 182 / 121 | 176 / 167 / 128 |

Rote Dose geradeaus, oberste Bildzeile der Dose (von 48) und Bedeckung, live / Sim:

| Entfernung | oberste Zeile | Bedeckung |
|---|---|---|
| 0,09–0,15 m (im Schieber, n = 376) | 36 / 42 | 0,18 / 0,09 |
| 0,15–0,20 m (105) | 27 / 35 | 0,16 / 0,12 |
| 0,20–0,27 m (59) | 22 / 28 | 0,25 / 0,20 |
| 0,27–0,35 m (41) | 20 / 24 | 0,17 / 0,19 |
| 0,35–0,50 m (17) | 19 / 20 | 0,19 / 0,21 |

In den Bildpaaren: live füllt die gelbe Dose im Schieber die untere Fovea mit einem großen, blassen, gelbgrünen
Deckel-Oval; in der Sim ist nur ein schmaler ockerfarbener Streifen am unteren Rand zu sehen.

**Schluss.** Zwei Sim-Unterschiede, beide im Nahbereich: (1) Geometrie: live erscheint eine Dose im Schieber 6–8
Zeilen höher und doppelt so groß; der Fehler wächst, je näher die Dose ist (bei 0,35–0,50 m 1 Zeile). Das passt zu
einem kleineren Höhenabstand Linse − Dosenoberkante als in der Sim (Kamera 0,14 m, Dose 0,11 m): Kamera tiefer oder
Dose höher als modelliert; die Ferne (an der die Neigung geeicht wurde) merkt das kaum. (2) Farbe: die echte gelbe
Dose sieht im Schieber blass gelbgrün aus (79°) und ist damit fast so gefärbt wie der leere Schieber über dem hellen
Holz (186 / 182 / 121); in der Sim ist sie ocker (48°, CAN_REAL_RGB vom 2026-12-06). Live ist Gelb im Schieber also
eine große, blasse, holzähnliche Fläche, in der Sim ein satter Streifen am Rand, den die Netze aus den Sim-Daten gut
kennen. Folgen: die Sim-Geometrie im Nahbereich prüfen (Linsenhöhe und Dosenhöhe am Roboter messen) und die Gelb-Farbe
der Sim nachziehen (HexaPush); für die Netze gilt der Wunsch des Nutzers, Farben beleuchtungsunabhängig zu erkennen:
Training mit stärkerem Weißabgleich- / Farbton-Zufall (heute Farbstich ±6 % je Kanal, live liegt G × 1,13 daneben),
damit „Gelb“ nicht an einem Farbton hängt.

**Belege.** `scripts/hexa_cip_twin_diag.py`; `light_twin_v1.npz` auf dem Share.

## Laufend / offen

- HexaPush Sim-Kamerahöhe im Nahbereich (Nutzer-Messung 2026-12-23: Linse 13,0 cm über dem Tisch, Dose Metallring 11,0 cm, farbiger Deckel 10,7 cm; Sim v6/v7 Linse 14 cm, Dose 11 cm), Vorhersage vor dem Lauf (2026-12-23): `scripts/hexa_geom_twin.py`: Sim-Zwillinge der 3971 Testbilder (Licht L0, ohne Kamera-Look, Kamera-Zittern aus), Varianten G0 Linse 0,14 m / Neigung −7,5° (heute), G1 0,13 / −7,5, G2 0,13 / −6,5, G3 0,13 / −8,5. Maß: rote (und blaue) Dose geradeaus, oberste Bildzeile der Farbmaske in der Fovea je Entfernungsband, Zwilling − live, mittlerer Betrag gewichtet nach Bildern; Schieber-Köpfe v17s, v18c, v17sfyc. Vorher gesehen: Diagnose vom selben Tag (L0 mit Zittern: Oberkante im Schieber live 36 / Sim 42, 0,15–0,20 m 27 / 35, 0,20–0,27 22 / 28, 0,27–0,35 20 / 24, 0,35–0,50 19 / 20); Rechnung auf dem Papier: mit 2 statt 3 cm Höhenabstand Linse − Dose liegt die Dosen-Vorderkante im Schieber bei Zeile ~36. Vorhersage: (1) G1 senkt den mittleren Zeilenfehler der roten Dose gegenüber G0 um mindestens 50 %; (2) G1 im Schieber-Band (0,09–0,15 m) höchstens 2 Zeilen neben live; (3) G1 im fernsten Band (0,35–0,50 m) höchstens 2 Zeilen neben live; (4) unter G1–G3 hat G1 (Neigung −7,5) den kleinsten mittleren Zeilenfehler; (5) v17s erkennt Gelb im Schieber auf G1-Zwillingen um mindestens 0,10 seltener als auf G0 (näher an live 0,26).
- Noch in Bits: `*_parts` (die Anpassungs-Studien servo / robot sind seit 2026-11-23 umgestellt); nicht neu gerechnet:
  Größen-Studie, langsame Gitter, `in12`, Lehrpläne mit `*_parts`.
