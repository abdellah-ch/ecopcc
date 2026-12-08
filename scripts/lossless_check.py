import sys
import numpy as np
from pcio import load

def table(c):
    a = np.column_stack([np.rint(c[k]).astype(np.int64)
                         for k in ("x", "y", "z", "red", "green", "blue")])
    return a[np.lexsort(a.T[::-1])]

o, d = table(load(sys.argv[1])), table(load(sys.argv[2]))
print("same number of points:", len(o) == len(d))
if len(o) == len(d):
    print("identical (positions and colours):", np.array_equal(o, d))
    print("largest difference:", int(np.abs(o - d).max()))
