# DESIGN_GUIDELINE
## Gestaltungsvorgaben für die Hackathon-Webanwendung

**Zielgruppe:** teilnehmende Studierendenteams  
**Version:** 1.1  
**Status:** verbindliche Gestaltungsleitplanken  

> Diese Guideline beschreibt das gewünschte visuelle und ergonomische Zielbild. Sie ist **keine Komponentenbibliothek und keine Implementierungsvorgabe**. Framework, Komponentenstruktur, Visualisierungsbibliothek und CSS-Architektur bleiben Teamentscheidung.

---

# 1. Zielbild

Entwickelt eine sachliche, kompakte und gut bedienbare Webanwendung für das Qualitäts- und Prozessmonitoring einer industriellen Produktion.

Die Anwendung richtet sich an Personen aus Produktion, Qualität und Process Engineering. Im Mittelpunkt stehen schnelle Orientierung, nachvollziehbare Analysen und operative Entscheidungen.

Die Oberfläche soll wirken:

- präzise,
- verlässlich,
- industriell,
- datenorientiert,
- kompakt,
- professionell.

## Grundprinzip

**Klarheit vor Dekoration.**

Farbe und Typografie sollen Bedeutung, Hierarchie und Status vermitteln. Vermeidet übertriebene Dashboard-Effekte, dekorative Widgets, starke Verläufe, Glassmorphism oder Animationen ohne fachlichen Nutzen.

---

# 2. nemetris-Farben

Die folgenden Farben bilden die visuelle Basis der Anwendung.

## Primär- und Neutralfarben

| Rolle | Hex | Verwendung |
|---|---|---|
| **nemetris Orange** | `#F6A900` | primärer Akzent, aktive Elemente, Branding |
| Dunkel / Primärtext | `#21282E` | Text, dunkle Navigation, Kontrastfarbe auf Orange |
| Dunkelgrau | `#42505C` | Sekundärtext, dunkle Flächen |
| Mittelgrau | `#6A7884` | gedämpfter Text |
| Hellgrau | `#D6DCE2` | Rahmen und Trennlinien |
| Hintergrund | `#E9E9EA` | heller Anwendungs-Hintergrund |
| Oberfläche | `#FFFFFF` | Panels, Tabellen und Inhaltsflächen |
| Sekundäre Oberfläche | `#F3F6FA` | Tabellenköpfe, Filter- oder Toolbarbereiche |

## Statusfarben

| Status | Hex | Textfarbe |
|---|---|---|
| **Information** | `#0063B0` | Weiß |
| **Warnung** | `#FFCE0A` | `#21282E` |
| **Erfolg / Normal** | `#6DAA2D` | `#21282E` |
| **Fehler / Kritisch** | `#DF0029` | Weiß |
| **Sonderkategorie** | `#662482` | Weiß |

## Wichtige Farbregeln

- **Orange ist die Marken- und Akzentfarbe, nicht die Warnfarbe.** Warnungen verwenden Gelb `#FFCE0A`.
- Auf nemetris Orange `#F6A900` immer **dunklen Text `#21282E`** verwenden, keinen weißen Text.
- Auf Grün `#6DAA2D` ebenfalls dunklen Text verwenden.
- Auf Rot, Blau und Violett weißen Text verwenden.
- Rot möglichst ausschließlich für Fehler und kritische Zustände einsetzen.
- Status niemals ausschließlich über Farbe darstellen. Ergänzt mindestens Text oder Symbol.

### Beispiel

```text
NORMAL       Grün + Text "Normal"
INFORMATION  Blau + Text "Info"
WARNUNG      Gelb + Text "Warnung"
KRITISCH     Rot  + Text "Kritisch"
```

---

# 3. Light Theme als Standard

Für den Hackathon genügt ein sauber umgesetztes Light Theme.

Empfohlen:

