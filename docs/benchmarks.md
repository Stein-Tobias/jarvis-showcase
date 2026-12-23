# Benchmarks

Alle Messungen liefen auf dem KI-Knoten (AMD Ryzen AI Max+ 395 mit Radeon 8060S, gfx1151, 128 GB Unified Memory). Jede Zahl stammt aus einer datierten Belegdatei des Projekts. Die meisten Vergleiche beruhen auf einem einzigen Lauf je Variante; Abweichungen davon stehen bei der Tabelle.

## Methode

- Vor jeder Messung schreibe ich einen Plan mit Messgröße, Kontrollgröße und Abbruchkriterium.
- Eine Kontrollgröße läuft bei jedem Lauf ohne Nebenwirkung mit, die eigentliche Messgröße wird am echten Vorgang erhoben.
- Jeder Vergleich ändert nur eine Größe, damit sich ein Effekt eindeutig zuordnen lässt.
- Bei jeder Zahl steht, ob sie isoliert oder im vollständigen Sprachpfad gemessen wurde, weil sich isolierte Werte nicht zur Gesamtlatenz addieren.
- Eine gesetzte Option belegt nicht, dass sie am Server ankam. Ich lese sie im Mitschnitt oder im Server-Log nach.
- Falsche Zahlen bleiben in der Belegdatei stehen und werden als Messfehler markiert.

## Backend: Vulkan gegen ROCm

Im Juli 2026 habe ich dasselbe Modell mit demselben llama.cpp-Build auf beiden Backends gemessen.

| Backend | Erzeugen | Einlesen |
|---|---|---|
| Vulkan (RADV) | 11,32 Token/s | 291,6 Token/s |
| ROCm | 10,57 Token/s | 318,5 Token/s |

Vulkan ist der Standard, weil im Sprachpfad die Erzeugung zählt.

## Geteilter Server: Sprachantwort unter Agentenlast

Am 14.09.2026 teilten sich Sprache und Agent einen llama-server mit zwei Slots. Gemessen habe ich die Zeit für eine Sprachantwort von 40 Token im ersten Slot, während der zweite Slot belegt war.

| Zweiter Slot | Sprachantwort |
|---|---|
| leer | 1,28 s |
| Agent erzeugt | +0,3 s |
| Agent liest 12.000 Token ein | 63,5 s |

Im echten Verkehr der Vorwoche lagen 10,7 % der Agent-Anfragen über 2.000 neu einzulesenden Token. Daraufhin habe ich zwei getrennte Server gebaut ([ADR-068](adr/068-zwei-modellserver.md)).

## Getrennte Server: Bandbreite bleibt geteilt

Am 23.09.2026 liefen zwei llama-server und die Sprachausgabe auf derselben iGPU.

| Lage | Sprachantwort (40 Token) | erster Ton der Sprachausgabe |
|---|---|---|
| ohne Last | 1,48 s | 4,6 s |
| Agent liest ein | 3,90 s | 18,7 s (Spitze 62 s) |
| Agent erzeugt | 3,28 s | 11,7 s |

Am selben Tag habe ich drei Gegenmittel gemessen.

| Gegenmittel | Ergebnis |
|---|---|
| Agentenserver per `SIGSTOP` anhalten | Sprachantwort und erster Ton liegen wieder auf der Grundlinie; das greift binnen einer Sekunde |
| Anhalten und Weiterlaufen im Takt | drosselt nicht |
| kleineres Agentenmodell | halbiert die Last |

Gebaut habe ich die Pause, solange ein Satellit spricht. Mit Pause erzeugt das Sprachmodell 31,6 statt 11,9 Token/s, und der erste Ton kommt nach 2,0–2,5 s statt nach etwa 12 s. Der Pause-Befehl ist 9,3 ms nach dem Ereignis in Home Assistant quittiert.

## Sprachmodell

Gemessen ist Gemma 4 26B-A4B (Q4) auf llama.cpp mit Vulkan.

| Größe | Wert |
|---|---|
| Erzeugen, Median über 144 Werkzeugproben | 46,5–46,8 Token/s |
| Werkzeugaufruf (Musik), Median | 0,9–1,0 s |
| kaltes Einlesen eines echten HA-Prompts | 6.751 Token in 6,1 s |
| GTT je Prozess, warm | 18,55 GiB |
| Vorgänger zum Vergleich, kaltes Einlesen | 8.190 Token in 20,9 s |

## Agentenmodelle

Die Modelle liefen auf der Produktionshardware als Agentenmodell, je ein Lauf.

| Modell | Erzeugen | Modelltest Werkzeug / Schleife / Aufträge | Anmerkung |
|---|---|---|---|
| Qwen3.8-27B, Q4 | 29,2 Token/s | 47/47, 6/6, 5/5 | dichtes Modell |
| Ornith 1.0 35B (MoE), Q4 | 70,4 Token/s | 45/47, 6/6, 5/5 | ohne Denken nur 3/6 bei der Schleife |
| Qwen4 35B-A3B (MoE), Q4, llama.cpp | 48,1 Token/s | 45/47, 6/6, 4/5 | Engine am 19.12. gewechselt, siehe unten |

