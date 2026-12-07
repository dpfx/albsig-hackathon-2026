# Aufgabe: gemeinsames Verständnis des Teams

Stand: 27.11.2026, erstellt mit `/kickoff`; ergänzt 07.12. (Analyse bis Welle 6). Gilt vor der eigenen Lektüre der Dokumente.
Änderungen im Laufe des Tages (Antworten der Organisatoren, Management-Anforderung) hier nachtragen.

Alle Aussagen mit Quelle. **Beobachtung** = aus den Daten gezählt (read-only, nichts importiert),
keine Vorgabe von nemetris. Lücken stehen unter „Offene Fragen“ und werden nicht durch Annahmen gefüllt.

## Quellen

| Kürzel | Datei | Version / Datum |
|---|---|---|
| K1–K9 | `nemetris/01_Studenten_Kickoff.pdf` (Folien 1–9) | 26.11.2026 (PDF-Metadaten) |
| V1–V23 | `Firmenvorstellung_nemetris_und_Hackathon-Aufgabe (1).pdf` (Vorab-Präsentation) | Oktober 2026, „vertraulich“; Folie 17 trägt die aufgedruckte Seitenzahl 5 |
| 03 | `nemetris/03_Studenten_Initialbriefing.md` | ohne Datum |
| 04 | `nemetris/04_Finale_Hackathon_Aufgabe.md` | ohne Datum |
| 07 | `nemetris/07_Datenbeschreibung.md` | ohne Datum |
| DG | `DESIGN_GUIDELINE_Studenten_V1_1.md` | Version 1.1, „verbindliche Gestaltungsleitplanken“ (identisch mit der Kopie in `nemetris/`) |
| CSV | `data/Hackathon_Schraubstellen.csv` (im Backend-Container `/data/…`) | 9,3 MB, 58.520 Datenzeilen; in K9 als `historical_august.csv` angekündigt |
| MGMT | `data/05_Management_Changes.md` (Management-Änderung, „intern bis zur Ausgabe bei T+5:00“) | 27.11.2026 |
| PLC | Legende „PLC-Status: Beschreibung“ (Bildschirmfoto, von Robin ins Team gebracht) | 27.11.2026 |

PDFs, CSV und der Ordner `nemetris/` sind nicht im Git (vertraulich); bei Bedarf im Team weitergeben.

## Abweichungen zwischen den Dokumenten

- Dateiname: K9 nennt `historical_august.csv`, geliefert wurde `Hackathon_Schraubstellen.csv`.
- K3: „Bei erfolgreicher Erstverschraubung sind beide Statuszeilen identisch.“ **Beobachtung:** identisch bis auf `sequence_number` (Status 10 → 1, Status 00 → 2).
- „Prozessgruppen“ kommt in 04 und K2 vor, ist in 07 aber nicht definiert (→ Offene Frage 3).
- Teamgröße: 03 „zwei Teams mit jeweils sechs“, K1 „3 Teams · je 4“, V14 „2–3 Teams mit jeweils 4–6“.
- Format: 07 nennt CSV; Welle 1 (`wave_01_2026_09_01_14`, 01.–14.09., 29.960 Zeilen) kam als Excel-Datei mit denselben 22 Spalten. **Beobachtung:** Excel speichert Codes als Zahlen (`status` 0 statt `00`, `station_plc` 50 statt `050`); der Import ergänzt die führenden Nullen (Stellenzahl wie im August-CSV).

## Anforderungen

### Muss

| # | Anforderung | Quelle |
|---|---|---|
| M1 | Historische Daten persistent importieren und validieren | 04; K5 Nr. 1 |
| M2 | Drei Datenwellen inkrementell übernehmen | 04; K5 Nr. 2; K6 |
| M3 | Doppelimporte kontrolliert verhindern oder behandeln („ohne unkontrollierte Duplikate“) | 04; K5 Nr. 3 |
| M4 | FTTQ, Nacharbeit, NOK und Fallzahlen korrekt berechnen | 04; K5 Nr. 4 |
| M5 | Drehmoment und Drehwinkel (zeitlich) analysieren | 04; K5 Nr. 5 |
| M6 | Schraubstellen, Prozessgruppen, Varianten und Werkstückträger vergleichen; zeitliche Verläufe vergleichen; Varianten und Werkstückträger „als möglichen Kontext untersuchen“ | 04; K5 Nr. 6–7 |
| M7 | Veränderungen / Auffälligkeiten gegenüber einer Referenz erkennen | 04; K5 Nr. 8 |
| M8 | Persistente Alarme mit Kontext, Schweregrad, Referenz, Fallzahl und Begründung | 04; K5 Nr. 9 |
| M9 | Datenbank → Python → API → Web-Oberfläche integriert demonstrieren | 04; K5 Nr. 10 |
| M10 | Echte persistente Datenbank, Python-Backend, HTTP/JSON, dokumentierte Schnittstelle, eigene Web-Oberfläche | 04; K4 „Verbindlich“; V20 |
| M11 | „Fachlogik darf nicht ausschließlich im Frontend liegen. Eine Datenbank darf nicht durch direktes CSV-Rendering ersetzt werden.“ | V19 |
| M12 | Kennzahlen mit Bezeichnung, Wert, Einheit, Zeitraum, Bezugsrahmen, Fallzahl, ggf. Referenz | DG §8 |
| M13 | Diagramme: Titel, Achsen, Einheit, Zeitraum, Legende, Fallzahl; „Jedes Diagramm muss eine konkrete fachliche Frage beantworten.“ | DG §10 |
| M14 | Alarmübersicht (Titel, Schweregrad, Status, Erkennungszeitpunkt, Kontext, Kennzahl) und Alarmdetail (Beginn, Schraubstelle/Gruppe, aktuelle Kennzahl, Referenzwert, Fallzahl, Begründung, mögliche Einflussfaktoren, Beobachtung vs. Interpretation) | DG §12 |
| M15 | Übrige Gestaltungsregeln der Design Guideline (Farben, Light Theme, kein Font-CDN zur Laufzeit, Lade-/Leer-/Fehlerzustände) | DG §2–§16 |
| M16 | KI-Dokumentation, maximal eine Seite: Werkzeuge, wesentliche Prompts oder Nutzungskategorien, übernommene Vorschläge, menschliche Prüfung, veränderte oder verworfene Empfehlungen | K7; V21 |
| M17 | **Management-Anforderung (T+5:00):** bei einem Alarm E-Mail verschicken; weitere Benachrichtigungskanäle (z. B. Slack, Teams) sollen später möglich sein. Vorerst nur E-Mail, so einfach wie möglich. Umgesetzt: Kanäle mit `type` + `config` (`/api/notification-channels`, Typ `email`), Versand nur bei neuen Alarmen, Auswertung automatisch nach jedem Import (Event von Rolle A), lokal Mailpit unter <http://localhost:8025> | mündlich, 27.11. (vom Team weitergegeben) |
| M18 | **Management-Änderung (T+5:00):** „Die Produktion erhält inzwischen zu viele Einzelmeldungen. Ab sofort sind Alarmqualität, Priorisierung und verständliche Begründung wichtiger als die reine Anzahl erkannter Auffälligkeiten. Fachlich zusammengehörige Ereignisse sollen, soweit sinnvoll, gebündelt und nach Schweregrad priorisiert werden.“ Umgesetzt siehe Frage 13 (Bündeln je Station, kritisch sofort / Warnung erst ab 2 Tagen, Mail nur bei neu oder Eskalation, Mindest-Schweregrad je Kanal, Prioritätsreihenfolge, Mail mit Zusammenfassung zuerst) | MGMT |

