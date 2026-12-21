# Bücherbabys-Alarm (Stadtteilbibliothek Nippes)

Prüft alle 10 Minuten (im Winter ca. 6–23 Uhr, im Sommer ca. 7–24 Uhr) die Veranstaltungen der Stadtbibliothek Köln und schickt eine
Push-Nachricht über [ntfy](https://ntfy.sh), sobald ein neuer Bücherbabys-Termin in Nippes online
ist oder ein ausgebuchter Termin wieder frei wird.

## Einrichtung
1. ntfy-App installieren und ein geheimes Thema abonnieren (z. B. `buecherbabys-nippes-x7k2q9`).
2. Settings → Secrets and variables → Actions → Secret `NTFY_TOPIC` mit diesem Namen anlegen.
3. Actions → „Bücherbabys-Check“ → „Run workflow“: auf dem Handy kommt „Bücherbabys-Wächter aktiv“.

## Dateien
- `seen.json`: gemerkter Stand (Termin-ID → Status und Datum). Löschen ⇒ nächster Lauf schickt wieder „Bücherbabys-Wächter aktiv“.
  Termine, die kurzzeitig in der Liste fehlen, aber noch in der Zukunft liegen, bleiben gemerkt (kein falscher „Neuer Termin“-Alarm).
- `status.json`: Fehlerzähler und monatliches Lebenszeichen.
  - Schlägt die Abfrage 3-mal in Folge fehl, kommt einmal „Bücherbabys-Wächter gestört!“ (und eine Fehler-Mail von GitHub),
    sobald es wieder klappt „Bücherbabys-Wächter läuft wieder“.
  - Das Lebenszeichen ändert sich einmal im Monat und erzeugt so einen Commit. Sonst schaltet GitHub geplante
    Workflows nach 60 Tagen ohne Aktivität im Repo ab.
