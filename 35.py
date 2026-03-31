
"""
35.py — Python Profiler Runner (cProfile + tracemalloc) with Markdown report
Features:
  - Runs a target script under cProfile; dumps stats and prints top N functions
  - Optional tracemalloc snapshot to list top allocators
  - Writes Markdown report and .pstats file for later analysis
Usage:
  python 35.py run target.py -- script_arg1 script_arg2
  python 35.py run target.py -o report.md --top 30 --alloc 20
"""
import argparse, cProfile, pstats, io, runpy, sys, tracemalloc, time
from pathlib import Path

def profile_script(script_path: str, script_args: list[str], top: int, alloc_top: int, out: str | None):
    prof = cProfile.Profile()
    argv_backup = sys.argv[:]
    sys.argv = [script_path] + script_args
    tracemalloc.start() if alloc_top > 0 else None
    t0 = time.perf_counter()
    try:
        prof.enable()
        runpy.run_path(script_path, run_name="__main__")
    finally:
        prof.disable()
    elapsed = time.perf_counter() - t0
    snapshot = tracemalloc.take_snapshot() if alloc_top > 0 else None
    tracemalloc.stop() if alloc_top > 0 else None
    sys.argv = argv_backup

    s = io.StringIO()
    ps = pstats.Stats(prof, stream=s).sort_stats(pstats.SortKey.CUMULATIVE)
    ps.print_stats(top)
    stats_text = s.getvalue()

    md_lines = []
    md_lines.append(f"# Profile Report for `{Path(script_path).name}`\n")
    md_lines.append(f"- Elapsed: **{elapsed:.3f} s**\n")
    md_lines.append("## Top functions by cumulative time\n")
    md_lines.append("```\n" + stats_text + "```\n")

    if snapshot and alloc_top > 0:
        md_lines.append("## Top memory allocations\n")
        top_stats = snapshot.statistics("lineno")[:alloc_top]
        md_lines.append("| Rank | File:Line | Size | Count |")
        md_lines.append("|---:|---|---:|---:|")
        for i, stat in enumerate(top_stats, start=1):
            md_lines.append(f"| {i} | {stat.traceback[0]} | {stat.size/1024:.1f} KiB | {stat.count} |")

    if out:
        Path(out).write_text("\n".join(md_lines), encoding="utf-8")
    # also dump pstats
    pstats_path = str(Path(out).with_suffix(".pstats")) if out else str(Path(script_path).with_suffix(".pstats"))
    prof.dump_stats(pstats_path)
    print(f"Wrote profile to {out or '(stdout)'} and stats {pstats_path}")
    if not out:
        print("\n".join(md_lines))

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("run")
    p.add_argument("script")
    p.add_argument("-o","--out", help="Markdown report path (default: print)")
    p.add_argument("--top", type=int, default=30)
    p.add_argument("--alloc", type=int, default=0, help="Top allocators count (uses tracemalloc)")
    p.add_argument("script_args", nargs=argparse.REMAINDER, help="Arguments passed to the script after --")
    args = ap.parse_args()

    if args.cmd == "run":
        script_args = [a for a in args.script_args if a != "--"]
        profile_script(args.script, script_args, args.top, args.alloc, args.out)

if __name__ == "__main__":
    main()
