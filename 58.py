
"""
58.py — gitstats: Parse `git log --numstat` to summarize activity
Features:
  - Computes commits per author/day, lines added/removed per author and overall
  - Top changed files and breakdown by extension
  - Outputs JSON or Markdown
Usage:
  python 58.py --json out.json
  python 58.py --md out.md
"""
import argparse, json, subprocess, os
from collections import defaultdict, Counter
from datetime import datetime
from pathlib import Path

def run_git():
    # pretty: author|timestamp ISO
    fmt = "%an|%ad"
    env = os.environ.copy()
    env["TZ"] = "UTC"
    cmd = ["git","log","--date=iso","--numstat","--pretty={}".format(fmt)]
    out = subprocess.check_output(cmd, env=env).decode("utf-8", errors="ignore").splitlines()
    return out

def parse(lines):
    author = None
    date = None
    stats = {
        "authors": defaultdict(lambda: {"commits":0, "added":0, "removed":0}),
        "days": Counter(),
        "files": Counter(),
        "ext": Counter(),
        "total": {"commits":0, "added":0, "removed":0}
    }
    for ln in lines:
        if "|" in ln and not ln.strip().replace("|","").isdigit() and ln.count("|")==1:
            # header
            try:
                author, dt = ln.split("|", 1)
                day = dt.strip().split(" ")[0]
                stats["authors"][author]["commits"] += 1
                stats["days"][day] += 1
                stats["total"]["commits"] += 1
            except Exception:
                continue
        elif ln.strip() == "":
            continue
        else:
            parts = ln.split("\t")
            if len(parts) == 3:
                a, r, path = parts
                try: a = int(a)
                except: a = 0
                try: r = int(r)
                except: r = 0
                stats["authors"][author]["added"] += a
                stats["authors"][author]["removed"] += r
                stats["total"]["added"] += a
                stats["total"]["removed"] += r
                stats["files"][path] += a + r
                ext = Path(path).suffix.lower() or "(noext)"
                stats["ext"][ext] += a + r
    return stats

def to_markdown(stats):
    lines = ["# gitstats summary", "","## Totals", f"- Commits: {stats['total']['commits']}", f"- Added: {stats['total']['added']}", f"- Removed: {stats['total']['removed']}",""]
    lines.append("## By author")
    for a, s in sorted(stats["authors"].items(), key=lambda x: -x[1]["commits"]):
        lines.append(f"- **{a}**: {s['commits']} commits, +{s['added']}/-{s['removed']} lines")
    lines.append("")
    lines.append("## Top extensions")
    for ext, v in stats["ext"].most_common(10):
        lines.append(f"- {ext}: {v}")
    lines.append("")
    lines.append("## Top files")
    for f, v in stats["files"].most_common(10):
        lines.append(f"- {f}: {v}")
    lines.append("")
    lines.append("## Activity by day")
    for day, c in sorted(stats["days"].items()):
        lines.append(f"- {day}: {c}")
    return "\n".join(lines)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json")
    ap.add_argument("--md")
    args = ap.parse_args()
    lines = run_git()
    stats = parse(lines)
    if args.json:
        Path(args.json).write_text(json.dumps(stats, indent=2), encoding="utf-8")
        print(f"Wrote {args.json}")
    if args.md:
        Path(args.md).write_text(to_markdown(stats), encoding="utf-8")
        print(f"Wrote {args.md}")
    if not args.json and not args.md:
        print(json.dumps(stats, indent=2))

if __name__ == "__main__":
    main()
