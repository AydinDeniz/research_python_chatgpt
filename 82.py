
"""
82.py — taskflow: JSON-defined task runner with dependencies (Make-lite)
Features:
  - tasks.json format:
    {
      "build": {"cmd": "python build.py", "deps": ["install"]},
      "install": {"cmd": "pip install -r requirements.txt"},
      "test": {"cmd": "pytest -q", "deps": ["build"]}
    }
  - Runs tasks with topological ordering; detects cycles; supports --list and --dry-run
  - Caches last run timestamps per task in .taskflow.json; use --force to ignore cache
Usage:
  python 82.py build --file tasks.json
"""
import argparse, json, os, subprocess, time
from pathlib import Path

def load_tasks(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))

def topo_sort(tasks: dict):
    visited, order, temp = set(), [], set()
    def dfs(t):
        if t in visited: return
        if t in temp: raise SystemExit(f"Cycle detected at task '{t}'")
        temp.add(t)
        for d in tasks.get(t, {}).get("deps", []):
            if d not in tasks: raise SystemExit(f"Missing dependency '{d}' for '{t}'")
            dfs(d)
        temp.remove(t); visited.add(t); order.append(t)
    for k in tasks.keys(): dfs(k)
    return order

def run_task(name, spec, dry, env):
    cmd = spec.get("cmd")
    if not cmd: 
        print(f"[skip] {name}: no cmd"); return True, 0
    print(f"[run] {name}: {cmd}")
    if dry: return True, 0
    t0 = time.time()
    proc = subprocess.run(cmd, shell=True, env=env)
    dt = time.time() - t0
    ok = (proc.returncode == 0)
    print(f"[done] {name} -> rc={proc.returncode} in {dt:.2f}s")
    return ok, dt

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("task", nargs="?")
    ap.add_argument("--file", default="tasks.json")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    tf = Path(args.file)
    tasks = load_tasks(tf)
    if args.list or not args.task:
        print("Tasks:"); [print(" -", k) for k in tasks]; 
        if not args.task: return
    order = topo_sort(tasks)
    cachep = Path(".taskflow.json")
    cache = {}
    if cachep.exists():
        try: cache = json.loads(cachep.read_text(encoding="utf-8"))
        except Exception: cache = {}
    env = os.environ.copy()
    for t in order:
        if args.task != t and t not in tasks.get(args.task, {}).get("deps", []):
            continue
        spec = tasks[t]
        # skip if cached and unchanged
        stamp = cache.get(t, 0)
        if not args.force and stamp and spec.get("cmd") and "touch" not in spec.get("cmd",""):
            print(f"[cache] {t} (use --force to rerun)"); continue
        ok, _ = run_task(t, spec, args.dry_run, env)
        if not ok: raise SystemExit(f"Task '{t}' failed")
        cache[t] = time.time()
    cachep.write_text(json.dumps(cache, indent=2), encoding="utf-8")

if __name__ == "__main__":
    main()
