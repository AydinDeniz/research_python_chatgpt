
"""
23.py — Token-Bucket Rate Limiter (library + CLI demo)
Features:
  - In-memory token bucket with capacity, refill rate (tokens/sec)
  - Thread-safe; decorator for functions; CLI to simulate throughput
Usage:
  python 23.py demo --rate 5 --capacity 10 --actions 25
"""
import time, threading, argparse
from typing import Callable

class TokenBucket:
    def __init__(self, rate: float, capacity: float):
        self.rate = float(rate)
        self.capacity = float(capacity)
        self.tokens = float(capacity)
        self.last = time.monotonic()
        self.lock = threading.Lock()

    def _refill(self):
        now = time.monotonic()
        delta = now - self.last
        self.last = now
        self.tokens = min(self.capacity, self.tokens + delta * self.rate)

    def try_consume(self, n: float = 1.0) -> bool:
        with self.lock:
            self._refill()
            if self.tokens >= n:
                self.tokens -= n
                return True
            return False

    def wait(self, n: float = 1.0):
        while True:
            with self.lock:
                self._refill()
                if self.tokens >= n:
                    self.tokens -= n
                    return
                needed = n - self.tokens
                # time to wait
                t = needed / self.rate if self.rate > 0 else 0.1
            time.sleep(max(t, 0.001))

def rate_limited(bucket: TokenBucket, cost: float = 1.0):
    def deco(fn: Callable):
        def wrapper(*args, **kwargs):
            bucket.wait(cost)
            return fn(*args, **kwargs)
        return wrapper
    return deco

def demo(rate: float, capacity: float, actions: int):
    tb = TokenBucket(rate, capacity)
    start = time.perf_counter()
    for i in range(actions):
        tb.wait(1.0)
        print(f"{i+1}/{actions} at {time.perf_counter()-start:.3f}s")
    print("done")

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_demo = sub.add_parser("demo")
    p_demo.add_argument("--rate", type=float, default=5.0)
    p_demo.add_argument("--capacity", type=float, default=10.0)
    p_demo.add_argument("--actions", type=int, default=25)
    args = ap.parse_args()

    if args.cmd == "demo":
        demo(args.rate, args.capacity, args.actions)

if __name__ == "__main__":
    main()
