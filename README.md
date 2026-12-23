# Jarvis

**English summary.** Jarvis is a self-hosted AI platform that I have been building and running in my own home since July 2026. Two LLM servers run on an AMD Strix Halo machine: one serves a voice assistant in five rooms, the other a tool-using agent that has no direct access to the internet or the infrastructure. Every action the agent takes goes through a separate policy service that enforces typed operations and risk classes, creates a restore point before writes and logs every decision. The three-node Proxmox cluster is managed with Ansible and documented in 100 architecture decision records. This repository is a sanitized excerpt; apart from this summary, it is in German.

- 3,185 commits over 130 active days, an estimated 680–930 hours of work
- Policy service for the agent: 57 typed operations and 34 test cases against the running service (30 attacks, 4 positive controls), [code excerpt with tests](examples/agent-grenze/)
- Models are chosen with my own evals rather than public benchmarks; the same model ran 2.3× faster after switching the inference engine from llama.cpp to gufo ([benchmarks](docs/benchmarks.md))

---

Jarvis ist eine KI-Plattform, die ich seit Juli 2026 für mein eigenes Haus baue und betreibe. Modelle, Agent und Dienste laufen auf einem eigenen Proxmox-Cluster mit drei Knoten. Nur die Spracherkennung nutzt im Alltag einen Cloud-Dienst; die lokale Erkennung mit whisper steht als Ersatz bereit. Das Produktiv-Repo ist privat. Dieses Repo zeigt einen bereinigten Auszug: die Architektur, zehn Entscheidungen als ADR, die Kontrollinstanz des Agenten, Evals, Benchmarks und Konfig-Beispiele.

Die Zahlen haben den Stand vom 23.12.2026. Bis auf die geschätzte Arbeitszeit stammt jede aus einer Messung oder einer Zählung im Produktiv-Repo.

## Was Jarvis tut

Ein Sprachassistent antwortet in fünf Räumen. Feste Sätze erkennt Home Assistant ohne Modell; nur was keinem Satz entspricht, geht an ein lokales LLM.

Ein Agent auf Basis von OpenClaw arbeitet Aufträge ab, zum Beispiel Recherchen, einen täglichen Fachbericht aus Feeds oder Änderungen an der Konfiguration von Proxmox-Gästen. Er hat weder Internetzugang noch direkten Zugriff auf die Infrastruktur.

Jede Aktion des Agenten mit Außenwirkung läuft über eine eigene Kontrollinstanz, die Agent-Grenze. Sie kennt nur fest definierte Operationen mit Gefahrenklassen, legt vor schreibenden Operationen einen Wiederherstellungspunkt an und schreibt jede Entscheidung in ein Audit-Log.

Dazu kommen Monitoring, Backup, Patchen mit Snapshot und eine Dokumentation, die aus den Configs der Gäste erzeugt wird.

## Umfang

| Größe | Wert |
|---|---|
| Zeitraum | 12.07.–23.12.2026, Commits an 130 von 165 Tagen |
| Arbeitszeit (Schätzung) | 680–930 Stunden, Methode unten |
| Commits | 3.185 |
| Infrastruktur als Code | 68 Ansible-Rollen, 68 Playbooks, rund 20 Gäste auf 3 Proxmox-Knoten |
| Entscheidungen | 100 ADRs |
| Tests | 132 Testprogramme im pre-commit-Check, 35 Verifikations-Playbooks gegen den echten Cluster, 42 Testdateien für Alarmregeln |
| Dokumentierte Fehlerfälle | 143, jeder mit Datum und Messwert |
| Agent-Grenze | 57 Operationen, ein Testskript mit 30 Angriffen und 4 Gegenproben |

Die Arbeitszeit ist nicht erfasst. Ich habe sie aus den Zeitstempeln der Commits geschätzt, indem ich Commits mit kleinem Abstand zu Sitzungen zusammengefasst und jeder Sitzung einen Vorlauf gegeben habe. Mit einer Sitzungsgrenze von einer Stunde und 30 Minuten Vorlauf ergeben sich 679 Stunden, mit zwei Stunden und 30 Minuten 807 Stunden, mit zwei Stunden und 60 Minuten 929 Stunden. Darin steckt auch Zeit, in der der Coding-Agent gearbeitet hat und ich geprüft oder entschieden habe. Hardware, Verkabelung und Planung ohne Commit fehlen.

