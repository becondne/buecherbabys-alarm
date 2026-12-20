#!/usr/bin/env python3
"""Meldet neue Bücherbabys-Termine der Stadtteilbibliothek Nippes per Push (ntfy.sh).

Nur Standardbibliothek, kein pip install nötig.
Konfiguration über Umgebungsvariablen:
  NTFY_TOPIC  (Pflicht)  geheimer Topic-Name, z.B. "buecherbabys-nippes-x7k2q9"
  STATE_FILE  (optional) Pfad zur Merkdatei, Standard: seen.json neben dem Skript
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
STATE_FILE = os.environ.get("STATE_FILE") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "seen.json")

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
    return [
        e for e in resp["data"]
        if e.get("location_id") == LOCATION_ID
        and KEYWORD in (e.get("title", "") + " " + e.get("descr", "")).lower()
    ]


def push(title, message, click=None, priority="high"):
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
        },
    )
    urllib.request.urlopen(req, timeout=30).read()


def fmt(e):
    start = dt.datetime.fromisoformat(e["start"])
    day = ["Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"][start.weekday()]
    return f"{day} {start:%d.%m.%Y %H:%M} – {e.get('booked_out_text', '').strip()}"


def main():
    events = fetch_events()
    first_run = not os.path.exists(STATE_FILE)
    seen = {} if first_run else json.load(open(STATE_FILE, encoding="utf-8"))

    current = {e["id"]: e.get("booked_out_class", "") for e in events}
    print(f"{len(events)} Bücherbabys-Termine in Nippes gefunden, {len(seen)} bekannt.")

    if first_run:
        push("Bücherbabys-Wächter aktiv",
             f"Überwachung läuft. Aktuell {len(events)} Termine in Nippes online.", BASE + "?s=bücherbabys",
             priority="default")
    else:
        for e in sorted(events, key=lambda e: e["start"]):
            old = seen.get(e["id"])
            if old is None:
                push("Neuer Bücherbabys-Termin!", fmt(e), e.get("link"), priority="urgent")
            elif old == "red" and current[e["id"]] != "red":
                push("Bücherbabys: Platz frei geworden!", fmt(e), e.get("link"))

    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(current, f, indent=1, sort_keys=True)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # Seite kaputt/geändert -> lieber Bescheid geben als still scheitern
        print(f"FEHLER: {exc}", file=sys.stderr)
        sys.exit(1)