### Soll (Empfehlungen)

- Fragen aus K2 beantworten: Entwicklung von FTTQ, Nacharbeitsquote, NOK-Rate; auffällige Schraubstellen/Prozessgruppen; Drehmoment/Winkel im Zeitverlauf; Häufung bei Varianten/Werkstückträgern; welche Referenz und Fallzahl eine Aussage stützen; welche Auffälligkeit ein Alarm wird. Dazu V15: „Seit wann besteht eine Veränderung?“
- Fehlalarme vermeiden; zusammengehörige Ereignisse zusammenfassen, keine lange Folge nahezu identischer Einzelalarme (03; DG §12).
- Zeitreihen mit historischer oder rollierender Referenz und technischen Grenzwerten (DG §10).
- Datenmodell und API-Grundsätze früh gemeinsam festlegen; zuerst ein End-to-End-Pfad mit echten Daten; früh integrieren; „mindestens einige Kernprüfungen“ automatisieren; Fallzahlen und Referenzen sichtbar halten; Zeit für Demo und Fachgespräch reservieren (K8).
- Relationale DB, SvelteKit + TypeScript, Tailwind, OpenAPI, Git (K4; V20). Im Repo bereits so umgesetzt.

### Nicht gefordert

Benutzerverwaltung, produktive SPS-/MES-Anbindung, Cloud-/Hochverfügbarkeitsbetrieb, automatische Maschinensteuerung, produktionsreife Enterprise-Infrastruktur (K5); spezialisierte Zeitreihendatenbank (04); Mobile-/Touch-Optimierung (DG §16).

## KPI-Definitionen (wörtlich)

Aus 07, „Fachliche Definitionen“:

- Schraubfall: `product_id + screw_point_id`
- Status 10: erster Versuch
- Status 00: finales Ergebnis
- Nacharbeit: Status 10 mit `attempt_count > 1`
- FTTQ: Status 10 mit `attempt_count == 1`

Aus K3: „Bei erfolgreicher Erstverschraubung sind beide Statuszeilen identisch. Bei Nacharbeit enthält Status 10 den ersten und Status 00 den finalen Versuch.“

- **NOK / NOK-Rate:** keine Definition vorhanden (→ Offene Frage 1).
- **Nenner der Quoten:** nicht angegeben. DG §8 zeigt als Beispiel „FTTQ 97,66 % · 1.258 Schraubfälle · 15.–20.09. · Referenz August: 97,87 %“. **Beobachtung:** 28.636 / 29.260 Schraubfälle = 97,87 %. Das passt zu „alle Schraubfälle als Nenner“, ist aber noch zu bestätigen (→ Offene Frage 2).

## Daten

### Format (07)

Semikolon, Dezimalkomma, UTF-8 mit BOM, ISO-8601-Zeitstempel. **Beobachtung:** Zeilenende CRLF, Zeitstempel ohne Zeitzone.

### Lieferungen (07, K3, K6)

August (03.08.–31.08.2026) ist die historische Referenz: 2.926 Produkte, 29.260 Schraubfälle, 58.520 Statusdatensätze, 10 Schraubstellen, 37 Produktvarianten, 36 Werkstückträger (K3). September kommt in drei chronologischen, nicht überlappenden Wellen (07) um T+2:00, T+4:15 und T+6:00 (K6).

### Spalten

07 nennt nur: „22 Felder zu Produktionszeitpunkt, Batch, pseudonymisiertem Produkt, Variante, Werkstückträger, Schraubstelle, Versuch/Status, Drehmoment und Winkel.“ Einheiten Nm und ° ergeben sich aus den Spaltennamen und den Achsen in V17. Alle übrigen Angaben in der Tabelle sind **Beobachtungen** aus dem August.

| Spalte | Beobachtung |
|---|---|
| `production_timestamp` | ein Wert je Produkt; Status 10 und 00 haben denselben Zeitpunkt |
| `ingestion_batch` | nur `historical_2026_08` |
| `product_id` | `PRODUCT-000001` … `PRODUCT-002926`; Reihenfolge ≠ Zeitreihenfolge |
| `product_variant` | 37 Werte (Muster `FS-######-###`), je Produkt konstant |
| `fixture_carrier` | 36 Werte 202–238 (228 fehlt), je Produkt konstant (nicht garantiert, s. Frage 14) |
| `screw_point_id` / `position_number` | 10 Schraubstellen, Nummer = Positionsnummer |
| `sequence_number` | Status 10 → 1, Status 00 → 2; bei 3 Produkten 3/4 (`PRODUCT-001339`, `-002492`, `-002745`) |
| `station` | 50, 60, 80, 120; konstant je Schraubstelle |
| `station_plc` | 050, 060, 070, 080, 120, 130; wechselt innerhalb einer Schraubstelle (B13) |
| `description` | 6 Texte; wechselt bei A-FS-7/8 (B13) |
| `status` | 10 / 00 |
| `plc_status` | I / N im August. Bedeutung laut PLC: C = Nachgearbeitet, I = OK, M = Manuell, N = NIO, V = Nicht übertragen, X = Nicht benutzt (→ Frage 4) |
| `attempt_count` | nur 1 oder 2 |
| `torque_min_nm`, `torque_max_nm`, `angle_min_deg`, `angle_max_deg` | konstant je Schraubstelle (Tabelle unten) |
| `torque_actual_nm`, `angle_actual_deg` | Platzhalter-ähnliche Werte 0,00 / 99,99 Nm und 999,99° (B11) |
| `torque_status`, `angle_status` | 00 / 01; Bedeutung nicht angegeben |

### Schraubstellen (Beobachtung, August, n = 2.926 Schraubfälle je Schraubstelle)

