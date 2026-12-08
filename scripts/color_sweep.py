#!/usr/bin/env python3
"""TMC13 colour-coder sweep (paper claim 1): lossless geometry, lossy colour."""
import csv, glob, io, os, re, subprocess, time
import numpy as np
from scipy.spatial import cKDTree

ROOT = os.path.expanduser("~/ecopcc")
TMC3 = f"{ROOT}/mpeg-pcc-tmc13/build/tmc3/tmc3"
CFG = f"{ROOT}/mpeg-pcc-tmc13/cfg"
SEQ = "longdress_vox10_1300"
ORIG = f"{ROOT}/data/{SEQ}.ply"              # original: reference for quality
INPUT = f"{ROOT}/data/{SEQ}_bin_color.ply"   # same points and colours, binary
OUT = f"{ROOT}/results/color"
RATES = ["r01", "r02", "r03", "r04", "r05", "r06"]
REPS = 3
CODERS = {
    "raht_pred":   ("octree-raht",     []),
    "raht_nopred": ("octree-raht",     ["--rahtPredictionEnabled=0"]),
    "lifting":     ("octree-predlift", []),
}
RAPL = "/sys/class/powercap/intel-rapl:0"
TYPES = {"float": "<f4", "float32": "<f4", "double": "<f8", "float64": "<f8",
         "uchar": "u1", "uint8": "u1"}

def read_uj():
    return int(open(f"{RAPL}/energy_uj").read())

MAX_UJ = int(open(f"{RAPL}/max_energy_range_uj").read())

def delta_j(a, b):
    return ((b - a) % MAX_UJ) / 1e6

def idle_power(seconds=5):
    e0 = read_uj(); time.sleep(seconds); e1 = read_uj()
    return delta_j(e0, e1) / seconds

def preflight():
    gov = open("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor").read().strip()
    ac = [open(p).read().strip() for p in glob.glob("/sys/class/power_supply/*/online")]
    print("governor:", gov, "| AC online:", ac)
    if gov != "performance" or "1" not in ac:
        raise SystemExit("not in measurement state: plug in and use governor=performance")
    try:
        read_uj()
    except PermissionError:
        raise SystemExit("cannot read energy: sudo chmod a+r " + RAPL + "/energy_uj")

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

def quality(o, rec_path):
    d = load(rec_path)
    po = np.column_stack([o["x"], o["y"], o["z"]]).astype(float)
    pd = np.column_stack([d["x"], d["y"], d["z"]]).astype(float)
    dist, idx = cKDTree(pd).query(po)
    ro, go, bo = (o[k].astype(float) for k in ("red", "green", "blue"))
    rd, gd, bd = (d[k][idx].astype(float) for k in ("red", "green", "blue"))
    luma = lambda r, g, b: 0.2126 * r + 0.7152 * g + 0.0722 * b
    mse = np.mean((luma(ro, go, bo) - luma(rd, gd, bd)) ** 2)
    return 10 * np.log10(255 ** 2 / mse), float(dist.max())

def run(args, tag):
    tfile = f"{OUT}/logs/{tag}.time"
    e0 = read_uj()
    with open(f"{OUT}/logs/{tag}.log", "w") as log:
        subprocess.run(["/usr/bin/time", "-f", "%e %M", "-o", tfile, TMC3] + args,
                       stdout=log, stderr=subprocess.STDOUT, check=True)
    e1 = read_uj()
    secs, kb = open(tfile).read().split()
    return float(secs), int(kb), delta_j(e0, e1), open(f"{OUT}/logs/{tag}.log").read()

for sub in ("logs", "streams", "recon"):
    os.makedirs(f"{OUT}/{sub}", exist_ok=True)
preflight()
print("measuring idle power for 5 s, do not touch the laptop...")
idle_w = idle_power()
print(f"idle CPU package power: {idle_w:.2f} W")
orig = load(ORIG)
n_pts = len(orig["x"])

csv_path = f"{OUT}/color_sweep.csv"
is_new = not os.path.exists(csv_path)
with open(csv_path, "a", newline="") as f:
    w = csv.writer(f)
    if is_new:
        w.writerow(["content", "coder", "rate", "qp", "rep", "orig_points",
                    "geom_bytes", "color_bytes", "total_bytes", "total_bpp",
                    "color_bpp", "y_psnr_db", "max_pos_err", "enc_s", "dec_s",
                    "enc_j", "dec_j", "idle_w", "enc_maxrss_kb", "dec_maxrss_kb"])
    for coder, (tree, extra) in CODERS.items():
        for rate in RATES:
            d = f"{CFG}/{tree}/lossless-geom-lossy-attrs/{SEQ}/{rate}"
            qp = int(re.search(r"^qp:\s*(\d+)", open(f"{d}/encoder.cfg").read(), re.M).group(1))
            psnr = err = None
            for rep in range(1, REPS + 1):
                tag = f"{SEQ}_{coder}_{rate}_r{rep}"
                bin_path = f"{OUT}/streams/{tag}.bin"
                rec = f"{OUT}/recon/{tag}.ply"
                enc_s, enc_kb, enc_j, enc_log = run(
                    extra + ["-c", f"{d}/encoder.cfg", f"--uncompressedDataPath={INPUT}",
                     f"--compressedStreamPath={bin_path}"], tag + ".enc")
                dec_s, dec_kb, dec_j, _ = run(
                    ["-c", f"{d}/decoder.cfg", f"--compressedStreamPath={bin_path}",
                     f"--reconstructedDataPath={rec}"], tag + ".dec")
                geom = int(re.search(r"positions bitstream size (\d+) B", enc_log).group(1))
                col = int(re.search(r"colors bitstream size (\d+) B", enc_log).group(1))
                total = os.path.getsize(bin_path)
                if rep == 1:
                    psnr, err = quality(orig, rec)
                os.remove(rec)
                w.writerow([SEQ, coder, rate, qp, rep, n_pts, geom, col, total,
                            round(total * 8 / n_pts, 4), round(col * 8 / n_pts, 4),
                            round(psnr, 3), err, enc_s, dec_s, round(enc_j, 3),
                            round(dec_j, 3), round(idle_w, 3), enc_kb, dec_kb])
                f.flush()
                print(f"{coder} {rate} qp{qp} rep{rep}: {total} B, "
                      f"Y {psnr:.2f} dB, enc {enc_s}s, dec {dec_s}s")
print("done:", csv_path)
