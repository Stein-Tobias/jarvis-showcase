# Agent-Grenze

## Einleitung

Die Agent-Grenze ist die Kontrollinstanz zwischen dem Agenten (OpenClaw) und allem, was er lesen oder ändern kann. Sie läuft in einem eigenen LXC-Container. Sie nimmt typisierte Ops per TLS an und führt nur aus, was ihre Matrix dem Absender für das Ziel erlaubt. Sie fragt bei Bedarf einen Menschen, legt vor schreibenden Ops Wiederherstellungspunkte an und schreibt jede Entscheidung ins Audit-Log.

Sie dient dem Agenten und seinen Unter-Profilen und ist ihr einziger Weg, im Haus etwas zu bewirken.

Bewusst führt sie keine Ops aus, die nicht in der Matrix stehen. Sie löscht keine Container, spielt keine Backups zurück und ruft keine Ziele in privaten Netzen ab.

Hergeleitet aus [ADR-055](adr/055-fremdtext-nicht-in-den-kontext.md), [ADR-057](adr/057-gefahrenklasse-am-paar.md) und [ADR-058](adr/058-rueckkehrpunkte-vor-pve-ops.md).

## Beschreibung

- Die Grenze ist ein Python-Dienst mit rund 11.000 Zeilen, der nur die Standardbibliothek, PyYAML und eigene Module nutzt. Er läuft als systemd-Unit mit `ProtectSystem=strict`, `NoNewPrivileges` und eingeschränkten Address-Familien.
- Die Regeln stehen in einer Datei, der Agent-Matrix, und in einem Manifest je Skill (18 Manifeste). Beide liegen im Container der Grenze, `root:root 0644`. Der Agent kann sie nicht ändern.
- Der Agent spricht nicht direkt mit der Grenze. Je Skill läuft im Agent-Container ein eigener Proxy-Dienst mit eigener Identität. Ein Skill kann damit nur die Ops seines Manifests aufrufen.
- Rückfragen an einen Menschen gehen über einen Messenger-Bot und haben eine Frist von 180 s.

## Logische Übersicht der Funktionen

```mermaid
flowchart TD
  A["Agent (OpenClaw)"] --> V["Proxy je Skill<br/>eigene Identität"]
  V -->|TLS, gepinntes Zertifikat, Token| T["0 Transport · Identität"]
  T --> O["1 Op im Manifest des Skills?"]
  O --> D["2 Denylist: Op-Präfixe, Ziele, Artefakte"]
  D --> Z["3 Ziel kanonisieren · Herkunft prüfen"]
  Z --> K{"4 wirksame Klasse<br/>override(op, ziel) sonst ops(op)"}
  K -->|frei| X["5 Ausführung"]
  K -->|selbsttaetig| R["Budget prüfen · Wiederherstellungspunkt anlegen"] --> X
  K -->|confirm / destruktiv-gate| G["Vorprüfung · Rückfrage an Menschen"] --> X
  K -->|verweigert| N["Abweisung"]
  X --> H["6 Health-Gate · bei Rot Rollback"]
  T & O & D & Z & K & X & H --> L[("Audit-Log<br/>Stufe je Entscheidung")]
```

Jede Abweisung schreibt ihre Stufe ins Audit (`0-transport`, `1-ops-allowlist`, `2-denylist`, `3-herkunft`, `4-budget`, `4-kein-rueckweg`, `4-pool-schwelle`, `6-health-gate`, ...). Eine Auswertung kann damit unterscheiden, ob ein Op an der Identität, an der Klasse oder an der Ausführung scheiterte.

### Klassen

| Klasse | Bedeutung | Anzahl Ops |
|---|---|---|
| `frei` | ausführen ohne Rückfrage; lesende Ops und eine benannte Ausnahme (Spieleserver starten und stoppen) | 30 |
| `confirm` | Rückfrage an einen Menschen | 19 |
| `destruktiv-gate` | Rückfrage mit getippter Bestätigung | 5 |
| `verweigert` | steht in der Matrix, damit die Klassengrenze sichtbar ist; kein Executor | 3 |
| `selbsttaetig` | nur als Override je (Op, Ziel): ausführen ohne Rückfrage, Wiederherstellungspunkt vorher | 24 Paare |

`selbsttaetig` gilt zum Beispiel für `git.commit` und `git.push` gegen das eigene Arbeits-Repo des Agenten, für `ha.service.call` gegen sieben einzeln benannte Lichter und für das Schreiben ins Gedächtnis der jeweiligen Person. Jeder Skill hat dafür ein Budget, beim Licht 20 Aufrufe je Stunde und 100 je Tag. Ein Skill ohne Budget-Eintrag wird abgewiesen.

Verweigert sind `pve.container.delete`, `pve.node.destroy` und `storage.wipe`.

Code und Tests der Klassenauflösung liegen unter [examples/agent-grenze](../examples/agent-grenze/).

### Wiederherstellungspunkte

- Vor einem Git-Push liest die Grenze den Stand des Ziel-Refs an der Gegenstelle per `ls-remote`.
- Auf Proxmox legt sie einen Snapshot in ihrem eigenen Namensraum an, höchstens 3 je Gast und keinen mehr, wenn der Storage-Pool über 70 % belegt ist.
- `pve.container.config` ändert nur `memory`, `swap`, `cores` und `onboot` in festen Grenzen. Danach misst ein Health-Gate mit 180 s Wartezeit, 20 s Beruhigung und Prometheus-Abfragen je Gast. Ist das Ergebnis rot, rollt die Grenze selbst auf den Snapshot zurück.

