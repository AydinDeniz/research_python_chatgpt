
"""
62.py — cron-next: Compute next N run times for standard 5-field cron
Fields: minute hour day month weekday
  - Ranges (e.g., 1-5), lists (1,2,3), steps (*/5), names (jan,fri), * wildcard
  - Weekday: 0-6 (Sun=0) or names; Month: 1-12 or names
Usage:
  python 62.py "*/15 9-17 * * mon-fri" --n 10 --from "2025-11-15 09:00:00"
"""
import argparse
from datetime import datetime, timedelta

NAMES_MONTH = {m:i for i,m in enumerate(["jan","feb","mar","apr","may","jun","jul","aug","sep","oct","nov","dec"], start=1)}
NAMES_WDAY = {n:i for i,n in enumerate(["sun","mon","tue","wed","thu","fri","sat"])}

def parse_field(spec, minv, maxv, names=None):
    spec = spec.strip().lower()
    vals = set()
    for part in spec.split(","):
        part = part.strip()
        if part == "*":
            vals.update(range(minv, maxv+1)); continue
        step = 1
        if "/" in part:
            part, step_s = part.split("/", 1)
            step = int(step_s)
        if "-" in part:
            a, b = part.split("-", 1)
            a = names.get(a, int(a)) if names else int(a)
            b = names.get(b, int(b)) if names else int(b)
            vals.update(range(a, b+1, step))
        else:
            v = part
            if names and v in names:
                vals.add(names[v])
            elif part == "*":
                vals.update(range(minv, maxv+1, step))
            else:
                vals.add(int(v))
    # clip
    vals = {v for v in vals if minv <= v <= maxv}
    return sorted(vals)

def parse_cron(expr: str):
    parts = expr.split()
    if len(parts) != 5:
        raise SystemExit("Cron must have 5 fields: m h dom mon dow")
    m = parse_field(parts[0], 0, 59)
    h = parse_field(parts[1], 0, 23)
    dom = parse_field(parts[2], 1, 31)
    mon = parse_field(parts[3], 1, 12, NAMES_MONTH)
    dow = parse_field(parts[4], 0, 6, NAMES_WDAY)
    return {"m": m, "h": h, "dom": dom, "mon": mon, "dow": dow}

def next_runs(expr: str, start: datetime, n: int):
    c = parse_cron(expr)
    out = []
    t = start.replace(second=0, microsecond=0) + timedelta(minutes=1)
    while len(out) < n:
        if (t.minute in c["m"] and t.hour in c["h"] and t.day in c["dom"] and
            t.month in c["mon"] and ((t.weekday()+1)%7) in c["dow"]):
            out.append(t)
        t += timedelta(minutes=1)
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("expr")
    ap.add_argument("--n", type=int, default=5)
    ap.add_argument("--from", dest="from_ts")
    args = ap.parse_args()
    base = datetime.now() if not args.from_ts else datetime.strptime(args.from_ts, "%Y-%m-%d %H:%M:%S")
    runs = next_runs(args.expr, base, args.n)
    for r in runs:
        print(r.strftime("%Y-%m-%d %H:%M:%S"))

if __name__ == "__main__":
    main()
