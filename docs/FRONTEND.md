# Frontend: Seiten, Klickwege, Datenbedarf

Stand: 27.11.2026 · Rolle D (Frontend) · Branch `feature/frontend`

Grundlage: `docs/TASK.md`, Kickoff Folie 2 (Fragen F1–F6), Design-Guideline (DG) §6–§14.
Seitenzuordnung und Klickwege sind ein **Vorschlag des Frontends**, keine Vorgabe von nemetris.

## Für wen

DG §1: „Personen aus Produktion, Qualität und Process Engineering“; im Mittelpunkt „schnelle
Orientierung, nachvollziehbare Analysen und operative Entscheidungen“. Desktop mit Maus und
Tastatur, dichte Darstellung (DG §16). Personas oder Anforderungen je Gruppe gibt es nicht.
Deshalb richtet sich jede Seite nach mindestens einer Frage aus Kickoff Folie 2:

| | Frage |
|---|---|
| F1 | Wie entwickeln sich FTTQ, Nacharbeitsquote und NOK-Rate? |
| F2 | Welche Schraubstellen oder Prozessgruppen sind auffällig? |
| F3 | Verändern sich Drehmoment oder Drehwinkel im Zeitverlauf? |
| F4 | Treten Auffälligkeiten bei bestimmten Varianten oder Werkstückträgern gehäuft auf? |
| F5 | Welche Referenz und welche Fallzahl stützen eine Aussage? |
| F6 | Welche Auffälligkeiten sind so relevant, dass daraus ein Alarm entstehen sollte? |

F5 gilt überall: Jede Kennzahl zeigt Wert, Einheit, Zeitraum, n und Referenz (DG §8).

## Seiten

DG §6 verlangt 8 Bereiche. Varianten und Werkstückträger teilen sich eine Seite mit Umschalter.

| Seite | Route | Fragen | Inhalt | Interaktion | Daten von |
|---|---|---|---|---|---|
| Qualitätsübersicht | `/` | F1, F6 | Kacheln FTTQ, Nacharbeit, NOK (n, Zeitraum, Referenz August); offene Alarme nach Schweregrad; Datenstand | Tooltip mit KPI-Definition | B, C, A |
| Schraubstellenvergleich | `/screw-points` | F2 | Tabelle je Schraubstelle: n, FTTQ, Nacharbeit, NOK, Δ Referenz, offene Alarme | Sortieren; Zeile → Detailbereich (Station, Beschreibung, Grenzwerte, Mediane) | B, C |
| Zeitliche Analyse | `/trends` | F3, F1 | KPI-Verlauf je Tag/Woche; Drehmoment und Winkel je Schraubstelle mit Grenzwerten und Referenzband | Schraubstelle wählen; Tooltip je Punkt (Wert, Zeit, n); Alarm-Markierungen | C, B |
| Gruppenvergleich | `/groups` | F4 | Umschalter Variante / Werkstückträger; Tabelle mit n, Raten, Δ Referenz; Hinweis „zu wenig Daten“ unter Mindestfallzahl | Zeile → Detailbereich (Raten je Schraubstelle) | B |
| Alarmübersicht | `/alarms` | F6 | Titel, Schweregrad (Farbe + Text), Status, Erkennungszeitpunkt, Kontext, Kennzahl (DG §12) | Filter Schweregrad und Status; Zeile → Alarmdetail | C |
| Alarmdetail | `/alarms/[id]` | F6, F5 | Beginn, Schraubstelle/Gruppe, aktueller Wert vs. Referenz, n, Begründung, mögliche Einflussfaktoren, Beobachtung und Interpretation getrennt (DG §12) | „← Alarmübersicht“; vorheriger/nächster Alarm, falls Zeit | C |
| Datenstand | `/imports` | F5 | je Importlauf: Welle, Zeitpunkt, neue / doppelte / fehlerhafte Zeilen | Zeile → Detailbereich (Gründe für fehlerhafte Zeilen); CSV per Drag & Drop oder Dateiauswahl hochladen (siehe unten) | A |

## Klickwege

