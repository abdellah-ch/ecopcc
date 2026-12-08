import sys
import numpy as np

src, dst = sys.argv[1], sys.argv[2]
with open(src) as f:
    for i, line in enumerate(f):
        if line.startswith("end_header"):
            skip = i + 1
            break
xyz = np.loadtxt(src, skiprows=skip, usecols=(0, 1, 2)).astype("<f4")
header = (
    "ply\nformat binary_little_endian 1.0\n"
    f"element vertex {len(xyz)}\n"
    "property float x\nproperty float y\nproperty float z\n"
    "end_header\n"
)
with open(dst, "wb") as f:
    f.write(header.encode())
    f.write(xyz.tobytes())
print("wrote", dst, len(xyz), "points")
