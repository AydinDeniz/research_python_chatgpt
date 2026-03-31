
"""
94.py — cronlite: Minimal crontab runner (within this process)
Features:
  - Reads a schedule JSON file: [{"name":"job1","cron":"*/5 * * * *","cmd":"echo hi"}]
  - Cron fields: minute hour day month weekday (0=Sun); supports ranges/lists/steps (*/N)
  - Commands executed via shell; logs start/end and rc; --once prints next run times without executing
  - --until duration (e.g., 10m, 2h) to limit runtime; otherwise runs indefinitely
Usage:
  python 94.py jobs.json --until 1h
  python 94.py jobs.json --once
"""
import argparse, json, os, re, subprocess, time, sys
from datetime import datetime, timedelta

DUR_RX = re.compile(r"^(\d+)([smhd])$")

def parse_duration(s):
    if not s: return None
    m = DUR_RX.match(s)
    if not m: raise SystemExit("Bad duration")
    n = int(m.group(1)); u = m.group(2)
    return {"s":1,"m":60,"h":3600,"d":86400}[u]*n

def parse_field(expr, minv, maxv):
    vals = set()
    for part in expr.split(","):
        if part == "*":
            vals.update(range(minv, maxv+1)); continue
        if "/" in part:
            base, step = part.split("/")
            step = int(step)
            if base == "*":
                rng = range(minv, maxv+1)
            elif "-" in base:
                a,b = base.split("-"); rng = range(int(a), int(b)+1)
            else:
                rng = [int(base)]
            for v in rng:
                if (v - minv) % step == 0 and minv <= v <= maxv:
                    vals.add(v)
            continue
        if "-" in part:
            a,b = part.split("-"); vals.update(range(int(a), int(b)+1))
        else:
            vals.add(int(part))
    return sorted([v for v in vals if minv <= v <= maxv])

def match(cron, dt):
    m,h,dom,mon,dow = cron
    wd = dt.weekday()  # Monday=0
    # Convert to cron's 0=Sunday..6=Saturday
    cron_dow = (wd+1) % 7
    return (dt.minute in m and dt.hour in h and dt.day in dom and (dt.month) in mon and cron_dow in dow)

def parse_cron(expr):
    fields = expr.split()
    if len(fields) != 5: raise SystemExit(f"Bad cron: {expr}")
    mins = parse_field(fields[0], 0, 59)
    hrs  = parse_field(fields[1], 0, 23)
    dom  = parse_field(fields[2], 1, 31)
    mon  = parse_field(fields[3], 1, 12)
    dow  = parse_field(fields[4], 0, 6)
    return (mins, hrs, dom, mon, dow)

def next_runs(cron, start, n=5):
    out = []
    dt = start.replace(second=0, microsecond=0)
    # cap iterations
    tries = 0
    while len(out) < n and tries < 50000:
        if match(cron, dt):
            out.append(dt); dt = dt + timedelta(minutes=1)
        else:
            dt = dt + timedelta(minutes=1)
        tries += 1
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("jobs_json")
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--until", help="duration like 10m, 2h")
    args = ap.parse_args()

    jobs = json.loads(Path(args.jobs_json).read_text(encoding="utf-8"))
    parsed = [(j["name"], parse_cron(j["cron"]), j["cmd"]) for j in jobs]
    now = datetime.now()
    if args.once:
        for name, cron, cmd in parsed:
            nr = next_runs(cron, now, 5)
            print(name, "next:", ", ".join([d.strftime("%Y-%m-%d %H:%M") for d in nr]))
        return
    deadline = None
    dur = parse_duration(args.until) if args.until else None
    if dur: deadline = time.time() + dur
    print("cronlite started. Ctrl+C to stop.")
    try:
        while True:
            now = datetime.now().replace(second=0, microsecond=0)
            for name, cron, cmd in parsed:
                if match(cron, now):
                    print(f"[{now}] start {name}: {cmd}")
                    rc = subprocess.call(cmd, shell=True)
                    print(f"[{datetime.now()}] end {name}: rc={rc}")
            time.sleep(60 - (datetime.now().second))
            if deadline and time.time() >= deadline:
                print("Reached deadline; exiting.")
                break
    except KeyboardInterrupt:
        print("Exiting.")

if __name__ == "__main__":
    main()