| Weitere Messung am Agentenserver | Ergebnis |
|---|---|
| spekulatives Dekodieren (MTP) am 27B | Lange Antworten sind 45 % schneller (Median 91,9 → 50,2 s), das Einlesen ist 11–13 % langsamer, der GPU-Speicher steigt um 1,2–1,3 GiB. |
| `--lazy-mode on` bei Qwen4 | 14,1 GB der Datei sind eine N-Gramm-Tabelle. Die Option lässt 14,2 GiB Hostspeicher frei, ohne langsamer zu erzeugen. |
| kaltes Einlesen von 120.000 Token | 166 s. Deshalb habe ich den Kontext auf 262.144 Token begrenzt und nicht auf 1M gesetzt. |
| Lesetest mit 10 eingebauten Fehlern | Beide 35B-MoE fanden 10/10; Qwen4 brauchte 649 s, Ornith 902 s. |

## Inference-Engines: llama.cpp, gufo, vLLM

**Gleiches Modell, andere Engine (19.12.2026).** Ich habe Qwen4 35B-A3B auf dem Agentenserver einmal auf llama.cpp und einmal auf gufo gemessen. Den Plan mit Schwellen habe ich vor dem ersten Lauf geschrieben.

| | llama.cpp | gufo (mit MTP) |
|---|---|---|
| Werkzeugwahl / Schleife / Aufträge | 44/47, 6/6, 4/5 | 45/47, 6/6, 4/5 |
| Erzeugen | 48,5 Token/s | 111 Token/s |
| Einlesen | 658 Token/s | 1.625 Token/s |
| erste Antwort | 1,26 s | 0,55 s |
| sieben echte Aufgaben über den Agenten | 1.517 s* | 345 s |

\* Dieser Wert stammt vom 04.12. und wurde mit einer anderen Quantisierungsdatei desselben Modells gemessen. Alle anderen Zeilen nutzen dieselbe Datei.

gufo belegt im Lauf 7–15 GiB mehr Speicher, weil sein Prompt-Cache fest 8 GiB hält. Einen API-Key prüft gufo nicht; das übernimmt seitdem ein haproxy davor. Seit dem 19.12. läuft der Agentenserver auf gufo.

**Nächster Kandidat auf drei Engines (22.12.2026).** Ein 95B-MoE-Modell (Q4) lief auf dem Agentenserver, während Sprachserver und Sprachausgabe weiterliefen. Die Antworten hat ein Prüf-Agent (LLM) blind bewertet, der nicht wusste, welche Antwort von welchem Aufbau stammte.

| | Qwen4 auf gufo (Bezug) | 95B auf llama.cpp | 95B auf gufo | 95B auf vLLM |
|---|---|---|---|---|
| Werkzeugwahl und Argumente | 45/47 | 44/47 | 46/47 | 47/47 |
| Blindurteil Inhalt (11 Aufgaben) | 10/11 | 9/11 | 9/11 | 9/11 |
| Einlesen 100.000 Token plus Bild | – | 236 s | – | 53 s |
| Bildbeschreibung eines Testbilds | – | richtig | – | falsch |
| Erzeugen | 111 Token/s | 31–41 Token/s | 62–64 Token/s | 40–55 Token/s |
| kleinster freier Speicher im Lauf | – | 19,5 GiB | 15,9 GiB, Watchdog griff ein | 17,4 GiB |

Keine Engine bringt das größere Modell inhaltlich über Qwen4. Der Abstand zum Speicher-Watchdog (16 GiB) beträgt 1,4 bis 3,5 GiB; gefordert hatte ich 8. Auf gufo scheiterte der Lauf an einer Speicherspitze von 9,7 GiB beim Einlesen. Ab dem 23.12. ist ein Probebetrieb des 95B-Modells auf llama.cpp bis zum 01.01.2027 geplant, um es an echten Aufträgen zu messen.

## Speicher

| Größe | Wert |
|---|---|
| GTT am Gerät, beide Server warm (23.09., beide auf llama.cpp) | 40,6 GiB |
| MemAvailable mit gufo, ohne Lab-VM (22.12., eine Lesung) | 46,2 GiB |
| GTT-Grenze per `ttm.pages_limit` | 100 GiB |
| Schwelle des Speicher-Watchdogs | 16 GiB MemAvailable |

## Sprachpfad

| Messung | Ergebnis |
|---|---|
| lokaler Pfad whisper + Piper bis zum ersten Ton | 0,65–0,87 s (Home-Assistant-Kette 540–760 ms, Piper 114 ms) |
| whisper large-v3-turbo, kalt wie warm | 238 ms |
| Piper gegen Cloud-TTS, ein Satz, n=7 | 133 ms gegen 421 ms im Median |
| Trefferrate für Raumnamen, Cloud-STT gegen lokales whisper | 79,6 % gegen 81,6 %, kein belegbarer Unterschied |
| 4B-Klassifikator, kalter GPU-Pfad | 637–1.663 ms; Ursache ist das Abschalten von GPU-Einheiten im Leerlauf, nicht die Taktsteuerung |

## Betrieb

| Messung | Ergebnis |
|---|---|
| Log-Filter am Ursprung (Alloy) | 112.336 von 124.813 Journalzeilen in 24 h (90,0 %) waren Blackbox-INFO und werden vor dem Versand verworfen. |
| C-State-Grenze gegen Paketverluste im Leerlauf | +2,14 W |
| Archiv der Spielwelt ohne rollende Zwischenstände | 1.848.234 → 235.010 Byte |

## Kalibrierung

Meine Schätzungen für MoE-Modelle lagen um den Faktor 1,6 zu hoch: geschätzt waren über 100 Token/s, gemessen 63,5. Seitdem teile ich Schätzungen vor einer Entscheidung durch diesen Faktor und messe danach.
