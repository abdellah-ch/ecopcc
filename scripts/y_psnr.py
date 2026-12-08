import io, sys
import numpy as np
from scipy.spatial import cKDTree

TYPES = {"float": "<f4", "float32": "<f4", "double": "<f8", "float64": "<f8",
         "uchar": "u1", "uint8": "u1"}

def load(path):
    data = open(path, "rb").read()
    end = data.index(b"end_header\n") + len(b"end_header\n")
    n, fmt, props, in_vertex = 0, None, [], False
    for line in data[:end].decode().splitlines():
        w = line.split()
        if w[0] == "format":
            fmt = w[1]
        elif w[0] == "element":
            in_vertex = (w[1] == "vertex")
            if in_vertex:
                n = int(w[2])
        elif w[0] == "property" and in_vertex:
            props.append((w[2], w[1]))
    if fmt == "ascii":
        a = np.loadtxt(io.BytesIO(data[end:]))
        return {name: a[:, i] for i, (name, _) in enumerate(props)}
    rec = np.frombuffer(data, dtype=[(nm, TYPES[t]) for nm, t in props],
                        count=n, offset=end)
    return {nm: rec[nm] for nm, _ in props}

o, d = load(sys.argv[1]), load(sys.argv[2])
po = np.column_stack([o["x"], o["y"], o["z"]]).astype(float)
pd = np.column_stack([d["x"], d["y"], d["z"]]).astype(float)
dist, idx = cKDTree(pd).query(po)
print("points:", len(po), len(pd), "| largest position error:", dist.max())

def rgb(c, sel=slice(None)):
    return [c[k][sel].astype(float) for k in ("red", "green", "blue")]

ro, go, bo = rgb(o)
rd, gd, bd = rgb(d, idx)
for name, a, b in (("red", ro, rd), ("green", go, gd), ("blue", bo, bd)):
    print(f"{name}: mean original {a.mean():.1f}, decoded {b.mean():.1f}")

luma = lambda r, g, b: 0.2126 * r + 0.7152 * g + 0.0722 * b
mse = np.mean((luma(ro, go, bo) - luma(rd, gd, bd)) ** 2)
print(f"Y-PSNR: {10 * np.log10(255 ** 2 / mse):.2f} dB")
