# KI-Dokumentation

> Pflichtabgabe laut Aufgabenstellung: **maximal eine Seite** mit Werkzeugen, wesentlichen Prompts
> oder Nutzungskategorien, übernommenen Vorschlägen, menschlicher Prüfung sowie veränderten oder
> verworfenen Empfehlungen. Laufend ergänzen, nicht erst am Ende. Vor der Abgabe kürzen.

## Werkzeuge

| Werkzeug | Eingesetzt für |
|---|---|
| Claude Code (Modell Claude Opus 5.5) | Vorbereitung: Entwicklungsumgebung und Projektgerüst; Hackathon: Review und Überarbeitung der Analyse |
| Claude Code (Modell Claude Sonnet 5) | Hackathon: erster Entwurf von KPI-Service und Veränderungserkennung |

## Nutzung

| Wann | Kategorie | Zweck / wesentlicher Prompt | Übernommen | Menschliche Prüfung | Geändert / verworfen |
|---|---|---|---|---|---|
| Vorbereitung | Architektur- und Lösungsvarianten | Empfehlung für eine gemeinsame Docker-Compose-Umgebung; Vergleich MySQL/PostgreSQL und Flask/FastAPI | Stack PostgreSQL + FastAPI + SvelteKit | Entscheidung im Team (PostgreSQL statt des zunächst bevorzugten MySQL) | MySQL und Flask nach Abwägung verworfen |
| Vorbereitung | Codeerzeugung | Projektgerüst: Docker-Compose-Umgebung, Health-Endpoint, Swagger, je ein Beispiel in Backend und Frontend, Tests | Gerüst ohne Fachlogik | *offen: wer hat was geprüft?* | Ein erster, umfangreicherer Entwurf (Import-Pipeline, Umsetzung der Design Guideline) wurde bewusst verworfen, damit die eigentliche Lösung am Hackathon-Tag entsteht |
| Vorbereitung | Architektur- und Lösungsvarianten | Recherche und Test von UI-Bibliotheken für SvelteKit 3 | bits-ui und ECharts als Kandidaten (in einer Testumgebung geprüft, noch nicht übernommen) | | shadcn-svelte wegen Kompatibilitätsrisiko mit SvelteKit 3 verworfen; Fuse React verworfen (kommerziell, React statt Svelte) |
| Vorbereitung | Codeerzeugung | Neutrales Seitenlayout: App-Bar, Navigation, Filterbereich, Inhalt, Detailbereich (Struktur nach Guideline §6), inkl. eingebetteter API-Dokumentation | Layout-Gerüst ohne nemetris-Gestaltung | | Farben, Schrift und Komponenten der Design Guideline bewusst nicht vorbereitet (Teil der Lösung, §18) |
| Vorbereitung | Dokumentation | Arbeitsregeln für KI-Sitzungen: CLAUDE.md je Bereich, testgetriebenes Vorgehen im Backend, HANDOFF.md; offizielle Svelte-Werkzeuge recherchiert; Start-Prompts für Teamsitzungen | CLAUDE.md-Dateien, Svelte-Skill (unverändert übernommen, MIT) und Svelte-MCP-Server (remote); Projekt-Skills `/onboard` (Einrichtung prüfen, Profil in HANDOFF.md) und `/kickoff` (eine Person erstellt das gemeinsame `docs/TASK.md`) | | Svelte-Plugin verworfen (benötigt Node.js auf jedem Rechner); Frontend-Tests mit Vitest bewusst weggelassen; Reihenfolge in `/onboard` nach Testlauf korrigiert |
| Vorbereitung | Fehlersuche und Tests | Frontend-Container startete auf einem zweiten Rechner nicht (npm EACCES): Container-Benutzer fest auf uid 1000, Entwickler hat 1002 | Benutzer-/Gruppen-ID per HOST_UID/HOST_GID aus .env (Ansatz wie Laravel Sail) | | Verworfen: Schreibrechte per ACL nur auf diesem Rechner; Arbeiten als anderer Linux-Benutzer |
| Vorbereitung | Architektur- und Lösungsvarianten · Codeerzeugung | Lokalisierung: Recherche, wie vergleichbare Systeme (Home Assistant, Saleor, Open WebUI, Immich, Pocket ID) Texte zwischen Python-Backend und SvelteKit-Frontend aufteilen; danach Spike mit Paraglide | Backend liefert Fehlercodes statt Texte; alle UI-Texte in `messages/de.json` (typgeprüft per `make check`); Validierungsfehler auf Deutsch | | Geändert: Paraglide von Hand statt mit `sv add` eingebunden (keine Sprach-URLs), Plugin aus `node_modules` statt CDN (offline baubar), Englisch nach dem Test wieder entfernt. Verworfen: svelte-i18n (nicht mehr gepflegt), i18next (keine gepflegte Svelte-Anbindung), Übersetzung im Backend (zwei Textkataloge) |
| Hackathon | Codeerzeugung · Fehlersuche und Tests | KPI-Service (`app/services/kpi.py`): FTTQ, Nacharbeitsquote, finale NOK-Rate, testgetrieben mit Handrechnung aus dem Lernleitfaden (W001–W004, 200/190/10) und der August-Referenz (29.260 / 624 / 20) | `compute_quality_kpis`, `is_final_nok` | | NOK-Regel (jede Fehler-Kennung auf der Status-00-Zeile) als Team-Entscheidung markiert. Review mit Opus 5.5 fand einen Fehler von Sonnet 5: finale NOK im August wurde mit 0 statt 20 angegeben (CRLF in der letzten CSV-Spalte), korrigiert |
| Hackathon | Codeerzeugung · Unterstützung bei Analyseideen | Prozessanalyse (`timeseries.py`, `change_detection.py`): Lage/Streuung, Zeitreihe je Tag/Woche, Vergleich mit Referenz, Beginn einer Veränderung, Gruppenvergleich über Raten | siehe Code, Tests mit Handrechnung aus dem Lernleitfaden (Abschnitte 05–07) | | Erster Entwurf (Sonnet 5) prüfte nur eine %-Abweichung des Mittelwerts und lieferte deutsche Sätze aus dem Backend. Im Review (Opus 5.5) verworfen: Schwelle jetzt in Vielfachen der Referenz-Streuung, Befunde strukturiert (`kind` + Werte), Text baut das Frontend |
| Hackathon | Codeerzeugung · Fehlersuche und Tests | Analyse-API auf `screw_results` (Opus 5.5): `/api/kpi`, `/kpi/timeseries`, `/kpi/groups`, `/process/timeseries`, `/findings`, testgetrieben über den API-Client | Endpunkte, Datenschicht `services/analysis.py`, Frontend-Typen per `make types` | | Gegen echte Augustdaten geprüft (FTTQ 97,87 %, Nacharbeit je Schraubstelle wie in TASK.md, Wochenwerte wie B17). Geändert: Gruppen natürlich sortiert (A-FS-7 vor A-FS-10); Messwerte in 4 statt 40 Abfragen geladen |
| Hackathon | Codeerzeugung · Unterstützung bei Analyseideen | Persistente Alarme (Opus 5.5): Tabelle `alarms`, Zusammenfassen je Station, Abgleich bei jeder Auswertung, Status open/acknowledged/resolved, mögliche Einflussfaktoren aus den Daten | `services/alarms.py`, `/api/alarms` (evaluate, Liste, Detail, Quittieren), Migration | | Einflussfaktoren bewusst nur als Datenfakten (neue Stammdaten/Varianten), keine erzeugten Ursachen. Geändert: ein angebrochener letzter Tag mit < 5 Fällen beendet einen Alarm nicht mehr (sonst Flackern) |

Kategorien laut Aufgabenstellung: Architektur- und Lösungsvarianten · Codeerzeugung und Refactoring ·
Fehlersuche und Tests · Dokumentation · Unterstützung bei Analyseideen · sprachliche Erklärung von Ergebnissen
