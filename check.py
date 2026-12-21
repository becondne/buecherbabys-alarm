#!/usr/bin/env python3
"""Meldet neue Bücherbabys-Termine der Stadtteilbibliothek Nippes per Push (ntfy.sh).

Nur Standardbibliothek, kein pip install nötig.
Konfiguration über Umgebungsvariablen:
  NTFY_TOPIC  (Pflicht)  geheimer Topic-Name, z.B. "buecherbabys-nippes-x7k2q9"
  STATE_FILE  (optional) Pfad zur Merkdatei, Standard: seen.json neben dem Skript
  STATUS_FILE (optional) Pfad zur Statusdatei (Fehlerzähler, Lebenszeichen), Standard: status.json
"""
import datetime as dt
import http.cookiejar
import json
import os
import re
import sys
import urllib.parse
import urllib.request

BASE = "https://stadt-koeln.easy2book.de/"
LOCATION_ID = 19          # Stadtteilbibliothek Nippes
KEYWORD = "bücherbaby"    # findet auch "Bücherbabies" über die Beschreibung
NTFY_TOPIC = os.environ.get("NTFY_TOPIC", "").strip()
HERE = os.path.dirname(os.path.abspath(__file__))
STATE_FILE = os.environ.get("STATE_FILE") or os.path.join(HERE, "seen.json")
STATUS_FILE = os.environ.get("STATUS_FILE") or os.path.join(HERE, "status.json")
FAIL_ALERT_AFTER = 3      # erst nach so vielen Fehlschlägen in Folge Push (kurze Aussetzer ignorieren)
START_LINK = BASE + "?s=" + urllib.parse.quote("bücherbabys")

opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
opener.addheaders = [("User-Agent", "Mozilla/5.0 (termin-check)")]


def fetch_events():
    # 1. Startseite laden: liefert Session-Cookie und Formular-Token
    html = opener.open(BASE, timeout=30).read().decode("utf-8", "replace")
    m = re.search(r'name="(b2mt[a-f0-9]+)" id="formtoken"', html)
    if not m:
        raise RuntimeError("Formular-Token nicht gefunden – Seite hat sich geändert?")
    # 2. Alle Termine der nächsten 15 Monate holen (gefiltert wird im Browser, nicht serverseitig)
    today = dt.date.today()
    data = urllib.parse.urlencode({
        "task": "eventcalendar.events",
        "start": today.isoformat(),
        "end": (today + dt.timedelta(days=460)).isoformat(),
        m.group(1): "1",
    }).encode()
    resp = json.loads(opener.open(BASE + "index.php?option=com_samedi", data=data, timeout=60).read())
    if not resp.get("success"):
        raise RuntimeError(f"API meldet keinen Erfolg: {str(resp)[:300]}")
    if not resp.get("data"):
        # Über alle Standorte gibt es sonst immer Termine -> leere Liste ist ein Fehler der Seite
        raise RuntimeError("API liefert gar keine Termine (an keinem Standort) – Seite gestört?")
    return [
        e for e in resp["data"]
        if e.get("location_id") == LOCATION_ID
        and KEYWORD in (e.get("title", "") + " " + e.get("descr", "")).lower()
    ]


def push(title, message, click=None, priority="urgent", button=None):
    """button: Beschriftung eines Aktionsknopfs in der Benachrichtigung, der `click` öffnet."""
    print(f"PUSH: {title} | {message}")
    if not NTFY_TOPIC:
        print("  (NTFY_TOPIC nicht gesetzt – nur Ausgabe)")
        return
    req = urllib.request.Request(
        "https://ntfy.sh/" + urllib.parse.quote(NTFY_TOPIC),
        data=message.encode("utf-8"),
        headers={
            # HTTP-Header müssen ASCII/latin-1 sein -> Umlaute ersetzen
            "Title": title.replace("ü", "ue").replace("ö", "oe").replace("ä", "ae"),
            "Priority": priority,
            "Tags": "baby,books",
            **({"Click": click} if click else {}),
            # ntfy-Aktionsknopf: öffnet die Terminseite direkt (Header muss ASCII sein)
            **({"Actions": f"view, {button}, {click}, clear=true"} if button and click else {}),
        },
    )
    urllib.request.urlopen(req, timeout=30).read()


def fmt(e):
    start = dt.datetime.fromisoformat(e["start"])
    day = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"][start.weekday()]
    return f"{day} {start:%d.%m.%Y %H:%M} – {e.get('booked_out_text', '').strip()}"


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return default


