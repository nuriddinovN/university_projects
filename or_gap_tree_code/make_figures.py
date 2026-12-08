"""Draws the report figures into figures/.  Run: python3 make_figures.py
Needs matplotlib; reads results/benchmark.json and results/simulation.json."""
import json, math, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle, FancyArrowPatch
from gap_tree import GapTree, RED

W = 6.3                      # text width of the report page, inches
BLUE, GREY, ORANGE, DARK = "#1f5fa8", "#8a8a8a", "#d9731a", "#222222"
os.makedirs("figures", exist_ok=True)
plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Liberation Serif", "DejaVu Serif"],
                     "font.size": 8, "axes.labelsize": 8, "axes.titlesize": 9, "xtick.labelsize": 7,
                     "ytick.labelsize": 7, "legend.fontsize": 7, "legend.frameon": False,
                     "axes.spines.top": False, "axes.spines.right": False, "savefig.dpi": 300,
                     "savefig.bbox": "tight", "axes.titleweight": "regular", "axes.titlelocation": "left"})

# ---- example day: T = 15 min turnover, effective end = surgery end + 15 --------
T = 15
SURG = [("A", 0, 75), ("B", 100, 185), ("C", 215, 315), ("D", 400, 465), ("E", 500, 535), ("F", 555, 585)]
tree = GapTree(0, 600)
for lab, s, e in SURG:
    assert tree.book(s, e + T, lab)


def inorder(x, out):
    if x is tree.NIL:
        return
    inorder(x.left, out); out.append(x); inorder(x.right, out)


nodes = []; inorder(tree.root, nodes)
xpos = {id(n): i for i, n in enumerate(nodes)}


def depth(n):
    d = 0
    while n.parent is not tree.NIL:
        n = n.parent; d += 1
    return d


def trace(d):                                  # nodes examined by _search for a query of length d
    seen = []

    def rec(x, E):
        if x is tree.NIL or x.max_end <= E or x.max_gap < d:
            return None
        seen.append(x)
        r = rec(x.left, E)
        if r is not None:
            return r
        if x.left is not tree.NIL and x.left.max_end >= E and x.start - x.left.max_end >= d:
            return x.left.max_end
        if x.right is not tree.NIL and x.end >= E and x.right.min_start - x.end >= d:
            return x.end
        return rec(x.right, E)
    p = tree._floor(0); q = tree._successor(p)
    res = rec(tree.root, q.end)
    return seen, res


# ============================ Figure 1: the augmented tree =======================
D = 55                                                         # add-on 40 min + 15 turnover
visited, found = trace(D)
fig, ax = plt.subplots(figsize=(W, 3.5))
ax.set_xlim(-0.7, len(nodes) - 0.3); ax.set_ylim(-4.05, 1.05); ax.axis("off")
bw, bh = 0.96, 0.92
for n in nodes:
    for c in (n.left, n.right):
        if c is not tree.NIL:
            ax.plot([xpos[id(n)], xpos[id(c)]], [-depth(n) * 1.15 - bh / 2, -depth(c) * 1.15 + bh / 2],
                    color=GREY, lw=1, zorder=1)
for n in nodes:
    x, y = xpos[id(n)], -depth(n) * 1.15
    on_path = n in visited
    face = "#c8341f" if n.color == RED else "#222222"
    ax.add_patch(FancyBboxPatch((x - bw / 2, y - bh / 2), bw, bh, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc="white", ec=face, lw=2.4 if on_path else 1.4, zorder=2))
    if on_path:
        ax.add_patch(FancyBboxPatch((x - bw / 2 - 0.04, y - bh / 2 - 0.04), bw + 0.08, bh + 0.08,
                                    boxstyle="round,pad=0.02,rounding_size=0.1", fc="none", ec=ORANGE, lw=1.6, zorder=3))
    name = n.label if n.label in ("<open>", "<close>") else f"{n.label} [{n.start},{n.end})"
    name = name.replace("<open>", "open").replace("<close>", "close")
    ax.text(x, y + 0.31, name, ha="center", va="center", fontsize=7, color=DARK, zorder=4)
    ax.text(x, y + 0.08, f"minStart {n.min_start}", ha="center", va="center", fontsize=7, color=DARK, zorder=4)
    ax.text(x, y - 0.13, f"maxEnd {n.max_end}", ha="center", va="center", fontsize=7, color=DARK, zorder=4)
    ax.text(x, y - 0.33, f"maxGap {n.max_gap}", ha="center", va="center", fontsize=7, color=BLUE, fontweight="bold", zorder=4)
ax.text(-0.65, 0.92, "Node border: red = red node, black = black node.   Orange halo = node examined by FIRST-FIT(55).",
        fontsize=7, color=DARK, va="center")
ax.text(-0.65, -3.75, f"Result: the earliest 55-minute slot starts at t = {found} (only the root is examined).",
        fontsize=7, color=DARK, ha="left", fontweight="bold")
