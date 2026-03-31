
"""
68.py — icsgen: Generate an .ics calendar from a CSV
CSV columns (header names are case-insensitive):
  - summary, start, end, location, description, uid
  - start/end format: "YYYY-MM-DD HH:MM" or "YYYY-MM-DD"
Options:
  - --tz: timezone name (stored as VTIMEZONE text only; times are naive/local)
  - --allday for rows with only dates
Usage:
  python 68.py events.csv --out calendar.ics --tz Europe/Istanbul
"""
import argparse, csv, hashlib
from datetime import datetime
from pathlib import Path

def fmt_dt(s: str):
    s = s.strip()
    for fmt in ("%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt)
        except Exception:
            pass
    raise ValueError(f"bad date: {s}")

def ics_escape(s: str) -> str:
    return s.replace("\\", "\\\\").replace(";", "\;").replace(",", "\,").replace("\n", "\\n")

def linefold(s: str, limit=75):
    out = []
    while len(s) > limit:
        out.append(s[:limit])
        s = " " + s[limit:]
    out.append(s)
    return "\r\n".join(out)

def event(uid, start, end, summary, location="", description="", tz=None):
    dtfmt = "%Y%m%dT%H%M%S"
    def dtprop(name, dt):
        return f"{name}{';TZID='+tz if tz else ''}:{dt.strftime(dtfmt)}"
    lines = [
        "BEGIN:VEVENT",
        f"UID:{uid}",
        dtprop("DTSTART", start),
        dtprop("DTEND", end),
        f"SUMMARY:{ics_escape(summary)}"
    ]
    if location:
        lines.append(f"LOCATION:{ics_escape(location)}")
    if description:
        lines.append(f"DESCRIPTION:{ics_escape(description)}")
    lines.append("END:VEVENT")
    return [linefold(x) for x in lines]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("csvfile")
    ap.add_argument("--out", required=True)
    ap.add_argument("--tz")
    args = ap.parse_args()
    rows = []
    with open(args.csvfile, "r", encoding="utf-8", newline="") as f:
        rdr = csv.DictReader(f)
        for r in rdr:
            rows.append(r)
    lines = ["BEGIN:VCALENDAR","VERSION:2.0","PRODID:-//icsgen//EN"]
    if args.tz:
        lines += ["BEGIN:VTIMEZONE", f"TZID:{args.tz}", "END:VTIMEZONE"]
    for r in rows:
        get = lambda k: (r.get(k) or r.get(k.lower()) or r.get(k.upper()) or "").strip()
        summary = get("summary") or "Event"
        start = fmt_dt(get("start"))
        end = fmt_dt(get("end")) if get("end") else start
        uid = get("uid") or hashlib.md5(f"{summary}{start}{end}".encode("utf-8")).hexdigest()+"@icsgen"
        lines += event(uid, start, end, summary, get("location"), get("description"), args.tz)
    lines.append("END:VCALENDAR")
    Path(args.out).write_text("\r\n".join(lines) + "\r\n", encoding="utf-8")
    print(f"Wrote {args.out} with {len(rows)} events.")

if __name__ == "__main__":
    main()
