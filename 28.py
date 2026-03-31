
"""
28.py — Graph Toolkit (BFS/DFS/Dijkstra/PageRank) from edge list
Features:
  - Input: CSV/TXT edges "src,dst,weight?" (weight optional, default 1)
  - Builds adjacency; supports directed/undirected
  - Algorithms: BFS shortest hops, DFS order, Dijkstra (non-negative weights), PageRank
  - Outputs JSON with results
Usage:
  python 28.py bfs edges.csv --src A --undirected
  python 28.py dijkstra edges.csv --src A --dst Z
  python 28.py pagerank edges.csv --iters 50 --alpha 0.85
"""
import argparse, csv, math, heapq, json
from collections import defaultdict, deque
from typing import Dict, List, Tuple

def load_edges(path: str, undirected: bool) -> Dict[str, List[Tuple[str,float]]]:
    g: Dict[str, List[Tuple[str,float]]] = defaultdict(list)
    with open(path, "r", encoding="utf-8", newline="") as f:
        rdr = csv.reader(f)
        for row in rdr:
            if not row or row[0].startswith("#"):
                continue
            src = row[0].strip()
            dst = row[1].strip()
            w = float(row[2]) if len(row) > 2 and row[2] != "" else 1.0
            g[src].append((dst, w))
            if undirected:
                g[dst].append((src, w))
    return g

def bfs(g, src):
    dist = {src: 0}
    parent = {src: None}
    q = deque([src])
    while q:
        u = q.popleft()
        for v,_ in g.get(u, []):
            if v not in dist:
                dist[v] = dist[u] + 1
                parent[v] = u
                q.append(v)
    return {"dist": dist, "parent": parent}

def dfs(g, src):
    seen = set()
    order = []
    def visit(u):
        seen.add(u)
        order.append(u)
        for v,_ in g.get(u, []):
            if v not in seen:
                visit(v)
    visit(src)
    return {"order": order}

def dijkstra(g, src, dst=None):
    dist = {src: 0.0}
    parent = {src: None}
    pq = [(0.0, src)]
    while pq:
        d,u = heapq.heappop(pq)
        if d != dist.get(u, math.inf):
            continue
        if dst is not None and u == dst:
            break
        for v,w in g.get(u, []):
            nd = d + w
            if nd < dist.get(v, math.inf):
                dist[v] = nd
                parent[v] = u
                heapq.heappush(pq, (nd, v))
    return {"dist": dist, "parent": parent}

def pagerank(g, alpha=0.85, iters=50):
    nodes = set(g.keys())
    for u, adj in g.items():
        for v,_ in adj:
            nodes.add(v)
    n = len(nodes) or 1
    pr = {u: 1.0/n for u in nodes}
    out_deg = {u: max(1, len(g.get(u, []))) for u in nodes}

    for _ in range(iters):
        new = {u: (1 - alpha)/n for u in nodes}
        for u in nodes:
            share = pr[u] / out_deg[u]
            for v,_ in g.get(u, []):
                new[v] += alpha * share
            if out_deg[u] == 1 and len(g.get(u, [])) == 0:  # dangling
                # distribute evenly
                for v in nodes:
                    new[v] += alpha * share
        pr = new
    return pr

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("bfs","dfs","dijkstra","pagerank"):
        sub.add_parser(name)
    ap.add_argument("file")
    ap.add_argument("--src")
    ap.add_argument("--dst")
    ap.add_argument("--undirected", action="store_true")
    ap.add_argument("--alpha", type=float, default=0.85)
    ap.add_argument("--iters", type=int, default=50)
    args = ap.parse_args()

    g = load_edges(args.file, undirected=args.undirected)
    if args.cmd == "bfs":
        res = bfs(g, args.src)
    elif args.cmd == "dfs":
        res = dfs(g, args.src)
    elif args.cmd == "dijkstra":
        res = dijkstra(g, args.src, args.dst)
    else:
        res = {"pagerank": pagerank(g, alpha=args.alpha, iters=args.iters)}
    print(json.dumps(res, indent=2))

if __name__ == "__main__":
    main()
