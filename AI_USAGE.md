# KI-Dokumentation

> Pflichtabgabe laut Aufgabenstellung: **maximal eine Seite** mit Werkzeugen, wesentlichen Prompts
> oder Nutzungskategorien, übernommenen Vorschlägen, menschlicher Prüfung sowie veränderten oder
> verworfenen Empfehlungen. Laufend ergänzen, nicht erst am Ende. Vor der Abgabe kürzen.

## Werkzeuge

| Werkzeug | Eingesetzt für |
|---|---|
| Claude Code (Modell Claude Opus 5.5) | Vorbereitung: Entwicklungsumgebung und Projektgerüst |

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
| Hackathon | Codeerzeugung und Refactoring · Fehlersuche und Tests | Zeitreihen-/Veränderungserkennung (`app/services/timeseries.py`, `change_detection.py`): Mittelwert/Median/Streuung, Vergleich gegen Referenz, Alarm-Schweregrad, Beobachtung/Interpretation getrennt (M5-M8, M14). Tests mit Handrechnung aus Lernleitfaden (Streuungsbeispiele Abschnitt 05, Alarmbeispiel A17 Abschnitt 07) | `descriptive_stats`, `detect_change`, `describe_finding`, 10 Tests | *offen* | Alarmschwellen (min_n=30, min_effect_pct=10%, critical=25%) sind Team-Annahme (Offene Frage 13), nicht bestätigt, als Parameter statt hartkodiert; „mögliche Einflussfaktoren" bewusst nicht automatisch erzeugt, um keine Fachursache zu erfinden |

Kategorien laut Aufgabenstellung: Architektur- und Lösungsvarianten · Codeerzeugung und Refactoring ·
Fehlersuche und Tests · Dokumentation · Unterstützung bei Analyseideen · sprachliche Erklärung von Ergebnissen