| Schraubstelle | Station | Beschreibung | Drehmoment min–max | Winkel min–max | Median Nm / ° | Nacharbeit |
|---|---|---|---|---|---|---|
| A-FS-7 | 50 | Ground Strap EPS to Steering Gear¹ | 10,2–13,8 Nm | 10–200° | 12,07 / 15,93 | 126 (4,31 %) |
| A-FS-8 | 50 | Ground Strap EPS to Front Frame¹ | 10,2–13,8 Nm | 10–200° | 12,05 / 47,58 | 61 (2,08 %) |
| A-FS-9 | 60 | Steering Gear to Front Frame | 111,3–205,0 Nm | 75–105° | 153,3 / 89,74 | 0 |
| A-FS-10 | 60 | Steering Gear to Front Frame | 111,3–205,0 Nm | 75–105° | 152,3 / 89,74 | 0 |
| A-FS-11 | 60 | Steering Gear to Front Frame | 111,3–205,0 Nm | 75–105° | 150,8 / 89,73 | 0 |
| A-FS-13 | 80 | KBB EPS Primär | 6,8–9,2 Nm | 5–200° | 8,06 / 80,38 | 65 (2,22 %) |
| A-FS-21 | 120 | ARB to Front Frame | 85,0–115,0 Nm | 5–120° | 100,3 / 78,26 | 85 (2,90 %) |
| A-FS-22 | 120 | ARB to Front Frame | 85,0–115,0 Nm | 5–120° | 100,2 / 83,32 | 85 (2,90 %) |
| A-FS-23 | 120 | ARB to Front Frame | 85,0–115,0 Nm | 5–120° | 100,3 / 58,40 | 101 (3,45 %) |
| A-FS-24 | 120 | ARB to Front Frame | 85,0–115,0 Nm | 5–120° | 100,3 / 59,33 | 101 (3,45 %) |

¹ Bis etwa 06.08. lautet die Beschreibung „Ground Strap EPS to Steering Gear and Front Frame“ (B13). Mediane über alle Zeilen.
Gesamt: 624 Nacharbeitsfälle von 29.260 = 2,13 %; FTTQ 97,87 %.

Sollwerte, Toleranzen vs. Grenzwerte und Alarmschwellen sind in keinem Dokument angegeben (→ Offene Fragen 12 und 13).

### Weitere Beobachtungen

- **B1** Zeitraum 03.08. 09:25:01 bis 31.08. 23:14:39, 23 Produktionstage (keine Daten an Sonntagen sowie am 08.08. und 15.08.). Die Menge steigt im Monat stark: 120 Zeilen am 07.08., 5.560 am 25.08.
- **B2** Jeder Schraubfall hat genau eine Zeile Status 10 und eine Zeile Status 00. Keine leeren Felder, keine exakten Doppelzeilen, alle Zahlen lesbar.
- **B3** `attempt_count` ist in beiden Zeilen eines Schraubfalls gleich. Da nur 1 oder 2 vorkommt, ergänzen sich FTTQ und Nacharbeit im August zu 100 %.
- **B4** Für Nacharbeit gibt es keinen eigenen Zeitstempel: Status 10 und 00 tragen denselben Zeitpunkt.
- **B7** `plc_status N` gibt es nur in 612 Zeilen, alle Status 10 mit `attempt_count 2`; `torque_status 01` steht genau in diesen 612 Zeilen. Status 00 ist im ganzen August `plc_status I`.
- **B8** 12 Nacharbeitsfälle haben einen Erstversuch mit `plc_status I`, `torque_status 00` und `angle_status 00` (A-FS-7: 6, A-FS-8: 3, A-FS-13: 3).
- **B9** 39 Zeilen von A-FS-7 haben `angle_status 01` bei `plc_status I` und `torque_status 00` (19 × Status 10, 20 × Status 00). Stichprobe: Winkel 8,3–9,9° bei `angle_min_deg` 10°.
- **B10** Status und Grenzwerte decken sich nicht ganz: 62 Status-10-Zeilen haben `torque_status 01` bei Drehmoment innerhalb min–max, 98 Zeilen `angle_status 01` bei Winkel innerhalb min–max.
- **B11** In den N-Zeilen kommen vor: Drehmoment 0,00 (30×) und 99,99 (14×), Winkel 999,99 (418×). Sie verzerren Mittelwert und Streuung (z. B. A-FS-13: Mittelwert 8,10, Standardabweichung 2,76 Nm, Median 8,06 Nm).
  **Präzisierung (Zählung über die ganze CSV, 27.11.):** Alle 612 `N`-Zeilen haben `torque_status=01` **und** `angle_status=01`. Nur 418 davon haben den Winkel-Platzhalter 999,99°. `torque_actual_nm` ist in den NIO-Zeilen meist **kein** fester Platzhalter, sondern ein beliebiger Wert weit unter `torque_min_nm` (Beispiele: 0,2 / 0,4 / 1,31 / 11,3 / 30,3 / 31,1 Nm bei Sollbereich 85–115 bzw. 10,2–13,8 Nm). NIO-Zeilen deshalb über `plc_status=N` erkennen, nicht über einen Vergleich mit festen Platzhalterzahlen, und für Drehmoment-/Winkelstatistiken ausschließen. Hinweis: Die CSV hat CRLF-Zeilenenden; wer die letzte Spalte (`angle_status`) ohne Entfernen des `\r` vergleicht, findet keine Treffer.
- **B12** Grenzwerte sind je Schraubstelle konstant; es gibt 4 Grenzwertgruppen.
- **B13** Stammdatenwechsel: `station_plc` von A-FS-7 ist 050 bis 06.08., danach 130. Die Beschreibungen von A-FS-7/8 ändern sich um den 06.08. A-FS-9/10/11 haben bei 17 Produkten (19.–22.08.) `station_plc` 070 statt 060.
- **B14** Nacharbeit tritt paarweise auf: A-FS-21 + A-FS-22 und A-FS-23 + A-FS-24 haben identische Anzahlen und erscheinen gemeinsam. 401 von 2.926 Produkten haben mindestens einen Nacharbeitsfall.
- **B15** Die Varianten sind sehr ungleich verteilt: 1 bis 586 Produkte je Variante (Median 11; 9 Varianten mit nur 1 Produkt). Werkstückträger haben je 77–86 Produkte, außer 234: 35 Produkte, erst ab 25.08.
- **B16** A-FS-9/10/11: keine Nacharbeit. Das Drehmoment streut breit (Standardabweichung ca. 12–13 Nm), der Winkel eng (ca. 0,25°). V17: „Der Drehwinkel dient zusätzlich der Überwachung.“ Eine Interpretation ist offen.
- **B17** Nacharbeitsquote je ISO-Kalenderwoche. Das sind Hinweise, keine Alarme: frühe Wochen haben kleine n, die Produktion läuft hoch.

  | Schraubstelle | KW32 (n=236) | KW33 (n=449) | KW34 (n=789) | KW35 (n=1.190) | KW36 = nur 31.08. (n=262) |
  |---|---|---|---|---|---|
  | A-FS-7 | 8,05 % | 14,92 % | 2,79 % | 1,34 % | 0,76 % |
  | A-FS-13 | 0,42 % | 2,00 % | 2,66 % | 1,18 % | 7,63 % |
  | A-FS-23/24 | 15,25 % | 7,57 % | 1,14 % | 1,43 % | 1,91 % |

