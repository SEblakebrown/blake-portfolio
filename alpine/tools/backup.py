"""SQLite online backup. Restore to a NEW path with the service stopped."""
import argparse,sqlite3
from pathlib import Path
p=argparse.ArgumentParser()
p.add_argument("source",type=Path);p.add_argument("destination",type=Path)
args=p.parse_args()
if not args.source.is_file() or args.destination.exists(): p.error("Source must exist; destination must be new")
with sqlite3.connect(args.source.resolve().as_uri()+"?mode=ro",uri=True) as src, sqlite3.connect(args.destination) as dst:
    src.backup(dst)
    assert dst.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
print("Snapshot verified.")
