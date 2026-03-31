
"""
19.py — Bloom Filter CLI (create/add/check/save/load).
Features:
  - Create a bloom filter with target capacity and false-positive rate
  - Add items from stdin or file; check membership for tokens
  - Save/load compact binary filter file
Usage:
  python 19.py create filter.bf --capacity 100000 --fp 0.01
  python 19.py add filter.bf --in words.txt
  echo "needle" | python 19.py check filter.bf
"""
import argparse, math, os, struct, sys, hashlib
from pathlib import Path

def optimal_m(n: int, p: float) -> int:
    # m = -n*ln(p) / (ln2^2)
    return int(-n * math.log(p) / (math.log(2) ** 2)) or 1

def optimal_k(m: int, n: int) -> int:
    # k = (m/n) * ln2
    return max(1, int((m / n) * math.log(2)))

def hash_i(i: int, data: bytes) -> int:
    # double hashing: h1 + i*h2
    h1 = int.from_bytes(hashlib.sha256(b"1" + data).digest(), "big")
    h2 = int.from_bytes(hashlib.sha256(b"2" + data).digest(), "big")
    return h1 + i * h2

class Bloom:
    MAGIC = b"BF01"

    def __init__(self, m: int, k: int, bits: bytearray | None = None):
        self.m = m
        self.k = k
        self.bits = bits if bits is not None else bytearray((m + 7)//8)

    def add(self, s: str):
        b = s.encode("utf-8")
        for i in range(self.k):
            idx = hash_i(i, b) % self.m
            self.bits[idx // 8] |= (1 << (idx % 8))

    def contains(self, s: str) -> bool:
        b = s.encode("utf-8")
        for i in range(self.k):
            idx = hash_i(i, b) % self.m
            if not (self.bits[idx // 8] & (1 << (idx % 8))):
                return False
        return True

    def save(self, path: Path):
        with open(path, "wb") as f:
            f.write(self.MAGIC)
            f.write(struct.pack(">II", self.m, self.k))
            f.write(bytes(self.bits))

    @classmethod
    def load(cls, path: Path):
        with open(path, "rb") as f:
            if f.read(4) != cls.MAGIC:
                raise ValueError("bad bloom file")
            m, k = struct.unpack(">II", f.read(8))
            bits = bytearray(f.read())
            return cls(m, k, bits)

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_create = sub.add_parser("create")
    p_create.add_argument("file")
    p_create.add_argument("--capacity", type=int, required=True)
    p_create.add_argument("--fp", type=float, default=0.01)

    p_add = sub.add_parser("add")
    p_add.add_argument("file")
    p_add.add_argument("--in", dest="inp", help="Input file of newline-delimited tokens (default stdin)")

    p_check = sub.add_parser("check")
    p_check.add_argument("file")
    p_check.add_argument("--token", help="Single token; if omitted, read from stdin")

    args = ap.parse_args()

    if args.cmd == "create":
        m = optimal_m(args.capacity, args.fp)
        k = optimal_k(m, args.capacity)
        Bloom(m, k).save(Path(args.file))
        print(f"Created bloom {args.file} (m={m}, k={k})")
    elif args.cmd == "add":
        bf = Bloom.load(Path(args.file))
        inp = open(args.inp, "r", encoding="utf-8") if args.inp else sys.stdin
        count = 0
        with inp:
            for line in inp:
                tok = line.strip()
                if not tok:
                    continue
                bf.add(tok)
                count += 1
        bf.save(Path(args.file))
        print(f"Added {count} tokens.")
    elif args.cmd == "check":
        bf = Bloom.load(Path(args.file))
        if args.token is not None:
            print("maybe" if bf.contains(args.token) else "no")
        else:
            for line in sys.stdin:
                tok = line.strip()
                if not tok:
                    continue
                print("maybe" if bf.contains(tok) else "no")

if __name__ == "__main__":
    main()
