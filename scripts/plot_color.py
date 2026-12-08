import csv, os
import numpy as np
import matplotlib.pyplot as plt
from scipy.interpolate import PchipInterpolator

ROOT = os.path.expanduser("~/ecopcc/results/color")
rows = list(csv.DictReader(open(f"{ROOT}/color_sweep.csv")))
coders = ["raht_pred", "raht_nopred", "lifting"]
label = {"raht_pred": "RAHT + prediction", "raht_nopred": "RAHT, no prediction",
         "lifting": "Lifting"}
idle = float(rows[0]["idle_w"])

def med(rs, k):
    return float(np.median([float(r[k]) for r in rs]))

data = {}
for c in coders:
    pts = []
    for rate in ["r01", "r02", "r03", "r04", "r05", "r06"]:
        rs = [r for r in rows if r["coder"] == c and r["rate"] == rate]
        pts.append(dict(psnr=float(rs[0]["y_psnr_db"]),
                        total=float(rs[0]["total_bytes"]),
                        color=float(rs[0]["color_bytes"]),
                        enc_s=med(rs, "enc_s"), dec_s=med(rs, "dec_s"),
                        enc_j=med(rs, "enc_j") - idle * med(rs, "enc_s"),
                        dec_j=med(rs, "dec_j") - idle * med(rs, "dec_s")))
    data[c] = pts

def bd(ref, other, key):
    """Percent more bytes `other` needs than `ref` at equal Y-PSNR."""
    a = PchipInterpolator([p["psnr"] for p in data[ref]], np.log([p[key] for p in data[ref]]))
    b = PchipInterpolator([p["psnr"] for p in data[other]], np.log([p[key] for p in data[other]]))
    lo = max(data[ref][0]["psnr"], data[other][0]["psnr"])
    hi = min(data[ref][-1]["psnr"], data[other][-1]["psnr"])
    xs = np.linspace(lo, hi, 2001)
    y = b(xs) - a(xs)
    area = np.sum((y[1:] + y[:-1]) / 2 * np.diff(xs))
    return (np.exp(area / (hi - lo)) - 1) * 100

print("BD-rate: % more bytes than the reference at equal Y-PSNR")
for ref, other in (("raht_pred", "raht_nopred"), ("raht_pred", "lifting"),
                   ("raht_nopred", "lifting")):
    print(f"{label[other]} vs {label[ref]}: total {bd(ref, other, 'total'):+.1f}% | "
          f"colour only {bd(ref, other, 'color'):+.1f}%")

print(f"\nidle power in this session: {idle:.2f} W")
print(f"{'coder':<22}{'enc s':>7}{'dec s':>7}{'enc J':>8}{'dec J':>8}   (J above idle)")
mean = lambda c, k: np.mean([p[k] for p in data[c]])
for c in coders:
    print(f"{label[c]:<22}{mean(c,'enc_s'):>7.2f}{mean(c,'dec_s'):>7.2f}"
          f"{mean(c,'enc_j'):>8.1f}{mean(c,'dec_j'):>8.1f}")

fig, ax = plt.subplots(2, 2, figsize=(11, 8))
for c in coders:
    ax[0, 0].plot([p["total"] for p in data[c]], [p["psnr"] for p in data[c]], "o-", label=label[c])
    ax[0, 1].plot([p["color"] for p in data[c]], [p["psnr"] for p in data[c]], "o-", label=label[c])
for a, t in ((ax[0, 0], "total bytes (log)"), (ax[0, 1], "colour bytes only (log)")):
    a.set_xscale("log"); a.set_xlabel(t); a.set_ylabel("Y-PSNR (dB)"); a.grid(True, alpha=0.3)
ax[0, 0].legend(); ax[0, 0].set_title("Rate vs quality, lossless geometry")
ax[0, 1].set_title("Attribute rate vs quality")
x = np.arange(3); w = 0.35
for a, k, ttl, yl in ((ax[1, 0], "s", "Time (mean over rate points)", "seconds"),
                      (ax[1, 1], "j", "CPU energy above idle", "joules")):
    a.bar(x - w/2, [mean(c, "enc_" + k) for c in coders], w, label="encode")
    a.bar(x + w/2, [mean(c, "dec_" + k) for c in coders], w, label="decode")
    a.set_xticks(x); a.set_xticklabels([label[c] for c in coders], fontsize=8)
    a.set_title(ttl); a.set_ylabel(yl); a.legend()
fig.suptitle("TMC13 colour coders, longdress frame 1300, AMD Ryzen 5 5625U")
fig.tight_layout()
fig.savefig(f"{ROOT}/color_summary.png", dpi=150)
print("saved", f"{ROOT}/color_summary.png")
