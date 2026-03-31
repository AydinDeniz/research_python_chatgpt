
"""
30.py — LRU Cache Decorator with TTL + Simple CLI Demo
Features:
  - Thread-safe LRU with capacity limit and per-item TTL
  - @lru_ttl(capacity=..., ttl=...) decorator for functions
  - CLI demo: cached fibonacci and HTTP GET caching (urllib)
Usage:
  python 30.py fib 40 --capacity 1024 --ttl 60
  python 30.py get https://httpbin.org/get --capacity 256 --ttl 120
"""
import argparse, threading, time, urllib.request, hashlib

class LRUCache:
    def __init__(self, capacity: int = 1024, ttl: int = 60):
        self.capacity = capacity
        self.ttl = ttl
        self.lock = threading.Lock()
        # store: key -> [value, expire, prev, next]
        self.store = {}
        # double-linked list for recency
        self.head = ["HEAD", 0, None, None]
        self.tail = ["TAIL", 0, None, None]
        self.head[3] = self.tail
        self.tail[2] = self.head

    def _attach(self, node):
        # insert right after head
        node[2] = self.head
        node[3] = self.head[3]
        self.head[3][2] = node
        self.head[3] = node

    def _detach(self, node):
        prev, nxt = node[2], node[3]
        if prev: prev[3] = nxt
        if nxt: nxt[2] = prev

    def _evict(self):
        # remove from end
        node = self.tail[2]
        if node is self.head:
            return
        self._detach(node)
        key = node[0]
        self.store.pop(key, None)

    def set(self, key, value):
        with self.lock:
            now = time.time()
            if key in self.store:
                node = self.store[key]
                node[1] = now + self.ttl
                node[0] = value
                self._detach(node)
                self._attach(node)
                return
            node = [key, now + self.ttl, None, None, value]
            self.store[key] = node
            self._attach(node)
            if len(self.store) > self.capacity:
                self._evict()

    def get(self, key):
        with self.lock:
            node = self.store.get(key)
            if not node:
                return None
            if node[1] < time.time():
                # expired
                self._detach(node); self.store.pop(key, None)
                return None
            self._detach(node); self._attach(node)
            return node[4]

def lru_ttl(capacity=1024, ttl=60):
    cache = LRUCache(capacity, ttl)
    def deco(fn):
        def wrapper(*args, **kwargs):
            key = (fn.__name__, args, tuple(sorted(kwargs.items())))
            cache_key = hashlib.sha256(repr(key).encode("utf-8")).hexdigest()
            val = cache.get(cache_key)
            if val is not None:
                return val
            res = fn(*args, **kwargs)
            cache.set(cache_key, res)
            return res
        return wrapper
    return deco

def fib_cli(n: int, capacity: int, ttl: int):
    @lru_ttl(capacity=capacity, ttl=ttl)
    def fib(k: int) -> int:
        if k < 2: return k
        return fib(k-1) + fib(k-2)
    t0 = time.perf_counter()
    val = fib(n)
    dt = (time.perf_counter() - t0) * 1000
    print(f"fib({n}) = {val} in {dt:.2f} ms")

def get_cli(url: str, capacity: int, ttl: int):
    @lru_ttl(capacity=capacity, ttl=ttl)
    def fetch(u: str) -> bytes:
        with urllib.request.urlopen(u, timeout=20) as resp:
            return resp.read()
    t0 = time.perf_counter()
    data = fetch(url)
    dt = (time.perf_counter() - t0) * 1000
    print(f"GET {url} -> {len(data)} bytes in {dt:.2f} ms (cached if repeated within TTL)")

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_f = sub.add_parser("fib"); p_f.add_argument("n", type=int)
    p_g = sub.add_parser("get"); p_g.add_argument("url")
    for sp in (p_f, p_g):
        sp.add_argument("--capacity", type=int, default=1024)
        sp.add_argument("--ttl", type=int, default=60)
    args = ap.parse_args()
    if args.cmd == "fib":
        fib_cli(args.n, args.capacity, args.ttl)
    else:
        get_cli(args.url, args.capacity, args.ttl)

if __name__ == "__main__":
    main()
