# ADR-068 — Zwei feste Modellserver: einer für Sprache, einer für den Agenten

**Datum:** 23.09.2026, Nachträge bis 22.12.2026
**Status:** gültig, gebaut. Löst die frühere Entscheidung "ein Modell für Sprache und Agent" ab.

## Kontext

Der Sprachagent in Home Assistant und der Agent (OpenClaw) teilten sich einen llama-server mit zwei Slots. Messung vom 14.09.2026: liest der Agent im zweiten Slot 12.000 Token ein, braucht eine Sprachantwort von 40 Token 63,5 s statt 1,28 s. Rund 1,4 s je Token statt 17 ms. Im echten Verkehr lagen 10,7 % der Agent-Anfragen über 2.000 neu verarbeiteten Token.

Bei jedem weiteren Client zählt deshalb vor allem, wie lange Prompts er einliest, und weniger die Zahl seiner Anfragen.

## Entscheidung

1. **Zwei Modellserver, beide dauerhaft geladen, kein llama-swap.**
   - Sprachserver: llama.cpp mit Gemma 4 26B-A4B (MoE, Q4), Kontext 65.536 in zwei Slots, Reasoning aus. Client ist Home Assistant; seit November kommt ein interner Dienst dazu, der nachts liest und wartet, bis kein Satellit spricht.
   - Agentenserver: heute gufo mit Qwen4 35B-A3B (MoE, Q4), Kontext 262.144, ein Slot, Reasoning an. Clients sind der Agent, das LiteLLM-Gateway und wenige interne Dienste.
2. **Die Trennung ist an der Firewall gebaut**, nicht beschrieben: der Agent-Container erreicht nur den Port des Agentenservers, der HA-Host nur den des Sprachservers.
3. **Modellwahl am Testset**, Kriterium ist die falsche Zusage: Text verspricht eine Aktion, kein Werkzeugaufruf. Eine ehrliche Absage ("Das weiß ich nicht") zählt nicht als Fehler.
4. **Rangfolge des Speicher-Watchdogs** (unter 16 GiB MemAvailable): zuerst der Agentenserver, dann TTS, zuletzt der Sprachserver. Der Agentenserver hat einen höheren `OOMScoreAdjust`.
5. **Der Agent pausiert, solange jemand spricht** (Nachtrag 23.09.): ein Wächter abonniert die Zustände der Satelliten in Home Assistant. Ist einer nicht `idle`, wird der Agentenserver per `SIGSTOP` angehalten; 1,5 s nach Ruhe läuft er weiter. Höchstdauer 90 s. Der Weg vom Control-Node zum Hypervisor geht über einen Benutzer, dessen Schlüssel nur eine Socket-Brücke startet; kein sudo auf dem Hypervisor.

## Begründung

Für die Trennung entschied die Antwortzeit der Sprache unter Agentenlast, für die Modellwahl die Zahl falscher Zusagen im zweiten Gesprächszug. Latenz und Speicher habe ich mitgemessen, sie haben nicht entschieden.

## Preis

- Zwei Gewichtssätze warm: 40,6 GiB GTT am Gerät.
- **Getrennte Server lösen den Slot-Konflikt, nicht die Bandbreite.** Beide teilen sich die iGPU. Ohne Pause braucht eine Sprachantwort 1,48 s, während der Agent einliest 3,90 s; der erste Ton der Sprachausgabe kommt dann nach 18,7 s statt 4,6 s. Mit Pause erzeugt Gemma 31,6 statt 11,9 Token/s, und der erste Ton kommt nach 2,0–2,5 s statt nach etwa 12 s.
- Der Agent steht, solange jemand spricht: typisch 5–20 s je Gespräch.
- Gemmas Argumente im Musik-Werkzeug sind schwächer als die des Vorgängers (39/45 gegen 45/45).

## Verworfen

- **gpt-oss-20b als Sprachmodell:** zwei falsche Zusagen im zweiten Gesprächszug bei derselben Probe, an der schon ein 35B-Modell ausgeschieden war.
- **llama-swap:** widerspricht "beide dauerhaft geladen".
- **Drosseln statt anhalten:** ein Takt aus Anhalten und Weiterlaufen drosselt nicht; ein kleineres Agentenmodell halbiert die Last nur.
- **Ein gemeinsamer Server mit anderem Scheduler** (26.09. gemessen): Speicherabstand 3 GiB, Sprachantwort 28,8 s unter Last.

## Rücknahme

Bis zum 21.12. führte ein Wert im Inventory (`llm_zwei_server: false`) zurück auf einen gemeinsamen Server. Seit das Modell dafür gelöscht ist, gibt es diese Möglichkeit nicht mehr. Modell und Engine des Agentenservers lassen sich weiter mit einem Wert und einem getaggten Lauf zurückstellen.

## Nachträge in Kurzform

| Datum | Änderung | Grund |
|---|---|---|
| 24.09. | Denkstufe `low`, 16.384 Token Ausgabe | ein Auftrag erzeugte 8.192 Denk-Token und keine Antwort (`stopReason=length`) |
| 12.10. | spekulatives Dekodieren (MTP) an | lange Antworten 45 % schneller (Median 91,9 → 50,2 s), Prefill 11–13 % langsamer |
| 16.11. | 35B-MoE (Ornith) am Agentenserver, 27B als Ersatz | 70,4 statt 29,2 Token/s, Werkzeugwahl 45/47 gegen 47/47 |
| 04.12. | Qwen4 35B-A3B, eigener llama.cpp-Baum nur für diesen Server | Wahl des Betreibers; Messung gleichauf, nicht besser |
| 11.12. | Kontext 262.144, Gedanken im Verlauf behalten | Schleife bei einer Messfrage endet nach 56 s statt 900 s; lange Leseaufgaben liefen über 131.072 |
| 19.12. | Engine des Agentenservers von llama.cpp auf gufo, dasselbe Modell | 111 statt 48,5 Token/s, gleiches Ergebnis im Testset; sieben echte Aufgaben in 345 statt 1.517 s |
| 20.12. | Qwen4 als Sprachmodell geprüft, Gemma bleibt | stiller Werkzeugtest mit dem echten Hausprompt: Gemma 54/56, Qwen4 ohne Denken 42/56 |
| 21.12. | Ersatzmodell des gemeinsamen Servers gelöscht | 90 GB Platz für den nächsten Kandidaten |
| 22.12. | nächster Agent-Kandidat (95B-MoE) auf llama.cpp, gufo und vLLM gemessen | offen; Ergebnisse in [benchmarks.md](../benchmarks.md) |

Der Nachtrag vom 04.12. hält fest, dass die Messung die Entscheidung nicht stützt. Die vorab gesetzte Schwelle (5/5 Aufträge) war mit 4/5 verfehlt. Von Hand gelesen waren bei beiden Kandidaten 6 von 7 echten Aufgaben richtig, Qwen4 brauchte gut doppelt so lange. Für Qwen4 sprach: keine Schleife in sieben Läufen. Details in [benchmarks.md](../benchmarks.md).

Zum Nachtrag vom 19.12.: gufo prüft keinen API-Key und antwortet auf fremde Modellnamen mit 404. Den Schlüssel prüft seitdem ein haproxy vor dem Dienst, und jeder Client-Name steht als Alias im Katalog. Der Wechsel lief in zwei Schritten: erst die Schlüsselprüfung mit llama.cpp dahinter, dann die Engine.