## Architektur

```mermaid
flowchart LR
  subgraph Haus
    SAT["Voice-Satelliten<br/>(5 Räume)"]
    HA["Home Assistant<br/>Sätze zuerst, LLM bei Nichttreffer"]
  end

  subgraph KI["KI-Knoten (Strix Halo, 128 GB unified)"]
    SPR[("Sprachserver<br/>llama.cpp, Gemma 4 26B-A4B")]
    AGS[("Agentenserver<br/>gufo, Qwen4 35B-A3B")]
    STT["STT whisper (Ersatz) / TTS"]
  end

  subgraph Agent["Agent-Zone (kein Internet)"]
    OC["OpenClaw<br/>Agent-Profile je Aufgabe"]
  end

  TR["Tracing-Container<br/>LiteLLM · Langfuse"]
  GR["Agent-Grenze<br/>Operationen · Klassen · Wiederherstellungspunkte · Audit"]
  MCP["MCP-Container<br/>Git lesen · Suche · PVE lesen · Grafana lesen<br/>je ein Filter, mTLS"]
  PX["Egress-Proxy<br/>Allowlist je Gast"]
  ZIEL(("Proxmox-API · HA · Git · Web"))

  SAT --> HA --> SPR
  HA --> STT
  OC -->|Fachbericht, Textaufträge| TR --> AGS
  OC --> AGS
  OC --> GR --> ZIEL
  OC --> MCP --> PX --> ZIEL
  HA -. "Agent pausiert, solange jemand spricht" .-> AGS
```

Der Cluster besteht aus drei Proxmox-Knoten und einem eigenen Home-Assistant-Host. Dienststrecken zwischen Hosts laufen über TLS mit gepinntem Zertifikat. Dienste ohne eigene Authentifizierung (STT, TTS, Logs, MCP) stehen zusätzlich hinter mTLS. Nur der Backup-Transport zur NAS läuft über SMB ohne TLS.

## Komponenten

| Komponente | Aufbau | Stand |
|---|---|---|
| Lokale Modelle | Zwei Server teilen sich die iGPU. Der Sprachserver (llama.cpp) bedient Home Assistant, der Agentenserver (gufo) den Agenten. Dazu kommen an beiden wenige interne Dienste. Beide Server bleiben dauerhaft geladen. | läuft; [ADR-068](docs/adr/068-zwei-modellserver.md) |
| Routing | Home Assistant prüft zuerst feste Sätze. Erst ein Nichttreffer geht an das LLM. | läuft; [ADR-034](docs/adr/034-routing-inversion.md) |
| LiteLLM-Gateway | LiteLLM steht vor dem Agentenserver und leitet Anfragen nur weiter. Budgets, Filter und eigene Schlüssel sind bewusst abgeschaltet, damit neben der Agent-Grenze keine zweite Regelschicht entsteht. | läuft für den Fachbericht und meine Aufträge an den Agenten |
| Langfuse | Langfuse zeichnet die Anfragen über LiteLLM per OTel auf. Es läuft selbst gehostet als Docker-Compose-Stapel in einem LXC-Container. | läuft |
| Agent mit Kontrollinstanz | OpenClaw hat keinen Internetzugang. Jede Aktion geht als Operation an die Agent-Grenze. Dort gibt es 57 Operationen in vier Klassen; für 24 Paare aus Operation und Ziel gilt die Ausnahme "ohne Rückfrage, aber mit Wiederherstellungspunkt". | läuft; [docs/agent-grenze.md](docs/agent-grenze.md) |
| MCP-Server | Vier fremde MCP-Server (GitHub lesen, SearXNG, Proxmox lesen, Grafana lesen) laufen in einem eigenen Container. Vor jedem sitzt ein eigener Filter, der Methoden, Tools und Argumente auf eine Allowlist begrenzt. | läuft; [ADR-060](docs/adr/060-mcp-server-hinter-filter.md) |
| Kubernetes (Talos) | Von Oktober bis Dezember 2026 liefen LiteLLM und Langfuse in einem Ein-Knoten-Cluster mit Talos und Argo CD. Am 22.12. habe ich ihn abgebaut, weil ein größeres Modell den Speicher brauchte. | abgebaut; [ADR-081](docs/adr/081-talos-lab.md) |
| 3D-Druck | Jarvis erzeugt Druckteile aus parametrischen Vorlagen. Ein Geometrie-Prüfer und ein Vorschaubild sichern jeden Entwurf ab. Ein Druck startet nur nach meiner ausdrücklichen Freigabe. | gebaut und ausgeschaltet, der Drucker ist noch nicht geliefert; [ADR-098](docs/adr/098-3d-druck-kette.md) |
| Monitoring | Prometheus, Alertmanager, Grafana und Loki überwachen den Cluster mit 119 Alarmregeln. Ein zweiter Host meldet, wenn die Überwachung selbst schweigt. | läuft |
| Backup | vzdump sichert täglich. Ein Transport kopiert die Stände mit sha256-Prüfung auf die NAS, und ein Spiegel liegt auf einem zweiten Knoten. Modelle sind bewusst ausgeschlossen, weil sie sich über gepinnte Downloads wiederherstellen lassen. | läuft |

