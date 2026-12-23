# ADRs

Auswahl aus 100 ADRs des Produktiv-Repos. Nummern sind die Originalnummern. Gekürzt und überarbeitet; spätere Messungen sind eingearbeitet. Hostnamen, Adressen und interne Pfade sind entfernt.

Aufbau jedes ADR: Kontext, Entscheidung, Begründung, Preis, verworfene Alternativen und Rücknahme. Nachträge werden angehängt, nicht eingearbeitet. Falsche Aussagen werden als Messfehler markiert und stehen gelassen (Beispiel in ADR-057).

| ADR | Thema | Warum ausgewählt |
|---|---|---|
| [034](034-routing-inversion.md) | Sätze zuerst, LLM bei Nichttreffer | ein Modell entfernt, weil es eine Frage doppelt beantwortete |
| [037](037-gruen-ueber-der-leeren-menge.md) | Grün über der leeren Menge | Grundlage des Prüfkonzepts |
| [055](055-fremdtext-nicht-in-den-kontext.md) | Nicht vertrauenswürdiger Text nicht im Kontext mit Schreibrechten | Prompt-Injection über die Werkzeugmenge begrenzt, Restfläche benannt |
| [057](057-gefahrenklasse-am-paar.md) | Gefahrenklasse je (Op, Ziel) | Wiederherstellungspunkt statt Rückfrage |
| [058](058-rueckkehrpunkte-vor-pve-ops.md) | Snapshots durch die Agent-Grenze | was der Agent auf Proxmox darf und was nicht |
| [060](060-mcp-server-hinter-filter.md) | MCP-Server hinter eigenem Filter | Annahme gemessen und widerlegt, bevor gebaut wurde |
| [068](068-zwei-modellserver.md) | Zwei Modellserver | Latenzproblem gemessen, Preis der Lösung benannt |
| [081](081-talos-lab.md) | Talos-Lab mit Argo CD, LiteLLM, Langfuse | Kubernetes bewusst als Lab begrenzt |
| [094](094-sorgfalt-nach-risiko.md) | Sorgfalt nach Risiko | eigene Regeln zurückgenommen, als sie die Arbeit bremsten |
| [098](098-3d-druck-kette.md) | 3D-Druck-Kette | ein LLM-Werkzeug mit physischer Wirkung: Vorlage statt freiem Zeichnen, Prüfer, Druck nur nach Freigabe |
