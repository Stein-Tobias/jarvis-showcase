# ADR-081 — Talos-Lab: Kubernetes als Versuchsfläche, GitOps über Argo CD

**Datum:** 13.10.2026, Nachträge bis 22.12.2026
**Status:** von Oktober bis Dezember in Betrieb, am 22.12.2026 abgebaut. LiteLLM und Langfuse laufen seitdem als Docker-Compose-Stapel in einem LXC-Container weiter (Nachtrag unten).

## Kontext

Für Dienste, die als Container-Stapel kommen (LLM-Gateway, Tracing), fehlte eine Fläche, die sich deklarativ aufbauen und wieder abreißen lässt, ohne die Hausdienste anzufassen. Das Haus läuft auf Proxmox-Gästen; das Lab ist kein Teil des Sprachpfads.

## Entscheidung

1. **Eine VM mit einem Knoten:** Sie läuft auf dem KI-Knoten mit Talos v1.14.2, Kubernetes v1.37.1 und fest zugewiesenen 24 GiB RAM.
2. **Knotenkonfiguration reproduzierbar aus Repo und Vault:** Ein Patch und der `talosctl gen config`-Aufruf stehen in den Rollen-Defaults, die Secrets im Vault. Abgeleitete Dateien stehen nicht im Repo. Ein Ansible-Tag vergleicht byte-genau mit der laufenden Konfiguration.
3. **Netz:** Flannel setzt NetworkPolicies durch, im Namespace gilt default-deny. Sie sind die innere Sperre, die Gast-Firewall der VM die äußere. Ausgehender Verkehr läuft nur über den Egress-Proxy.
4. **GitOps über Argo CD v3.5:** Argo verwaltet sich selbst aus Git (automated, selfHeal; prune ist für Argo selbst aus und für die Apps an). Das Repo-Secret steht nicht in Git.
5. **Die VM geht früh:** bei Speichermangel stoppt der Speicher-Watchdog sie vor allen Modellservern, hart per `qm stop`.

## Nachtrag 14.10. — LiteLLM als Gateway, nur im Lab

Für den Produktivbetrieb hatte ich LiteLLM im September abgelehnt, weil es einen weiteren Dienst zum Pinnen bedeutet und weil im März 2026 kompromittierte PyPI-Versionen erschienen waren. Für das Lab habe ich eine Ausnahme gemacht und jeden Grund einzeln beantwortet:

1. Im Lab ist der zusätzliche Dienst der Zweck.
2. Ich nutze das offizielle Image, per Digest gepinnt, und keine Version aus dem Vorfall.
3. Der dritte Grund, llama-swap als eigener OpenAI-Eingang, war mit ADR-068 entfallen.

**Grenzen:** LiteLLM leitet Anfragen nur weiter. Budgets, Filter und eigene Schlüssel sind bewusst abgeschaltet, damit neben der Agent-Grenze keine zweite Regelschicht entsteht. `master_key` ist derselbe Schlüssel wie am Agentenserver; wer hier durchkommt, käme auch direkt durch. Die Gesundheitsprüfungen sind aus, weil sie eigene Anfragen an das Modell schicken und die Zählung verfälschen würden.

## Nachtrag 14.10. — Langfuse

- **ClickHouse läuft außerhalb des Charts** als eine Replik ohne Keeper. Der Chart verlangt sonst einen Operator (alpha) und einen KeeperCluster auch für eine Replik.
- **Kein Secret entsteht beim Rendern.** Argo rendert ohne `lookup`; jeder vom Chart erzeugte Zufallswert würde sich bei jedem Sync ändern. Alle Secrets legt Ansible aus dem Vault an.
- **Gepinnt ist, was tatsächlich läuft.** Der Unter-Chart rendert SeaweedFS 4.23, obwohl die Langfuse-Werte 3.95 nennen.
- **Speicher:** Die Daten liegen auf einer zweiten virtuellen Platte. Der Local Path Provisioner läuft in einem eigenen Namespace mit `privileged`; `lab` und `argocd` bleiben `restricted`.
- **Zählregel statt Vertrauen:** Zwischen TLS-Terminator und Agentenserver schreibt ein haproxy je Anfrage eine Zeile mit Absender (PROXY-Protokoll), ohne Köpfe und Inhalte. Langfuse-Traces werden gegen die Anfragen mit Absender "Lab" gezählt. Läufe vor dem ersten Logeintrag gelten als nicht erhoben.

## Was das nicht ist

Das Lab war kein HA-Cluster, kein Ersatz für die Proxmox-Gäste und kein Teil des Sprachpfads. Ein Dienst, den das Haus braucht, gehörte nicht allein ins Lab.

## Preis

- Der Cluster hatte einen Knoten. Fiel die VM aus, fiel alles darin aus.
- Die Lab-VM hatte kein Backup, keine Admission Policy und kein Monitoring der Pods.
- Langfuse speichert Inhalte der getracten Läufe ohne Löschfrist. Getract werden deshalb nur der Fachbericht und die Textaufträge des Betreibers, nicht die anderer Haushaltsmitglieder.
- Beim Aufbau traten fünf Fallstricke auf, einige davon nur einmal beobachtet. Beispiel: eine NetworkPolicy greift für einen neuen Pod erst nach einem kurzen Startfenster; Negativtests warten deshalb.

## Nachtrag 22.12. — Abbau

Der nächste Agent-Kandidat, ein 95B-MoE-Modell, passte nicht mit genug Abstand zum Speicher-Watchdog auf den KI-Knoten. Die Lab-VM belegte dort 24 GiB fest, trug aber nur noch LiteLLM und Langfuse, die zusammen rund 4,6 GB brauchten. Ich habe sie deshalb abgebaut und die beiden Dienste in einen unprivilegierten LXC-Container auf einem anderen Knoten verlegt, als Docker-Compose-Stapel mit denselben Images per Digest. Argo CD und Kubernetes entfallen.

- Die Adresse des Gateways blieb gleich. Firewall-Regeln, Zertifikat und die Konfiguration des Agenten mussten deshalb nicht geändert werden.
- LiteLLM bleibt nur ein weiterleitender Proxy; die Ausnahme vom 14.10. gilt unverändert für den neuen Ort.
- Langfuse hat neu angefangen. Die alten Traces lagen in der VM und sind mit ihr gelöscht.
- Die Rolle hält jetzt den abgebauten Zustand fest: keine VM, keine Firewall-Regel, keine Cluster-Zugänge auf dem Control-Node. Der Aufbau steht in der Git-Historie.

Die Manifeste unter [examples/kubernetes](../../examples/kubernetes/) zeigen den Stand vor dem Abbau.

## Prüfung

Egress-Test grün (kein Weg nach außen außer Proxy); den absichtlich herbeigeführten Fehlerfall erkennt er. Server-seitiger Probelauf gegen Pod Security "restricted" ohne Verletzung außer einem Helm-Test-Hook, den Argo nicht ausspielt. Beispiele der Manifeste: [examples/kubernetes](../../examples/kubernetes/).
