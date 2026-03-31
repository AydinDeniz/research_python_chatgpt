
"""
51.py — Multi-file Tail & Alert (tail -F style with regex alerts and context)
Features:
  - Tails one or more files (globs allowed) and prints new lines as they arrive
  - Detects log rotation (inode change) and reopens automatically
  - Optional regex filter to only print matching lines; before/after context around matches
  - Alert hooks: on match, write to a JSONL log and/or execute a shell command template
  - --since: start tailing from last N bytes or from file start
Usage:
  python 51.py app.log --match "\bERROR\b" --before 2 --after 2 --alert-log alerts.jsonl
  python 51.py "/var/log/*.log" --cmd "echo ALERT: {file}:{line_no}:{text}"
"""
import argparse, fnmatch, glob, io, json, os, re, shlex, subprocess, sys, time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, List, Deque
from collections import deque

@dataclass
class Stream:
    path: Path
    fh: io.TextIOWrapper
    inode: int
    size: int
    line_no: int = 0
    buf_before: Deque[str] = None

def open_stream(p: Path, since_bytes: int) -> Optional[Stream]:
    try:
        st = p.stat()
        fh = p.open("r", encoding="utf-8", errors="ignore")
        if since_bytes < 0:
            # from start
            pass
        elif since_bytes == 0:
            fh.seek(st.st_size)
        else:
            fh.seek(max(0, st.st_size - since_bytes))
        return Stream(path=p, fh=fh, inode=st.st_ino, size=st.st_size, line_no=0, buf_before=deque(maxlen=1000))
    except Exception:
        return None

def rotate_if_needed(s: Stream) -> Stream:
    try:
        st = s.path.stat()
    except Exception:
        return s
    if st.st_ino != s.inode or st.st_size < s.size:
        try:
            s.fh.close()
        except Exception:
            pass
        ns = open_stream(s.path, since_bytes=0)
        return ns or s
    s.size = st.st_size
    return s

def expand_paths(patterns: List[str]) -> List[Path]:
    out = []
    for pat in patterns:
        out += [Path(p) for p in glob.glob(pat)]
    # unique
    seen = set(); uniq = []
    for p in out:
        if p not in seen:
            seen.add(p); uniq.append(p)
    return uniq

def run():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+", help="Files or globs to tail")
    ap.add_argument("--match", help="Regex to filter lines (print only matches)")
    ap.add_argument("--ignore-case", action="store_true")
    ap.add_argument("--before", type=int, default=0, help="Lines of context before a match")
    ap.add_argument("--after", type=int, default=0, help="Lines of context after a match")
    ap.add_argument("--alert-log", help="Write JSONL events to this file")
    ap.add_argument("--cmd", help="Shell command template on match (vars: file, line_no, text)")
    ap.add_argument("--since-bytes", type=int, default=0, help="Start from last N bytes (0=end, -1=start)")
    ap.add_argument("--poll", type=float, default=0.5, help="Polling interval seconds")
    args = ap.parse_args()

    flags = re.I if args.ignore_case else 0
    rx = re.compile(args.match) if args.match else None

    paths = expand_paths(args.files)
    streams = []
    for p in paths:
        st = open_stream(p, args.since_bytes)
        if st: streams.append(st)

    after_countdown = {id(s): 0 for s in streams}

    while True:
        any_read = False
        for i, s in enumerate(list(streams)):
            ns = rotate_if_needed(s)
            if ns is not s:
                streams[i] = ns
                s = ns
            line = s.fh.readline()
            if not line:
                continue
            any_read = True
            s.line_no += 1
            text = line.rstrip("\n")
            matched = (rx.search(text) is not None) if rx else True

            if matched:
                # print before buffer
                if args.before and s.buf_before:
                    for b in list(s.buf_before)[-args.before:]:
                        print(f"{s.path}:{s.line_no-1}~ {b}")
                print(f"{s.path}:{s.line_no}: {text}")
                after_countdown[id(s)] = args.after
                # alert hooks
                if args.alert_log:
                    try:
                        with open(args.alert_log, "a", encoding="utf-8") as f:
                            f.write(json.dumps({"ts": int(time.time()), "file": str(s.path), "line_no": s.line_no, "text": text}, ensure_ascii=False) + "\n")
                    except Exception:
                        pass
                if args.cmd:
                    try:
                        cmd = args.cmd.format(file=str(s.path), line_no=s.line_no, text=text.replace('"','\"'))
                        subprocess.Popen(cmd, shell=True)
                    except Exception:
                        pass
            else:
                # store for potential before context
                if args.before:
                    s.buf_before.append(text)
                # handle after-context
                if after_countdown.get(id(s), 0) > 0:
                    print(f"{s.path}:{s.line_no}- {text}")
                    after_countdown[id(s)] -= 1

        if not any_read:
            time.sleep(args.poll)

if __name__ == "__main__":
    run()
