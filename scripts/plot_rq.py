import csv, os
from collections import defaultdict
import matplotlib.pyplot as plt

ROOT = os.path.expanduser("~/ecopcc")
rows = list(csv.DictReader(open(f"{ROOT}/results/gpcc.csv")))

by_scale = defaultdict(list)
for r in rows:
    psnr = float(r["d1_psnr_db"])
    if psnr != float("inf"):   # lossless point can't sit on a finite axis
        by_scale[float(r["scale"])].append((float(r["bits_per_input_point"]), psnr))

scales = sorted(by_scale)
# size and PSNR are identical across repetitions, so the first one is enough
bpp = [by_scale[s][0][0] for s in scales]
psnr = [by_scale[s][0][1] for s in scales]

fig, ax = plt.subplots(figsize=(6, 4))
ax.plot(bpp, psnr, "o-")
for s, x, y in zip(scales, bpp, psnr):
    ax.annotate(f"scale {s}", (x, y), textcoords="offset points", xytext=(6, -12))
ax.set_xscale("log")
ax.set_xlabel("bits per input point (log scale)")
ax.set_ylabel("D1 PSNR (dB)")
ax.set_title("G-PCC (TMC13), longdress frame 1300, geometry only")
ax.grid(True, alpha=0.3)
fig.tight_layout()
fig.savefig(f"{ROOT}/results/rq_gpcc.png", dpi=150)
print("saved results/rq_gpcc.png")
