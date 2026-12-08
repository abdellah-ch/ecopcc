#!/usr/bin/env python3
"""G-PCC (TMC13) sweep: size, D1 quality, time, memory and CPU-package energy -> CSV."""
import csv, glob, os, subprocess, time
import numpy as np
from scipy.spatial import cKDTree

ROOT = os.path.expanduser("~/ecopcc")
TMC3 = f"{ROOT}/mpeg-pcc-tmc13/build/tmc3/tmc3"
FRAME = f"{ROOT}/data/longdress_vox10_1300.ply"          # original, used for quality
FRAME_BIN = f"{ROOT}/data/longdress_vox10_1300_bin.ply"  # same points, binary, encoder input
OUT = f"{ROOT}/results"
SCALES = [0.125, 0.25, 0.5, 1]
REPS = 5
PEAK = 1023
RAPL = "/sys/class/powercap/intel-rapl:0"                # package-0 energy counter

def read_uj():
    return int(open(f"{RAPL}/energy_uj").read())

MAX_UJ = int(open(f"{RAPL}/max_energy_range_uj").read())

def delta_j(a, b):
    d = b - a
    if d < 0:            # counter wrapped around its maximum
        d += MAX_UJ
    return d / 1e6

def idle_power(seconds=5):
    e0 = read_uj(); time.sleep(seconds); e1 = read_uj()
    return delta_j(e0, e1) / seconds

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

def run(args, tag):
    """Run tmc3; return (seconds, peak memory KB, package energy in joules)."""
    tfile = f"{OUT}/logs/{tag}.time"
    e0 = read_uj()
    with open(f"{OUT}/logs/{tag}.log", "w") as log:
        subprocess.run(["/usr/bin/time", "-f", "%e %M", "-o", tfile, TMC3] + args,
                       stdout=log, stderr=subprocess.STDOUT, check=True)
    e1 = read_uj()
    secs, kb = open(tfile).read().split()
    return float(secs), int(kb), delta_j(e0, e1)

def d1_psnr(orig, tree_orig, dec):
    d_ab, _ = cKDTree(dec).query(orig)   # original -> nearest decoded
    d_ba, _ = tree_orig.query(dec)       # decoded -> nearest original
    mse = max(np.mean(d_ab ** 2), np.mean(d_ba ** 2))
    return float("inf") if mse == 0 else 10 * np.log10(PEAK ** 2 / mse)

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

for sub in ("logs", "streams", "recon"):
    os.makedirs(f"{OUT}/{sub}", exist_ok=True)

preflight()
print("measuring idle power for 5 s, do not touch the laptop...")
idle_w = idle_power()
print(f"idle CPU package power: {idle_w:.2f} W")

orig = read_ascii_ply(FRAME)
tree_orig = cKDTree(orig)
n_orig = len(orig)

csv_path = f"{OUT}/gpcc.csv"
is_new = not os.path.exists(csv_path)
with open(csv_path, "a", newline="") as f:
    w = csv.writer(f)
    if is_new:
        w.writerow(["content", "frame", "scale", "rep", "orig_points", "dec_points",
                    "stream_bytes", "bits_per_input_point", "d1_psnr_db",
                    "enc_s", "dec_s", "enc_j", "dec_j", "idle_w",
                    "enc_maxrss_kb", "dec_maxrss_kb"])
    for s in SCALES:
        for r in range(1, REPS + 1):
            tag = f"longdress_1300_q{s}_r{r}"
            bin_path = f"{OUT}/streams/{tag}.bin"
            rec_path = f"{OUT}/recon/{tag}.ply"

            enc_s, enc_kb, enc_j = run(["--mode=0", f"--uncompressedDataPath={FRAME_BIN}",
                                        f"--compressedStreamPath={bin_path}",
                                        f"--positionQuantizationScale={s}"], tag + ".enc")
            dec_s, dec_kb, dec_j = run(["--mode=1", f"--compressedStreamPath={bin_path}",
                                        f"--reconstructedDataPath={rec_path}"], tag + ".dec")
            size = os.path.getsize(bin_path)

            if r == 1:   # quality is deterministic, so compute it once per scale
                dec = read_binary_ply(rec_path)
                n_dec = len(dec)
                psnr = d1_psnr(orig, tree_orig, dec)
            else:
                os.remove(rec_path)

            w.writerow(["longdress", 1300, s, r, n_orig, n_dec, size,
                        round(size * 8 / n_orig, 4), round(psnr, 3),
                        enc_s, dec_s, round(enc_j, 3), round(dec_j, 3), round(idle_w, 3),
                        enc_kb, dec_kb])
            f.flush()
            print(f"scale {s} rep {r}: {size} B, D1 {psnr:.2f} dB, "
                  f"enc {enc_s}s {enc_j:.1f}J, dec {dec_s}s {dec_j:.2f}J")
print("done:", csv_path)
