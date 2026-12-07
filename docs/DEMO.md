# Demo-Ablauf (Präsentation 09.12.)

Folien vorab: `docs/Praesentation_Techstack.pptx` (Aufbau und Techstack je Rolle A–D).

Ziel: in etwa 8 Minuten zeigen, dass die App Probleme **findet**, **begründet** (mit n, Zeitraum,
Referenz) und **ehrlich** bleibt (Beobachtung ≠ Ursache). Details zu Zahlen und Regeln: `docs/TASK.md`,
Abschnitt „Analyse bis Welle 6“.

## Vorbereitung (vor dem Termin)

1. `make up`, alle Wellen importiert (Seite **Datenstand**), Browser auf <http://localhost:5173>.
2. Alarmliste prüfen: Mit Daten bis 25.11. erkennt die App genau 3 Alarme, alle vorbei (am 07.12. aus
   leerer Tabelle neu ausgewertet): Nacharbeit Station 120 (A-FS-21/22, 17.09.–28.10., darin WT 230
   14.–20.10.), WT 230 an A-FS-13 (08.–14.09.), Streuung Winkel A-FS-8 (01.–10.09.).
3. Mailpit offen: <http://localhost:8025>. Swagger offen: <http://localhost:8000/api/docs>.
4. Startansicht: Zeitraum „Seit Ref.“, Tag, keine Schraubstelle gewählt.

## Ablauf

| # | Zeigen | Sagen (Kern) |
|---|---|---|
| 1 | Datenstand | Import ist wiederholbar, Duplikate erkannt, ungültige Zeilen mit Grund abgewiesen (16.11.: 2 Produkte mit `plc_status C`, leeres `station_plc`). |
| 2 | Monitoring, KPI-Leiste | Jede Kennzahl mit Zeitraum, n und Referenz August. Alles rechnet das Backend. |
| 3 | Alarm Station 120 (Nacharbeit A-FS-21/22, 17.09.–28.10.) anklicken | Ab 17.09. mehrfache Nacharbeit, Gründe: Drehmoment zu niedrig. **Auffällige Gruppen: WT 230** 18,7 % gegen 8,9 % beim Rest. |
| 4 | Werkstückträger-Filter „230“ | Die Welle sitzt zu einem großen Teil auf einem Träger. Das ist ein Hinweis, wo man suchen sollte, und keine bestätigte Ursache. |
| 5 | Alarm „Auffälliger Werkstückträger 230“ (A-FS-13) | Derselbe Träger fällt an einer zweiten Station auf (08.–14.09.); erkannt per Binomialtest gegen die anderen Träger derselben Tage. |
| 6 | Tab **Befunde** → Probleme / Hinweise | Probleme werden zu Alarmen. Hinweise sind Befunde innerhalb der Toleranz, Programmwechsel und Plausibilität. Ein Klick markiert den Befund im Chart. |
| 7 | Hinweis Programmwechsel A-FS-7 | Neue Grenzwerte = neues Programm mit eigener Referenz. Deshalb kein Fehlalarm mehr wie am 09.09. (3 Produkte mit 110–145 Nm). |
| 8 | Hinweise „IO trotz NIO-Messung“ und „IO trotz Wert außerhalb der Grenzen“ | 14 Produkte mit OK bei 0 Nm / 0°; A-FS-23 am 24.11.: 155,97 Nm bei 85–115 Nm als OK gemeldet. Produkt-IDs zum Prüfen. |
| 9 | A-FS-8, Serie „±2 s je Tag“ | Streuung sichtbar als Band, nicht nur als Zahl. |
| 10 | Einstellungen → Kanal testen, dann Mailpit | Mail nur bei neuem **laufendem** Alarm oder Eskalation; vergangene Episoden werden ohne Mail als behoben gespeichert. Mit Daten bis 25.11. läuft kein Alarm, deshalb hier nur die Testnachricht. |
| 11 | Swagger | Jeder Endpunkt dokumentiert. Das Backend liefert nur Codes und Zahlen, die Texte kommen aus dem Frontend. |

## Grenzen (offen ansprechen)

- Langsame Drift im November (A-FS-9/10/11, A-FS-8 Winkel) wird nur im Chart sichtbar, ohne
  Alarm. Ein Trend-Test lieferte auf den echten Daten zu viele Einzeltreffer.
- A-FS-9 Drehmoment: Beginn erkannt am 23.09., im Chart eher ab 16./17.09.
- WT 216/229 außer Umlauf (ab 12./14.11.) und eine andere Messauflösung bei A-FS-9 (16.–28.09.) sind nur Datenfakten,
  keine Erkennung.

## Fragen, die kommen können

- **Warum p < 1e-6?** Es gibt viele Träger, Tage und Schraubstellen, also viele Tests. Mit einer
  strengen Schwelle bleiben Zufallstreffer aus; geprüft an den echten Daten.
- **Warum nicht Rohzahlen?** Träger laufen unterschiedlich oft. Verglichen werden Quoten gegen den
  Rest desselben Zeitraums.
- **Warum ist die Drehmoment-Linie so gerade?** Sie ist echt flach: A-FS-8 streut um s = 0,03 Nm,
  A-FS-21 um 0,15 Nm, die Achse zeigt aber die Grenzen (z. B. 85–115 Nm). In der Legende „Grenzen“,
  „Zonen“ und „Ref. ±2 s“ ausschalten, dann zoomt die Achse auf die Werte. Tage ohne Produktion sind
  Lücken in der Linie, keine Verbindung.
- **Was ist die Referenz?** August je Schraubstelle und Programm; für ein neues Programm die ersten
  7 Tage mit mindestens 30 Werten.
