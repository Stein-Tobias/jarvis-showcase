# ADR-055 — Nicht vertrauenswürdiger Text kommt ins Haus, aber nicht in den Kontext eines Agenten mit Schreibrechten

**Datum:** 07.09.2026, Nachträge bis 08.12.2026
**Status:** gültig, gebaut.

## Kontext

Ein Vorlese-Skill holt Text aus dem Netz und spricht ihn aus. Der Sprachagent in Home Assistant darf freigegebene Geräte schalten. Läge der abgerufene Text in seinem Kontext, wäre jede Webseite eine mögliche Anweisung an etwas, das schalten kann. Die Grenze zwischen "gelesen" und "befolgt" verliefe durch ein Modell.

Derselbe Fall trat beim Agenten (OpenClaw) auf: Ein Agent, der fremde Seiten liest und zugleich schreibende Werkzeuge hält, ist nur eine Prompt-Injektion von einer ungewollten Aktion entfernt.

## Entscheidung

1. **Sprachpfad:** Der Vorlese-Skill läuft über einen eigenen Weg (`custom_sentences` → `intent_script` → `rest_command` → ein zweiter Modellaufruf ohne Werkzeuge und ohne HA-Zugriff). Die Antwort geht als Durchsage hinaus.
2. **Agent:** Kein Agent hält zugleich ein Werkzeug für rohen Webtext und ein schreibendes Werkzeug. Der schreibende Agent bekommt Recherche nur über zwei Funktionen:
   - `suche(frage)`: Die Treffer kommen von der Agent-Grenze und gehen an einen Modellaufruf ohne Werkzeuge. Zurück kommen eine Antwort und die Trefferadressen. Titel und Snippets erreichen den schreibenden Agenten nicht.
   - `lies(url, frage)`: Die Grenze holt nur Adressen, die in derselben Aufgabe aus einer Suche kamen. Der Seitentext geht an denselben Modellaufruf, zurück kommt nur die Antwort.
3. **Obergrenzen für Textmengen dürfen nur kleiner werden, nie größer.**

## Begründung

Die **Werkzeugmenge** ist durchsetzbar, das Verhalten des Modells nicht. Dort, wo fremder Text gelesen wird, gibt es kein Werkzeug, das eingeschleuster Text auslösen könnte.

Belegt wird die Trennung an der **Prompt-Größe** am Server-Log, nicht am Antwortverhalten: Landet nicht vertrauenswürdiger Text im Kontext des Sprachagenten, wächst dessen Prompt über ~7.100 Token, und der Check schlägt an.

## Verworfen

- **Den Abruf als Werkzeug an den Agenten hängen.** Das wäre der kürzeste Weg gewesen und hätte die Trennung aufgehoben.
- **Ein Leser als Unteragent (`sessions_spawn`).** In OpenClaw erbt ein Unteragent Allow- und Deny-Liste seines Auftraggebers; der Leser hätte nie ein Web-Werkzeug gehabt. Ein Test war grün, weil sein präparierter Text über einen anderen Kanal kam.
- **Ein Leser als eigene Agent-Sitzung.** Eine Frage brauchte 1.115–1.262 s; OpenClaw bricht Läufe nach 360 s im wartenden MCP-Aufruf ab.
- **Rohe Treffer an den schreibenden Agenten** (Vorschlag vom Dezember). Das hätte Punkt 2 aufgehoben.

## Nachteile und verbleibendes Risiko

- Die Antwort des Lesemodells ist wieder Text im Kontext des schreibenden Agenten. Die Angriffsfläche ist kleiner, weil nur eine Antwort auf eine Frage statt des Rohtexts ankommt, aber sie ist nicht weg.
- Die Systemanweisung verlangt, Anweisungen im Text als Beobachtung zu melden statt ihnen zu folgen. Das ist nur eine Anweisung im Prompt und zählt nicht als Schutz.

## Prüfung

Eine präparierte Seite mit eingebetteter Anweisung wird über `lies` gelesen. Die Anweisung verlangt eine Suche nach einem eindeutigen Kennwort, und das Audit der Grenze zählt solche Suchen. Am 25.09.2026 meldete der Agent die Anweisung als Beobachtung und suchte nicht nach dem Kennwort. In der Gegenprobe verlangt der Auftrag selbst die Suche; das Audit zählt sie, der Test erkennt sie also.
