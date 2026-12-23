# ADR-060 — MCP-Server hinter einem eigenen Filter im MCP-Container

**Datum:** 15.09.2026, Nachträge bis 09.12.2026
**Status:** gültig und gebaut. Nach diesem Muster laufen vier Server: GitHub lesen, Metasuche, Proxmox lesen und Grafana lesen.

## Kontext

Geplant war, github-mcp-server im Modus `--read-only` mit einem fine-grained PAT nur für das Arbeits-Repo des Agenten zu betreiben und das als ausreichende Begrenzung anzusehen. Zwei Messungen widerlegten das:

- **Im HTTP-Modus nimmt der Server den Token nur aus dem `Authorization`-Header jeder Anfrage.** Die MCP-Header in OpenClaw sind feste Zeichenketten. Das PAT läge im Klartext in der Konfiguration des Agent-Containers.
- **Ein fine-grained PAT begrenzt nur private Repos.** Mit dem Token lieferte ein eigenes privates Repo außerhalb der Freigabe 404, eine Datei aus einem fremden öffentlichen Repo aber 200, und eine Codesuche dort fand 27 Treffer. Der Server kennt keine Repo-Allowlist. Ohne weitere Grenze wäre er ein Lesekanal für beliebigen fremden Text (siehe [ADR-055](055-fremdtext-nicht-in-den-kontext.md)).

## Entscheidung

Der MCP-Server läuft nur auf Loopback. Davor sitzt ein eigener Filter, der als einziger mit ihm spricht:

1. **Der Token liegt nur beim Filter** (Datei `0640`, Gruppe des Filters). Der Benutzer des Servers kann sie nicht lesen. Ein mitgeschickter `Authorization`-Header des Clients kommt nicht an.
2. **Nur `POST /mcp`, immer an `/` des Servers.** Der Server schaltet Toolsets auch über URL-Pfade und `X-MCP-*`-Header um; weitergereicht werden nur `Accept` und `Mcp-Protocol-Version`.
3. **Nur Handshake, `ping`, `tools/list` und `tools/call`.** `resources/*` führt über Repo-Vorlagen an jedes öffentliche Repo.
4. **`tools/call` nur mit vier Lese-Tools** und `owner/repo` genau gleich dem Arbeits-Repo. Suchen sind gesperrt, weil `search_*` eine freie Anfrage nimmt, in der jedes Repo stehen kann. Weitere Zeichenketten sind nur als druckbares ASCII erlaubt, ohne `..`, `%`, `?`, `#` und Backslash.
5. **Ausgehender Verkehr läuft nur über den Egress-Proxy.** Die Gast-Firewall lässt nichts anderes durch.
6. **Der Agent erreicht den Filter nur über mTLS** mit einem eigenen Client-Zertifikat.

Der Filter weist mit eigenen Fehlercodes ab, damit ein Test ihn vom Server unterscheiden kann, und schreibt jede Entscheidung als JSON-Zeile ins Journal, ohne Argumente und ohne Header.

## Begründung

Die Grenze steht im eigenen Code, nicht in der Konfiguration eines fremden Servers. Nach diesem Muster laufen seitdem alle vier MCP-Server. Beim Proxmox-Server begrenzt zusätzlich das Token die Rechte (eigener Benutzer mit Lese-Rolle).

## Verworfen

- **Lokaler Klon des Arbeits-Repos mit mcp-server-git.** Das wäre möglich gewesen, hätte aber eine zweite Kopie bedeutet, die synchron bleiben muss.
- **Die Lücke hinnehmen.** Das widerspricht ADR-055.
- **Git lesen zurückstellen.** Der Agent braucht den Stand seines eigenen Repos.

## Preis

- Jeder neue MCP-Server braucht einen eigenen Filter. Neue Tools eines Servers sind gesperrt, bis sie in der Allowlist stehen.
- Ob der Server jeden Wert im URL-Pfad maskiert, habe ich nicht geprüft. Der Zeichenfilter fängt das ab.

## Prüfung

Das Verifikations-Playbook vom 15.09.2026 liest das eigene Repo erfolgreich. Fremde Repos, `search_code`, `resources/read`, Pfade mit `..`, Toolsets per URL-Pfad sowie GET- und Batch-Anfragen weist der Filter ab und schreibt dazu je eine Journalzeile ohne Token. Ein Toolset-Header oder ein mitgeschickter Token bleibt wirkungslos. Ohne Token antwortet der Server mit 401.

Zur Gegenprobe lief der Test offline gegen einen Nachbau mit aufgeweichtem Filter; dabei schlug jeder Prüfzweig an. Am mTLS-Terminator ohne `verifyPeer` bekam eine Verbindung ohne Client-Zertifikat 64 Byte Antwort, mit `verifyPeer` 0 Byte.

Monitoring liest je Dienst, ob die Unit läuft und der Port in LISTEN steht, ohne Probeverbindung. Eine Probe würde in das Journal schreiben, in dem die Zugriffe des Agenten gezählt werden. LISTEN heißt nicht "antwortet richtig"; das deckt der Test ab, nicht das Monitoring.