```text
Anwendungshintergrund:  #E9E9EA
Panel/Card:              #FFFFFF
sekundäre Fläche:        #F3F6FA
Primärtext:              #21282E
Sekundärtext:            #6A7884
Border:                  #D6DCE2
Akzent:                  #F6A900
```

Ein Dark Theme ist **optional** und bringt keinen fachlichen Bonus, wenn dadurch weniger Zeit für Analyse, Datenqualität oder Integration verbleibt.

---

# 4. Typografie

## Empfohlene Schrift

```text
Inter, Verdana, Arial, sans-serif
```

Inter kann selbst gehostet oder durch eine lokal verfügbare Systemschrift ersetzt werden. Die Anwendung darf nicht davon abhängen, dass zur Laufzeit ein externer Font-CDN erreichbar ist.

## Größen als Orientierung

| Rolle | Größe | Gewicht |
|---|---:|---:|
| Seitentitel | 28 px | 700 |
| Bereichsüberschrift | 22 px | 600 |
| Panelüberschrift | 18 px | 600 |
| Standardtext | 15 px | 400 |
| Tabellenzelle | 14 px | 400 |
| Caption / Hilfstext | 13 px | 400 |

Für Zahlenspalten wird eine Schrift mit tabellarischen Ziffern empfohlen:

```css
font-variant-numeric: tabular-nums;
```

---

# 5. Abstände und Formen

Verwendet möglichst ein **4-Pixel-Raster**.

Empfohlene Abstände:

```text
4 px
8 px
12 px
16 px
20 px
24 px
32 px
40 px
48 px
64 px
```

## Radien

| Element | Radius |
|---|---:|
| Input / Button | 4 px |
| Panel / Card / Dropdown | 8 px |
| Modal | 12 px |
| Status-Pill | vollständig rund |

Vermeidet zufällige Zwischenwerte wie 13 px oder 21 px.

---

# 6. Seitenstruktur

Die Anwendung soll mindestens folgende Analysebereiche sinnvoll erreichbar machen:

1. Qualitätsübersicht
2. Schraubstellenvergleich
3. zeitliche Analyse
4. Produktvariantenanalyse
5. Werkstückträgeranalyse
6. Alarmübersicht
7. Alarmdetail
8. Datenstand / importierte Datenwellen

## Empfohlener Aufbau

```text
App-Bar / Anwendungstitel
Hauptnavigation
Filter- und Kontextbereich
Hauptinhalt
optionaler Detailbereich
```

Die aktuelle Ansicht muss in der Navigation eindeutig erkennbar sein.

---

# 7. Panels und Inhaltsbereiche

Panels helfen, fachlich zusammengehörige Informationen zu gruppieren.

## Empfehlung

- weiße Panel-Fläche auf hellgrauem Hintergrund,
- 1-px-Rahmen in `#D6DCE2`,
- 8-px-Radius,
- kompakte Innenabstände,
- klare Panelüberschrift.

Für besonders wichtige Bereichsüberschriften kann eine kompakte orange Titelleiste verwendet werden:

```text
Hintergrund: #F6A900
Text:        #21282E
```

**Kein weißer Text auf Orange.**

Orientierungswert für eine kompakte Titelleiste: etwa **32 px Höhe**.

Vermeidet zu viele verschachtelte Cards. Ein Panel soll jeweils eine fachlich zusammengehörige Informationseinheit darstellen.

---

# 8. Kennzahlen

Kennzahlen sollen nicht nur als große Zahl dargestellt werden.

Mindestens sichtbar beziehungsweise eindeutig ableitbar:

- Bezeichnung,
- Wert,
- Einheit,
- Zeitraum,
- Bezugsrahmen,
- Fallzahl, sofern relevant,
- Vergleich oder Referenz, sofern eine Auffälligkeit behauptet wird.

## Beispiel

```text
FTTQ
97,66 %
1.258 Schraubfälle · 15.–20.09.
Referenz August: 97,87 %
```

Eine rote oder gelbe Kennzahl ohne Begründung ist kein ausreichender Alarm.

---

# 9. Tabellen

