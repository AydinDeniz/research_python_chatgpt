
"""
38.py — K-Means Clustering for CSV (no numpy)
Features:
  - Reads CSV, selects numeric columns by name or auto-detect
  - K-means++ initialization; max iterations and tolerance
  - Writes CSV with appended 'cluster' column and centroid JSON
Usage:
  python 38.py data.csv --k 4 --cols age,income --out clustered.csv
"""
import argparse, csv, math, random, json
from pathlib import Path

def read_csv(path, cols=None, delim=','):
    with open(path, 'r', encoding='utf-8', newline='') as f:
        rdr = csv.reader(f, delimiter=delim)
        header = next(rdr)
        if cols:
            idx = [header.index(c) for c in cols]
        else:
            # auto numeric columns (simple heuristic: parseable as float for most rows)
            sample = [row for _, row in zip(range(200), rdr)]
            f.seek(0); next(rdr)  # reset
            numeric_idx = list(range(len(header)))
            counts = [0]*len(header)
            for row in sample:
                for i, v in enumerate(row):
                    try:
                        float(v); counts[i]+=1
                    except Exception:
                        pass
            idx = [i for i,c in enumerate(counts) if c >= max(1, len(sample)//2)]
        rows = [row for row in rdr]
    X = []
    for r in rows:
        vec = []
        ok = True
        for i in idx:
            try:
                vec.append(float(r[i]))
            except Exception:
                ok = False; break
        if ok:
            X.append(vec)
    return header, rows, X, idx

def dist2(a, b):
    return sum((x-y)*(x-y) for x,y in zip(a,b))

def kmeans_pp(X, k, rnd):
    # choose first randomly, others by D^2 weighting
    centroids = [rnd.choice(X)]
    d2 = [dist2(x, centroids[0]) for x in X]
    for _ in range(1, k):
        total = sum(d2) or 1.0
        r = rnd.random() * total
        cum = 0.0
        for i, val in enumerate(d2):
            cum += val
            if cum >= r:
                centroids.append(X[i]); break
        d2 = [min(d, dist2(x, centroids[-1])) for d, x in zip(d2, X)]
    return centroids

def kmeans(X, k, max_iter=100, tol=1e-4, seed=42):
    rnd = random.Random(seed)
    C = kmeans_pp(X, k, rnd)
    labels = [0]*len(X)
    for _ in range(max_iter):
        changed = 0
        # assign
        for i, x in enumerate(X):
            best, bestd = None, float('inf')
            for j, c in enumerate(C):
                d = dist2(x, c)
                if d < bestd: bestd, best = d, j
            if labels[i] != best:
                labels[i] = best; changed += 1
        # recompute
        sums = [[0.0]*len(X[0]) for _ in range(k)]
        counts = [0]*k
        for x, lab in zip(X, labels):
            counts[lab] += 1
            for d in range(len(x)):
                sums[lab][d] += x[d]
        for j in range(k):
            if counts[j] > 0:
                C[j] = [s/counts[j] for s in sums[j]]
        if changed/len(X) < tol:
            break
    return labels, C

def write_output(in_header, in_rows, labels, idx, out_path, centroids):
    # append cluster labels to original rows that were numeric-OK; leave others empty
    out_header = in_header + ['cluster']
    out_rows = []
    li = 0
    for r in in_rows:
        try:
            # check if row was included
            for i in idx: float(r[i])
            lab = labels[li]; li += 1
        except Exception:
            lab = ''
        out_rows.append(r + [lab])
    with open(out_path, 'w', encoding='utf-8', newline='') as f:
        w = csv.writer(f)
        w.writerow(out_header)
        w.writerows(out_rows)
    Path(out_path + '.centroids.json').write_text(json.dumps(centroids, indent=2), encoding='utf-8')

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('csvfile')
    ap.add_argument('--k', type=int, required=True)
    ap.add_argument('--cols')
    ap.add_argument('--delimiter', default=',')
    ap.add_argument('--out', required=True)
    args = ap.parse_args()

    cols = [c.strip() for c in args.cols.split(',')] if args.cols else None
    header, rows, X, idx = read_csv(args.csvfile, cols=cols, delim=args.delimiter)
    if not X:
        raise SystemExit("No numeric rows/columns to cluster.")
    labels, C = kmeans(X, args.k)
    write_output(header, rows, labels, idx, args.out, C)
    print(f"Wrote {args.out} and {args.out}.centroids.json")

if __name__ == '__main__':
    main()
