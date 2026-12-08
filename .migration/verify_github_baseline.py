"""Verify the imported snapshot, or immutable numeric data and map."""
import argparse, hashlib, json
from pathlib import Path
root=Path(__file__).resolve().parent
p=argparse.ArgumentParser()
p.add_argument("--full-snapshot", action="store_true")
args=p.parse_args()
manifest=json.loads((root/"GITHUB_IMPORT_SHA256.json").read_text())
assert len(manifest["files"])==112
assert sum(n.endswith(".npy") for n in manifest["files"])==20
for n,info in manifest["files"].items():
    if args.full_snapshot or n.endswith(".npy") or n=="source.webp":
        b=(root/n).read_bytes()
        assert len(b)==info["size"] and hashlib.sha256(b).hexdigest()==info["sha256"],n
print("GAIA_GITHUB_BASELINE_PASS", "full snapshot" if args.full_snapshot else "data and map")
