
"""
27.py — Cron Expression Next-Run Calculator (5 fields: m h dom mon dow)
Features:
  - Supports standard 5-field cron: "*/5 9-17 * * 1-5"
  - Lists the next N run times from a given start (default: now, local time)
  - Handles ranges, lists, steps, and names for months/days (Jan, Mon, etc.)
  - Optional timezone shift (minutes) for simple offset use-cases
Usage:
  python 27.py "*/15 8-18 * * Mon-Fri" --count 10 --offset 0
"""
import argparse, re
from datetime import datetime, timedelta

MONS = ["jan","feb","mar","apr","may","jun","jul","aug","sep","oct","nov","dec"]
DOWS = ["sun","mon","tue","wed","thu","fri","sat"]

def parse_field(field: str, min_v: int, max_v: int, names=None):
    names = names or []
    field = field.strip().lower()
    # replace names with numbers
    for i, n in enumerate(names):
        field = re.sub(rf"\b{n}\b", str(i if names is DOWS else i+1), field)
    vals = set()
    for part in field.split(","):
        if part == "*":
            rng = range(min_v, max_v+1)
            step = 1
        else:
            if "/" in part:
                base, step = part.split("/",1)
                step = int(step)
            else:
                base, step = part, 1
            if base == "*":
                rng = range(min_v, max_v+1)
            elif "-" in base:
                a,b = base.split("-",1)
                rng = range(int(a), int(b)+1)
            else:
                rng = range(int(base), int(base)+1)
        for v in rng:
            if min_v <= v <= max_v and (v - min_v) % step == 0:
                vals.add(v)
    return sorted(vals)

def matches(dt: datetime, mins, hours, doms, mons, dows):
    if dt.minute not in mins: return False
    if dt.hour not in hours: return False
    if dt.month not in mons: return False
    dow = dt.weekday()  # Mon=0
    dow = (dow + 1) % 7  # Sun=0
    if dow not in dows: return False
    if dt.day not in doms: return False
    return True

def next_runs(expr: str, start: datetime, count: int, offset_min: int = 0):
    parts = expr.split()
    if len(parts) != 5:
        raise SystemExit("Cron must have 5 fields: m h dom mon dow")
    m, h, dom, mon, dow = parts
    mins = parse_field(m, 0, 59)
    hours = parse_field(h, 0, 23)
    doms = parse_field(dom, 1, 31)
    mons = parse_field(mon, 1, 12, MONS)
    dows = parse_field(dow, 0, 6, DOWS)

    dt = start + timedelta(minutes=1)  # start after 'start'
    out = []
    limit = 525600  # 1 year of minutes guard
    while len(out) < count and limit > 0:
        if matches(dt, mins, hours, doms, mons, dows):
            out.append(dt + timedelta(minutes=offset_min))
        dt += timedelta(minutes=1)
        limit -= 1
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("expr")
    ap.add_argument("--count", type=int, default=10)
    ap.add_argument("--offset", type=int, default=0, help="Timezone-like minute offset")
    args = ap.parse_args()
    start = datetime.now()
    runs = next_runs(args.expr, start, args.count, args.offset)
    for dt in runs:
        print(dt.strftime("%Y-%m-%d %H:%M"))

if __name__ == "__main__":
    main()
