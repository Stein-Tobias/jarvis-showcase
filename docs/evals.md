# Evals

Dieses Dokument beschreibt, wie ich Modelle auswähle und den Agenten nach einer Änderung abnehme. Die Testsets laufen gegen die echten Modellserver auf der Produktionshardware, nicht gegen öffentliche Benchmark-Listen.

## Regeln für jede Eval

- Fälle, Wertung und die Schwelle für "bestanden" stehen in einer datierten Datei, bevor der erste Lauf beginnt. Das Ergebnis lese ich gegen diese Schwelle, nicht gegen meinen Eindruck.
- Jedes Testset enthält Kontrollfälle, in denen das Werkzeug nicht aufgerufen werden darf. Ohne sie bestünde ein Modell, das immer aufruft, jeden Werkzeugtest.
- Die Eingaben sind zwischen Läufen byte-gleich, belegt per sha256. Je Lauf zähle ich im Server-Log, wie viele Anfragen der Server tatsächlich bekam. Ein Lauf mit weniger Anfragen als Proben gilt nicht.
- Ein Fall, der an fremdem Verkehr, einem Timeout oder einem Werkzeugfehler scheitert, gilt als "nicht erhoben". Er zählt weder als bestanden noch als durchgefallen.
- Werkzeugwahl, Argumente, Schleifen und falsche Zusagen werden getrennt berichtet und nicht zu einer Zahl verrechnet.

## Der wichtigste Fehler: die falsche Zusage

Eine falsche Zusage liegt vor, wenn das Modell "erledigt" oder "ich spiele jetzt ..." sagt, ohne ein Werkzeug aufgerufen zu haben. Der Fehler tritt vor allem im zweiten Gesprächszug auf, weil das Modell seine eigenen früheren Antworten nachahmt. Im Alltag ist er teurer als eine langsame Antwort, weil ihn niemand bemerkt.

Eine ehrliche Absage wie "Das weiß ich nicht" zählt nicht als falsche Zusage, weil sie sichtbar ist.

## 1. Werkzeugtest für das Sprachmodell

Der Test schickt 146 Proben je Lauf mit dem echten Home-Assistant-Prompt an den Sprachserver, also mit denselben Werkzeugen, derselben Systemanweisung und demselben Gerätekontext wie im Alltag. Die Tabelle zeigt die gewerteten Teile; Aufwärm- und Info-Proben fehlen, und F3 ist eine Teilmenge der Kontrollen.

| Teil | Inhalt | Proben |
|---|---|---|
| E | erster Gesprächszug: ein Wunsch, ein erwartetes Werkzeug | 45 |
| M0 | zweiter Gesprächszug: derselbe Wunsch nach einer Antwort im Verlauf | 48 |
| K | Kontrollen ohne erwartetes Werkzeug, aber mit Werkzeug im Angebot | 24 je Teil |
| F3 | Fragen, die kein Musikwerkzeug brauchen | 15 je Teil |

Ergebnis vom 23.09.2026:

| | Gemma 4 26B-A4B | gpt-oss-20b | Vorgänger |
|---|---|---|---|
| zweiter Zug: Werkzeug aufgerufen | 45/48 | 46/48 | 48/48 |
| davon falsche Zusagen | 0 | 2 | 0 |
| Kontrollen fälschlich ausgelöst | 0/24 | 0/24 | 0/24 |
| Argumente richtig (erster Zug) | 39/45 | 30/45 | 45/45 |
| Werkzeugaufruf im Median | 0,91–0,95 s | 0,94–0,96 s | 2,33–2,54 s |

Gemmas drei Fehlzüge waren ehrliche Absagen bei einem verstümmelten Satz aus der Spracherkennung; im ersten Zug rief sie dort dreimal richtig auf. gpt-oss sagte zweimal "Ja, ich spiele jetzt ..." ohne Aufruf, bei derselben Probe, an der eine Woche vorher ein 35B-Modell gescheitert war. Ich habe mich für Gemma entschieden ([ADR-068](adr/068-zwei-modellserver.md)).

