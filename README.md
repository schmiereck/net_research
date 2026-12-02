# NetResearch

Eine Forschungsplattform, um Architekturen neuronaler Netze unter **einheitlichem Input und Output** zu vergleichen
(Bild 3×16×16 rein, 64 Ausgaben raus, etwa 100k Parameter je Netz), und um Wege zu finden, wie ein trainiertes Netz
**schnell Neues lernt, ohne Altes zu vergessen und möglichst ohne Backprop**. Fernziel ist die Steuerung eines
Roboter-Arms (Partnerprojekt `rdf_thalamus_sml`, MuJoCo). Übergeordnet soll eine **Benchmark-Pipeline** früh sagen,
ob sich eine Architektur lohnt: Kleine, billige Aufgaben sagen vorher, wie ein Netz auf den teuren Roboter-Aufgaben
abschneidet.

**Ergebnisse mit Grafiken stehen im [Wiki](https://github.com/schmiereck/net_research/wiki).** Der Weg dahin, Studie für Studie mit Vorhersage vor dem Lauf, steht
im [`LOGBUCH.md`](LOGBUCH.md).

## Forschungsrichtungen

| Richtung | Kernergebnis | Wiki |
|---|---|---|
| **Plattform und Methodik** | Eine Schnittstelle für Bitmuster, Bilder, Text, Spiele und Roboter-Kamera; Aufgaben als gestufte Leiter (Sieb); jede Studie mit Vorhersage vor dem Lauf | [Plattform und Methodik](https://github.com/schmiereck/net_research/wiki/Plattform-und-Methodik) |
| **Architekturen** | Das Gitter mit geteilten Modulen (`layer_s`) ist auf 15 Aufgaben vorn (0,80); der Vorteil kommt aus der Modulbreite, nicht aus dem Teilen selbst | [Architekturen](https://github.com/schmiereck/net_research/wiki/Architekturen) |
| **Gedächtnis** | Notizblock mit Inhaltsadressierung löst die Gedächtnis-Batterie; Vergleichen wandernder Muster braucht eine Vorstufe (Lehrplan 0,00 → 1,00) | [Gedächtnis](https://github.com/schmiereck/net_research/wiki/Gedaechtnis) |
| **Schnelles Nachlernen** (Phasen A–C) | Bibliothek schneller Gewichte mit Auswahl per Fehlervergleich fast auf Orakel-Niveau, ohne Vergessen; Lernregel zweiter Ordnung am Kopf ohne Backprop | [Schnelles Nachlernen](https://github.com/schmiereck/net_research/wiki/Schnelles-Nachlernen) |
| **Roboter-Brücke und Prognose** | Blick-, Such- und Vergleichsaufgaben auf Fovea-Bildern gelöst und live in MuJoCo geprüft; kleine Aufgaben mit demselben Engpass sagen die Rangfolge vorher (rho bis +0,86) | [Roboter-Brücke](https://github.com/schmiereck/net_research/wiki/Roboter-Bruecke) |
| **Gelernter Teacher** (Phase D) | Eine per ES gefundene lokale Regel lernt eine Innen-Aufgabe schneller als Backprop; Übertragung auf andere Bauarten nur am Kopf | [Gelernter Teacher](https://github.com/schmiereck/net_research/wiki/Gelernter-Teacher) |
| **Wach- und Schlafphase** (Phase F) | Träume im Latent-Space tragen eine Blick-Kalibrierung in eine nie gesehene Hälfte des Blickfelds (0,96 statt 0,60; live in MuJoCo 0,93) | [Wach- und Schlafphase](https://github.com/schmiereck/net_research/wiki/Wach-und-Schlaf) |
| **Capture-Go: Handlungen im Traum bewerten** | Weltmodell im Latent trägt das Brett 4 Runden (0,98); Bewertung nur aus Ergebnissen trägt bis zur Grenze der Ziele; Engpass sind die Taktik-Modelle | [Capture-Go](https://github.com/schmiereck/net_research/wiki/Capture-Go) |
| **Arm: Planen im Latent** (Phase F am Arm) | Weltmodell im Latent trägt die Hand 4 Schritte; Vorausschau mit Erfolgs- und Wert-Kopf aus eigener Erfahrung führt die Hand live in MuJoCo zu 97,5 % zum Würfel; auf einer nie geübten Seite 0,98 gegen 0,27 des eingeübten Netzes, wenn Bewegung und Erfolg dort erlebt wurden, auch aus reinem Zufalls-Bewegen (0,93–0,97, nur mit dem Wert aus Träumen); im Schlaf in einen schnellen Kopf ohne Suche übertragen 0,84–0,95, auch aus nur geträumten Zuständen; im Wechsel von Tag (selbst handeln) und Nacht (neu lernen) lernt das System die nie geübte Seite selbst, 0,99 nach zwei Nächten | [Arm: Planen im Latent](https://github.com/schmiereck/net_research/wiki/Arm-Planen) |
| **Kopplung mit ProveNet** | Bewiesene Programme als eingefrorene Module am diskreten Port: Ein 544-Byte-Programm, aus unserer eigenen Erfahrung synthetisiert, steuert den Arm live auch auf der nie geübten Seite (0,96, mit unserer Wahrnehmung 0,91); ein bewiesenes Taktik-Orakel ersetzt in der Capture-Go-Vorausschau die Regeln (0,88 gegen 0,89); schreibt unser Netz den Brett-Code selbst (K1), spielt sie exakt wie auf dem wahren Brett; am Arm steuert auf einem frei gelernten 8-Bit-Code (K2) ein bewiesener Baum von 49 Byte die Hand zu 0,97 / 0,98 | [Kopplung mit ProveNet](https://github.com/schmiereck/net_research/wiki/ProveNet-Kopplung) |

## Dokumente im Repository

* **Stand der Forschung (Kurzfassung): [`STAND.md`](STAND.md)**, alle Themen mit Status: [`AGENDA.md`](AGENDA.md)
* Logbuch aller Studien: [`LOGBUCH.md`](LOGBUCH.md)
* Konzept: [`NetResearch.md`](NetResearch.md); Umsetzungsplan der Plattform: [`PLAN.md`](PLAN.md)
* Trainer-Netz, World-Model, Lernen ohne Backprop (Phasen A–F): [`PLAN_TRAINER.md`](PLAN_TRAINER.md), [`PHASE_D.md`](PHASE_D.md)
* Benchmark-Tabellen: [`results/report.md`](results/report.md); Worker-PC: [`WORKER.md`](WORKER.md)
* Externe Reviews und Einschätzungen: [`extern/`](extern/README.md)

## Schnittstelle in Kürze

| Bereich | Slots | Verwendung |
|---|---|---|
| Motorik | 0–7 | Aktionen in Spielen (noop, links, rechts, hoch, runter, …) |
| Klassifikation | 8–17 | Klasse des Bildes |
| Bit-Vorhersage | 18–25 | nächstes Bit / nächste Bitzeile |
| Symbol-Vorhersage | 26–63 | nächstes Zeichen; die 25 Brettstellen von Capture-Go |

Jedes Netz hat die API `forward(x, state) -> (logits, state)` und etwa 100k Parameter, sodass alle Netze ohne
Anpassung gegen alle Aufgaben antreten. Spiele werden per DAgger von einem Skript-Experten gelernt; ihr Score ist
zwischen Zufall (0) und Experte (1) normiert.

## Setup

```
python -m venv .venv
.venv\Scripts\python -m pip install torch --index-url https://download.pytorch.org/whl/cpu
.venv\Scripts\python -m pip install numpy matplotlib pillow pandas pytest
```

## Benutzung

```
# Tests
.venv\Scripts\python -m pytest -q tests

# Benchmark (resumable, Ergebnisse in results/runs.jsonl; ~0.3 GB RAM je Worker)
.venv\Scripts\python -m netresearch.bench --models all --tasks all --seeds 0 --updates 1500 --workers 6
.venv\Scripts\python -m netresearch.bench --models gru hier_s --tasks cycle_mem --seeds 0 1 2

# Multi-Task: ein Modell lernt alle Tasks gleichzeitig (results/multitask.jsonl; ~1 GB RAM je Worker)
.venv\Scripts\python -m netresearch.bench --multitask --models layer_s hier_s cnn --workers 3

# Report -> results/report.md + results/heatmap.png
.venv\Scripts\python -m netresearch.report

# GUI: trainierte Modelle live nebeneinander beobachten (braucht results/checkpoints aus einem Bench-Lauf)
.venv\Scripts\python -m netresearch.gui
```

## Struktur

| Pfad | Inhalt |
|---|---|
| `netresearch/spec.py` | einheitliche Schnittstelle, Ausgabebereiche |
| `netresearch/tasks/` | Patterns, Bilder, Text, Spiele (mit Skript-Experten) |
| `netresearch/models/` | Baselines, Bus-Netze, Layer- und Hierarchie-Gitter, Parameter-Matching |
| `netresearch/train.py` | Training (überwacht, DAgger), Einzel- und Multi-Task, Lernkurven |
| `netresearch/analysis.py` | Gradienten-Analyse für geteilte Module und zwischen Tasks |
| `netresearch/bench.py`, `report.py`, `gui.py` | Benchmark, Report, Beobachtungs-GUI |
| `results/phase1/`, `results/phase2/` | archivierte Ergebnisse früherer Phasen |

## Erweitern

* **Neues Modell:** Eine Klasse mit `init_state(B)` und `forward(x, state) -> (logits[B,64], state)` anlegen
  (siehe `netresearch/models/basic.py`) und in `MODELS`/`MODEL_ORDER` in `netresearch/models/__init__.py`
  eintragen. Ein Konstruktor mit `width`-Argument genügt, das Parameter-Matching geschieht automatisch.
* **Neuer Task:** `SupervisedTask.sample()` beziehungsweise ein `Game` mit `reset/step/render/expert`
  implementieren und in `netresearch/tasks/registry.py` registrieren.

## Daten

* `data/alice.txt`: „Alice's Adventures in Wonderland“, Project Gutenberg (gemeinfrei).
* `data/digits.npz` wird beim ersten Start aus den Windows-System-Fonts erzeugt. Test-Fonts sind Georgia,
  Trebuchet, Constantia und Segoe Print.