### Welle 1 (Beobachtung, 27.11., `Hackathon_Wave_1_Schraubstellen.xlsx`)

Ausgewertet über die API, nach Import in die lokale Datenbank.

- **W1** 29.960 Zeilen, `ingestion_batch = wave_01_2026_09_01_14`, 01.09. 00:30 bis 14.09. 23:42, 1.498 Produkte = 14.980 Schraubfälle. Import: 0 Duplikate, 0 abgelehnt. Wieder nur `plc_status` I und N.
- **W2** FTTQ 98,70 % (August 97,87 %), Nacharbeit 1,30 % (2,13 %), finale NOK 0 (August 20). Alle finalen Zeilen sind I/00/00.
- **W3** Nacharbeit je Schraubstelle niedriger als im August, außer **A-FS-8: 3,34 % (50 / 1.498) statt 2,08 %**.
- **W4** **3 Produkte am 09.09. 09:49–09:50** (PRODUCT-003222, -003224, -003225) liefen an allen vier Schraubstellen von Station 120 mit **anderen Grenzwerten**: 110–145 Nm und 75–105° statt 85–115 Nm und 5–120°. Drehmoment 114,6–125,2 Nm, Status OK. Sie lösten zunächst einen kritischen Streuungsalarm aus (Fehlalarm). Seitdem vergleicht die Analyse nur noch Messungen mit dem Referenzprogramm (siehe Frage 13); die 3 Produkte stehen unter `other_programs`.
- **W5** Winkel A-FS-8: Die Streuung war vom 29.08. (also schon in der Referenz) bis 04.09. 1,8- bis 3-fach erhöht und am 10.09. 1,8-fach, seit 11.09. normal (0,8- bis 1,2-fach). Median 47,5° (August) → 49,1°. Ein Streuungsalarm entstand und wurde wieder aufgelöst, weil der letzte Tag normal ist. Passt zu W3 und dazu, dass im August 23 von 61 Nacharbeitsfällen an A-FS-8 „Winkel zu hoch“ hatten. Ursache nicht bekannt.
- **W6** 11 der 194 NIO-Erstversuche haben `angle_status 00` (im August hatten alle 612 eine 01).

### Welle 2 (Beobachtung, 27.11., `Hackathon_Wave_2_Schraubstellen.xlsx`)

- **W7** 25.160 Zeilen, `ingestion_batch = wave_02_2026_09_15_20`, 15.09. 00:12 bis 20.09. 23:48, 1.258 Produkte = 12.580 Schraubfälle. Import: 0 Duplikate, 0 abgelehnt. Wieder nur `plc_status` I und N; alle finalen Zeilen I/00/00.
- **W8** FTTQ 97,66 % (Welle 1 98,70 %, August 97,87 %), Nacharbeit 2,34 %, finale NOK 0. **Das ist genau das Beispiel aus DG §8** („FTTQ 97,66 % · 1.258 Schraubfälle · 15.–20.09. · Referenz August: 97,87 %“). 97,66 % ergibt sich nur pro Schraubfall (12.580 Fälle); pro Produkt wären es 86,96 %. Die „1.258“ im Beispiel sind die Produkte (→ Frage 2).
- **W9** **A-FS-21 und A-FS-22: Nacharbeit 8,43 % (106 / 1.258)**, August 2,90 %, Welle 1 1,74 %. Pro Tag: bis 16.09. 1–3 %, dann **17.09. 7,6 %, 18.09. 12,9 %, 19.09. 18,6 %**, 20.09. 12,9 % (n = 62, angebrochen). Gründe: alle NIO mit Drehmoment zu niedrig, 92 von 99 ohne Winkelwert, d. h. das Sollmoment wurde nicht erreicht. Alle Varianten betroffen (6–12 %). Einzelne Werkstückträger (224, 220, 228) 21–29 %, aber nur n = 17–36 je Träger: Hinweis, kein Beleg. Ursache nicht bekannt.
- **W10** Die bisherigen Alarme (Mittelwert/Streuung der OK-Erstversuche) meldeten W9 **nicht**, weil NIO-Erstversuche dort bewusst nicht einfließen. Daraufhin Alarm auf die Nacharbeitsquote ergänzt (Frage 13): Alarm 3, kritisch, Station 120 (A-FS-21, A-FS-22), Beginn 17.09., 12,69 % (99 / 780) seit Beginn gegenüber 2,90 %, Faktor 4,4; Mail verschickt.
- **W11** Wieder 1 Produkt an Station 120 mit anderem Programm (110–145 Nm, 15.09. 07:01); zusammen mit W4 jetzt 4 Produkte.
- **W12** An den übrigen Schraubstellen ist die Nacharbeit gleich oder niedriger als im August (z. B. A-FS-7 0,79 %, A-FS-8 2,46 %, A-FS-23/24 0,95 %).

### Analyse bis Welle 6 (Beobachtung und Erkennungsregeln, 07.12., Branch `robin`)

Daten 03.08.–25.11.2026, ausgewertet über die API. Beobachtungen sind gezählt, keine bestätigten
Ursachen. ✔ = die App findet es automatisch (Befunde bzw. Alarme), ✘ = nur im Chart sichtbar oder nicht erkannt.

- **A1 ✔** Nacharbeitswelle Station 120 (A-FS-21/22) 17.09.–28.10., Faktor 3,1 (9,1 % gegen 2,9 %, n = 13.424), kritischer Alarm. **Werkstückträger 230** hat dort
  18,7 % Nacharbeit (68 / 363) gegenüber 8,9 % bei allen anderen Trägern im selben Zeitraum.
- **A2 ✔** WT 230 auch an A-FS-13 auffällig (08.–14.09., 12 von 36 = 33 % gegen 1,4 %, eigener kritischer
  Alarm) und an A-FS-21/22 (14.–20.10., Befund im Alarm von A1).
- **Alarme** (07.12. aus leerer Tabelle neu ausgewertet): genau diese 3 Alarme (A1, A2 an A-FS-13 und
  Streuung Winkel A-FS-8 01.–10.09.), alle vorbei, also ohne Mail. Die früheren Fehlalarme
  (09.09. Station 120, Streuung A-FS-7) entstehen mit den heutigen Regeln nicht mehr.
- **A3 ✔** Programmwechsel (neuer Grenzwertsatz) an A-FS-7/8 und das Nebenprogramm 110–145 Nm an
  A-FS-21–24 (vgl. W4). Jedes Programm wird mit eigener Referenz verglichen.