## Code-Auszug: Agent-Grenze

[`examples/agent-grenze/klassen.py`](examples/agent-grenze/klassen.py) zeigt, wie die Grenze entscheidet, ob ein Aufruf ohne Rückfrage, mit Rückfrage oder gar nicht ausgeführt wird. Der Code ist aus dem Dienst herausgezogen. Die Logik ist die des Originals, Kommentare und Fehlermeldungen sind sinngemäß gekürzt.

```python
def klasse_fuer(ops, overrides, op, kanon_target):
    klasse = overrides.get((op, kanon_target))
    if klasse is not None:
        return klasse, QUELLE_OVERRIDE
    klasse = ops.get(op)
    if klasse is None:
        return None, None          # unbekannte Operation: abweisen
    return klasse, QUELLE_OP_DEFAULT
```

Der größere Teil steckt in `overrides_laden`. Die Funktion prüft beim Start mit 16 Bedingungen, ob die Policy gültig ist, und weist sie sonst ganz ab, statt sie halb zu laden. Ein Override darf zum Beispiel kein gesperrtes Ziel freischalten und keine verweigerte Operation aufweichen.

[`test_klassen.py`](examples/agent-grenze/test_klassen.py) prüft jede dieser Bedingungen mit einem Fall, der genau an ihr scheitern muss; dafür vergleicht der Test die Fehlermeldung (26 Tests, `python3 -m unittest -v test_klassen.py`). Zur Gegenprobe habe ich jede der 16 Bedingungen einzeln aus dem Code entfernt, und jedes Mal ist ein Test rot geworden. Die Tests laufen in der CI dieses Repos. Im Produktiv-Repo wird zusätzlich die laufende Grenze mit einem Testskript angegriffen.

## Wie ich Entscheidungen treffe

- Jede Entscheidung bekommt ein ADR mit Kontext, Preis, verworfenen Alternativen und einem Weg zurück, falls sie sich als falsch erweist. Nachträge werden angehängt, nichts wird umgeschrieben. Zehn der 100 ADRs stehen hier gekürzt und mit späteren Messungen in [docs/adr/](docs/adr/README.md).
- Die Sorgfalt richtet sich nach dem Risiko. Umkehrbares entscheide ich schnell und nenne es im Bericht. Für Netzgrenze, Backup, Secrets, Alarme und alles, was Daten löscht, prüft zusätzlich ein unabhängiger Review-Agent, und der Fehlerfall wird einmal absichtlich herbeigeführt ([ADR-094](docs/adr/094-sorgfalt-nach-risiko.md), [ADR-037](docs/adr/037-gruen-ueber-der-leeren-menge.md)).
- Modelle wähle ich an eigenen Testsets aus. Das wichtigste Kriterium ist die falsche Zusage, also ein "erledigt" ohne Werkzeugaufruf; Geschwindigkeit kommt danach ([docs/evals.md](docs/evals.md)). Jede Messung hat einen vorab geschriebenen Plan und eine Kontrollgröße ([docs/benchmarks.md](docs/benchmarks.md)).

## Was ich dabei gelernt habe

