# ADR-034 — Routing-Inversion: Home Assistant matcht zuerst, ein Modell nur bei Nichttreffer

**Datum:** Juli 2026
**Status:** gültig. Der Klassifikator aus dem ursprünglichen Entwurf ist seit 15.09.2026 abgeschaltet; Äußerungen ohne Treffer gehen seitdem direkt an den LLM-Agenten.

## Kontext

Der erste Entwurf schickte jede Äußerung nach der Spracherkennung durch einen 4B-Klassifikator, der eine Route wählte (direkte Aktion, Frage, Agent). Die Messungen am Testset ergaben:

- Der Klassifikator traf 96,4 %. Das ist ein Fehler auf 28 Äußerungen, auf dem häufigsten Pfad ("Licht an").
- Er lieferte per Grammatik nur ein Label. Den eigentlichen Service-Call (Entität, Wert) konnte er nicht bauen; Home Assistant musste die Äußerung ohnehin auflösen.
- Ein kalter GPU-Pfad kostete 637–1663 ms, weil die iGPU im Leerlauf Engines abschaltet. Bei wenigen Äußerungen am Tag ist jede Äußerung kalt.

## Entscheidung

```
alt:  STT → 4B-Klassifikator (alles) → Route
neu:  STT → HA-Sentence-Match ──Treffer──→ ausführen, kein Modell
                               └─Nichttreffer─→ LLM-Agent
```

Umgesetzt ist das mit der Home-Assistant-Option `prefer_local_intents`, ohne eigenen Vermittlungscode. Für alles, was im Haus häufig ist oder eine Aktion auslöst, gibt es eigene Sätze (`custom_sentences`, `intent_script`).

## Begründung

Die Gründe, nach Gewicht geordnet:

1. **Redundanz.** Ein Sentence-Match ist bereits die Klassifikation. Zwei Systeme beantworteten dieselbe Frage, und eines davon tat es deterministisch und ohne Kosten.
2. **Determinismus.** Derselbe Satz trifft immer denselben Intent oder gar keinen. Ein Fehlmatch löst eine echte Geräteaktion aus.
3. **Latenz.** Der Treffer-Pfad kostet mit lokalem whisper konstant ~240 ms für die Erkennung, ohne LLM. Im Alltag läuft die Erkennung heute über einen Cloud-Dienst; whisper steht als Ersatz bereit. Das ist das schwächste Argument, weil der LLM-Pfad selten genug ist.

## Preis

- Die Option `prefer_local_intents` hat eine Historie von Regressionen in Home Assistant. Sie wird nach jedem HA-Update durch einen Routing-Test geprüft, nicht angenommen.
- Überspezifizierte Slots in eigenen Sätzen fallen still an das LLM durch. Die Liste fester Sätze braucht Pflege.

## Prüfung

Jeder feste Satz wird gegen die erwartete Area und den erwarteten Intent geprüft. Der aktuelle Stand ist 106 von 106.

## Folge

Später zeigte sich: Das LLM sagt im zweiten Gesprächszug "erledigt", ohne ein Werkzeug aufzurufen, weil es frühere Antworten nachahmt. Wünsche, die etwas auslösen (Musik, Licht, Spiele), werden deshalb lokal erkannt, bevor ein Modell sie sieht.