- **A4 ✔** 14 Produkte mit finalem `plc_status I` bei `torque_status` und `angle_status 01` und 0 Nm / 0°
  (ab 21.09.; A-FS-7 10×, A-FS-13 3×, A-FS-8 1×; nie im August). Zählen als finale NOK.
- **A5 ✔** A-FS-23, 24.11., PRODUCT-031397: Erstversuch 155,97 Nm bei Grenzen 85–115 Nm, trotzdem
  `plc_status I`, Kennungen 00; die Endergebniszeile desselben Versuchs (`attempt_count 1`) sagt 100,2 Nm.
- **A6 ✔** Streuung Drehwinkel A-FS-8 (vgl. W5); A-FS-9 Drehmoment ab September (Beginn erkannt 23.09.,
  im Chart eher 16./17.09.); A-FS-23/24 Winkel Sep.–Okt. innerhalb der Toleranz, normal ab 28.10. (Hinweise).
- **A7 ✔** 2 Produkte am 16.11. mit `attempt_count 0` und `plc_status C` und leerem `station_plc`:
  beim Import abgewiesen (`missing_value`, Seite Datenstand).
- **A8 ✘** November: Drehmoment/Winkel an A-FS-9/10/11 und Winkel an A-FS-8 driften langsam
  (+0,5 bis 0,8 s). Ein Trend-Detektor wurde getestet und verworfen (vereinzelte, doppelte Treffer).
- **A9 ✘** WT 216 ab 12.11. und WT 229 ab 14.11. nicht mehr im Umlauf; A-FS-9 16.–28.09. mit anderer
  Messauflösung. Nur Datenfakten, keine Erkennung.

Erkennungsregeln (Team-Entscheidung Robin, 07.12.; Parameter in `backend/app/services/`):

- **Auffälliger Werkstückträger** (`carrier_anomaly`, `carriers.py`): 7-Tage-Fenster, exakter
  Binomialtest gegen alle anderen Träger derselben Tage und Schraubstelle, p < 1e-6, mindestens
  4 Nacharbeitsfälle und mindestens 3-fache Quote; kritisch ab 10-fach. Wird zum Alarm wie die anderen.
- **Auffällige Gruppen** (`conspicuous_groups`): Für einen Nacharbeitsbefund oder Alarm werden Träger
  und Varianten mit mindestens doppelter Quote gegenüber dem Rest desselben Zeitraums genannt
  (p < 1e-6, ≥ 4 Fälle, höchstens 5). Ersetzt die Liste „neuer Varianten/Träger“ als Einflussfaktoren.
- **Programm** = Satz der Grenzwerte; je Tag zählt das häufigste Programm. Jedes Programm hat eine
  eigene Referenz (August, sonst die ersten 7 Tage des Programms mit ≥ 30 Werten).
- **Zonen:** Eine Lageverschiebung zählt über die Zonen nur, wenn die neue Zone schlechter ist als die
  Zone, in der die Referenz selbst liegt.
- **Plausibilität** (Hinweis, kein Alarm): IO trotz NIO-Kennungen (A4) und IO-Zeile mit Wert außerhalb
  der eigenen Grenzen bei Kennung 00 (A5); jeweils mit Produkt-IDs zum Prüfen.

## Abgabe und Ablauf

- **Zeitplan (K6):**
  - T+0:00: Aufgabe, Datenbeschreibung, historische Daten
  - T+2:00: neue Produktionsdaten
  - T+4:15: weitere Produktionsdaten
  - T+5:00: zusätzliche Management-Anforderung
  - T+6:00: weitere Produktionsdaten
  - T+7:15: Code Freeze
  - T+7:30: Präsentationen und Fachgespräch
  - Mittagspause laut K8, Zeitpunkt nicht genannt.
- **Abgabe:** Live-Demo des integrierten Systems und Fachgespräch (V14; K6), dokumentierte API (K4), KI-Dokumentation mit max. 1 Seite (K7). Es gibt interne Abnahmetests, die vorab nicht bekannt sind (03; V22).
- **Bewertung (K7, 100 Punkte):**
  - 35: Datenmodell, Architektur und Verarbeitung
  - 30: Qualitäts- und Ursachenanalyse
  - 20: Monitoring, Alarmierung und Robustheit
  - 15: Oberfläche, Änderung, KI und Präsentation
- **Leitsätze:**
  - „Qualität zählt mehr als Feature-Menge“ (K7)
  - „Nicht die Menge der KI-Nutzung wird bewertet, sondern Transparenz, Validierung und verantwortliche Integration.“ (V21)
  - „Baut nicht die größte Lösung. Baut die Lösung, deren Ergebnisse ihr am Ende überzeugend erklären könnt.“ (K9)
  - „Korrelation ist ein Hinweis, aber nicht automatisch ein Beweis für eine technische Ursache.“ (K2)
  - „Ein Messwert innerhalb technischer Grenzwerte bedeutet nicht automatisch, dass sich ein Prozess nicht verändert.“ (V16)

## Offene Fragen (an die Organisatoren)

Blockierend für die Kennzahlen:

1. **NOK-Rate:** Wie ist NOK definiert? Mögliche Kandidaten sind `plc_status = N`, `torque_status` / `angle_status = 01`, ausgewertet auf Status 10 oder Status 00. Auf Status 00 wäre NOK im August 0 (B7).

   **Team-Entscheidung (Rollen B+C, 27.11., von den Organisatoren noch nicht bestätigt):**
   - *Erstversuch-NOK* (Schraubfall braucht einen 2., 3., … Versuch) ist zahlengleich mit der
     Nacharbeitsquote (Status 10 mit `attempt_count > 1`). Das ist keine eigene Kennzahl.
   - *Finale NOK-Rate* (Lernleitfaden Abschnitt 04: „endgültig NOK / abgeschlossene Aufgaben“):
     Ein Schraubfall ist final NOK, wenn seine Status-00-Zeile **irgendeinen** Grund trägt. Die API
     liefert die Gründe mit (`final_nok_reasons`, ein Fall kann mehrere haben):
     - `plc_nio`: `plc_status=N` (NIO laut PLC-Legende, Frage 4)
     - `plc_unconfirmed`: `plc_status` V, X, M oder ein unbekannter Code (die Steuerung meldet kein OK)
     - `torque`: `torque_status=01`
     - `angle`: `angle_status=01`

     `I` (OK) und `C` (Nachgearbeitet, gilt als OK nach Nacharbeit; die Nacharbeit zählt über
     `attempt_count`) sind kein Grund. Das gilt unabhängig von der Zahl der Versuche. Der Wert wird
     bei jeder API-Abfrage live berechnet, nichts wird zusätzlich gespeichert. Die Regel steht an
     einer Stelle: `final_nok_reasons` in `backend/app/services/kpi.py`.
   - **Beobachtung August:** 20 von 29.260 Schraubfällen sind final NOK (0,07 %), alle an A-FS-7
     und alle über `angle_status=01` (B9). `plc_status=N` und `torque_status=01` kommen auf Status
     00 nie vor.
   - **Überschneidung mit FTTQ:** 19 dieser 20 Fälle haben `attempt_count=1`. Nach der Definition
     aus 07 zählen sie als FTTQ (sofort OK), das Flag sagt aber NOK. Wir behalten beide
     Definitionen wie geliefert und weisen die Überschneidung aus (→ Frage 7).
   - **Gründe mit Richtung** (`attempt_reasons`): ob eine Zeile NOK ist, entscheidet nur der
     gelieferte Status (PLC-Code und die zwei Flags, Lernleitfaden 03: nicht überschreiben). Die
     Werte liefern nur die Richtung: `torque_low` / `torque_high` / `torque_flag` (Flag 01, Wert
     innerhalb der Grenzen, B10), `angle_low` / `angle_high` / `angle_flag`, `angle_no_value`
     (999,99°). Dieselbe Regel erklärt die **Nacharbeit** über den Erstversuch (`rework_reasons`
     in `/api/kpi`, `unexplained` bei Erstversuch ohne Kennung, B8). August: A-FS-7 meist NIO mit
     Drehmoment zu niedrig, Station 120 fast nur Drehmoment zu niedrig ohne Winkel, A-FS-8 oft
     Winkel zu hoch; die 20 finalen NOK sind alle `angle_low`.
   - Getestet mit Handrechnungen aus dem Lernleitfaden (W001–W004: 25 %; 200-Aufgaben-Fallstudie:
     1 %) und der August-Referenz (20 / 29.260).
2. **Nenner** von FTTQ und Nacharbeitsquote: alle Schraubfälle? Das Beispiel in DG §8 passt dazu.
   **Beobachtung (W8):** Das DG-Beispiel ist Welle 2; FTTQ 97,66 % ergibt sich nur mit allen Schraubfällen als Nenner (pro Produkt 86,96 %). Der Nenner ist damit bestätigt. Offen für die Anzeige: Das Beispiel nennt als Fallzahl 1.258 (= Produkte), die API liefert n = 12.580 Schraubfälle. Welche Zahl die Oberfläche zeigt, ist noch zu entscheiden.
3. **Prozessgruppe:** Welche Spalte ist gemeint: `station`, `station_plc` oder `description`? Die beiden letzten wechseln innerhalb einer Schraubstelle (B13).

Wichtig für Analyse und Alarme:

4. Bedeutung von `plc_status` I/N und `torque_status` / `angle_status` 00/01. Gibt es Kriterien jenseits von min–max (B10)?

   **Teilantwort `plc_status` (PLC, 27.11.):**

   | Code | Bedeutung |
   |---|---|
   | C | Nachgearbeitet |
   | I | OK |
   | M | Manuell |
   | N | NIO (nicht in Ordnung) |
   | V | Nicht übertragen |
   | X | Nicht benutzt |

   - **Beobachtung August:** Nur `I` und `N` kommen vor (B7). Nachgearbeitete Schraubfälle tragen
     auf Status 00 `I`, nicht `C`.
   - **Umgesetzt (Rollen B+C, 27.11.):** Bezeichnung im Code auf „NIO“ korrigiert. Für Mittelwert
     und Streuung zählen jetzt nur noch Erstversuche mit `plc_status=I`, also Messungen, die die
     Steuerung als OK bestätigt. N (oft Platzhalter, B11) sowie V, X und M (keine bestätigten
     Messwerte) fallen dort heraus, zählen aber weiter als NOK (Frage 1). Für den August ändert
     das nichts, weil dort nur I und N vorkommen.
   - Weiterhin offen: Bedeutung von `torque_status` / `angle_status` 00/01 und Kriterien jenseits
     von min–max (B10). Ob die Wellen weitere Codes (C, M, V, X) enthalten, ist unbekannt; der
     Import speichert unbekannte Codes wie geliefert.
5. Bedeutung von 0,00 / 99,99 Nm und 999,99° (Abbruch?). Sollen diese Werte aus den Drehmoment- und Winkel-Statistiken heraus (B11)?
6. Warum haben 12 Nacharbeitsfälle einen Erstversuch mit I/00/00 (B8)?
7. Sind die 20 finalen Zeilen von A-FS-7 mit `angle_status 01` bei `plc_status I` OK oder NOK (B9)? Das Team zählt sie vorläufig als NOK (siehe Frage 1). 19 davon haben `attempt_count=1`, zählen also gleichzeitig als FTTQ.
8. Ist der Stammdatenwechsel (B13) eine echte Prozessänderung oder nur Datenpflege?
9. Referenz: der ganze August oder ohne die Hochlaufphase? Ist eine rollierende Referenz erwünscht (DG §10 nennt beide)?
   Umgesetzt: Standard ist der ganze August (`ingestion_batch = historical_2026_08`). Über `reference_from` / `reference_to` lässt er sich einschränken.
   **Beobachtung (27.11., `/api/findings` mit 24.–31.08. gegen 10.–21.08.):** Der Winkel an A-FS-23 und A-FS-24 liegt seit etwa 26.08. um ca. 15° (≈ 1,7 s) höher, an beiden Stellen gleichzeitig (vgl. B14). Der Winkel an A-FS-8 streut dort etwa 2,4-mal so stark. Damit ist auch das Ende des August keine stabile Referenz für diese Stellen. Ursache nicht bekannt.
   **Prüfung einer engeren Referenz (27.11., Rollen B+C):** Kein fester Zeitraum ist für alle Schraubstellen „normal“. Winkel A-FS-7 (Median): 03.–16.08. ≈ 43–45°, **17.–30.08. ≈ 14–15°**, ab 31.08. ≈ 33–35°. Winkel A-FS-23/24: Sprung am 26.08. (≈ 59° → 77°), seitdem dauerhaft. Nacharbeit A-FS-21/22 im Zeitraum 17.–25.08. höher (3,9 %) als im ganzen August (2,9 %).
   - Referenz 17.–25.08. hätte A-FS-7 im September als kritische Verschiebung um 3,4 s gemeldet, obwohl der September näher am Anfang des August liegt: Fehlalarm.
   - Referenz 10.–25.08. enthält noch die Hochlaufphase (höhere Nacharbeit, B17) und macht den Nacharbeitsalarm unempfindlicher.
   - **Entscheidung:** Standard bleibt der ganze August (passt auch zu DG §8: „Referenz August: 97,87 %“ ist die FTTQ des ganzen August). Über `reference_from` / `reference_to` lässt sich die Referenz je Anfrage einschränken. An die Organisatoren: Sind die Niveauwechsel an A-FS-7 (17.08., 31.08.) und A-FS-23/24 (26.08.) gewollte Änderungen (Programm, Werkzeug) oder Störungen? Davon hängt ab, was die richtige Referenz ist (vgl. Frage 8).

