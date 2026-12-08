import sys
import numpy as np
from scipy.spatial import cKDTree

def read_ascii_ply(path):
   with open(path) as f:
       for i, line in enumerate(f):
           if line.startswith("end_header"):
               skip = i + 1
               break
   return np.loadtxt(path, skiprows=skip, usecols=(0, 1, 2))

def read_binary_ply(path):
   data = open(path, "rb").read()
   end = data.index(b"end_header\n") + len(b"end_header\n")
   header = data[:end].decode()
   n = int([l for l in header.splitlines()
            if l.startswith("element vertex")][0].split()[2])
   return np.frombuffer(data, dtype="<f8", count=n * 3, offset=end).reshape(n, 3)

orig = read_ascii_ply(sys.argv[1])
dec = read_binary_ply(sys.argv[2])
print("points: original", len(orig), "decoded", len(dec))
print("original min/max:", orig.min(0), orig.max(0))
print("decoded  min/max:", dec.min(0), dec.max(0))

d_ab, _ = cKDTree(dec).query(orig)   # original -> nearest decoded
d_ba, _ = cKDTree(orig).query(dec)   # decoded -> nearest original
mse_ab, mse_ba = np.mean(d_ab**2), np.mean(d_ba**2)
print("mean distance  A->B:", d_ab.mean(), " B->A:", d_ba.mean())
print("MSE            A->B:", mse_ab, " B->A:", mse_ba)
mse = max(mse_ab, mse_ba)
print("D1 PSNR (dB):", 10 * np.log10(1023**2 / mse))

