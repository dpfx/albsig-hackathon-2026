# Demo 09.12. – Spickzettel

**Vorher:** Stack läuft (nicht neu starten, sonst sind die Mails in Mailpit weg) · Internet an
(Swagger lädt vom CDN) · Tabs: App `localhost:5173`, Mailpit `localhost:8025`, Swagger
`localhost:8000/api/docs` · Monitoring auf **Seit Ref.**, **Tag**, alle Schraubstellen.

## Ablauf (~8 Min)

1. **Datenstand** → Importlauf *Wave_6* anklicken
   Sagen: Import wiederholbar, Duplikate erkannt, 4 Zeilen mit Grund abgewiesen (16.11., Pflichtwert fehlt).

2. **Monitoring** → KPI-Leiste
   Sagen: Jede Zahl mit Zeitraum, n und Referenz August. Gerechnet wird nur im Backend.

3. Rechts **Alle (3)** → **#3 Anstieg Nacharbeitsquote** → im Detail nach unten scrollen
   Sagen: Station 120 ab 17.09.: Nacharbeit 9,14 % statt 2,90 %, Grund Drehmoment zu niedrig.
   Auffällige Gruppe: WT 230 18,7 % gegen 8,9 % beim Rest.

4. Filter **Alle WT → WT 230**
   Sagen: Nacharbeit 15,82 % (Ref. 5,95 %). Ein Hinweis, wo man suchen sollte, keine bestätigte Ursache.

5. **← Liste** → nochmal **Alle (3)** → **#1 Auffälliger Werkstückträger 230**
   Sagen: Derselbe Träger an Station 80 (A-FS-13), 08.–14.09.: 33 % (12/36) gegen 1,4 % bei den
   anderen Trägern derselben Tage (Binomialtest).

6. Tab **Befunde (22)** → **Probleme (6)** / **Hinweise (16)**
   Sagen: Probleme werden Alarme, Hinweise liegen in der Toleranz. Ein Klick markiert den Befund im Chart.

7. Hinweise → **A-FS-7 Programmwechsel**
   Sagen: Ab 06.10. neue Grenzen 10,0–13,5 Nm, also neues Programm mit eigener Referenz. Genauso das
   Nebenprogramm 110–145 Nm an A-FS-21–24: wird getrennt verglichen, darum kein Fehlalarm mehr wie am 09.09.

8. Hinweise → **A-FS-23 IO trotz Wert außerhalb der Grenzen**, dann **A-FS-7 IO trotz NIO-Messung**
   Sagen: 24.11. 155,97 Nm bei 85–115 Nm als OK gemeldet; 10 Produkte OK bei 0 Nm / 0°.
   Produkt-IDs stehen zum Prüfen da (im Tagesmittel des Charts sieht man den Einzelwert nicht).

9. **Probleme** → **A-FS-8 Streuungszunahme · Drehwinkel**
   Sagen: s 23,7° statt 12,7°. Das Band „±2 s je Tag“ zeigt die Streuung direkt im Chart.

10. **Einstellungen** → Kanal *Mailpit* → **Testmail** → Tab Mailpit
    Sagen: Testmail plus 2 Alarm-Mails (nach Welle 1: WT 230, nach Welle 2: Station 120). Mail nur
    bei laufendem Alarm; #2 (A-FS-8) war beim Eintreffen von Welle 1 schon vorbei, steht nur im Verlauf.

11. Tab Swagger
    Sagen: Jeder Endpunkt dokumentiert. Das Backend liefert Codes und Zahlen, die Texte macht das Frontend.

## Grenzen (offen sagen)

- Langsame Drift im November (A-FS-8/9/10/11) nur im Chart sichtbar, kein Alarm.
- A-FS-9 Drehmoment: Beginn erkannt 23.09., im Chart eher ab 16./17.09.
- WT 216/229 außer Umlauf, andere Messauflösung bei A-FS-9: nur Datenfakten, keine Erkennung.

## Falls gefragt

- **Warum p < 1e-6?** Viele Tests (Träger × Tage × Schraubstellen); die strenge Schwelle hält Zufallstreffer raus.
- **Warum Quoten statt Anzahl?** Träger laufen unterschiedlich oft; verglichen wird mit dem Rest derselben Tage.
- **Warum ist die Drehmoment-Linie so flach?** Sie ist echt flach (A-FS-8: s 0,03 Nm), die Achse zeigt die
  Grenzen. In der Legende Grenzen, Zonen und Ref. ±2 s ausschalten, dann zoomt die Achse.
- **Was ist die Referenz?** August je Schraubstelle und Programm; neues Programm: erste 7 Tage mit ≥ 30 Werten.
