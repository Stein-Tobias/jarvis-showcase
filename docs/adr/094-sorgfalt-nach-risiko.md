# ADR-094 — Sorgfalt nach Risiko statt überall die volle Strenge

**Datum:** 10.12.2026
**Status:** umgestellt.

## Kontext

Die Regeln für den Coding-Agenten stammten aus August bis Oktober 2026, als das System strenger gefahren wurde. Drei davon bremsten die Arbeit:

- "Bei Blockern stoppen und fragen" und "Drift melden, der Betreiber entscheidet".
- "Jede Prüfung mindestens einmal im Fehlerfall erzwingen", ohne Abstufung.
- Jede schreibende Teilaufgabe brauchte einen eigenen Builder-Agenten und einen unabhängigen Prüfer-Agenten.

Der Anlass am selben Tag waren mehrere Bau- und Prüfrunden über Stunden für eine Wortliste.

## Entscheidung

1. **Umkehrbares entscheidet der Agent selbst** und nennt es im Bericht. Vorher fragt er nur bei Unumkehrbarem, bei einem vollen Ansible-Lauf ohne `--tags`, bei allem, was andere Bewohner im Alltag merken, bei allem, was festlegt, was das System sehen, speichern oder nach außen geben darf, und bei Richtungsentscheidungen mit mehr als einer vertretbaren Antwort.
2. **Die Testtiefe richtet sich nach dem Risiko.** Zur strengen Klasse gehören Netzgrenze und Firewall, Backup und Wiederherstellung, Secrets, Alarme und Monitoring-Checks sowie alles, was Daten löscht oder einen Gast zerstört. Dort prüft ein unabhängiger Review-Agent, der Fehlerfall wird einmal herbeigeführt, und die Wirkung wird am Zustand nachgelesen. Sonst genügt ein kurzer Funktionstest an vorher festgelegten Zielfällen.
3. **Kleine Änderungen gehen direkt auf `main`**, der pre-commit-Check bleibt. Builder und Prüfer kommen nur bei größeren Umbauten und in der strengen Klasse zum Einsatz.
4. **Höchstens zwei Bau-Prüf-Runden zur selben Sache.** Danach gilt der beste geprüfte Stand, oder der Agent zeigt mir den Stand.
5. **Drift zwischen Doku und Zustand wird nachgezogen**, wenn klar ist, was stimmt. Ist unklar, was gewollt ist, meldet der Agent die Abweichung.

Unverändert bleiben die Hooks gegen Secrets und Force-Push, der Wrapper für das Ausrollen und der Schreibschutz der Datei mit den im Haushalt vereinbarten Grundregeln.

## Begründung

Der Maßstab für die Klasse ist die Frage, wer den Fehler bemerkt und wie schnell er zurückgenommen ist. Ein falsches Wort in einer Wortliste fällt im Alltag auf und ist in Minuten korrigiert. Eine Firewall-Regel, die still zu viel erlaubt, fällt niemandem auf.

## Preis

- In der leichten Klasse fallen Review-Agent und Negativtest weg, außer bei neuen Sperren, Checks und Alarmen. Fehler, die sie gefangen hätten, zeigen sich dort erst im Alltag. Das ist vertretbar, weil sich Änderungen dieser Klasse in Minuten zurücknehmen lassen.
- Die Zuordnung zu einer Klasse ist ein Urteil, keine Mechanik.

## Folgen

Die Regeldatei für den Agenten schrumpfte von 161 auf 102 Zeilen (17.978 auf 13.081 Zeichen).

## Rücknahme

`git revert` des Umstellungs-Commits.
