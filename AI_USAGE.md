# KI-Dokumentation

> Pflichtabgabe laut Aufgabenstellung: **maximal eine Seite** mit Werkzeugen, Nutzungskategorien,
> übernommenen Vorschlägen, menschlicher Prüfung sowie veränderten oder verworfenen Empfehlungen.

## Werkzeuge

| Werkzeug | Eingesetzt für |
|---|---|
| Claude Code (Claude Opus 5.5) | Projektgerüst, Aufgabenanalyse (`/kickoff`), Import, Analyse, Alarme, Benachrichtigung, Cache, Frontend, Reviews |
| Claude Code (Claude Sonnet 5) | erster Entwurf von KPI-Service und Veränderungserkennung |

## Nutzung

| Kategorie | Zweck | Übernommen | Menschliche Prüfung | Geändert / verworfen |
|---|---|---|---|---|
| Architektur · Codeerzeugung · Dokumentation | Vorbereitung: Projektgerüst (Docker, FastAPI, SvelteKit, Paraglide) und Arbeitsregeln für KI-Sitzungen (CLAUDE.md, testgetrieben, HANDOFF.md, Skills) | Stack PostgreSQL + FastAPI + SvelteKit; Fehlercodes statt Texte aus dem Backend | Entscheidung im Team (PostgreSQL statt des zunächst bevorzugten MySQL) | Verworfen: MySQL, Flask, shadcn-svelte, Übersetzung im Backend; umfangreicherer Erstentwurf bewusst verworfen, damit die Lösung am Hackathon-Tag entsteht |
| Dokumentation · Analyseideen | Kickoff: Aufgabendokumente gelesen, CSV nur aggregiert untersucht → `docs/TASK.md` (Definitionen, Beobachtungen, offene Fragen) | `docs/TASK.md` | TASK.md vor dem Schreiben inhaltlich freigegeben; Frage 14 (Werkstückträger) mit den Organisatoren geklärt | Einlesen der ganzen CSV in den KI-Kontext vom Entwickler gestoppt (nur Aggregate) |
| Architektur · Codeerzeugung · Tests | Datenimport (CSV, Excel), Duplikatregel, Validierung, Import-Event, Datenstand für den Cache | Import-Service, 4 Endpunkte, Excel-Leser, `events.py` | Fünf Entwurfsentscheidungen einzeln freigegeben; Import abgenommen: Zahlen stimmen mit Kickoff-Folie 3 überein (58.520 Zeilen, 2.926 Produkte, 29.260 Schraubfälle); Gesamtablauf freigegeben: Import löst Alarm aus, E-Mail kommt in Mailpit an | KI empfahl direkten Aufruf der Alarmauswertung, Entwickler bestand auf Entkopplung per Event. Verworfen: Produkt-Tabellen, Staging-Tabelle, Browser-Upload |
| Codeerzeugung · Tests | Kennzahlen FTTQ, Nacharbeit, finale NOK mit Gründen nach PLC-Legende, testgetrieben mit Handrechnungen | `kpi.py`, `final_nok_reasons` | | Review (Opus) fand Fehler von Sonnet: finale NOK August 0 statt 20 (CRLF). KI wollte nur „I“ werten; Entwickler: N/V/X/M zählen als NOK, gerechnet wird nur mit bestätigten Werten |
| Codeerzeugung · Analyseideen | Prozessanalyse und Analyse-API: Lage, Streuung, Zeitreihen, Befunde gegenüber der Referenz | `analysis.py`, `change_detection.py`, 5 Endpunkte | | Sonnet-Entwurf (%-Schwelle, deutsche Sätze aus dem Backend) verworfen: Schwellen in Vielfachen der Streuung, strukturierte Befunde. Später: Entscheidung über die laufende Folge auffälliger Tage; engere Referenz nach Messung verworfen (hätte Fehlalarm an A-FS-7 erzeugt) |
| Codeerzeugung · Analyseideen | Persistente Alarme, Auswertung der Wellen 1 und 2, Nacharbeitsalarm (p-Karte) | `alarms.py`, `/api/alarms`, `detect_rework_increase` | | Kritischer Alarm an Station 120 war ein Fehlalarm (3 Produkte mit anderem Programm) → nur gleiches Programm vergleichen. Lücke gefunden: Nacharbeit A-FS-21/22 2,9 % → 12,7 % ohne Alarm → p-Karte ergänzt |
| Architektur · Codeerzeugung | Management T+5:00: E-Mail bei Alarm; Alarme je Station bündeln, priorisieren, Mail nur bei neu oder Eskalation | `notifications.py`, Mailpit, `group_findings`, `min_severity` | | Bewusst einfach (kein Versandprotokoll, Slack/Teams nur vorbereitet). Keine Bündelung über Stationen. Auf Wunsch des Entwicklers: kritische Befunde sofort melden. Erzeugte Migration ohne Standardwerte von Hand korrigiert |
| Architektur · Codeerzeugung | Redis-Cache je Datenstand und Filter, `/api/filters` | `cache.py`, Listener mit fester Reihenfolge | | Gemessen `/api/kpi` 1,7 s → 4 ms; ohne Redis rechnet die API direkt. Nachteil akzeptiert: Import-Antwort ca. 7 s länger |
| Architektur · Codeerzeugung | Schweregrad aus Zonen zwischen Min/Max (Idee des Entwicklers) | `zones.py`, `/api/zone-settings` | | Winkel-Mitte = August-Median statt Mitte der Grenzen (sonst A-FS-7 dauerhaft Warnung); erzeugte Migration bereinigt |
| Codeerzeugung | Frontend: eine Monitoring-Seite mit gemeinsamem Zeitverlauf, KPI-Zeile, Alarmliste und -detail (ECharts) | `chartOption.ts`, Komponenten | | Vorgaben des Entwicklers: altes Frontend verworfen, eckige Formen, keine Erklärtexte. Nach Browser-Prüfung überarbeitet (Mindesthöhen, gruppierte Auswahl) |
| Analyseideen · Codeerzeugung · Tests | Endstand bis Welle 6: alle Daten auf Auffälligkeiten untersucht, Erkennung und Performance überarbeitet, Befundliste und Datenstand im Frontend, Demo-Ablauf und Folien | Referenz je Programm, Werkstückträger-Vergleich (Binomialtest), Befunde „IO trotz NIO-Messung“, alle Endpunkte < 1 s | | Eigener Drift-Detektor nach Messung an echten Daten verworfen (nur vereinzelte oder doppelte Treffer) |

Kategorien laut Aufgabenstellung: Architektur- und Lösungsvarianten · Codeerzeugung und Refactoring ·
Fehlersuche und Tests · Dokumentation · Unterstützung bei Analyseideen · sprachliche Erklärung von Ergebnissen