Import:

10. Haben die Wellen dasselbe Schema? Welche `ingestion_batch`-Werte tragen sie? Welche Doppelimporte sind zu erwarten: dieselbe Datei zweimal, überlappende Zeilen, Korrekturen?
11. `production_timestamp` ohne Zeitzone: Ist das Ortszeit? Was bedeutet `sequence_number` 3/4 (3 Produkte)?

Grenzwerte:

12. Sind `*_min` / `*_max` Toleranz oder Grenzwert? Einen Sollwert gibt es in den Daten nicht (03 nennt „Sollwert, Toleranz und Grenzwert“).
13. Sind Alarmschwellen und Schweregrade eine Teamentscheidung? Sie sind nirgends vorgegeben.

    **Team-Annahme (Rollen B+C, 27.11., vorläufig):** Abweichungen werden in Vielfachen der
    Referenz-Standardabweichung s gemessen, nicht in % vom Mittelwert. Grund: Die Schraubstellen
    streuen sehr unterschiedlich (Winkel A-FS-9 ca. 0,25°, Drehmoment A-FS-9 ca. 12 Nm, B16). Eine
    %-Schwelle würde an der einen Stelle echte Drifts übersehen und an der anderen Fehlalarme
    auslösen.
    - Mindestfallzahl `min_n = 30` für Referenz, aktuellen Zeitraum und Gruppenvergleich.
    - Mittelwertverschiebung: erkannt ab 1 s (oder Info-Zone); Schweregrad seit 27.11. aus den Zonen (unten), nicht mehr aus s.
    - Streuungszunahme bei gleichem Mittelwert: ab Faktor 1,5 „warning", ab 2 „critical".
    - Beginn einer Veränderung: der erste Tag bzw. die erste Woche der letzten ununterbrochenen
      Folge von Zeiträumen, die mindestens 1 s in dieselbe Richtung abweichen. Zeiträume mit weniger
      als 5 Fällen unterbrechen die Folge.
    - Prozesswerte: nur Erstversuche (Status 10) mit `plc_status=I` (siehe Frage 4).
      So zählt jeder Schraubfall einmal, und Erst- und Wiederholversuche werden nicht gemischt.

    - **Schweregrad aus Zonen zwischen den Grenzwerten** (Team-Entscheidung 27.11.,
      `backend/app/services/zones.py`): Min/Max der Zeile sind der Rahmen. Von einer Mittellinie
      aus wird der Weg zur Grenze auf jeder Seite in Prozent geteilt: unter 25 % normal, ab 25 %
      **Info** (erhöht/gesenkt, harmlos), ab 60 % **Warnung**, jenseits von Min/Max **kritisch**.
      Mittellinie: Drehmoment = (Min + Max) / 2 (Grenzen liegen symmetrisch um das Sollmoment);
      Winkel = August-Median (Winkelgrenzen sind ein breites Überwachungsfenster, z. B. 10–200°;
      mit der Mitte der Grenzen wäre A-FS-7 dauerhaft „Warnung gesenkt“). Mitte und Prozente sind
      je Schraubstelle und Messgröße einstellbar (`/api/zone-settings`, Oberfläche Rolle D).
      Lage-Befund: an aufeinanderfolgenden Tagen ist der Tagesmittelwert ≥ 1 s auffällig **oder**
      der Tagesmedian mindestens in der Info-Zone; Schweregrad = Zone des Medians (normal → Info).
      Streuung: Schweregrad = schlechtere Zone von Median ± 3 s (wo 99,7 % der Werte liegen).
      **Info erzeugt keinen Alarm und keine Mail**, ist nur Befund/Status. Einzelwerte jenseits
      der Grenzen sind bereits NOK (Flag 01) und laufen über den Nacharbeits-Alarm; Zonen
      überschreiben nie einen gelieferten Status. Hinweis A-FS-7 Winkel: Der August-Median 15,8°
      stammt aus der Phase 17.–30.08. (drei Niveaus, Frage 9); die Info-Linie nach unten liegt
      dadurch bei 14,3°. Bei Bedarf in der Oberfläche eine andere Mitte setzen.
    - **Betrachtungszeitraum:** Mittelwert und Streuung werden über die **laufende Folge
      auffälliger Tage** entschieden, nicht über den Durchschnitt aller neuen Daten (sonst
      verwässern viele normale Tage eine Veränderung der letzten Tage; Beispiel A-FS-23 Winkel:
      letzte 3 Tage > 1 s, 20-Tage-Schnitt 0,89 s). Die Werte im Befund beschreiben genau diese
      Tage. Zeitabschnitt bleibt der Tag (200–270 Fälle je Schraubstelle; kürzer wäre vor allem
      Rauschen).
    - **Persistente Alarme** (`backend/app/services/alarms.py`, `POST /api/alarms/evaluate`,
      automatisch nach jedem Import): **Alle laufenden Befunde einer Station sind ein Alarm**
      (ein Ereignis), z. B. Nacharbeit an A-FS-21/22 und Winkel an A-FS-23 (M18, DG §12). Der
      Alarm enthält die Liste seiner Befunde (`findings`), wichtigste zuerst: Schweregrad, dann
      Anzahl Schraubstellen, dann Art (Nacharbeit vor Mittelwert vor Streuung). Die Überschrift
      (`kind`, `metric`) ist der erste Befund. **Alarmqualität:** Ein **kritischer** Befund wird
      sofort am ersten auffälligen Tag zum Alarm (mit Mail); eine **Warnung** erst ab
      **2 auffälligen Tagen in Folge**, bis dahin bleibt sie ein Befund in `/api/findings`
      (Team-Entscheidung 27.11.: Wichtiges sofort, kleine Ausreißer ohne Lärm). **Priorisierung:** Die Alarmliste ist sortiert nach aktiv vor behoben,
      kritisch vor Warnung, mehr Schraubstellen, längere Dauer, neuer. **Meldungen:** Mail nur
      für neue Alarme und bei **Eskalation** Warnung → kritisch, nicht für unveränderte
      laufende Alarme; je Kanal `min_severity` („critical“ = nur kritische). Die Mail beginnt
      mit Schweregrad und Zusammenfassung, dann je Befund Was, Wo, Seit wann, Wie stark (mit
      Referenz und n) und bei Nacharbeit die Gründe, zuletzt die Interpretation. Ein Alarm, der
      weiter besteht, wird aktualisiert, nicht neu erzeugt. Status: `open` → `acknowledged` (von einem Menschen
      quittiert) → `resolved` (automatisch beim Auswerten, sobald die Bedingung nicht mehr
      erfüllt ist: Der letzte Tag mit mindestens 5 Fällen weicht nicht mehr um 1 s ab bzw. streut
      nicht mehr mindestens 1,5-mal so stark wie die Referenz). Kommt das Problem zurück, entsteht
      ein neuer Alarm. Von Hand auflösen geht nicht; Quittieren löst nicht auf.
    - **Nur gleiches Programm vergleichen** (Lernleitfaden 05): Die Daten haben keine
      Programmnummer; Ersatz ist der Satz Grenzwerte einer Zeile. Statistik und Alarme verwenden
      nur Messungen mit dem häufigsten Grenzwertsatz der Referenz. Andere Grenzwerte stehen in
      `other_programs` (Prozess-Zeitreihe, Alarmdetail), vgl. W4.
    - **Alarm auf die Nacharbeitsquote** (`detect_rework_increase`, p-Karte, vgl. W10): Referenz =
      Nacharbeitsquote der Schraubstelle im August (p0). Ein Tag ist auffällig, wenn seine Quote
      über p0 + 3 · √(p0 (1 − p0) / n) liegt, er mindestens 30 Fälle und mindestens 3
      Nacharbeitsfälle hat (ein einzelner Fall an einer Stelle ohne August-Nacharbeit ist kein
      Alarm). Läuft und endet wie die anderen Alarme (letzter Tag mit ≥ 30 Fällen). Kritisch ab
      dem 3-fachen der Referenzquote seit Beginn. Der Alarm nennt die Nacharbeitsgründe seit Beginn.
      Einschränkung: Die möglichen Einflussfaktoren im Alarmdetail beziehen sich auf alle neuen
      Daten, nicht nur auf den Zeitraum ab Beginn.
    - **Mögliche Einflussfaktoren** im Alarmdetail sind nur Fakten aus den Daten, keine Ursachen:
      Werte von `station_plc` und `description` in den neuen Daten, die es in der Referenz nicht gab
      (vgl. B13). Varianten und Träger stehen seit 07.12. als „Auffällige Gruppen“ (Quotenvergleich,
      siehe „Analyse bis Welle 6“) im Alarmdetail. Die Ursache bleibt „nicht bestätigt“.

    Alle Werte sind Parameter in `backend/app/services/change_detection.py` und `kpi.py`, also an
    einer Stelle änderbar. Getestet mit dem Alarmbeispiel A17 aus dem Lernleitfaden (45° → 60°,
    +33,3 %), den Streuungsbeispielen A/B (gleicher Mittelwert, s = 1,58 bzw. 7,91 Nm) und dem
    Fallzahl-Beispiel WT-04 (n = 10 → kein Alarm). Die Referenz (ganzer August oder ohne
    Hochlaufphase, Frage 9) wird beim Aufruf übergeben und ist noch nicht festgelegt.

