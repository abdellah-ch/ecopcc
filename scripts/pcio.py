import io
import numpy as np

TYPES = {"float": "<f4", "float32": "<f4", "double": "<f8", "float64": "<f8",
         "uchar": "u1", "uint8": "u1"}

def load(path):
    """Read an ASCII or binary PLY; return {property name: numpy array}."""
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