fig.savefig("figures/fig1_tree.png")
plt.close(fig)

# ============================ Figure 2: the schedule ============================
fig, ax = plt.subplots(figsize=(W, 1.75))
for lab, s, e in SURG:
    ax.add_patch(Rectangle((s, 0.15), e - s, 0.6, fc=BLUE, ec="white", lw=0.8))
    ax.add_patch(Rectangle((e, 0.15), T, 0.6, fc="#bcd0e8", ec="white", lw=0.8, hatch="////"))
    ax.text((s + e) / 2, 0.45, lab, ha="center", va="center", color="white", fontsize=8, fontweight="bold")
ax.add_patch(Rectangle((315 + T, 0.15), 40, 0.6, fc=ORANGE, ec="white", lw=0.8))
ax.add_patch(Rectangle((315 + T + 40, 0.15), T, 0.6, fc="#f3c9a0", ec="white", lw=0.8, hatch="////"))
ax.text(330 + 20, 0.45, "add-on", ha="center", va="center", color="white", fontsize=7, fontweight="bold")
ax.annotate("", xy=(330, 0.9), xytext=(400, 0.9), arrowprops=dict(arrowstyle="<->", color=DARK, lw=0.9))
ax.text(365, 1.0, "largest idle gap = 70 min", ha="center", va="bottom", fontsize=7)
ax.set_xlim(-5, 610); ax.set_ylim(0, 1.35)
ticks = list(range(0, 601, 60)); ax.set_xticks(ticks)
ax.set_xticklabels([f"{8 + t // 60:02d}:00" for t in ticks])
ax.set_yticks([]); ax.spines["left"].set_visible(False)
ax.set_xlabel("Time of day, one operating room")
ax.legend(handles=[Rectangle((0, 0), 1, 1, fc=BLUE, label="booked case"),
                   Rectangle((0, 0), 1, 1, fc="#bcd0e8", hatch="////", ec="white", label="turnover (cleaning, set-up)"),
                   Rectangle((0, 0), 1, 1, fc=ORANGE, label="add-on placed by FIRST-FIT")],
          loc="upper left", ncol=3, bbox_to_anchor=(0, 1.22), handlelength=1.2, columnspacing=1.2)
fig.savefig("figures/fig2_schedule.png"); plt.close(fig)

# ============================ Figure 3: rotation ================================
fig, ax = plt.subplots(figsize=(W, 2.5))
ax.set_xlim(0, 12.6); ax.set_ylim(0, 5); ax.axis("off")


def box(cx, cy, text, w=1.0, h=0.55, fc="white", ec=DARK):
    ax.add_patch(FancyBboxPatch((cx - w / 2, cy - h / 2), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=fc, ec=ec, lw=1.3))
    ax.text(cx, cy, text, ha="center", va="center", fontsize=8)


def tri(cx, cy, text):
    ax.add_patch(plt.Polygon([[cx, cy + 0.45], [cx - 0.45, cy - 0.3], [cx + 0.45, cy - 0.3]], fc="#eef2f7", ec=GREY, lw=1))
    ax.text(cx, cy - 0.12, text, ha="center", va="center", fontsize=8)


def edge(a, b):
    ax.plot([a[0], b[0]], [a[1] - 0.28, b[1] + 0.25], color=GREY, lw=1)


# before: x with left alpha and right y(beta, gamma)
box(1.8, 4.2, "x"); box(3.3, 3.0, "y"); tri(0.8, 2.2, "α"); tri(2.5, 1.5, "β"); tri(4.2, 1.5, "γ")
edge((1.8, 4.2), (0.8, 2.4)); edge((1.8, 4.2), (3.3, 3.0)); edge((3.3, 3.0), (2.5, 1.8)); edge((3.3, 3.0), (4.2, 1.8))
ax.text(2.5, 0.8, "before LEFT-ROTATE(x)", ha="center", fontsize=8)
ax.add_patch(FancyArrowPatch((5.2, 3.2), (6.4, 3.2), arrowstyle="-|>", mutation_scale=12, color=DARK))
# after: y with left x(alpha, beta) and right gamma
box(8.4, 4.2, "y"); box(7.0, 3.0, "x"); tri(6.2, 1.5, "α"); tri(7.8, 1.5, "β"); tri(9.9, 2.2, "γ")
edge((8.4, 4.2), (7.0, 3.0)); edge((8.4, 4.2), (9.9, 2.4)); edge((7.0, 3.0), (6.2, 1.8)); edge((7.0, 3.0), (7.8, 1.8))
ax.text(8.0, 0.8, "after", ha="center", fontsize=8)
ax.text(10.7, 4.55, "Only x and y change their subtree.", fontsize=7.5, va="top", color=DARK)
ax.text(10.7, 3.95, "Recompute in this order:", fontsize=7.5, va="top", color=DARK)
ax.text(10.7, 3.45, "1. x from α and β", fontsize=7.5, va="top", color=BLUE)
ax.text(10.7, 3.05, "2. y from x and γ", fontsize=7.5, va="top", color=BLUE)
ax.text(10.7, 2.45, "α, β, γ keep their\nsubtrees, so their\nfields stay valid.", fontsize=7.5, va="top", color=DARK)
ax.text(10.7, 1.35, "Cost: O(1) per rotation.", fontsize=7.5, va="top", color=DARK, fontweight="bold")
fig.savefig("figures/fig3_rotation.png"); plt.close(fig)

