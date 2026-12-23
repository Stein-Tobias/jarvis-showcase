# ADR-057 — Die Gefahrenklasse hängt am Paar aus Operation und Ziel; `selbsttaetig` heißt: ohne Rückfrage, aber nur mit vorherigem Wiederherstellungspunkt

**Datum:** 09.09.2026
**Status:** gültig, gebaut.

## Kontext

Bis dahin war die Klasse eine Eigenschaft des Verbs: `git.commit` hatte eine Klasse, gleich wohin. Das genügt, solange jedes Ziel gleich teuer ist. Es genügt nicht mehr, sobald es ein Repo gibt, das dem Agenten gehört, und eines, dessen Inhalt beim nächsten Ansible-Lauf mit Admin-Rechten auf dem Cluster ausgeführt wird.

Die drei Klassen `frei`, `confirm` und `destruktiv-gate` zwangen bei jedem schreibenden Op zur Wahl zwischen einer Rückfrage, die den Op im Alltag unbrauchbar macht, und `frei`, das lesenden Ops vorbehalten ist.

## Entscheidung

- **Die wirksame Klasse ist `override[(op, kanonisches Ziel)]`, sonst `ops[op]`.** Das Ziel wird über eine Alias-Tabelle kanonisiert, ohne Netzabfrage. Ein Override gilt für genau ein Paar.
- **Die Prüfreihenfolge bleibt.** Die Denylist liegt vor der Klassenauflösung. Ein Override kann kein gesperrtes Ziel erreichbar machen.
- **Die vierte Klasse heißt `selbsttaetig`.** Ein Op dieser Klasse läuft ohne Rückfrage, aber die Grenze legt vorher selbst einen Wiederherstellungspunkt an. Sie ermittelt ihn, speichert ihn und führt erst dann aus. Ohne registrierten hinterlegte Wiederherstellungsfunktion oder bei gescheiterter Ermittlung wird abgewiesen, mit eigener Stufe im Audit.
- Die ersten Einträge betreffen `git.commit` und `git.push` gegen das eigene Arbeits-Repo des Agenten. Dieselben Ops gegen jedes andere Ziel und `git.push_force` gegen dieses Ziel behalten ihren Default.

## Begründung

- **Den Wiederherstellungspunkt legt die Grenze an, nicht der Skill.** Für `git.push` liest die Grenze den Stand des Ziel-Refs an der Gegenstelle per `ls-remote`. Ein Remote-Tracking-Ref ohne `fetch` kann beliebig alt sein.
- **Ein Wiederherstellungspunkt zählt erst, wenn er anwendbar ist.** Er enthält den Wert und den Ort, an dem er sich anwenden lässt.
- **Er wird zweimal geschrieben.** Das Audit-Log dient der Rekonstruktion nach einem Vorfall, eine eigene Liste der Wiederherstellungspunkte beantwortet im Betrieb die Frage, wohin es zurückgeht.
- **Credentials erreichen keine Kommandozeile und keine Umgebungsvariable.** Git bekommt den Pfad zur Token-Datei. Ein Token in der Remote-URL landet in `.git/config`, eines in `http.extraHeader` in `/proc`.

## Verworfen

- **Je Ziel ein eigenes Op** (`git.commit_workspace`). Dann stünde die Zielinformation im Op-Namen, und die Denylist für Ziele sähe sie nicht.
- **Den Wiederherstellungspunkt erst nach der Ausführung anlegen.** Er fehlt genau beim Absturz, gegen den er gedacht ist.
- **`git.push` mit `reset --hard` beginnen.** Das würde den Commit verwerfen, den der Push hochladen soll, und danach "nichts zu pushen" melden, also grün über null Commits.

## Konsequenzen

- Beim Laden der Matrix prüft die Grenze die Overrides auf unzulässige Einträge (im [Code-Auszug](../../examples/agent-grenze/klassen.py) sind es 16 Bedingungen). Eine unzulässige Zeile lässt die Grenze nicht starten.
- Die wirksame Klassenkarte steht am Health-Endpunkt der Grenze; jeder Audit-Eintrag führt, aus welcher Tabelle seine Klasse kam.
- Am 23.12.2026 kennt die Matrix 57 Ops und 24 Overrides.

## Messfehler, korrigiert am selben Tag

Erste Fassung: "Das Repo-Token trägt mehr Rechte als nötig (`admin`)." Falsch. Der `permissions`-Block an `GET /repos/{owner}/{repo}` beschreibt die Rolle des Nutzers am Repo, nicht die Grants des Tokens. Nachgemessen an einem Endpunkt, der `administration=read` verlangt: 403. Das Token hat genau die Rechte, die der Op braucht. Wer Token-Rechte wissen will, ruft einen Endpunkt auf, der das Recht verlangt, und liest `X-Accepted-GitHub-Permissions`.
