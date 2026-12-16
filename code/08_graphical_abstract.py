#!/usr/bin/env python3
"""08_graphical_abstract.py - graphical abstract (paper/graphical_abstract.{png,pdf,tif}) from output/*.json.

Every number drawn comes from output/rd_results.json and output/bunching_results.json.
"""
import json, os
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RD = json.load(open(os.path.join(ROOT, "output", "rd_results.json")))
BU = json.load(open(os.path.join(ROOT, "output", "bunching_results.json")))
OUT = os.path.join(ROOT, "paper")

BLUE, ORANGE, INK, MUTED, GRID, FAINT = "#2a78d6", "#eb6834", "#0b0b0b", "#52514e", "#e4e3df", "#f3f2ee"
plt.rcParams.update({"font.family": "Liberation Sans", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#9a9993", "axes.linewidth": 0.6, "xtick.color": MUTED, "ytick.color": MUTED,
                     "pdf.fonttype": 42})


def m(v, d=2):
    return f"{v:+.{d}f}".replace("-", "−")


fig = plt.figure(figsize=(10, 4.2))
fig.text(0.015, 0.955, "Do inspection thresholds improve housing conditions?", fontsize=14, fontweight="bold", color=INK, va="top")
fig.text(0.015, 0.885, "Pre-registered regression discontinuity at HUD's physical inspection schedule • "
         f"{RD['n_index']:,} multifamily inspections, 2001–2005", fontsize=9.5, color=MUTED, va="top")

# ---- Panel 1: the rule and the first stage
ax1 = fig.add_axes([0.03, 0.17, 0.27, 0.56]); ax1.set_xlim(55, 100); ax1.set_ylim(0, 3.9)
ax1.set_title("1  The rule", loc="left", fontsize=10.5, fontweight="bold", color=INK, pad=8)
bands = [(55, 59.5, 1, "fail"), (59.5, 79.5, 1, "every year"), (79.5, 89.5, 2, "every 2 years"), (89.5, 100, 3, "every 3 years")]
for lo, hi, yrs, lab in bands:
    col = "#c9c8c2" if lab == "fail" else BLUE
    ax1.add_patch(FancyBboxPatch((lo + 0.25, 0), hi - lo - 0.5, yrs, boxstyle="round,pad=0,rounding_size=0.6",
                                 linewidth=0, facecolor=col, alpha=0.9 if lab != "fail" else 1))
    ax1.text((lo + hi) / 2, yrs + 0.12, lab, ha="center", va="bottom", fontsize=8, color=INK)
ax1.set_xticks([60, 80, 90, 100]); ax1.set_yticks([1, 2, 3]); ax1.set_yticklabels(["1 yr", "2 yr", "3 yr"])
ax1.set_xlabel("Previous inspection score"); ax1.tick_params(length=0)
fs80, fs90 = RD["primary"]["80"]["first_stage"], RD["primary"]["90"]["first_stage"]
ax1.text(56, 3.0, f"Crossing 80 or 90 adds\nabout a year before the\nnext inspection\n(+{fs80:.2f} and +{fs90:.2f} yr)",
         fontsize=8, color=MUTED, va="top")

# ---- Panel 2: effect on the next score
ax2 = fig.add_axes([0.39, 0.17, 0.25, 0.56])
ax2.set_title("2  Effect on the next score", loc="left", fontsize=10.5, fontweight="bold", color=INK, pad=8)
for yv, k in ((1, "80"), (0, "90")):
    o = RD["primary"][k]
    ax2.plot(o["ci"], [yv, yv], color=ORANGE, lw=2.2, solid_capstyle="round")
    ax2.plot(o["jump"], yv, "o", color=ORANGE, ms=8, mec="white", mew=1.5, zorder=3)
    ax2.text(o["jump"], yv + 0.2, f"{m(o['jump'])}  [{m(o['ci'][0])}, {m(o['ci'][1])}]", ha="center", fontsize=8, color=INK)
ax2.axvline(0, color=MUTED, linestyle=(0, (3, 3)), lw=0.8)
ax2.set_yticks([1, 0]); ax2.set_yticklabels(["At 80", "At 90"], fontsize=9, color=INK); ax2.set_ylim(-0.6, 1.6)
ax2.set_xlim(-2.4, 1.4); ax2.set_xlabel("Change in next score, points (95% CI)")
ax2.xaxis.grid(True, color=GRID, lw=0.5); ax2.set_axisbelow(True); ax2.tick_params(length=0); ax2.spines["left"].set_visible(False)
ax2.text(-2.35, -0.5, "No measurable decline from\nan extra year between inspections", fontsize=8, color=MUTED, va="bottom")

# ---- Panel 3: score of 59 under NSPIRE
ax3 = fig.add_axes([0.715, 0.17, 0.27, 0.56])
ax3.set_title("3  Mass at 59 under NSPIRE", loc="left", fontsize=10.5, fontweight="bold", color=INK, pad=8)
b = BU["nspire_MF"]; g = np.array(b["grid"]); obs = np.array(b["observed"]); cf = np.array(b["counterfactual"])
sel = (g >= 45) & (g <= 80)
cols = [ORANGE if s == 59 else BLUE for s in g[sel]]
ax3.bar(g[sel], obs[sel], width=0.8, color=cols, linewidth=0)
ax3.plot(g[sel], cf[sel], color=INK, lw=1.2)
ax3.set_xlabel("NSPIRE score (multifamily)"); ax3.set_ylabel("Inspections", color=MUTED)
ax3.yaxis.grid(True, color=GRID, lw=0.5); ax3.set_axisbelow(True); ax3.tick_params(length=0)
ax3.set_xticks([50, 59, 70, 80])
ax3.text(60.8, obs[sel].max() * 0.97, f"Excess at 59: {b['excess']:.0f}\nMissing in 60–70: {b['missing']:.0f}\n→ consistent with the\n    unit-threshold rule",
         fontsize=8, color=INK, va="top")
ax3.text(45, 62, "counterfactual", fontsize=7.5, color=MUTED)

fig.text(0.015, 0.03, "Pre-analysis plan: osf.io/ab2es  •  Data: AHCP v1.0, doi:10.5281/zenodo.23200319  •  "
         "Paper and code: doi:10.5281/zenodo.25262211", fontsize=7.5, color=MUTED)

for ext, kw in (("png", {"dpi": 300}), ("pdf", {}), ("tif", {"dpi": 300, "pil_kwargs": {"compression": "tiff_lzw"}})):
    fig.savefig(os.path.join(OUT, f"graphical_abstract.{ext}"), facecolor="white", **kw)
print("wrote paper/graphical_abstract.{png,pdf,tif}")