- Ein Agent braucht eine Grenze außerhalb des Prompts. Die Agent-Grenze läuft in einem eigenen Container, kennt nur 57 fest definierte Operationen und weist alles andere ab. Der Agent kann diese Liste nicht ändern.
- Ein Wiederherstellungspunkt ist praktikabler als eine Rückfrage bei jeder Aktion. Für 24 fest definierte Paare aus Operation und Ziel darf der Agent ohne Rückfrage schreiben, weil die Grenze vorher einen Snapshot oder Git-Stand anlegt.
- Getrennte Modellserver lösen den Konflikt um die Slots, aber nicht den um die Speicherbandbreite. Liest der Agent 12.000 Token ein, braucht eine Sprachantwort auf einem gemeinsamen Server 63,5 s statt 1,28 s. Deshalb gibt es zwei Server, und der Agent pausiert, solange jemand spricht.
- Ein Wechsel der Engine brachte mehr als die letzten Modellwechsel. Dieselbe Modelldatei erzeugt auf gufo 111 Token/s und auf llama.cpp 48,5, bei gleichem Ergebnis im Testset. Beim nächsten Kandidaten lag die Grenze beim Speicher: vLLM las viermal so schnell ein wie llama.cpp, beschrieb aber ein Testbild falsch.
- Kubernetes habe ich als Lernfläche betrieben und abgebaut, als der Speicher für ein Modell gebraucht wurde. LiteLLM und Langfuse laufen seitdem als Compose-Stapel mit denselben Images weiter.

## Arbeitsweise mit Claude Code

Ich habe das System fast vollständig mit Claude Code gebaut und betreibe es damit; 3.000 der 3.185 Commits tragen Claude als Co-Autor. Ich lege fest, was gebaut wird, prüfe die Ergebnisse und entscheide, was ausgerollt wird. Die Regeln für den Agenten stehen im Repo:

- Ausgerollt wird nur über einen Wrapper aus `main`. Er sperrt parallele Läufe, prüft die Herkunft des Checkouts und wertet den RECAP aus.
- Ein pre-commit-Check fährt ansible-lint, ruff, die Testprogramme und eine Prüfung, dass kein Task ein Secret ausgeben kann. Er schlägt nur bei neuen Befunden an; der Altbestand ist eingefroren und darf nur sinken.
- Hooks sperren Werkzeugaufrufe gegen Secrets und Force-Push. Eine Absage wird gemeldet und nicht umgangen.

## Bekannte Lücken

- Es gibt einen Betreiber und keinen zweiten menschlichen Reviewer. Reviews kommen vom Coding-Agenten und von den automatischen Prüfungen.
- Es gibt keinen zweiten Prometheus. Fällt der Monitoring-Container aus, meldet das nur eine einfache Überwachung auf dem Control-Node.
- Ein Restore aus der Backup-Kette nach einem echten Verlust ist nicht belegt. Belegt sind Restore-Proben in Wegwerf-Gäste.
- Prompt-Injektion über die Antwort des Recherche-Modells ist eingegrenzt, aber nicht ausgeschlossen. Die Antwort landet wieder als Text im Kontext des schreibenden Agenten.
- Die 3D-Druck-Kette hat noch keinen echten Druck hinter sich.

## Begriffe

| Begriff in diesem Repo | Gängiger Begriff |
|---|---|
| Agent-Grenze | Policy Enforcement Point für den Agenten |
| Operation (kurz Op, im Code `op`) | typisierte Aktion mit festem Ziel, vergleichbar einem API-Endpunkt |
| Wiederherstellungspunkt | Restore Point (Snapshot oder Git-Stand) |
| `selbsttaetig` | ohne Rückfrage, aber nur mit vorherigem Restore Point |
| Verifikations-Playbook | Ansible-Playbook, das Erfolgs- und Fehlerfall am echten System prüft |

## Inhalt

```
README.md
LICENSE         MIT
docs/
  adr/            zehn ADRs, gekürzt
  agent-grenze.md Kontrollinstanz des Agenten
  evals.md        Testsets für Modellwahl und Agent-Abnahme
  benchmarks.md   Messungen mit Kontrollgröße
examples/
  agent-grenze/   Klassenauflösung der Agent-Grenze mit Unit-Tests
  kubernetes/     Argo CD, LiteLLM, NetworkPolicies, Langfuse-Helm-Werte (Stand vor dem Abbau)
  compose/        Docker Compose mit Digest-Pins
  ansible/        Agent-Matrix (Auszug), mTLS-Terminator, Patch-Ablauf
```

Alle Beispiele tragen Platzhalter (`<...>`) statt Adressen, Hostnamen und Secrets.
