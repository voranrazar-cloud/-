"""GAIA-QA-02: read-only acceptance of imported v0.28 geometry.
Run from an exact Git checkout: python qa_geometry.py /path/to/original.zip.
No new physical scale, canonical positions, or changes to the archive.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import random
import subprocess
import zipfile
import numpy as np
from PIL import Image
from world import World, LocalPatch, LocalAnomaly, FloatingBody
from generation import Tile, DetailProfile, CONTINUOUS, CATEGORICAL

ROOT = Path(__file__).resolve().parent
DIGEST = "95ed992bc7033559ec3a8adba7ca4ed9daa7281981bb4116c9e5984ed20c6e19"
def sha(data):
    return hashlib.sha256(data).hexdigest()

def verify_archive(path):
    assert sha(path.read_bytes()) == DIGEST, "wrong archive"
    with zipfile.ZipFile(path) as z:
        names = [i.filename for i in z.infolist() if not i.is_dir()]
        assert len(names) == len(set(names)) == 99 and z.testzip() is None
        assert sum(n.endswith(".npy") for n in names) == 20
        for n in names:
            expected = sha(z.read(n))
            assert sha((ROOT / n).read_bytes()) == expected, n
            blob = subprocess.check_output(
                ["git", "show", "HEAD:tools/gaia_geography/" + n], cwd=ROOT)
            assert sha(blob) == expected, "Git blob differs: " + n
    print("GAIA_QA_ARCHIVE_VERIFIED 99/99 arrays=20/20", flush=True)

def geometry():
    w = World(ROOT)
    assert w.manifest["shape_yx"] == [1065, 2048]
    assert w.manifest["projection"] is None
    with Image.open(ROOT / "source.webp") as image:
        assert image.size == (2048, 1065)
    assert sha((ROOT / "source.webp").read_bytes()) == w.manifest["source_sha256"]
    assert set(p.stem for p in (ROOT / "data").glob("*.npy")) == set(CONTINUOUS+CATEGORICAL)
    fields = {n: w.field(n) for n in CONTINUOUS+CATEGORICAL}
    for n, a in fields.items():
        assert a.shape == (1065, 2048) and not a.flags.writeable, n
        assert not np.isinf(a).any(), n
        if n != "water_pressure_gpa":
            assert np.isfinite(a).all(), n
    sc, seal, g, z = (fields[n] for n in ("surface_class", "seal_class", "gravity_g", "substrate_km"))
    assert set(np.unique(sc)) == {0, 1, 2}
    assert set(np.unique(seal)) == {0, 1, 2, 3}
    assert np.count_nonzero(seal == 3) == 5
    assert np.all(g[seal == 3] == 100) and np.all(g[seal == 2] == 10)
    assert np.all(g[seal == 0] >= 0)
    print("GAIA_QA_GRID", json.dumps({
        "shape": list(sc.shape), "surface_counts": np.bincount(sc.ravel()).tolist(),
        "seal": {str(k): {"count": int(np.count_nonzero(seal==k)),
            "g": [float(g[seal==k].min()), float(g[seal==k].max())],
            "z_km": [float(z[seal==k].min()), float(z[seal==k].max())]}
            for k in range(4)}}), flush=True)
    s = w.generation_source()
    rng = random.Random(2802)
    checks = 0
    for a in range(3):
        for b in range(4):
            ids = np.flatnonzero((sc == a) & (seal == b))
            if not len(ids):
                continue
            for index in rng.sample(range(len(ids)), min(64, len(ids))):
                y, x = map(int, divmod(int(ids[index]), 2048))
                v = s.sample(x+.5, y+.5)
                for n, f in fields.items():
                    raw = f[y, x].item()
                    assert v["fields"][n] == (raw if math.isfinite(raw) else None), (n,x,y)
                assert v["relief_detail_km"] == 0
                q = s.sample(x+.137, y+.713)
                assert q["projection"] is None and q["local_water_state"] == "unknown"
                if b or a != 1:
                    assert q["relief_detail_km"] == 0
                else:
                    assert abs(q["relief_detail_km"]) <= s.profile.relief_amplitude_km
                if b:
                    assert q["fields"]["gravity_g"] == g[y,x]
                    assert q["scenario_surface_km"] == z[y,x]
                if b == 1:
                    assert q["gravity_vector_g"] is None
                    try: w.patch(x,y)
                    except ValueError: pass
                    else: raise AssertionError("ring got a fabricated vector")
                else:
                    assert q["gravity_vector_g"] == [0,0,-q["fields"]["gravity_g"]]
                if a != 1:
                    try: w.patch(x,y)
                    except ValueError: pass
                    else: raise AssertionError("unresolved land patch")
                checks += 1
    print("GAIA_QA_STRATIFIED_CELLS", checks, flush=True)
    for x,y,expected in [(0,0,[0,0]),(2048,0,[2047,0]),(0,1065,[0,1064]),(2048,1065,[2047,1064])]:
        assert s.sample(x,y)["anchor_xy"] == expected
    for x,y in [(-.01,0),(2048.01,0),(0,1065.01),(float("nan"),0),(0,float("inf"))]:
        try: s.sample(x,y)
        except ValueError: pass
        else: raise AssertionError("outside map accepted")
    points = [(0,0),(2046,1063),(1024,532)]
    for k in range(4):
        y,x = map(int,np.argwhere(seal==k)[0])
        points.append((min(x,2046),min(y,1063)))
    for x,y in points:
        for level in (0, 12, 32):
            t = Tile(level,x*(2**level),y*(2**level))
            u = s.tile(t,2)["vertices"]
            v = s.tile(Tile(level,t.x+1,t.y),2)["vertices"]
            assert [r[-1] for r in u] == [r[0] for r in v]
            if level < 32:
                child = s.tile(t.children()[0],1)["vertices"]
                assert child == [r[:2] for r in u[:2]]
    for value in (0., 1., 3., 10., 100.):
        p = LocalPatch((0,0),0,value,1,confirmed_dry=True)
        assert p.gravity(0,0,0) == (0,0,-value)
    p = LocalPatch((0,0),0,3,1,
        anomalies=(LocalAnomaly("pit",(0,0,0),(34,34,20),surface_delta_km=-12),),
        confirmed_dry=True, floating_bodies=(FloatingBody("isle",(0,0,10),(8,8,2),3),))
    assert p.sample(0,0,-11.99)["medium"] == "gas"
    assert p.sample(0,0,-12.01)["medium"] == "solid"
    assert p.sample(0,0,10)["floating_body"] == "isle"
    assert p.sample(0,0,5)["medium"] == "gas"
    print("GAIA_QA_GEOMETRY_PASS", flush=True)

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("archive", type=Path)
    args = p.parse_args()
    verify_archive(args.archive)
    geometry()
