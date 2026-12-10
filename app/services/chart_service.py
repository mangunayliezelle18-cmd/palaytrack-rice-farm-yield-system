import io, base64
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

def make_season_chart(summary):
    if not summary:
        return None
    labels = [x["season"] for x in summary]
    values = [x["harvest_kg"] for x in summary]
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
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight",
                facecolor="white")
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def make_trend_chart(summary):
    if not summary:
        return None
    labels = [x["period"] for x in summary]
    values = [x["production"] for x in summary]
    fig, ax = plt.subplots(figsize=(9, 4))
    positions = range(len(labels))
    ax.plot(positions, values, color="#254d35", linewidth=2.5,
            marker="o", markersize=6)
    ax.fill_between(positions, values, alpha=0.14, color="#78964b")
    ax.set_xticks(list(positions), labels)
    ax.set_title("Production trend", pad=14)
    ax.set_ylabel("Production (kg)")
    ax.set_xlabel("Period")
    ax.yaxis.set_major_formatter("{x:,.0f}")
    ax.set_axisbelow(True)
    ax.grid(color="#dfe5da", linewidth=0.8)
    ax.tick_params(axis="x", rotation=20, labelsize=9)
    fig.tight_layout(pad=1.2)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight",
                facecolor="white")
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode("ascii")


def make_farm_chart(summary):
    if not summary:
        return None
    labels = [x["farm"] for x in summary]
    values = [x["production"] for x in summary]
    fig, ax = plt.subplots(figsize=(9, max(4, min(0.45 * len(labels) + 1.5, 12))))
    ax.barh(labels, values, color="#78964b", height=0.62)
    ax.invert_yaxis()
    ax.set_title("Farm production comparison", pad=14)
    ax.set_xlabel("Production (kg)")
    ax.set_ylabel("Rice field")
    ax.xaxis.set_major_formatter("{x:,.0f}")
    ax.set_axisbelow(True)
    ax.grid(axis="x", color="#dfe5da", linewidth=0.8)
    ax.tick_params(axis="y", labelsize=9)
    fig.tight_layout(pad=1.2)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=150, bbox_inches="tight",
                facecolor="white")
    plt.close(fig)
    return base64.b64encode(buf.getvalue()).decode("ascii")