Tabellen sind ein zentrales Element der Anwendung.

## Anforderungen

- verständliche Spaltenüberschriften,
- numerische Spalten rechtsbündig,
- konsistente Dezimalstellen,
- Fallzahlen sichtbar,
- sinnvoller Default-Sortierung,
- ausgewählte Zeile klar erkennbar,
- Status zusätzlich durch Text oder Symbol kennzeichnen.

## Empfohlene Interaktionen

- Sortieren,
- Filtern,
- Zeile für Detailansicht auswählen,
- bei längeren Listen optional Suche.

Eine leicht dichte Darstellung ist erwünscht. Überdimensionierte Tabellenzeilen vermeiden.

---

# 10. Diagramme und Zeitreihen

Jedes Diagramm muss eine konkrete fachliche Frage beantworten.

## Mindestens enthalten

- aussagekräftiger Titel,
- beschriftete Achsen,
- Einheit,
- Zeitraum,
- Legende bei mehreren Reihen,
- erkennbare Fallzahl beziehungsweise Sample Count,
- Details per Tooltip oder vergleichbarer Darstellung, sofern sinnvoll.

## Zeitreihen

Zeitreihen sollen insbesondere ermöglichen:

- Qualitätsentwicklung über Zeit,
- Veränderungen von Drehmoment oder Winkel,
- Erkennen von Trends und Drift,
- Vergleich mit historischer oder rollierender Referenz,
- Darstellung technischer Grenzwerte.

## Farben in Charts

Für Charts gibt es keine verpflichtende nemetris-Farbpalette.

Beachtet aber:

- Statusfarben haben feste Bedeutung und sollen nicht beliebig als Diagrammfarben verwendet werden.
- Rot sollte in einer Qualitätsanwendung eine kritische Bedeutung behalten.
- Mehrere Datenreihen sollten zusätzlich über Beschriftung, Marker oder Linienstil unterscheidbar sein.

---

# 11. Filter

Sinnvolle Filter sind beispielsweise:

- Zeitraum,
- Schraubstelle,
- Produktvariante,
- Werkstückträger,
- Alarmstatus,
- Schweregrad.

## Anforderungen

- aktive Filter sichtbar machen,
- Filter einfach zurücksetzen können,
- aktuellen Analysekontext eindeutig anzeigen,
- leere Ergebnismenge verständlich darstellen.

Filter dürfen nicht zum Ersatz der Python-Fachlogik werden. Fachliche Kennzahlen und Entscheidungen gehören in das Backend.

---

# 12. Status und Alarme

## Status

Empfohlene Stufen:

```text
Normal
Information
Warnung
Kritisch
Unbekannt
```

## Alarmübersicht

Mindestens:

- Titel,
- Schweregrad,
- Status,
- Erkennungszeitpunkt,
- betroffener Kontext,
- betroffene Kennzahl.

## Alarmdetail

Mindestens:

- Zeitraum beziehungsweise Beginn,
- betroffene Schraubstelle oder Gruppe,
- aktuelle Kennzahl,
- Referenzwert,
- Fallzahl,
- Begründung,
- mögliche Einflussfaktoren,
- Unterscheidung zwischen Beobachtung und Interpretation.

Zusammengehörige Ereignisse sollten sinnvoll zusammengefasst werden. Eine lange Folge nahezu identischer Einzelalarme ist zu vermeiden.

---

# 13. Buttons und Interaktionen

## Primäraktion

```text
Hintergrund: #F6A900
Text:        #21282E
Radius:      4 px
```

## Sekundäraktion

- neutraler Hintergrund,
- dezenter Rahmen,
- normale Textfarbe.

## Gefährliche Aktion

```text
Hintergrund: #DF0029
Text:        Weiß
```

## Bedienbarkeit

- reine Icon-Buttons benötigen Tooltip und zugängliche Bezeichnung,
- fokussierte Elemente müssen sichtbar sein,
- deaktivierte Elemente müssen eindeutig deaktiviert wirken,
- Interaktionen sollen direktes Feedback geben.

