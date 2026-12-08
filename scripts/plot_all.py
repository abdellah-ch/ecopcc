import csv, os
from collections import defaultdict
import numpy as np
import matplotlib.pyplot as plt

ROOT = os.path.expanduser("~/ecopcc")
rows = list(csv.DictReader(open(f"{ROOT}/results/gpcc.csv")))
g = defaultdict(list)
for r in rows:
    g[float(r["scale"])].append(r)

def col(rs, k):
    return np.array([float(r[k]) for r in rs])

def stats(a):                       # median and distances to min / max
    m = float(np.median(a))
    return m, m - float(a.min()), float(a.max()) - m

S = []
for s in sorted(g):
    rs = g[s]
    idle = col(rs, "idle_w")[0]
    S.append(dict(
        scale=s,
        bpp=col(rs, "bits_per_input_point")[0],
        psnr=col(rs, "d1_psnr_db")[0],
        enc_s=stats(col(rs, "enc_s")), dec_s=stats(col(rs, "dec_s")),
        enc_j=stats(col(rs, "enc_j") - idle * col(rs, "enc_s")),   # net of idle power
        dec_j=stats(col(rs, "dec_j") - idle * col(rs, "dec_s"))))

print(f"{'scale':>6} {'bits/pt':>8} {'PSNR':>7} {'enc s':>7} {'dec s':>7} {'enc J':>8} {'dec J':>8}")
for d in S:
    print(f"{d['scale']:>6} {d['bpp']:>8.3f} {d['psnr']:>7.2f} {d['enc_s'][0]:>7.2f} "
          f"{d['dec_s'][0]:>7.3f} {d['enc_j'][0]:>8.2f} {d['dec_j'][0]:>8.3f}")

fin = [d for d in S if np.isfinite(d["psnr"])]       # lossless can't sit on a finite axis
y = [d["psnr"] for d in fin]
fig, ax = plt.subplots(1, 3, figsize=(15, 4))

ax[0].plot([d["bpp"] for d in fin], y, "o-")
ax[0].set_xscale("log")
ax[0].set_xlabel("bits per input point (log)")
ax[0].set_title("Rate vs quality")

for key, lab in (("enc_s", "encode"), ("dec_s", "decode")):
    m, lo, hi = zip(*[d[key] for d in fin])
    ax[1].errorbar(m, y, xerr=[lo, hi], fmt="o-", label=lab)
ax[1].set_xscale("log"); ax[1].set_xlabel("time (s, log), bars = min-max of 5 runs")
ax[1].set_title("Time vs quality"); ax[1].legend()

for key, lab in (("enc_j", "encode"), ("dec_j", "decode")):
    m, lo, hi = zip(*[d[key] for d in fin])
    ax[2].errorbar(m, y, xerr=[lo, hi], fmt="o-", label=lab)
ax[2].set_xscale("log"); ax[2].set_xlabel("CPU energy above idle (J, log)")
ax[2].set_title("Energy vs quality"); ax[2].legend()

for a in ax:
    a.set_ylabel("D1 PSNR (dB)"); a.grid(True, alpha=0.3)
fig.suptitle("G-PCC (TMC13), longdress frame 1300, geometry only, AMD Ryzen 5 5625U")
fig.tight_layout()
fig.savefig(f"{ROOT}/results/gpcc_summary.png", dpi=150)
print("saved results/gpcc_summary.png")
