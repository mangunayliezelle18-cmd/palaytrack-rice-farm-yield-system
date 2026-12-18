import io
import base64
from collections import OrderedDict
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def _as_base64_png(fig):
    buffer = io.BytesIO()
    fig.savefig(buffer, format="png", dpi=150, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def make_season_chart(summary):
    if not summary:
        return None
    labels = [item["season"] for item in summary]
    values = [item["harvest_kg"] for item in summary]
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.bar(labels, values, color="#78964b", width=0.62)
    ax.set_title("Production by cropping season", pad=14)
    ax.set_ylabel("Production (kg)")
    ax.set_xlabel("Cropping season")
    ax.yaxis.set_major_formatter("{x:,.0f}")
    ax.set_axisbelow(True)
    ax.grid(axis="y", color="#dfe5da", linewidth=0.8)
    ax.tick_params(axis="x", rotation=20, labelsize=9)
    fig.tight_layout(pad=1.2)
    return _as_base64_png(fig)


def make_variety_chart(summary):
    if not summary:
        return None
    labels = [item["variety"] for item in summary]
    values = [item["production"] for item in summary]
    fig, ax = plt.subplots(figsize=(9, max(4, min(0.45 * len(labels) + 1.5, 12))))
    ax.barh(labels, values, color="#78964b", height=0.62)
    ax.invert_yaxis()
    ax.set_title("Production by rice variety", pad=14)
    ax.set_xlabel("Production (kg)")
    ax.set_ylabel("Palay / rice variety")
    ax.xaxis.set_major_formatter("{x:,.0f}")
    ax.set_axisbelow(True)
    ax.grid(axis="x", color="#dfe5da", linewidth=0.8)
    ax.tick_params(axis="y", labelsize=9)
    fig.tight_layout(pad=1.2)
    return _as_base64_png(fig)


def make_trend_chart(summary):
    if not summary:
        return None
    fig, ax = plt.subplots(figsize=(9, 4))
    varieties = OrderedDict()
    for item in summary:
        varieties.setdefault(item.get("variety", "Total production"), {})[item["period"]] = item["production"]
    periods = sorted({item["period"] for item in summary})
    positions = list(range(len(periods)))
    for variety, values_by_period in varieties.items():
        values = [values_by_period.get(period, 0) for period in periods]
        ax.plot(positions, values, marker="o", linewidth=2, markersize=5, label=variety)
    ax.set_xticks(positions, periods)
    ax.set_title("Production trend by rice variety", pad=14)
    ax.set_ylabel("Production (kg)")
    ax.set_xlabel("Harvest period")
    ax.yaxis.set_major_formatter("{x:,.0f}")
    ax.set_axisbelow(True)
    ax.grid(color="#dfe5da", linewidth=0.8)
    ax.tick_params(axis="x", rotation=20, labelsize=9)
    if varieties:
        ax.legend(title="Palay variety", fontsize=7,
                  ncol=min(3, len(varieties)), loc="upper center",
                  bbox_to_anchor=(0.5, -0.22), frameon=False)
    fig.tight_layout(pad=1.2)
    return _as_base64_png(fig)


def make_farm_chart(summary):
    if not summary:
        return None
    labels = [f'{item["farm"]} — {item.get("variety", "All varieties")}' for item in summary]
    values = [item["production"] for item in summary]
    fig, ax = plt.subplots(figsize=(9, max(4, min(0.45 * len(labels) + 1.5, 14))))
    ax.barh(labels, values, color="#78964b", height=0.62)
    ax.invert_yaxis()
    ax.set_title("Farm production by rice variety", pad=14)
    ax.set_xlabel("Production (kg)")
    ax.set_ylabel("Rice field / variety")
    ax.xaxis.set_major_formatter("{x:,.0f}")
    ax.set_axisbelow(True)
    ax.grid(axis="x", color="#dfe5da", linewidth=0.8)
    ax.tick_params(axis="y", labelsize=9)
    fig.tight_layout(pad=1.2)
    return _as_base64_png(fig)