Produktkontext (nachgetragen beim Import, 27.11.):

14. Kann ein Produkt mehrere Werkstückträger, Varianten oder Zeitstempel haben? **Beobachtung:** Im August hat jedes Produkt genau einen Wert je Spalte.
    **Antwort der Organisatoren (27.11.), Werkstückträger:** Ein Werkstückträger kann jedes Produkt aufnehmen; dass ein Produkt immer auf demselben Werkstückträger liegt, ist nicht gegeben. → Der Import akzeptiert abweichende Werkstückträger. Vergleiche nach Werkstückträger immer je Zeile (z. B. FTTQ je Werkstückträger aus den Status-10-Zeilen), nie „der Werkstückträger des Produkts“.
    **Varianten und Zeitstempel: weiterhin offen.** Der Import weist Abweichungen dort als `product_mismatch` ab. Lockern geht ohne Schemaänderung: `PRODUCT_COLUMNS` anpassen und die Datei erneut importieren.

## Plan (Vorschlag)

### MVP in Prioritätsreihenfolge

1. **Datenmodell + August-Import** mit Validierung und Wiederholbarkeit. Doppelte Zeilen werden über `product_id + screw_point_id + status` erkannt; jeder Importlauf wird protokolliert (Datei, Zeitpunkt, neu / doppelt / fehlerhaft). Danach der erste End-to-End-Pfad: FTTQ August in der Oberfläche. Ziel vor T+2:00.
2. **Wellen-Import** auf demselben Weg, Doppelimport sichtbar behandelt. Muss zu T+2:00 stehen.
3. **KPI-API:** FTTQ, Nacharbeitsquote, NOK (sobald definiert) und n, gefiltert nach Zeitraum, Schraubstelle, Variante und Werkstückträger, je Tag oder Woche.
4. **Zeitreihen** Drehmoment und Winkel je Schraubstelle mit Grenzwerten und einem Referenzband aus dem August. Robuste Kennzahlen (Median, Quantile); Platzhalterwerte gemäß Frage 5 behandeln.
5. **Gruppenvergleich** über Raten mit n und einer Mindestfallzahl (B15).
6. **Veränderungserkennung gegen die Referenz + persistente Alarme:** Schweregrad, Referenz, n, Begründung; Beobachtung und Interpretation getrennt; zusammengehörige Alarme zusammengefasst.
7. **Puffer** für die Management-Anforderung um T+5:00. Ab etwa T+6:30 nur noch stabilisieren und die Demo üben.

### Arbeitsteilung (Vorschlag nach K8, 4 Personen; Namen eintragen)

| Rolle | Paket | Person |
|---|---|---|
| A | Datenbank + Import + Wellen (Datenmodell, Validierung, Doppelimporte, Tests) | |
| B | Python/API + KPI-Berechnung (Tests mit Handrechnung) | |
| C | Prozess-/Zeitreihenanalyse, Veränderungserkennung, Alarme | |
| D | Frontend: Kennzahlen, Zeitreihen, Vergleich, Alarmliste/-detail nach DG | |

Gemeinsam: Datenmodell und API-Grundsätze in den ersten 30 Minuten (K9), laufend integrieren, Demo vorbereiten.

### Risiken

- NOK-Definition offen: die Berechnung an einer Stelle halten, damit sie später leicht austauschbar ist.
- Platzhalterwerte (B11) verfälschen Mittelwerte und damit Alarme.
- Die Hochlaufphase Anfang August (kleine n, hohe Nacharbeit, B17) verzerrt die Referenz.
- Kleine Gruppen (Varianten mit n = 1) erzeugen Fehlalarme; daher eine Mindestfallzahl verwenden.
- Viele Einzelalarme statt zusammengefasster Ereignisse (DG §12).
- Zeitdruck: Wellen etwa alle 2 Stunden, der Import muss früh stehen.
- Vertraulichkeit: die CSV darf nicht ins Git.
