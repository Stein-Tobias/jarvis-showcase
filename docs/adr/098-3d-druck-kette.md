# ADR-098 — 3D-Druck: fertige Modelle oder parametrische Vorlagen, ein Geometrie-Prüfer und kein Druckstart per Sprache

**Datum:** 21.12.2026, Nachträge bis 22.12.2026
**Status:** gebaut und ausgeschaltet. Der Drucker ist gekauft, aber noch nicht geliefert; ein echter Druck steht aus.

## Kontext

Ich möchte Druckteile über Jarvis anstoßen, zum Beispiel einen Handtuchhaken für eine Tür. Es gibt drei Wege zu einem Teil: ein fertiges Modell suchen, eine parametrische Vorlage mit Maßen füllen oder das Modell frei vom LLM zeichnen lassen.

Ein Test vom 18.12. mit dem Agentenmodell ergab: frei gezeichnet waren 0 von 3 Teilen brauchbar, aus einer Vorlage 2 von 2.

Als Prüfer stand ein kleines Open-Source-Werkzeug zur Wahl, das Modelle aus kurzen Skripten baut und je Teil meldet, ob es geschlossen ist, aus wie vielen Stücken es besteht und welchen Begrenzungsquader und welches Volumen es hat. Im Test erkannte es schwebende Teile, ließ aber zwei falsch konstruierte Teile ("Kiste statt Haken") durch. Außerdem meldet es getrennte Stücke nur im JSON, nicht in der Textausgabe.

## Entscheidung

1. **Reihenfolge der Wege:** zuerst ein fertiges Modell suchen, sonst eine parametrische Vorlage (OpenSCAD mit BOSL2), in die das Modell nur Maße einsetzt. Freies Zeichnen ist kein Weg.
2. **Ablauf je Teil:** Jedes Teil wird erzeugt und geometrisch geprüft, und ich sehe es als Vorschaubild. Gedruckt wird nur nach meiner Freigabe für genau diesen Druck. Einen Druckstart per Sprache oder durch den Agenten gibt es nicht.
3. **Der Prüfer prüft die Geometrie, nicht die Absicht.** Er prüft, ob das Teil geschlossen ist, aus genau einem Stück besteht, in den Bauraum mit 256 mm Kantenlänge passt, ein Volumen größer null hat und keine Warnung erzeugt. Ob die Form die gemeinte ist, sehe nur ich auf dem Vorschaubild. Gelesen wird ausschließlich das JSON. Liefert der Prüfer kein Urteil, heißt das Ergebnis "nicht erhoben" und nie "grün".
4. **Alle Werkzeuge sind gepinnt.** Der Prüfer ist per SHA-256 aus den Prüfsummen des Releases festgelegt, BOSL2 an einem Commit und OrcaSlicer per SHA-256. Die Druckerprofile stammen aus dem Quellbaum desselben Tags und liegen im Repo.
5. **Klassen an der Agent-Grenze:** Falls der Agent ein Werkzeug bekommt, sind Entwerfen und Prüfen `frei`, der Upload `confirm` und der Druckstart `destruktiv-gate`. Ein Druck verbraucht Material und läuft stundenlang unbeaufsichtigt; er lässt sich nicht in Minuten zurücknehmen.
6. **Der Drucker läuft ohne Hersteller-Cloud** im LAN-Modus.

## Nachtrag 21.12. — Vorlagen-Bibliothek

Es gibt fünf Vorlagen (Türkantenhaken, Winkel, Wandhaken, Rohrclip, Halter) und einen Katalog mit Parametern, Einheit, Default und Grenzen. Das Werkzeug weist unbekannte Parameter und Werte außerhalb der Grenzen ab, bevor es etwas baut. Im Test wählte das Agentenmodell in 5 von 5 Sätzen die richtige Vorlage mit gültigen Maßen, je in 1–2 s. Eine Antwort kam in einem Codezaun, eine ohne schließende Klammer. Der Entwurfsweg erzwingt deshalb ein JSON-Schema und liest die Antwort zusätzlich tolerant.

## Nachtrag 22.12. — Entwurf aus einem Satz und Aufbereitung für den Drucker

- Ein Satz wie "Haken für eine 4 cm dicke Tür" wird zu Vorlage und Maßen. Das Ergebnis sind ein Vorschaubild, die gewählten Maße und ein STL.
- Ein eigener Container bereitet das Teil mit OrcaSlicer für den Drucker auf. Er ist nur vom Control-Node per SSH mit einem erzwungenen Befehl erreichbar, nimmt STL-Dateien bis 10 MB an und bricht nach 240 s ab.
- Vor jedem Druck prüft das System, ob der Druckweg eingeschaltet ist, ob der Drucker bereit ist und ob passendes Filament geladen ist. Eine Freigabe gilt nur für einen einzigen Druck und nur kurz. Ob der Druck läuft, liest das System danach am Druckerzustand nach; ohne Bestätigung meldet es "unklar" und nie "gestartet".
- Der Druckweg ist in der Konfiguration zweifach abgeschaltet. Eingeschaltet wird erst nach einer gemeinsamen Freigabe im Haushalt und einem ersten harmlosen Testdruck, bei dem ich am Gerät stehe.

## Preis

- Der Prüfer findet keinen Denkfehler in der Form. Die Sicherung dagegen ist das Vorschaubild, kein zweiter Prüfer.
- Der Prüfer ist ein junges Ein-Personen-Projekt. Er sitzt nur als Prüfer in der Kette; fällt er weg, bleiben Suche und Vorlage, und die Prüfung fällt an Slicer und Vorschaubild zurück.
- Die OpenSCAD-Version aus Debian ist alt. Die Rollenprüfung baut deshalb bei jedem Lauf ein BOSL2-Teil und prüft es.

## Prüfung

Logiktests mit Negativtest für die Prüflogik, eine Nachbedingung am Container bei jedem Rollout und für die Bibliothek je Vorlage ein Bau mit Prüfung. Der Weg bis zum Druckstart ist gebaut, aber nie gegen einen echten Drucker gelaufen.