def save_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, sort_keys=True, ensure_ascii=False)
        f.write("\n")


def is_future(start, now):
    try:
        return dt.datetime.fromisoformat(start) > now
    except (TypeError, ValueError):
        return False


def check():
    events = fetch_events()
    first_run = not os.path.exists(STATE_FILE)
    seen = load_json(STATE_FILE, {})
    # altes Format: {"id": "red"} -> neues Format: {"id": {"status": "red", "start": ...}}
    seen = {k: (v if isinstance(v, dict) else {"status": v, "start": None}) for k, v in seen.items()}

    current = {str(e["id"]): {"status": e.get("booked_out_class", ""), "start": e["start"]} for e in events}
    print(f"{len(events)} Bücherbabys-Termine in Nippes gefunden, {len(seen)} bekannt.")

    if first_run:
        push("Bücherbabys-Wächter aktiv",
             f"Überwachung läuft. Aktuell {len(events)} Termine in Nippes online.", START_LINK)
    else:
        for e in sorted(events, key=lambda e: e["start"]):
            old = seen.get(str(e["id"]))
            if old is None:
                push("Neuer Bücherbabys-Termin!", fmt(e), e.get("link"), button="Jetzt anmelden")
            elif old["status"] == "red" and current[str(e["id"])]["status"] != "red":
                push("Bücherbabys: Platz frei geworden!", fmt(e), e.get("link"), button="Jetzt anmelden")

    # Termine, die nur gerade fehlen (Seite liefert kurz unvollständig), aber noch in der Zukunft
    # liegen, behalten -> sonst käme beim Wiederauftauchen ein falscher "Neuer Termin"-Alarm.
    now = dt.datetime.now(dt.timezone.utc)
    for k, v in seen.items():
        if k not in current and is_future(v.get("start"), now):
            print(f"Termin {k} ({v['start']}) fehlt gerade in der Liste – bleibt gemerkt.")
            current[k] = v
    save_json(STATE_FILE, current)


def test_push(with_button=True):
    """Manuell ausgelöste Testnachricht, um Push und Anmelde-Knopf auf dem Handy auszuprobieren."""
    events = fetch_events()
    e = sorted(events, key=lambda e: e["start"])[0] if events else None
    link = e.get("link") if e else START_LINK
    push("TEST: Neuer Bücherbabys-Termin!",
         ("Test mit Anmelde-Knopf" if with_button else "Test ohne Knopf")
         + (f" ({fmt(e)})" if e else "") + ". Bitte nicht anmelden.",
         link, button="Jetzt anmelden" if with_button else None)


def main():
    test = os.environ.get("TEST_PUSH", "")
    if test in ("true", "mit Knopf", "ohne Knopf"):
        test_push(with_button=(test != "ohne Knopf"))
        return
    status = load_json(STATUS_FILE, {})
    # Lebenszeichen: ändert sich einmal im Monat -> monatlicher Commit, damit GitHub
    # den geplanten Workflow nicht nach 60 Tagen ohne Aktivität abschaltet.
    status["lebenszeichen"] = dt.date.today().strftime("%Y-%m")
    fails = status.get("fehler_in_folge", 0)
    exit_code = 0
    try:
        check()
        if fails >= FAIL_ALERT_AFTER:
            push("Bücherbabys-Wächter läuft wieder", f"Nach {fails} Fehlschlägen klappt die Abfrage wieder.",
                 START_LINK)
        status["fehler_in_folge"] = 0
        status.pop("letzter_fehler", None)
    except Exception as exc:  # Seite kaputt/geändert -> lieber Bescheid geben als still scheitern
        fails += 1
        print(f"FEHLER ({fails}. in Folge): {exc}", file=sys.stderr)
        status["fehler_in_folge"] = fails
        status["letzter_fehler"] = str(exc)[:300]
        if fails == FAIL_ALERT_AFTER:
            exit_code = 1  # nur einmal rot werden -> nur eine Fehler-Mail von GitHub
            try:
                push("Bücherbabys-Wächter gestört!",
                     f"Die Abfrage schlägt seit {fails} Läufen fehl: {str(exc)[:200]}", START_LINK)
            except Exception as push_exc:
                print(f"Auch der Fehler-Push ging schief: {push_exc}", file=sys.stderr)
    save_json(STATUS_FILE, status)
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
