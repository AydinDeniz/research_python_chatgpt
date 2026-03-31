
"""
70.py — notes-index: Build a tiny inverted index over .txt/.md and query
Features:
  - Tokenizes words, normalizes (lowercase; strips punctuation), stores postings with positions
  - Commands: index <dir> --out index.json ; query <index.json> "phrase and/or terms"
  - Supports AND/OR, phrase search (in quotes), file scoring by TF (term frequency)
Usage:
  python 70.py index notes/ --out idx.json
  python 70.py query idx.json '"deep learning" AND transformer OR attention'
"""
import argparse, json, os, re
from pathlib import Path
from collections import defaultdict, Counter

WORD = re.compile(r"[A-Za-z0-9_]+")

def tokenize(text: str):
    return [m.group(0).lower() for m in WORD.finditer(text)]

def index_dir(root: Path):
    index = {}  # term -> {file: [positions]}
    files = []
    for p, _, fs in os.walk(root):
        for name in fs:
            if not (name.endswith(".txt") or name.endswith(".md")): 
                continue
            path = Path(p) / name
            try:
                text = path.read_text(encoding="utf-8", errors="ignore")
            except Exception:
                continue
            toks = tokenize(text)
            files.append(str(path))
            for pos, tok in enumerate(toks):
                index.setdefault(tok, {}).setdefault(str(path), []).append(pos)
    return {"index": index, "files": files}

def parse_query(q: str):
    # recognize quoted phrases and AND/OR
    tokens = []
    i = 0
    while i < len(q):
        if q[i].isspace(): i += 1; continue
        if q[i] == '"':
            j = q.find('"', i+1)
            phrase = q[i+1:j] if j != -1 else q[i+1:]
            tokens.append(("PHRASE", [t.lower() for t in tokenize(phrase)]))
            i = (j+1) if j != -1 else len(q)
        else:
            # read word
            j = i
            while j < len(q) and not q[j].isspace():
                j += 1
            word = q[i:j]
            if word.upper() in ("AND","OR"):
                tokens.append((word.upper(), None))
            else:
                tokens.append(("TERM", word.lower()))
            i = j
    return tokens

def postings_for_term(idx, term):
    return idx.get(term, {})

def postings_for_phrase(idx, words):
    # intersect postings with positional adjacency
    if not words: return {}
    postings = postings_for_term(idx, words[0]).copy()
    for w in words[1:]:
        next_post = postings_for_term(idx, w)
        joined = {}
        for file, pos_list in postings.items():
            nxt = next_post.get(file, [])
            nxt_set = set(nxt)
            adj = [p+1 for p in pos_list if (p+1) in nxt_set]
            if adj:
                joined[file] = adj
        postings = joined
        if not postings: break
    return postings

def eval_query(index, tokens):
    # default operator = AND
    cur_docs = None
    op = "AND"
    for typ, payload in tokens:
        if typ in ("TERM","PHRASE"):
            if typ == "TERM":
                docs = set(postings_for_term(index, payload).keys())
            else:
                docs = set(postings_for_phrase(index, payload).keys())
            if cur_docs is None:
                cur_docs = docs
            else:
                if op == "AND":
                    cur_docs &= docs
                else:
                    cur_docs |= docs
        else:
            op = typ
    return cur_docs or set()

def score_files(index, docs, tokens):
    tf = Counter()
    terms = []
    for typ, payload in tokens:
        if typ == "TERM":
            terms.append(payload)
        elif typ == "PHRASE":
            terms.extend(payload)
    for t in set(terms):
        posts = postings_for_term(index, t)
        for f in docs:
            tf[f] += len(posts.get(f, []))
    return sorted(tf.items(), key=lambda x: -x[1])

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_i = sub.add_parser("index"); p_i.add_argument("dir"); p_i.add_argument("--out", required=True)
    p_q = sub.add_parser("query"); p_q.add_argument("index"); p_q.add_argument("q", nargs="+")
    args = ap.parse_args()

    if args.cmd == "index":
        data = index_dir(Path(args.dir))
        Path(args.out).write_text(json.dumps(data), encoding="utf-8")
        print(f"Indexed {len(data['files'])} files into {args.out}")
    else:
        data = json.loads(Path(args.index).read_text(encoding="utf-8"))
        tokens = parse_query(" ".join(args.q))
        docs = eval_query(data["index"], tokens)
        ranked = score_files(data["index"], docs, tokens)
        print(f"Matches: {len(docs)}")
        for f, sc in ranked[:50]:
            print(f"{sc:5d}  {f}")

if __name__ == "__main__":
    main()
