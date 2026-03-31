
"""
37.py — JSONL Sampler/Splitter with Stratification
Features:
  - Operates on .jsonl (one JSON object per line)
  - Random sampling by ratio or count
  - Stratified sampling by key (keeps class balance) with --key
  - Split into train/val/test with given ratios
  - Validates JSON and reports malformed lines
Usage:
  python 37.py sample data.jsonl --count 100 -o sample.jsonl
  python 37.py split data.jsonl --train 0.8 --val 0.1 --test 0.1 --key label --out-dir out/
"""
import argparse, json, random, os
from pathlib import Path
from collections import defaultdict

def read_jsonl(path: Path):
    rows, bad = [], 0
    for i, line in enumerate(path.read_text(encoding='utf-8', errors='ignore').splitlines(), start=1):
        line = line.strip()
        if not line: 
            continue
        try:
            obj = json.loads(line)
            rows.append(obj)
        except json.JSONDecodeError:
            bad += 1
    return rows, bad

def sample(rows, count=None, ratio=None, key=None):
    if key:
        groups = defaultdict(list)
        for r in rows:
            groups[r.get(key, None)].append(r)
        out = []
        for g, items in groups.items():
            if count is not None:
                # proportional by group size
                k = max(1, round(len(items) * (count / len(rows))))
            else:
                k = max(1, round(len(items) * ratio))
            out.extend(random.sample(items, min(k, len(items))))
        return out
    else:
        n = count if count is not None else int(round(len(rows) * ratio))
        return random.sample(rows, min(n, len(rows)))

def split(rows, train, val, test, key=None):
    assert abs((train + val + test) - 1.0) < 1e-6, "Ratios must sum to 1"
    if key:
        groups = defaultdict(list)
        for r in rows:
            groups[r.get(key, None)].append(r)
        parts = {'train': [], 'val': [], 'test': []}
        for g, items in groups.items():
            random.shuffle(items)
            n = len(items)
            t = int(round(n * train))
            v = int(round(n * val))
            parts['train'].extend(items[:t])
            parts['val'].extend(items[t:t+v])
            parts['test'].extend(items[t+v:])
        return parts
    else:
        rows = rows[:]
        random.shuffle(rows)
        n = len(rows)
        t = int(round(n * train))
        v = int(round(n * val))
        return {'train': rows[:t], 'val': rows[t:t+v], 'test': rows[t+v:]}

def write_jsonl(path: Path, rows):
    with path.open('w', encoding='utf-8') as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + '\n')

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    p_s = sub.add_parser('sample'); p_s.add_argument('file'); p_s.add_argument('-o','--out', required=True)
    p_s.add_argument('--count', type=int); p_s.add_argument('--ratio', type=float); p_s.add_argument('--key')
    p_sp = sub.add_parser('split'); p_sp.add_argument('file'); p_sp.add_argument('--train', type=float, default=0.8)
    p_sp.add_argument('--val', type=float, default=0.1); p_sp.add_argument('--test', type=float, default=0.1)
    p_sp.add_argument('--key'); p_sp.add_argument('--out-dir', required=True)

    args = ap.parse_args()
    rows, bad = read_jsonl(Path(args.file))
    if args.cmd == 'sample':
        if (args.count is None) == (args.ratio is None):
            raise SystemExit("Provide exactly one of --count or --ratio")
        out = sample(rows, count=args.count, ratio=args.ratio, key=args.key)
        write_jsonl(Path(args.out), out)
        print(f"Wrote {len(out)} rows to {args.out}; malformed lines: {bad}")
    else:
        parts = split(rows, args.train, args.val, args.test, key=args.key)
        out_dir = Path(args.out_dir); out_dir.mkdir(parents=True, exist_ok=True)
        for name, rows_ in parts.items():
            write_jsonl(out_dir / f"{name}.jsonl", rows_)
        print(f"Split -> train:{len(parts['train'])} val:{len(parts['val'])} test:{len(parts['test'])}; malformed: {bad}")

if __name__ == '__main__':
    main()
