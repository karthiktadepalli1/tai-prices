"""Create visualizations of TAI price reduction estimates."""

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
TOP_WATERFALL_SECTORS = 10

results = pd.read_csv(OUT / "tables" / "sector_price_reductions.csv", index_col=0)
summary = pd.read_csv(OUT / "tables" / "cpi_summary.csv")

total_col = "aggregate_total_reduction"
direct_col = "aggregate_direct_reduction"

direct_default_col = "direct_reduction"
total_default_col = "total_reduction"
purchasers_default_col = "purchasers_reduction"

# ============================================================
# Figure 1: Top 20 sectors by total price reduction
# ============================================================
fig, ax = plt.subplots(figsize=(10, 8))

top20 = results.dropna(subset=[total_default_col]).nlargest(20, total_default_col)
top20 = top20.sort_values(total_default_col)

y_pos = range(len(top20))
ax.barh(y_pos, top20[total_default_col] * 100, color="#2171b5", alpha=0.8, label="Total (with supply chain)")
ax.barh(y_pos, top20[direct_default_col] * 100, color="#6baed6", alpha=0.8, label="Direct only")

labels = [f"{name[:35]}" for name in top20["industry_name"]]
ax.set_yticks(y_pos)
ax.set_yticklabels(labels, fontsize=9)
ax.set_xlabel("Price Reduction (%)", fontsize=12)
ax.set_title("Top 20 sectors by price reduction from AI exposure", fontsize=13)
ax.legend(loc="lower right", fontsize=10)
ax.axvline(x=0, color="black", linewidth=0.5)

plt.tight_layout()
plt.savefig(OUT / "figures" / "top20_sectors.png", dpi=150, bbox_inches="tight")
plt.close()
print("Saved top20_sectors.png")

# ============================================================
# Figure 2: Aggregate consumer price reduction waterfall
# ============================================================
fig, ax = plt.subplots(figsize=(12, 6))

waterfall = results.dropna(
    subset=["industry_name", "pce_weight", purchasers_default_col, direct_default_col]
).copy()
waterfall["contribution_pp"] = waterfall["pce_weight"] * waterfall[purchasers_default_col] * 100
waterfall["direct_contribution_pp"] = waterfall["pce_weight"] * waterfall[direct_default_col] * 100
waterfall["indirect_contribution_pp"] = waterfall["contribution_pp"] - waterfall["direct_contribution_pp"]
waterfall = waterfall.sort_values("contribution_pp", ascending=False)

top_contrib = waterfall.head(TOP_WATERFALL_SECTORS).copy()
total_contrib = waterfall["contribution_pp"].sum()
other_direct = waterfall.iloc[TOP_WATERFALL_SECTORS:]["direct_contribution_pp"].sum()
other_indirect = waterfall.iloc[TOP_WATERFALL_SECTORS:]["indirect_contribution_pp"].sum()

labels = top_contrib["industry_name"].str.slice(0, 28).tolist() + ["Other sectors", "Total reduction"]
direct_values = top_contrib["direct_contribution_pp"].tolist() + [other_direct]
indirect_values = top_contrib["indirect_contribution_pp"].tolist() + [other_indirect]
total_values = [d + i for d, i in zip(direct_values, indirect_values)]
cumulative = np.cumsum([0.0] + total_values[:-1])

if summary.empty:
    raise ValueError("Missing summary row in cpi_summary.csv for waterfall stacked total bar.")
default_summary = summary.iloc[0]
aggregate_direct_pct = default_summary[direct_col] * 100
aggregate_total_pct = default_summary[total_col] * 100
aggregate_indirect_pct = aggregate_total_pct - aggregate_direct_pct

for i, (direct_value, indirect_value, total_value, base) in enumerate(
    zip(direct_values, indirect_values, total_values, cumulative)
):
    ax.bar(i, direct_value, bottom=base, color="#6baed6", width=0.75)
    ax.bar(i, indirect_value, bottom=base + direct_value, color="#2171b5", width=0.75)
    y = base + total_value
    ax.text(i, y + 0.25, f"{total_value:.1f}%", ha="center", va="bottom", fontsize=8, rotation=0)

total_bar_x = len(labels) - 1
ax.bar(total_bar_x, aggregate_direct_pct, color="#6baed6", width=0.75, label="Direct")
ax.bar(
    total_bar_x,
    aggregate_indirect_pct,
    bottom=aggregate_direct_pct,
    color="#2171b5",
    width=0.75,
    label="Indirect (supply chain)",
)
ax.text(
    total_bar_x,
    aggregate_total_pct + 0.25,
    f"{aggregate_total_pct:.1f}%",
    ha="center",
    va="bottom",
    fontsize=10,
    fontweight="bold",
)

ax.set_xticks(np.arange(len(labels)))
ax.set_xticklabels(labels, rotation=35, ha="right", fontsize=8)
ax.set_ylabel("Contribution to aggregate reduction (percentage points)", fontsize=11)
ax.set_title("Aggregate consumer price reduction", fontsize=13)
ax.grid(axis="y", linestyle="--", alpha=0.3)
ax.set_ylim(0, total_contrib + 4)
ax.legend(loc="upper left", fontsize=9)

plt.tight_layout()
plt.savefig(OUT / "figures" / "aggregate_waterfall.png", dpi=150, bbox_inches="tight")
plt.close()
print("Saved aggregate_waterfall.png")

# ============================================================
# Figure 3: Exposure vs labor share scatter
# ============================================================
fig, ax = plt.subplots(figsize=(8, 6))

plot_data = results.dropna(subset=["ai_exposure", "labor_share", "gross_output_millions"])
sizes = plot_data["gross_output_millions"] / plot_data["gross_output_millions"].max() * 500

scatter = ax.scatter(
    plot_data["ai_exposure"] * 100,
    plot_data["labor_share"] * 100,
    s=sizes,
    c=plot_data[total_default_col] * 100,
    cmap="YlOrRd",
    alpha=0.7,
    edgecolors="gray",
    linewidth=0.5,
)

for _, row in plot_data.nlargest(8, total_default_col).iterrows():
    ax.annotate(
        row["industry_name"][:25],
        (row["ai_exposure"] * 100, row["labor_share"] * 100),
        fontsize=7,
        alpha=0.8,
        ha="right",
        xytext=(-8, 4),
        textcoords="offset points",
    )

plt.colorbar(scatter, ax=ax, label="Total Price Reduction (%)")
ax.set_xlabel("AI Exposure (% of tasks)", fontsize=12)
ax.set_ylabel("Labor Share of Gross Output (%)", fontsize=12)
ax.set_title("AI exposure vs labor share by sector\n(bubble size = sector size)", fontsize=13)

plt.tight_layout()
plt.savefig(OUT / "figures" / "exposure_vs_laborshare.png", dpi=150, bbox_inches="tight")
plt.close()
print("Saved exposure_vs_laborshare.png")

print("\nAll figures saved.")
