
"""
77.py — archiver: Create/extract ZIP/TAR(.gz) with include/exclude
"""
import argparse, fnmatch, os, tarfile, zipfile
from pathlib import Path

def should_keep(root_rel, name, includes, excludes):
    rel = f"{root_rel}/{name}".strip("./")
    if includes and not any(fnmatch.fnmatch(name, g) or fnmatch.fnmatch(rel, g) for g in includes):
        return False
    if any(fnmatch.fnmatch(name, g) or fnmatch.fnmatch(rel, g) for g in excludes):
        return False
    return True

def create(src: Path, out: Path, includes, excludes):
    if out.suffix.lower() == ".zip":
        with zipfile.ZipFile(out, "w", compression=zipfile.ZIP_DEFLATED) as z:
            for p, _, files in os.walk(src):
                rel = Path(p).relative_to(src).as_posix()
                for name in files:
                    if should_keep(rel, name, includes, excludes):
                        z.write(Path(p)/name, arcname=(Path(rel)/name).as_posix())
    else:
        mode = "w:gz" if out.suffixes[-2:] == [".tar",".gz"] or out.suffix == ".tgz" else "w"
        with tarfile.open(out, mode) as t:
            for p, _, files in os.walk(src):
                rel = Path(p).relative_to(src).as_posix()
                for name in files:
                    if should_keep(rel, name, includes, excludes):
                        t.add(Path(p)/name, arcname=(Path(rel)/name).as_posix())

def safe_extract_tar(tar, path: Path):
    for member in tar.getmembers():
        mpath = Path(path, member.name).resolve()
        if not str(mpath).startswith(str(path.resolve())):
            raise RuntimeError("Unsafe path in tar member")
    tar.extractall(path)

def extract(archive: Path, dest: Path):
    if archive.suffix.lower() == ".zip":
        with zipfile.ZipFile(archive, "r") as z:
            z.extractall(dest)
    else:
        with tarfile.open(archive, "r:*") as t:
            safe_extract_tar(t, dest)

def list_archive(archive: Path):
    if archive.suffix.lower() == ".zip":
        with zipfile.ZipFile(archive, "r") as z:
            for i in z.infolist():
                print(f"{i.file_size:>10}  {i.filename}")
    else:
        with tarfile.open(archive, "r:*") as t:
            for m in t.getmembers():
                size = m.size if m.isfile() else "-"
                print(f"{size:>10}  {m.name}")

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_c = sub.add_parser("create"); p_c.add_argument("src"); p_c.add_argument("out"); p_c.add_argument("--include", action="append", default=[]); p_c.add_argument("--exclude", action="append", default=[])
    p_e = sub.add_parser("extract"); p_e.add_argument("archive"); p_e.add_argument("dest")
    p_l = sub.add_parser("list"); p_l.add_argument("archive")
    args = ap.parse_args()
    if args.cmd == "create":
        create(Path(args.src), Path(args.out), args.include, args.exclude)
    elif args.cmd == "extract":
        extract(Path(args.archive), Path(args.dest))
    else:
        list_archive(Path(args.archive))

if __name__ == "__main__":
    main()