# ============================ Figure 4: benchmark ===============================
from matplotlib.lines import Line2D
B = json.load(open("results/benchmark.json"))
wl = B["workloads"]
names = {"W1_rare_big_gap": ("rare large gap", "o", "-"), "W2_gaps_common": ("large gaps common", "s", "--"),
         "W3_no_fit": ("no slot exists", "^", ":")}
fig, axs = plt.subplots(1, 2, figsize=(W, 3.1), gridspec_kw={"wspace": 0.38})
n = wl["W1_rare_big_gap"]["n"]
for ax, (ykey_l, ykey_t, ylab, ttl) in zip(axs, (("list_us", "tree_us", "Median time per query (µs)", "(a) Query time"),
                                                 ("list_work", "tree_work", "Work per query (elements or nodes)", "(b) Work per query"))):
    for k, (lab, m, ls) in names.items():
        ax.plot(n, wl[k][ykey_l], color=GREY, marker=m, ls=ls, ms=4, lw=1.3)
        ax.plot(n, wl[k][ykey_t], color=BLUE, marker=m, ls=ls, ms=4, lw=1.6)
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("Bookings in the schedule, n"); ax.set_ylabel(ylab); ax.set_title(ttl, fontsize=9)
    ax.margins(0.06)
axs[1].plot(n, [2 * math.log2(v) for v in n], color=ORANGE, lw=1, ls="-.")
handles = [Line2D([], [], color=GREY, lw=1.5, label="linear scan of a sorted list"),
           Line2D([], [], color=BLUE, lw=1.8, label="gap tree"),
           Line2D([], [], color=ORANGE, lw=1, ls="-.", label="2·log₂ n (panel b)"),
           Line2D([], [], color="black", marker="o", ms=4, ls="-", lw=1.2, label="rare large gap"),
           Line2D([], [], color="black", marker="s", ms=4, ls="--", lw=1.2, label="large gaps common"),
           Line2D([], [], color="black", marker="^", ms=4, ls=":", lw=1.2, label="no slot exists")]
fig.legend(handles=handles, loc="lower center", ncol=3, bbox_to_anchor=(0.5, -0.12), handlelength=2.4, columnspacing=1.6)
fig.savefig("figures/fig4_benchmark.png"); plt.close(fig)

# ============================ Figure 5: simulation ==============================
S = json.load(open("results/simulation.json"))
rows = S["rows"]
xt = [f"{int(r['util'] * 100)}%\n({int(round(r['achieved_util'] * 100))}%)" for r in rows]
xs = range(len(rows))
fig, axs = plt.subplots(1, 2, figsize=(W, 2.5), gridspec_kw={"wspace": 0.35})
ax = axs[0]
ax.plot(xs, [100 * r["aware_placed"] for r in rows], color=BLUE, marker="o", ms=4, lw=1.6, label="turnover-aware (gap tree)")
ax.plot(xs, [100 * r["naive_placed"] for r in rows], color=GREY, marker="s", ms=4, lw=1.4, label="turnover ignored")
ax.set_xticks(list(xs)); ax.set_xticklabels(xt); ax.set_ylim(0, 100); ax.margins(x=0.08)
ax.set_xlabel("Target (achieved) elective utilisation"); ax.set_ylabel("Add-ons placed within 2 h (%)")
ax.set_title("(a) Add-ons placed", fontsize=9); ax.legend(loc="lower left", fontsize=7)
ax = axs[1]
ax.plot(xs, [100 * r["naive_turnover_violations"] for r in rows], color=ORANGE, marker="o", ms=4, lw=1.6)
ax.axhline(0, color=BLUE, lw=1.6)
ax.text(len(rows) - 1, 3, "turnover-aware: 0 by construction", color=BLUE, ha="right", fontsize=7)
ax.set_xticks(list(xs)); ax.set_xticklabels(xt); ax.set_ylim(-3, 60); ax.margins(x=0.08)
ax.set_xlabel("Target (achieved) elective utilisation"); ax.set_ylabel("Naive placements breaking turnover (%)")
ax.set_title("(b) Turnover violations", fontsize=9)
fig.savefig("figures/fig5_simulation.png"); plt.close(fig)
print("figures written:", sorted(os.listdir("figures")))