---

# 14. Lade-, Leer- und Fehlerzustände

## Laden

Ein einfacher Spinner oder eindeutiger Ladehinweis genügt.

Keine erfundene Prozentanzeige verwenden, wenn kein realer Fortschrittswert existiert.

## Leere Datenmenge

Macht erkennbar, dass für den ausgewählten Kontext keine Daten vorliegen. Eine leere Ansicht darf nicht wie ein technischer Defekt wirken.

## Fehler

Eine Fehlermeldung sollte beantworten:

1. Was ist passiert?
2. Was kann der Anwender jetzt tun?

Technische Stacktraces gehören nicht in die primäre Anwenderanzeige.

---

# 15. Accessibility und Kontrast

Mindestens berücksichtigen:

- ausreichender Textkontrast,
- Status nie allein durch Farbe,
- sichtbarer Fokuszustand,
- beschriftete Eingaben und Buttons,
- sinnvolle Überschriftenstruktur,
- Diagramminformationen nicht ausschließlich über Farbe vermitteln.

Besonders relevant:

```text
Orange #F6A900 + Weiß          → nicht verwenden
Orange #F6A900 + #21282E       → verwenden
Grün   #6DAA2D + #21282E       → verwenden
Rot    #DF0029 + Weiß          → verwenden
Blau   #0063B0 + Weiß          → verwenden
Gelb   #FFCE0A + #21282E       → verwenden
```

---

# 16. Desktop-Zielbild

Die Anwendung ist primär für einen klassischen Desktop- oder Laptop-Arbeitsplatz gedacht.

- Maus- und Tastaturbedienung berücksichtigen.
- Eine vollständige Mobile-/Touch-Optimierung ist nicht erforderlich.
- Informationen dürfen bewusst dichter dargestellt werden als bei einer Consumer-Webseite.
- Die Anwendung soll auch auf einem typischen Notebookbildschirm sinnvoll benutzbar bleiben.

---

# 17. Technische Freiheit

Die Teams entscheiden selbst über:

- Frontend-Framework,
- Komponentenstruktur,
- CSS-Ansatz,
- Chartbibliothek,
- Routing,
- State Management,
- API-Client,
- Testwerkzeuge.

Empfohlen wird:

```text
SvelteKit + TypeScript
optional Tailwind CSS
```

Diese Technologieempfehlung ist kein Bewertungskriterium.

---

# 18. Was nemetris bewusst nicht bereitstellt

- kein Frontend-Starterprojekt,
- keine Komponentenbibliothek,
- keine CSS-Token-Dateien,
- keine fertigen Seitenlayouts,
- kein Mock-Backend,
- kein API-Client,
- kein OpenAPI-Vertrag,
- keine fertigen Charts,
- keine vollständige interne nemetris-Designsystem-Dokumentation.

Die Umsetzung dieser Design Guideline ist Teil eurer Lösung.

---

# 19. Kurzreferenz

## Farben

```text
Orange / Akzent       #F6A900
Dunkel                #21282E
Dunkelgrau            #42505C
Mittelgrau            #6A7884
Hellgrau / Border     #D6DCE2
Hintergrund           #E9E9EA
Fläche                #FFFFFF
Sekundäre Fläche      #F3F6FA

Info                  #0063B0
Warnung               #FFCE0A
Normal / Erfolg       #6DAA2D
Fehler / Kritisch     #DF0029
Sonderkategorie       #662482
```

## Typografie

```text
Inter, Verdana, Arial, sans-serif
Body: 15 px
Tabelle: 14 px
Caption: 13 px
```

## Form

```text
Spacing-Raster: 4 px
Inputs/Buttons: 4 px Radius
Panels:         8 px Radius
Modals:        12 px Radius
```

## Merksatz

**Kompakt. Datenorientiert. Nachvollziehbar. Orange ist Akzent, Statusfarben tragen Bedeutung.**
