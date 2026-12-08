import sys
import numpy as np

src, dst = sys.argv[1], sys.argv[2]
with open(src) as f:
    for i, line in enumerate(f):
        if line.startswith("end_header"):
            skip = i + 1
            break
a = np.loadtxt(src, skiprows=skip, usecols=(0, 1, 2, 3, 4, 5))
names = ("x", "y", "z", "red", "green", "blue")
rec = np.empty(len(a), dtype=[("x", "<f4"), ("y", "<f4"), ("z", "<f4"),
                              ("red", "u1"), ("green", "u1"), ("blue", "u1")])
for i, k in enumerate(names):
    rec[k] = a[:, i]
header = ("ply\nformat binary_little_endian 1.0\n"
          f"element vertex {len(rec)}\n"
          "property float x\nproperty float y\nproperty float z\n"
          "property uchar red\nproperty uchar green\nproperty uchar blue\n"
          "end_header\n")
with open(dst, "wb") as f:
    f.write(header.encode())
    f.write(rec.tobytes())
print("wrote", dst, len(rec), "points")
