# ADR-037 — Grün über der leeren Menge: ein Prüflauf muss echte Tasks an echtem Zustand berühren

**Datum:** Juli 2026
**Status:** gültig, Arbeitsregel.

## Kontext

Vier Fälle desselben Musters in einer Sitzung:

1. `ansible-playbook --tags ai_lxc` lief grün mit `changed=0` und führte keinen Task aus. Die Rolle hatte keine Tags, der Filter schnitt alles weg. `ok=1` war Gathering Facts.
2. Ein Recovery-Guard wurde synthetisch gegen fünf Zustände geprüft und traf alle fünf. Geprüft war die Logik gegen meine Annahme über die Ausgabe von `pvesm`, nicht gegen Proxmox.
3. Derselbe Guard wäre am laufenden Gast grün gewesen. Im Normalzustand gibt es nichts wiederherzustellen; der Zweig, auf den es ankommt, wurde nie betreten.
4. Ein Fehler beim Kopieren in pmxcfs lief in jedem synthetischen Test grün und schlug erst am echten Proxmox auf. Er hätte die Recovery genau im Notfall blockiert.

Allen vier Fällen gemeinsam ist, dass der Lauf eine leere Menge prüft und dafür korrekt grün meldet.

## Entscheidung

1. **Ein Prüflauf ist nur ein Beleg, wenn er eine Anzahl größer null echter Tasks an echtem Zielzustand berührt hat.** `failed=0` allein ist kein Ergebnis. Bei `ok=1, changed=0` ist die erste Reaktion Misstrauen.
2. **Den Auslösefall erzwingen, ohne das Produktivobjekt zu riskieren.** Hängt der Mechanismus nicht an einer bestimmten VMID, nehme ich einen Wegwerf-Gast mit gleichem Aufbau auf dem echten System. Im konkreten Fall habe ich einen Gast mit zwei kleinen Platten angelegt, seine Konfiguration entfernt und den Guard laufen lassen. Beide Fehlerzweige wurden ausgelöst; danach habe ich den Gast gelöscht.

Reicht ein Wegwerf-Gast nicht, weil Datenmenge, Last oder spezielle Geräte fehlen, ist ein angekündigtes Wartungsfenster die Alternative, nicht ein synthetischer Test.

## Begründung

Entscheidend ist, wann der Code läuft. Code für den Notfall wird im Alltag nie nebenbei getestet.

## Preis

Der Wegwerf-Gast kostete Minuten und fand einen Fehler, der die Recovery vollständig blockiert hätte.

## Folgen

- Daraus entstand die Regel: für jede neue Sperre, jeden Check und jeden Alarm wird der Fehlerfall einmal erzwungen, und der Mechanismus muss ihn melden.
- Daraus entstand ein Katalog von 24 Mustern, in denen eine Prüfung grün meldet, ohne etwas geprüft zu haben (leere Menge, immer-wahres Prädikat, Abbruch vor dem Urteil, Fehlschlag aus dem falschen Grund, ...). Siehe [evals.md](../evals.md).
- Tags an `include_tasks` wirken nur auf die Include-Zeile. Jedes getaggte Include bekommt `apply:`; geprüft wird mit `--list-tasks`.