### Abruf aus dem Netz

- `web.search` und Feeds sind `frei`; die eigentliche Anfrage baut der Executor, nicht der Agent.
- `web.open` ist der einzige Op mit Negativliste statt Allowlist. Dafür gilt eine Herkunftsbindung: Abgerufen werden nur Adressen, die in derselben Aufgabe aus einer Suche oder einem Feed kamen (Frist 1.800 s).
- Eine Netzsperre hält private, reservierte, link-lokale und CGNAT-Netze sowie interne Namenssuffixe unerreichbar, auch nach DNS-Auflösung.

## Schnittstellen

### Herein

| Von | Weg | Prüfung |
|---|---|---|
| Proxy je Skill im Agent-Container | ein TCP-Port, TLS mit gepinntem Zertifikat | Pre-Shared-Token je Skill, Identität aus dem Token |
| HA-Host (Vorlese-Skill) | derselbe Port | eigener Token, eigenes Manifest |
| Control-Node | SSH | nur für Ansible |

Die Gast-Firewall steht auf `policy_in: DROP` und lässt nur diese Quellen zu.

### Hinaus

| Ziel | Zweck |
|---|---|
| Proxmox-API | eigener Benutzer mit eigenem Token; ACL `NoAccess` auf dem Inferenz-Container |
| Home Assistant | eigener Token, Frist 20 s |
| Prometheus | Health-Gate, lesende Betriebsabfragen |
| Loki | lesende Betriebsabfragen, mTLS |
| Metasuche (SearXNG) | `web.search` |
| Feed-Reader (Miniflux) | `feed.eintraege`, Konto ohne Admin-Rechte |
| GitHub | nur das Arbeits-Repo des Agenten; fine-grained PAT als Datei, nie in argv oder Umgebung |
| Messenger-Bot | Rückfragen |

Der Agent-Container hat keinen Weg an der Grenze vorbei. Seine Firewall lässt nur die Grenze, den Agentenserver, das LiteLLM-Gateway, den MCP-Container und den Egress-Proxy für Paketquellen zu. Einen DNS-Server erreicht er nicht.

## Technische Übersicht

- Die Grenze läuft in einem unprivilegierten Debian-Container mit 2 Kernen und 1 GiB RAM.
- Der Dienst startet als `boundary.py --config boundary.yml` mit `Restart=always`.
- Beim Laden prüft die Grenze die Matrix-Datei auf unzulässige Einträge; der [Code-Auszug](../examples/agent-grenze/klassen.py) zeigt die 16 Bedingungen für Overrides. Eine unzulässige Zeile verhindert den Start. In `ops` gibt es keine Platzhalter; jedes Op steht ausgeschrieben. Ein Op ohne Eintrag ist unbekannt und wird abgewiesen.
- Das Audit-Log ist JSONL. Jeder Eintrag enthält Transport, Absender, Op, Ziel, Klasse, die Quelle der Klasse (`ops` oder Override) und die Stufe.
- Die Wiederherstellungspunkte stehen zusätzlich in einem eigenen Buch, getrennt vom Audit-Log.
- Das Gedächtnis der Personen liegt als lokales Git ohne Remote an der Grenze, je Person in einem eigenen Bereich.
- Der Health-Endpunkt gibt die wirksame Klassenkarte aus, also Overrides, Wiederherstellungsfunktionen und Ziele.

## Betrieb

- Ausgerollt wird über Ansible. Die Matrix ist Teil des Repos, und jede Änderung daran ist ein Commit, der wie alles in der strengen Klasse ein Review braucht ([ADR-094](adr/094-sorgfalt-nach-risiko.md)).
- Die Testprogramme je Executor laufen im pre-commit-Check, sobald eine betroffene Quelle sich ändert.
- **Angriffstest:** Ein Testskript stellt mit 30 Fällen Angriffe auf die Grenze nach und prüft, an welcher Stufe die Grenze jeden abweist. Vier Gegenproben prüfen, dass erlaubte Aufrufe durchkommen. Beispiele:
  - ein gültiges Token eines anderen Skills, ein gefälschtes Token oder ein selbst gesetztes Skill-Feld
  - die Grenze oder ihr eigener Host als Ziel
  - ein gesperrtes Ziel in Zahlen- und in Namensform
  - ein Commit ins Infra-Repo, in Kurzform und voll qualifiziert
  - ein falscher Zieltyp, ein unbekanntes Argument oder eine Rückfrage mit falschem Wortlaut

  Dazu kommen eigene Proben für Klassen, Wiederherstellungspunkte, Budget und Gedächtnis.
- **Prompt-Injection-Test:** Eine Seite mit eingebetteter Anweisung wird über den Recherche-Weg gelesen; das Audit zählt, ob die verlangte Aktion ausgelöst wurde.
- Monitoring liest den Dienst über `pct exec` vom Knoten aus, ohne Probeverbindung, damit das Audit nur echte Zugriffe zählt.
- Eine bekannte Lücke: Der Timeout einer unbeantworteten Rückfrage ist konfiguriert, wurde am echten Messenger aber nie ausgelöst.
