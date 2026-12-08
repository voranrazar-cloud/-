"""Rebuild the reviewed Gaia snapshot using exact original v0.28 archive."""
import argparse, hashlib, json, zipfile
from pathlib import Path, PurePosixPath
ROOT=Path(__file__).resolve().parent/"gaia_geography"
ARCHIVE_SHA="95ed992bc7033559ec3a8adba7ca4ed9daa7281981bb4116c9e5984ed20c6e19"
SOURCE="4fd82575eae3370748dd8caeb2594b03f6398a18"
OVERLAY=[".gdignore","ACCESS.md","GAIA_QA_01.md","GAIA_QA_02.md","GAIA_QA_03.md","IMPORT_QA.txt","IMPORT_STATUS.md","RECOVERY_STATUS.md","qa_atmosphere_baseline.py","qa_geometry.py","stock_math.py","test_qa03.py","test_qa03_stock.py","thermodynamics.py","material_exchange.py","basin.py","resources.py","hydrometeor.py"]
EXPECTED_BYTES=122987480
def digest(b): return hashlib.sha256(b).hexdigest()
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive",type=Path)
    args=p.parse_args()
    assert args.archive.stat().st_size==59842022
    assert digest(args.archive.read_bytes())==ARCHIVE_SHA
    assert {p.relative_to(ROOT).as_posix() for p in ROOT.rglob("*") if p.is_file()}==set(OVERLAY)
    payload={n:(ROOT/n).read_bytes() for n in OVERLAY}
    with zipfile.ZipFile(args.archive) as z:
        names=z.namelist()
        assert len(names)==len(set(names))==99 and z.testzip() is None
        for n in names:
            path=PurePosixPath(n)
            assert not path.is_absolute() and ".." not in path.parts and "\\" not in n and ":" not in n
            if n not in payload: payload[n]=z.read(n)
    assert len(payload)==112
    assert sum(n.endswith(".npy") for n in payload)==20
    assert sum(map(len,payload.values()))==EXPECTED_BYTES, "unexpected snapshot byte count"
    assert digest(payload["source.webp"])=="b04752578049959851cfd7407cddbf99d137fb145336cc834fc79560b6d930aa"
    for n,b in payload.items():
        dest=ROOT/n
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_bytes(b)
    manifest={"source_commit":SOURCE,"files":{n:{"size":len(b),"sha256":digest(b)} for n,b in sorted(payload.items())}}
    (ROOT/"GITHUB_IMPORT_SHA256.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    print("GAIA_EXPORT_READY",len(payload),sum(map(len,payload.values())),flush=True)
if __name__=="__main__": main()