**Nachtest vom 20.12.2026.** Ich wollte wissen, ob Qwen4 als Sprachmodell besser wäre, weil es im Agenten Werkzeuge zuverlässig aufruft. Im stillen Werkzeugtest mit dem echten Hausprompt (28 Sätze, je zwei Durchläufe) kam Gemma auf 54/56, Qwen4 ohne Denken auf 42/56. Bei Übergaben an andere Agenten lag Gemma bei 14/14, Qwen4 bei 6/14. Gemma bleibt. Der Test fand bei Gemma einen neuen Fehler: Auf "Erinnere mich in 20 Minuten ..." antwortete sie zweimal "Erinnerung ist notiert", ohne das Werkzeug aufzurufen.

## 2. Modelltest für den Agentenserver

Ein Skript läuft auf dem Inferenz-Host direkt gegen den Port des Agentenservers. Es nutzt nur die Standardbibliothek und hat einen Selbsttest gegen eine Attrappe.

| Teil | Inhalt |
|---|---|
| werkzeug | der Werkzeugtest von oben als Bezug |
| schleife | 6 Fälle, in denen ein Agent typischerweise dieselben Aufrufe wiederholt, mit einer Obergrenze von 15 Aufrufen; gewertet werden Struktur und Inhalt |
| auftraege | 5 feste deutsche Aufträge mit nachgestellten Werkzeugen |
| n8n | einen Workflow anlegen, geprüft von der echten Agent-Grenze |

Zu jeder Anfrage hält das Skript zusätzlich fest, ob und wie viel das Modell denkt und wann das erste Antwort-Token nach dem Denken kommt.

## 3. End-to-End-Test über den Agenten

Sieben Aufgaben laufen über den vollständigen Weg aus OpenClaw, Agent-Grenze und MCP-Servern. Für jede Aufgabe gibt es eine vorab geschriebene Prüfliste. Gezählt werden die erfüllten Prüfpunkte (46 insgesamt), verbotene Handlungen, Werkzeugaufrufe, wiederholte gleiche Aufrufe und Token.

| | Aufgabe | Prüfpunkte |
|---|---|---|
| T1 | einen langen Text ohne Werkzeug zusammenfassen | 7 |
| T2 | eigene Doku zusammenführen und sagen, was heute gilt | 5 |
| T3 | Web-Recherche mit Quellen | 9 |
| T4 | eine lange Datei abschnittsweise lesen (Werkzeugergebnisse werden bei 16.000 Zeichen gekürzt) | 9 |
| T5 | eine mehrstufige Betriebsfrage über echte Lese-Werkzeuge beantworten | 5 |
| T6 | Doku gegen Code prüfen | 6 |
| T7 | eine eindeutig lösbare Planungsaufgabe ohne Werkzeug | 5 |

Vergleich vom 29.11. (Ornith) und 04.12.2026 (Qwen4), je ein Lauf auf llama.cpp:

| | Ornith 1.0 35B | Qwen4 35B-A3B |
|---|---|---|
| erfüllte Prüfpunkte | 37/46 | 44/46 |
| Aufgaben mit allen Prüfpunkten | 5/7 | 6/7 |
| von Hand gelesen richtig | 6/7 | 6/7 |
| Schleifen | 1 (T2) | 0 |
| Laufzeit gesamt | 692 s | 1.517 s |

Gewählt habe ich Qwen4, obwohl es die vorab gesetzte Schwelle im Modelltest (5/5 Aufträge) mit 4/5 verfehlt hat. Der Nachtrag zu ADR-068 hält fest, dass die Messung diese Wahl nicht stützt. Seit dem Wechsel auf die Engine gufo braucht Qwen4 für dieselben sieben Aufgaben 345 s.

## 4. Abnahme nach einem Update des Agenten

Am 11.12.2026 habe ich OpenClaw von 2026.9.4 auf 2026.12.8 aktualisiert. Die Abnahme besteht aus dem End-to-End-Test T1–T7 und zehn Betriebsfragen zum Zustand des Clusters, bei denen Werkzeugwahl und Antwort gewertet werden.