| Von | Klick auf | Nach (Filter werden übernommen) |
|---|---|---|
| Qualitätsübersicht | KPI-Kachel | Zeitliche Analyse, Verlauf dieser Kennzahl |
| Qualitätsübersicht | Alarmzähler | Alarmübersicht, gefiltert auf den Schweregrad |
| Qualitätsübersicht | Datenstand-Zeile | Datenstand |
| Schraubstellenvergleich | Detailbereich | Zeitliche Analyse bzw. Alarmübersicht für diese Schraubstelle |
| Gruppenvergleich | Detailbereich | Zeitliche Analyse für diese Variante / diesen Werkstückträger |
| Zeitliche Analyse | Alarm-Markierung | Alarmdetail |
| Alarmübersicht | Zeile | Alarmdetail |
| Alarmdetail | Kontext-Links | Zeitliche Analyse (Schraubstelle und Zeitraum des Alarms), Schraubstellen- oder Gruppenvergleich |

Jede Seite ist zusätzlich über die Navigation links erreichbar.

## Seitenübergreifend

- **Filter** (DG §11): Zeitraum, Schraubstelle, Variante, Werkstückträger. Sie stehen in der URL
  (Links lassen sich teilen, Klickwege übernehmen den Kontext), sind sichtbar und lassen sich
  zurücksetzen.
- **Zusatzinformationen:** Tooltip für Kleines (KPI-Definition, Datenpunkt), Detailbereich rechts
  für eine ausgewählte Zeile, eigene Seite für das Alarmdetail. Keine Modals: sie verdecken die
  Daten, mit denen man vergleicht.
- **Zustände** (DG §14): Laden, Leer („keine Daten für diesen Kontext“), Fehler (was ist passiert,
  was kann man tun).
- **Keine Berechnung im Frontend:** Raten, Referenzen, Mindestfallzahlen und Alarme kommen fertig
  aus dem Backend; das Frontend zeigt sie nur an und gibt Filter weiter.

## CSV-Upload per Drag & Drop (Teamidee, nicht in der Aufgabe gefordert)

Die Aufgabe verlangt den Import der Wellen, sagt aber nicht, wie die Dateien ankommen. Ob ein Upload
in der Produktion sinnvoll wäre, ist offen. Für die Demo bereitet das Frontend ihn vor:

- Ablagefläche auf der Seite Datenstand, zusätzlich ein Button „Datei auswählen“ (Tastatur,
  DG §16) und eine sichtbare Fokus-Markierung.
- Das Frontend liest die CSV **nicht** und prüft keine Inhalte: Es schickt die Datei unverändert an
  das Backend (`multipart/form-data`). Validierung, Duplikaterkennung und Import macht A.
- Danach zeigt es das Ergebnis des Imports (neu / doppelt / fehlerhaft mit Gründen) und lädt die
  Liste der Importläufe neu. Während des Uploads ein Ladehinweis ohne erfundene Prozentanzeige
  (DG §14); Fehler mit Text aus dem Fehlercode.

## Was das Frontend von der API braucht (zur Abstimmung mit A, B, C)

Vorschlag, keine Festlegung:

1. **Gleiche Filterparameter** auf allen Analyse-Endpunkten, z. B. `from`, `to`, `screw_point_id`,
   `variant`, `carrier`.
2. **Jede Kennzahl mit Kontext:** Wert, n, Zeitraum, Referenzwert (+ Referenzzeitraum).
3. **Gruppierte KPIs** (B): je Schraubstelle, Variante, Werkstückträger, Tag/Woche; mit einem Flag,
   wenn n unter der Mindestfallzahl liegt.
4. **Zeitreihen** (C): Drehmoment/Winkel je Schraubstelle mit Grenzwerten und Referenzband;
   Platzhalterwerte (TASK.md B11) nach Teamentscheidung behandelt.
5. **Alarme** (C): Liste und Detail mit allen Feldern aus DG §12. Texte wie Begründung als
   strukturierte Codes mit Parametern, nicht als fertige Sätze (das Frontend formuliert sie).
6. **Importläufe** (A): Welle, Zeitpunkt, Anzahl neu / doppelt / fehlerhaft, Gründe. Dazu ein
   Upload-Endpunkt, der eine CSV-Datei annimmt und dasselbe Ergebnis eines Importlaufs zurückgibt.
7. **Filterwerte** (A oder B): Listen der Schraubstellen, Varianten, Werkstückträger.
8. **Stubs zuerst:** Antwort-Schemas und Endpunkte mit leeren Daten früh pushen; dann kann das
   Frontend mit `make types` parallel bauen.
