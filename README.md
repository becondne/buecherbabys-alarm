# Bücherbabys-Alarm (Stadtteilbibliothek Nippes)

Prüft alle 10 Minuten (6–22 Uhr) die Veranstaltungen der Stadtbibliothek Köln und schickt eine
Push-Nachricht über [ntfy](https://ntfy.sh), sobald ein neuer Bücherbabys-Termin in Nippes online
ist oder ein ausgebuchter Termin wieder frei wird.

## Einrichtung
1. ntfy-App installieren und ein geheimes Thema abonnieren (z. B. `buecherbabys-nippes-x7k2q9`).
2. Settings → Secrets and variables → Actions → Secret `NTFY_TOPIC` mit diesem Namen anlegen.
3. Actions → „Bücherbabys-Check“ → „Run workflow“: auf dem Handy kommt „Bücherbabys-Wächter aktiv“.
