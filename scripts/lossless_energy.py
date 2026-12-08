#!/usr/bin/env python3
"""TMC13 lossless geometry + lossless colour: size, time, memory, energy, 5 reps."""
import csv, glob, os, re, subprocess, time

ROOT = os.path.expanduser("~/ecopcc")
TMC3 = f"{ROOT}/mpeg-pcc-tmc13/build/tmc3/tmc3"
D = (f"{ROOT}/mpeg-pcc-tmc13/cfg/octree-predlift/"
     "lossless-geom-lossless-attrs/longdress_vox10_1300")
INPUT = f"{ROOT}/data/longdress_vox10_1300_bin_color.ply"
OUT = f"{ROOT}/results/lossless"
REPS, N_PTS = 5, 857966
RAPL = "/sys/class/powercap/intel-rapl:0"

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

def run(args, tag):
    tfile = f"{OUT}/logs/{tag}.time"
    e0 = read_uj()
    with open(f"{OUT}/logs/{tag}.log", "w") as log:
        subprocess.run(["/usr/bin/time", "-f", "%e %M", "-o", tfile, TMC3] + args,
                       stdout=log, stderr=subprocess.STDOUT, check=True)
    e1 = read_uj()
    secs, kb = open(tfile).read().split()
    return float(secs), int(kb), delta_j(e0, e1), open(f"{OUT}/logs/{tag}.log").read()

for sub in ("logs", "streams"):
    os.makedirs(f"{OUT}/{sub}", exist_ok=True)
preflight()
print("measuring idle power for 5 s, do not touch the laptop...")
idle_w = idle_power()
print(f"idle CPU package power: {idle_w:.2f} W")

csv_path = f"{OUT}/lossless.csv"
is_new = not os.path.exists(csv_path)
with open(csv_path, "a", newline="") as f:
    w = csv.writer(f)
    if is_new:
        w.writerow(["content", "frame", "config", "rep", "orig_points", "geom_bytes",
                    "color_bytes", "total_bytes", "total_bpp", "ratio_vs_raw54",
                    "enc_s", "dec_s", "enc_j", "dec_j", "idle_w",
                    "enc_maxrss_kb", "dec_maxrss_kb"])
    for rep in range(1, REPS + 1):
        tag = f"longdress_1300_lossless_r{rep}"
        bin_path = f"{OUT}/streams/{tag}.bin"
        rec = f"{OUT}/streams/{tag}_rec.ply"
        enc_s, enc_kb, enc_j, enc_log = run(
            ["-c", f"{D}/encoder.cfg", f"--uncompressedDataPath={INPUT}",
             f"--compressedStreamPath={bin_path}"], tag + ".enc")
        dec_s, dec_kb, dec_j, _ = run(
            ["-c", f"{D}/decoder.cfg", f"--compressedStreamPath={bin_path}",
             f"--reconstructedDataPath={rec}"], tag + ".dec")
        os.remove(rec)
        geom = int(re.search(r"positions bitstream size (\d+) B", enc_log).group(1))
        col = int(re.search(r"colors bitstream size (\d+) B", enc_log).group(1))
        total = os.path.getsize(bin_path)
        w.writerow(["longdress", 1300, "raht_none_predt_lossless", rep, N_PTS, geom, col,
                    total, round(total * 8 / N_PTS, 4),
                    round(N_PTS * 54 / 8 / total, 3), enc_s, dec_s,
                    round(enc_j, 3), round(dec_j, 3), round(idle_w, 3), enc_kb, dec_kb])
        f.flush()
        print(f"rep {rep}: {total} B, enc {enc_s}s {enc_j:.0f}J, dec {dec_s}s {dec_j:.0f}J")
print("done:", csv_path)
