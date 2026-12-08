"""Check all original archive files except the five explicitly reviewed code files.
GAIA-QA-02 independently checked the original 99 Git blobs in CI 869.
"""
import hashlib
from pathlib import Path
import subprocess
import sys
import zipfile

root=Path(__file__).resolve().parent
archive=Path(sys.argv[1])
assert hashlib.sha256(archive.read_bytes()).hexdigest()=="95ed992bc7033559ec3a8adba7ca4ed9daa7281981bb4116c9e5984ed20c6e19"
with zipfile.ZipFile(archive) as z:
    names=[i.filename for i in z.infolist() if not i.is_dir()]
    assert len(names)==len(set(names))==99 and z.testzip() is None
    changed={"thermodynamics.py","material_exchange.py","basin.py","resources.py","hydrometeor.py"}
    assert changed.issubset(names)
    for n in names:
        if n in changed: continue
        data=z.read(n)
        assert (root/n).read_bytes()==data,n
        assert subprocess.check_output(["git","show","HEAD:tools/gaia_geography/"+n],cwd=root)==data,n
    assert sum(n.endswith(".npy") for n in names)==20
print("GAIA_QA03_BASELINE 94/94 unchanged; 20/20 arrays; source map unchanged",flush=True)
