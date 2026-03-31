
"""
9.py — Secrets scanner (regex + entropy) for repos. Outputs JSON findings.
Looks for common credential formats and high-entropy strings (base64/hex-like).
Usage:
  python 9.py scan ./project -o findings.json --ignore "*.png" --ignore ".git/*"
"""
import re, os, math, json, argparse, fnmatch
from pathlib import Path
from typing import Dict, List

DEFAULT_PATTERNS = {
    "AWS Access Key": re.compile(r"AKIA[0-9A-Z]{16}"),
    "AWS Secret": re.compile(r"(?i)aws(.{0,20})?(secret|access)?(.{0,5})?key.{0,5}[:=]\s*([A-Za-z0-9/+=]{40})"),
    "Google API Key": re.compile(r"AIza[0-9A-Za-z-_]{35}"),
    "Slack Token": re.compile(r"xox[baprs]-[0-9]{12}-[0-9]{12}-[0-9A-Za-z]{24,48}"),
    "Private Key Start": re.compile(r"-----BEGIN (RSA|EC|DSA|PRIVATE) KEY-----"),
    "GitHub Token": re.compile(r"gh[pousr]_[A-Za-z0-9]{36,}"),
    "Generic Password Assign": re.compile(r"(?i)password\s*[:=]\s*['\"][^'\"]+['\"]"),
}

TEXT_EXTS = {".txt",".md",".py",".js",".ts",".json",".yml",".yaml",".env",".ini",".cfg",".toml",".rb",".go",".java",".cs",".php",".html",".css",".xml",".sh",".ps1",".bat"}

def entropy(s: str) -> float:
    if not s:
        return 0.0
    probs = [s.count(c) / len(s) for c in set(s)]
    return -sum(p * math.log2(p) for p in probs)

def looks_high_entropy(token: str) -> bool:
    # Consider only plausible secret-like tokens
    if len(token) < 20:
        return False
    if not re.fullmatch(r"[A-Za-z0-9+/=_-]+", token):
        return False
    return entropy(token) >= 3.5

def iter_files(root: Path, ignores: List[str]):
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(root).as_posix()
        if any(fnmatch.fnmatch(rel, pat) or fnmatch.fnmatch(p.name, pat) for pat in ignores):
            continue
        if p.suffix.lower() not in TEXT_EXTS:
            # Heuristically skip binaries
            try:
                b = p.read_bytes()[:2048]
                if b.count(0) > 0 or any(c < 9 for c in b):
                    continue
            except Exception:
                continue
        yield p

def scan_file(path: Path) -> List[Dict]:
    findings = []
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except Exception:
        return findings
    lines = text.splitlines()
    for idx, line in enumerate(lines, start=1):
        for name, rx in DEFAULT_PATTERNS.items():
            for m in rx.finditer(line):
                findings.append({"rule": name, "path": str(path), "line": idx, "match": m.group(0)})
        # entropy candidates
        for tok in re.findall(r"[A-Za-z0-9_\-/+=]{20,}", line):
            if looks_high_entropy(tok):
                findings.append({"rule": "HighEntropyString", "path": str(path), "line": idx, "match": tok[:80]})
    return findings

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_scan = sub.add_parser("scan")
    p_scan.add_argument("root")
    p_scan.add_argument("-o","--output", required=True)
    p_scan.add_argument("--ignore", action="append", default=[])

    args = ap.parse_args()

    if args.cmd == "scan":
        root = Path(args.root).resolve()
        all_findings: List[Dict] = []
        for p in iter_files(root, args.ignore):
            all_findings.extend(scan_file(p))
        # Basic severity heuristic
        for f in all_findings:
            rule = f["rule"]
            if "Private Key" in rule:
                f["severity"] = "critical"
            elif "AWS Secret" in rule or "Token" in rule:
                f["severity"] = "high"
            elif rule == "HighEntropyString":
                f["severity"] = "medium"
            else:
                f["severity"] = "low"
        Path(args.output).write_text(json.dumps({"findings": all_findings}, indent=2), encoding="utf-8")
        print(f"Wrote {args.output} with {len(all_findings)} findings.")

if __name__ == "__main__":
    main()