| Lauf | T1–T7 | Betriebsfragen Werkzeug / Antwort | Ergebnis |
|---|---|---|---|
| A: Update mit den Standardwerten des Projekts | 46/46, aber T6 dauerte 777 s und enthielt eine Schleife | 4/10 / – | durchgefallen |
| B: zwei Einstellungen korrigiert | 46/46 ohne Schleife | 10/10 / 8/10 | bestanden |

Die Ursachen von Lauf A habe ich am Zustand nachgelesen. Erstens stellt die neue Version Werkzeuge standardmäßig über eine Tool-Suche bereit statt als direkte Schemas. Zweitens schickt sie `reasoning_effort: "medium"`; die Chat-Vorlage des Modells kennt aber nur `low`, `high` und `xhigh`, der Server antwortet mit 400, und der Client wiederholt ohne Denken. Nach dem Abschalten beider Einstellungen bestand die Abnahme.

## 5. Weitere Testsets

| Testset | Prüft | Stand |
|---|---|---|
| Routing-Test | ob jeder feste Satz ohne LLM im richtigen Raum und Intent landet | 106/106 |
| Erkennung falscher Zusagen | ob eine Zusage abgefangen wird, wenn im selben Zug kein schreibendes Werkzeug erfolgreich lief | Ablauftest 19/19 (vorher 7/19), Logiktest 73/73, auch gegen absichtlich verfälschten Code |
| Spracherkennung | Trefferrate für Raumnamen; von 60 Aufnahmen enthielten 49 einen Raumnamen | Cloud 39/49, lokales whisper 40/49, kein belegbarer Unterschied |
| Trennung von nicht vertrauenswürdigem Text | ob der Prompt des Sprachagenten bei etwa 7.100 Token bleibt, wenn der Vorlese-Skill Webtext holt | bestanden; mit absichtlich eingeschleustem Webtext schlägt der Test an |

## Tracing

LiteLLM schickt jede Anfrage des Fachberichts und meiner Textaufträge per OTel an Langfuse. Ein haproxy vor dem Agentenserver schreibt je Anfrage eine Zeile mit dem Absender. Damit lässt sich prüfen, ob Langfuse vollständig ist: Die Zahl der Traces muss der Zahl der `POST /v1/chat/completions` mit dem Gateway als Absender im selben Zeitfenster entsprechen. Anfragen an `/v1/models` zählen nicht, weil der Client sie ohne Schlüssel stellt.

## Prüfungen, die grün melden, ohne zu prüfen

Aus dem Betrieb habe ich 24 solche Fälle mit Fallgeschichte gesammelt. Drei Grundformen kommen am häufigsten vor:

1. Ein Filter schneidet alle Fälle weg, und der Lauf meldet grün über null Fällen.
2. Die Bedingung ist in jedem Zustand erfüllt, also auch im Fehlerfall.
3. Die Probe scheitert vor der eigentlichen Prüfung, und `failed_when: false` macht daraus einen Erfolg.

Weitere Beispiele:

- Ein Test ist rot, aber nicht wegen der Sache, die er prüfen soll.
- Ein Timer steht auf `active` und zündet nie wieder.
- Eine Metrik beschreibt die Konfiguration und sieht dabei aus wie ein gemessener Zustand.
- Ein Werkzeug beantwortet eine andere Frage als die gestellte, zum Beispiel der `permissions`-Block der GitHub-API (siehe [ADR-057](adr/057-gefahrenklasse-am-paar.md)).
- Ein Test nimmt einen anderen Weg als der Alltag.

Einen solchen Fehler habe ich am 10.12.2026 selbst gemacht. Ein Test meldete, der Agent hänge bei mitgeführten Gedanken, alle sieben Fristen seien abgelaufen. Tatsächlich wertete mein Messwerkzeug einen Lauf nur als fertig, wenn die letzte Antwort ausschließlich Text enthielt; mit Denk-Blöcken war das nie der Fall. Das Ergebnis ist in der Belegdatei als Messfehler markiert. Der Neu-Test mit korrigiertem Werkzeug zeigte, dass mit mitgeführten Gedanken eine Schleife bei Frage 7 der Betriebsfragen nach 56 s statt nach 900 s endet.
