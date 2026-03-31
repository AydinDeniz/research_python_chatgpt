
"""
97.py — graphx: Graph algorithms toolkit (CLI)
Features:
  - Read edges from file (u v w?) or stdin; supports directed/undirected
  - Algorithms: BFS, DFS, Dijkstra (non-negative), Bellman-Ford (negatives), Toposort, Kruskal MST, SCC (Kosaraju)
  - Outputs paths/distances or JSON reports
Usage:
  python 97.py bfs edges.txt A --undirected
  python 97.py dijkstra edges.txt A --to Z
  python 97.py scc edges.txt --directed
"""
import argparse, json, sys
from collections import defaultdict, deque

def read_edges(path, undirected=False, weighted=False):
    lines = sys.stdin.read().splitlines() if path == "-" else open(path, "r", encoding="utf-8").read().splitlines()
    g = defaultdict(list)
    nodes = set()
    for ln in lines:
        ln = ln.strip()
        if not ln or ln.startswith("#"): continue
        parts = ln.split()
        if weighted:
            if len(parts) < 3: raise SystemExit("Expected u v w")
            u, v, w = parts[0], parts[1], float(parts[2])
        else:
            if len(parts) < 2: raise SystemExit("Expected u v")
            u, v = parts[0], parts[1]; w = 1.0
        g[u].append((v, w)); nodes.update([u, v])
        if undirected:
            g[v].append((u, w))
    return g, nodes

def bfs(g, s):
    dist = {s: 0}; prev = {}
    dq = deque([s])
    while dq:
        u = dq.popleft()
        for v, _ in g.get(u, []):
            if v not in dist:
                dist[v] = dist[u] + 1
                prev[v] = u
                dq.append(v)
    return dist, prev

def dfs(g, s):
    order = []; seen = set()
    def rec(u):
        seen.add(u); order.append(u)
        for v, _ in g.get(u, []):
            if v not in seen: rec(v)
    rec(s)
    return order

def dijkstra(g, s):
    import heapq
    dist = {s: 0.0}; prev = {}
    pq = [(0.0, s)]
    while pq:
        d, u = heapq.heappop(pq)
        if d != dist[u]: continue
        for v, w in g.get(u, []):
            nd = d + w
            if w < 0: raise SystemExit("Negative weight found; use bellmanford")
            if v not in dist or nd < dist[v]:
                dist[v] = nd; prev[v] = u; heapq.heappush(pq, (nd, v))
    return dist, prev

def bellman_ford(g, nodes, s):
    dist = {n: float("inf") for n in nodes}; dist[s] = 0.0; prev = {}
    for _ in range(len(nodes) - 1):
        updated = False
        for u in nodes:
            for v, w in g.get(u, []):
                if dist[u] + w < dist[v]:
                    dist[v] = dist[u] + w; prev[v] = u; updated = True
        if not updated: break
    # detect negative cycle
    for u in nodes:
        for v, w in g.get(u, []):
            if dist[u] + w < dist[v]:
                raise SystemExit("Negative weight cycle detected")
    return dist, prev

def toposort(g, nodes):
    indeg = {n: 0 for n in nodes}
    for u in nodes:
        for v, _ in g.get(u, []):
            indeg[v] = indeg.get(v, 0) + 1
    dq = deque([n for n in nodes if indeg.get(n, 0) == 0])
    out = []
    while dq:
        u = dq.popleft(); out.append(u)
        for v, _ in g.get(u, []):
            indeg[v] -= 1
            if indeg[v] == 0: dq.append(v)
    if len(out) != len(nodes): raise SystemExit("Graph has a cycle; not a DAG")
    return out

def kruskal_mst(g, nodes):
    # build edges list (deduplicate undirected by sorted tuple)
    edges = []
    seen = set()
    for u in nodes:
        for v, w in g.get(u, []):
            key = tuple(sorted((u, v))) + (w,)
            if key in seen: continue
            edges.append((w, u, v)); seen.add(key)
    edges.sort()
    parent = {n: n for n in nodes}; rank = {n: 0 for n in nodes}
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    def union(a, b):
        ra, rb = find(a), find(b)
        if ra == rb: return False
        if rank[ra] < rank[rb]: parent[ra] = rb
        elif rank[rb] < rank[ra]: parent[rb] = ra
        else: parent[rb] = ra; rank[ra] += 1
        return True
    mst = []; total = 0.0
    for w, u, v in edges:
        if union(u, v):
            mst.append((u, v, w)); total += w
    return mst, total

def scc_kosaraju(g, nodes):
    gr = defaultdict(list)
    for u in nodes:
        for v, _ in g.get(u, []):
            gr[v].append(u)
    seen = set(); order = []
    def dfs1(u):
        seen.add(u)
        for v, _ in g.get(u, []):
            if v not in seen: dfs1(v)
        order.append(u)
    for n in nodes:
        if n not in seen: dfs1(n)
    seen.clear(); comps = []
    def dfs2(u, comp):
        seen.add(u); comp.append(u)
        for v in gr[u]:
            if v not in seen: dfs2(v, comp)
    for u in reversed(order):
        if u not in seen:
            comp = []; dfs2(u, comp); comps.append(comp)
    return comps

def reconstruct(prev, t):
    path = [t]
    while t in prev:
        t = prev[t]; path.append(t)
    path.reverse(); return path

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("algo", choices=["bfs","dfs","dijkstra","bellmanford","toposort","kruskal","scc"])
    ap.add_argument("edges")
    ap.add_argument("source", nargs="?")
    ap.add_argument("--to")
    ap.add_argument("--undirected", action="store_true")
    ap.add_argument("--weighted", action="store_true")
    ap.add_argument("--directed", action="store_true")
    args = ap.parse_args()

    undirected = args.undirected and not args.directed
    g, nodes = read_edges(args.edges, undirected=undirected, weighted=args.weighted or args.algo in ("dijkstra","bellmanford","kruskal"))
    if args.algo == "bfs":
        dist, prev = bfs(g, args.source)
        print(json.dumps({"dist": dist, "path": reconstruct(prev, args.to) if args.to else None}, indent=2))
    elif args.algo == "dfs":
        print(json.dumps({"order": dfs(g, args.source)}, indent=2))
    elif args.algo == "dijkstra":
        dist, prev = dijkstra(g, args.source)
        out = {"dist": dist}
        if args.to: out["path"] = reconstruct(prev, args.to)
        print(json.dumps(out, indent=2))
    elif args.algo == "bellmanford":
        dist, prev = bellman_ford(g, nodes, args.source)
        out = {"dist": dist}
        if args.to: out["path"] = reconstruct(prev, args.to)
        print(json.dumps(out, indent=2))
    elif args.algo == "toposort":
        print(json.dumps({"order": toposort(g, nodes)}, indent=2))
    elif args.algo == "kruskal":
        mst, total = kruskal_mst(g, nodes)
        print(json.dumps({"edges": mst, "total_weight": total}, indent=2))
    else:
        print(json.dumps({"scc": scc_kosaraju(g, nodes)}, indent=2))

if __name__ == "__main__":
    main()
