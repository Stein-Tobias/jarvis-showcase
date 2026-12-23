# Konfig-Beispiele

Auszüge aus dem Produktiv-Repo. Die Kommentare stammen aus dem Original, gekürzt, und erklären, warum eine Zeile so steht. Adressen, Hostnamen, Repo-URLs und Secret-Namen sind durch Platzhalter in spitzen Klammern ersetzt. Image-Digests sind die echten, öffentlichen Digests.

| Datei | Zeigt |
|---|---|
| `kubernetes/argocd-apps.yaml` (Stand vor dem Abbau des Labs) | Argo CD Application mit Helm-Werten, selfHeal, gezieltem `ignoreDifferences` |
| `kubernetes/networkpolicies.yaml` | default-deny im Namespace, dann einzeln erlaubte Wege |
| `kubernetes/litellm.yaml` | LiteLLM als reiner Durchreicher: ConfigMap, Deployment mit Pod Security "restricted" |
| `kubernetes/langfuse-values.yaml` | Helm-Werte für Langfuse: keine gerenderten Secrets, Digest-Pins, Speichergrenzen |
| `compose/docker-compose.yml.j2` | Docker Compose als Ansible-Template, mit Begründung jeder Abweichung von der Upstream-Vorlage |
| `ansible/agent-matrix.yml` | Auszug der Matrix der Agent-Grenze |
| `ansible/stunnel-mtls.conf.j2` | mTLS-Terminator vor einem Dienst ohne eigene Authentifizierung |
| `ansible/patch-mit-snapshot.yml` | Patchen eines Gastes: Sperre, Snapshot, Nachbedingung am Zustand, Rollback |
| `agent-grenze/klassen.py`, `agent-grenze/test_klassen.py` | Klassenauflösung der Agent-Grenze und 26 Unit-Tests; ohne Abhängigkeiten lauffähig |
