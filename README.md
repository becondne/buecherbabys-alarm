# Bücherbabys-Alarm (Stadtteilbibliothek Nippes)

Prüft alle 10 Minuten (im Winter ca. 6–23 Uhr, im Sommer ca. 7–24 Uhr) die Veranstaltungen der Stadtbibliothek Köln und schickt eine
Push-Nachricht über [ntfy](https://ntfy.sh), sobald ein neuer Bücherbabys-Termin in Nippes online
ist oder ein ausgebuchter Termin wieder frei wird.

## Einrichtung
1. ntfy-App installieren und ein geheimes Thema abonnieren (z. B. `buecherbabys-nippes-x7k2q9`).
2. Settings → Secrets and variables → Actions → Secret `NTFY_TOPIC` mit diesem Namen anlegen.
3. Actions → „Bücherbabys-Check“ → „Run workflow“: auf dem Handy kommt „Bücherbabys-Wächter aktiv“.

## Push testen
Antippen einer Benachrichtigung zu einem neuen oder frei gewordenen Termin öffnet direkt die Terminseite.
Testnachricht: Actions → „Bücherbabys-Check“ → „Run workflow“ → Häkchen bei
„Nur Testnachricht schicken“ → „Run workflow“. `seen.json` und `status.json` bleiben unverändert.
(Hinweis: ntfy-Aktionsknöpfe funktionieren nicht – damit stellt die iOS-App keinen Push zu.)

## Pünktlich alle 5 Minuten (cron-job.org)
GitHub startet geplante Workflows stark verzögert (real oft nur ca. 1x pro Stunde). Deshalb stößt ein
externer Cron-Dienst den Workflow an. Der GitHub-Zeitplan bleibt als Rückfallebene aktiv; doppelte
Läufe stören nicht (`concurrency`).

**1. GitHub-Token anlegen** (darf nur Workflows dieses Repos starten)
- GitHub → Settings → Developer settings → Personal access tokens → Fine-grained tokens → „Generate new token“
- Name: `cron-job.org Buecherbabys`, Expiration: 1 Jahr (Ablaufdatum notieren!)
- Repository access: „Only select repositories“ → `buecherbabys-alarm`
- Permissions → Repository permissions → **Actions: Read and write** (sonst nichts)
- Token kopieren (wird nur einmal angezeigt)

**2. Cronjob bei [cron-job.org](https://cron-job.org) anlegen** (kostenloses Konto)
- URL: `https://api.github.com/repos/becondne/buecherbabys-alarm/actions/workflows/check.yml/dispatches`
- Zeitplan: alle 5 Minuten, Zeitzone Europe/Berlin, z. B. 6–23 Uhr
- Erweitert → Request-Methode: **POST**
- Header:
  - `Authorization: Bearer <TOKEN>`
  - `Accept: application/vnd.github+json`
  - `X-GitHub-Api-Version: 2022-11-28`
- Request-Body: `{"ref":"main"}`
- Benachrichtigung bei Fehlschlag einschalten
- „Test run“: Antwort muss **204** sein, danach taucht unter Actions ein Lauf „workflow_dispatch“ auf.

Läuft der Token ab, antwortet GitHub mit 401 und cron-job.org meldet den Fehlschlag per Mail. Dann neuen
Token anlegen und im Header ersetzen.

## Dateien
- `seen.json`: gemerkter Stand (Termin-ID → Status und Datum). Löschen ⇒ nächster Lauf schickt wieder „Bücherbabys-Wächter aktiv“.
  Termine, die kurzzeitig in der Liste fehlen, aber noch in der Zukunft liegen, bleiben gemerkt (kein falscher „Neuer Termin“-Alarm).
- `status.json`: Fehlerzähler und monatliches Lebenszeichen.
  - Schlägt die Abfrage 3-mal in Folge fehl, kommt einmal „Bücherbabys-Wächter gestört!“ (und eine Fehler-Mail von GitHub),
    sobald es wieder klappt „Bücherbabys-Wächter läuft wieder“.
  - Das Lebenszeichen ändert sich einmal im Monat und erzeugt so einen Commit. Sonst schaltet GitHub geplante
    Workflows nach 60 Tagen ohne Aktivität im Repo ab.
