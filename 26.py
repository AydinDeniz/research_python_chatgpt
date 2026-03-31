
"""
26.py — Near-Duplicate Text Finder using SimHash + Jaccard on shingles
Features:
  - Reads lines from a file (one document per line) or stdin
  - Computes SimHash (64-bit) for each doc using 3-gram character shingles
  - Buckets by Hamming distance (<= threshold) for candidate pairs
  - Confirms with Jaccard similarity on shingles
  - Outputs JSON clusters of near-duplicates with representative text
Usage:
  python 26.py detect docs.txt --ham 3 --jaccard 0.8 --out clusters.json
Notes:
  - No external dependencies; intended for medium datasets (<= ~50k lines). 
  - For very large inputs, consider sampling or chunking.
"""
import argparse, sys, json, itertools, hashlib
from typing import List, Tuple, Dict, Set

def shingles(text: str, k: int = 3) -> Set[str]:
    s = text.strip().lower()
    if len(s) < k:
        return {s} if s else set()
    return {s[i:i+k] for i in range(len(s)-k+1)}

def simhash(sh: Set[str]) -> int:
    # 64-bit simhash
    v = [0] * 64
    for token in sh:
        h = int(hashlib.md5(token.encode('utf-8')).hexdigest(), 16)  # stable 128b
        for i in range(64):
            bit = (h >> i) & 1
            v[i] += 1 if bit else -1
    out = 0
    for i in range(64):
        if v[i] >= 0:
            out |= (1 << i)
    return out

def hamming(a: int, b: int) -> int:
    return (a ^ b).bit_count()

def jaccard(a: Set[str], b: Set[str]) -> float:
    if not a and not b:
        return 1.0
    inter = len(a & b)
    union = len(a | b) or 1
    return inter / union

def read_docs(path: str | None) -> List[str]:
    if path:
        return [line.rstrip('\n') for line in Path(path).read_text(encoding='utf-8', errors='ignore').splitlines()]
    else:
        return [line.rstrip('\n') for line in sys.stdin]

def cluster(docs: List[str], ham_thresh: int, jac_thresh: float, k: int) -> List[Dict]:
    # Compute features
    features = []
    for i, d in enumerate(docs):
        sh = shingles(d, k=k)
        if not sh:
            continue
        sim = simhash(sh)
        features.append((i, d, sh, sim))

    # Candidate generation via banding: group by top N bits (coarse) to reduce comparisons
    # We'll bucket by the upper 16 bits; also use lower 16 bits as secondary bucket to improve recall.
    buckets: Dict[Tuple[int,str], List[int]] = {}
    for idx, _, _, sim in features:
        k1 = (sim >> 48) & 0xFFFF
        k2 = sim & 0xFFFF
        buckets[(0, f"{k1:04x}")] = buckets.get((0, f"{k1:04x}"), []) + [idx]
        buckets[(1, f"{k2:04x}")] = buckets.get((1, f"{k2:04x}"), []) + [idx]

    idx_map = {i:i for i,_,_,_ in features}  # identity; use DSU for clusters
    parent = {i:i for i,_,_,_ in features}
    rank = {i:0 for i,_,_,_ in features}

    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    def union(a,b):
        ra, rb = find(a), find(b)
        if ra == rb: return
        if rank[ra] < rank[rb]:
            parent[ra] = rb
        elif rank[ra] > rank[rb]:
            parent[rb] = ra
        else:
            parent[rb] = ra
            rank[ra] += 1

    # Compare only within buckets
    pos = {i:(d,sh,sim) for i,d,sh,sim in features}
    for _, key in buckets:
        indices = buckets[(0,key)] if (0,key) in buckets else buckets[(1,key)]
        if len(indices) < 2:
            continue
        for a, b in itertools.combinations(indices, 2):
            if a not in pos or b not in pos: 
                continue
            _, sha, sima = pos[a]
            _, shb, simb = pos[b]
            if hamming(sima, simb) <= ham_thresh and jaccard(sha, shb) >= jac_thresh:
                union(a,b)

    # Build clusters
    clusters: Dict[int, List[int]] = {}
    for i,_,_,_ in features:
        clusters.setdefault(find(i), []).append(i)

    # Prepare output
    out = []
    for root, members in clusters.items():
        if len(members) == 1:
            continue
        texts = [docs[m] for m in members]
        # representative = longest text
        rep = max(texts, key=len)
        out.append({"size": len(members), "members": members, "representative": rep})
    return sorted(out, key=lambda x: -x["size"])

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file", nargs="?")
    ap.add_argument("--k", type=int, default=3, help="Shingle size")
    ap.add_argument("--ham", type=int, default=3, help="Max Hamming distance for SimHash")
    ap.add_argument("--jaccard", type=float, default=0.8, help="Min Jaccard similarity")
    ap.add_argument("--out", help="Write clusters JSON to file")
    args = ap.parse_args()

    docs = read_docs(args.file)
    res = cluster(docs, args.ham, args.jaccard, args.k)
    blob = json.dumps({"clusters": res}, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(blob, encoding="utf-8")
        print(f"Wrote {args.out} with {len(res)} clusters")
    else:
        print(blob)

if __name__ == "__main__":
    main()
