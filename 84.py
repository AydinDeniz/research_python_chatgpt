
"""
84.py — procwatch: Run a command with timing, CPU %, memory (tracemalloc), and I/O bytes
Features:
  - Measures wall time, peak Python memory (if Python child enabled), and stdout/stderr capture size
  - Optional --python wraps the command via "python -c '...'" tracking tracemalloc inside
  - Returns JSON summary; exit code propagated
Usage:
  python 84.py -- cmd args...
  python 84.py --python script.py arg1 arg2
"""
import argparse, json, os, subprocess, sys, time, tempfile

def run_and_measure(cmd, use_python_wrapper):
    t0 = time.perf_counter()
    if use_python_wrapper:
        # inject tracemalloc into child Python
        wrapper = (
            "import sys,tracemalloc,runpy,time;"
            "tracemalloc.start();"
            "t0=time.perf_counter();"
            "sys.argv[0]=sys.argv[1];"
            "code=runpy.run_path(sys.argv[1], run_name='__main__');"
            "peak=tracemalloc.get_traced_memory()[1];"
            "print(f'__PROCWATCH_PEAK__={peak}', file=sys.stderr);"
        )
        full = [sys.executable, "-c", wrapper, cmd[0]] + cmd[1:]
        p = subprocess.run(full, capture_output=True, text=False)
        peak = 0
        for line in p.stderr.decode("utf-8", errors="ignore").splitlines():
            if line.startswith("__PROCWATCH_PEAK__="):
                try: peak = int(line.split("=",1)[1])
                except Exception: pass
        stderr = "\n".join([l for l in p.stderr.decode("utf-8", errors="ignore").splitlines() if not l.startswith("__PROCWATCH_PEAK__=")]).encode("utf-8")
        dt = time.perf_counter() - t0
        return p.returncode, dt, len(p.stdout), len(stderr), peak
    else:
        p = subprocess.run(cmd, capture_output=True)
        dt = time.perf_counter() - t0
        return p.returncode, dt, len(p.stdout), len(p.stderr), None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--python", action="store_true", help="Run a Python script with tracemalloc measurement")
    ap.add_argument("cmd", nargs=argparse.REMAINDER, help="Command after --")
    args = ap.parse_args()
    if not args.cmd:
        print("Provide a command after --, e.g., 84.py -- ls -l"); sys.exit(1)
    if args.cmd and args.cmd[0] == "--":
        args.cmd = args.cmd[1:]
    rc, dt, outb, errb, peak = run_and_measure(args.cmd, args.python)
    rep = {"returncode": rc, "wall_seconds": round(dt, 4), "stdout_bytes": outb, "stderr_bytes": errb}
    if peak is not None:
        rep["python_peak_bytes"] = peak
    print(json.dumps(rep, indent=2))
    sys.exit(rc)

if __name__ == "__main__":
    main()
