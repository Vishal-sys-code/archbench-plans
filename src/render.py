"""Render floor plans as SVG and PNG images."""

import json
import sys
from pathlib import Path
from typing import Optional

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches
from matplotlib.lines import Line2D


ROOM_COLORS = {
    "living": "#A8D8EA",
    "kitchen": "#FCBAD3",
    "bedroom": "#AA96DA",
    "bathroom": "#FFFFD2",
    "hallway": "#E8E8E8",
    "storage": "#D4A373",
    "dining": "#CCD5AE",
    "office": "#B5C99A",
    "gallery": "#DDA0DD",
    "exhibit": "#E6B0AA",
    "lobby": "#AED6F1",
    "retail": "#F9E79F",
    "food_court": "#F5CBA7",
    "anchor": "#D5F5E3",
    "service": "#CCD1D1",
    "corridor": "#F0F0F0",
    "entrance": "#85C1E9",
    "courtyard": "#ABEBC6",
    "wc": "#F5F5DC",
    "staircase": "#D7BDE2",
    "mechanical": "#BDC3C7",
    "reception": "#F8C471",
}

DEFAULT_COLOR = "#E0E0E0"


def render_plan(
    plan: dict,
    output_path: Optional[str | Path] = None,
    *,
    title: str = "Floor Plan",
    figsize: tuple[float, float] | None = None,
    dpi: int = 150,
    show_doors: bool = True,
    show_windows: bool = True,
    show_labels: bool = True,
    show_dimensions: bool = True,
    show_legend: bool = True,
) -> plt.Figure:
    """Render a floor plan to a matplotlib figure.

    Args:
        plan: Validated plan dict.
        output_path: If given, save to this path (.svg or .png).
        title: Figure title.
        figsize: Figure size in inches. Auto-calculated if None.
        dpi: Resolution for PNG output.
        show_doors: Draw door indicators.
        show_windows: Draw window indicators.
        show_labels: Show room labels.
        show_dimensions: Show room dimensions.
        show_legend: Draw legend for doors and windows.

    Returns:
        The matplotlib Figure object.
    """
    plot = plan["plot"]
    rooms = plan["rooms"]
    doors = plan.get("doors", [])
    windows = plan.get("windows", [])
    room_map = {r["id"]: r for r in rooms}

    pw, ph = plot["width"], plot["height"]
    min_x = min([0.0] + [r["x"] for r in rooms])
    min_y = min([0.0] + [r["y"] for r in rooms])
    max_x = max([pw] + [r["x"] + r["w"] for r in rooms])
    max_y = max([ph] + [r["y"] + r["h"] for r in rooms])
    if figsize is None:
        scale = min(0.8, 12.0 / max(max_x - min_x, max_y - min_y))
        figsize = (max(6.0, (max_x - min_x) * scale + 2.5), max(5.0, (max_y - min_y) * scale + 2.0))

    fig, ax = plt.subplots(1, 1, figsize=figsize)
    ax.set_xlim(min_x - 0.5, max_x + 0.5)
    ax.set_ylim(min_y - 0.5, max_y + 0.5)
    ax.set_aspect("equal")
    ax.set_title(title, fontsize=13, fontweight="bold", pad=10)

    # Plot boundary
    plot_rect = patches.Rectangle(
        (0, 0), pw, ph,
        linewidth=2, edgecolor="black", facecolor="white", zorder=0,
    )
    ax.add_patch(plot_rect)

    # Rooms
    for room in rooms:
        color = ROOM_COLORS.get(room["type"], DEFAULT_COLOR)
        rect = patches.Rectangle(
            (room["x"], room["y"]), room["w"], room["h"],
            linewidth=1.5, edgecolor="black", facecolor=color, zorder=1,
        )
        ax.add_patch(rect)

        if show_labels:
            cx = room["x"] + room["w"] / 2
            cy = room["y"] + room["h"] / 2
            label = f"{room['type']}\n({room['id']})"
            if show_dimensions:
                label += f"\n{room['w']:.1f}\u00d7{room['h']:.1f}m"
            fontsize = max(5.5, min(9.5, min(room["w"], room["h"]) * 2.2))
            ax.text(cx, cy, label, ha="center", va="center", fontsize=fontsize, zorder=3)

    eps = 1e-6

    # Doors
    if show_doors:
        for door in doors:
            a_id, b_id = door["a"], door["b"]
            dw = door.get("width", 0.9)

            if a_id == "outside" or b_id == "outside":
                interior_id = b_id if a_id == "outside" else a_id
                if interior_id in room_map:
                    r = room_map[interior_id]
                    if abs(r["x"]) < eps:
                        dy = r["y"] + r["h"] / 2
                        ax.plot([0, 0], [dy - dw / 2, dy + dw / 2],
                                color="brown", linewidth=3.5, zorder=4)
                    elif abs(r["y"]) < eps:
                        dx = r["x"] + r["w"] / 2
                        ax.plot([dx - dw / 2, dx + dw / 2], [0, 0],
                                color="brown", linewidth=3.5, zorder=4)
                    elif abs(r["x"] + r["w"] - pw) < eps:
                        dy = r["y"] + r["h"] / 2
                        ax.plot([pw, pw], [dy - dw / 2, dy + dw / 2],
                                color="brown", linewidth=3.5, zorder=4)
                    elif abs(r["y"] + r["h"] - ph) < eps:
                        dx = r["x"] + r["w"] / 2
                        ax.plot([dx - dw / 2, dx + dw / 2], [ph, ph],
                                color="brown", linewidth=3.5, zorder=4)
            else:
                if a_id in room_map and b_id in room_map:
                    ra, rb = room_map[a_id], room_map[b_id]
                    ax1, ay1 = ra["x"], ra["y"]
                    ax2, ay2 = ra["x"] + ra["w"], ra["y"] + ra["h"]
                    bx1, by1 = rb["x"], rb["y"]
                    bx2, by2 = rb["x"] + rb["w"], rb["y"] + rb["h"]

                    if abs(ax2 - bx1) < eps or abs(bx2 - ax1) < eps:
                        wx = ax2 if abs(ax2 - bx1) < eps else bx2
                        oy1 = max(ay1, by1)
                        oy2 = min(ay2, by2)
                        if oy2 > oy1:
                            mid_y = (oy1 + oy2) / 2
                            ax.plot([wx, wx], [mid_y - dw / 2, mid_y + dw / 2],
                                    color="red", linewidth=3, zorder=4)
                    elif abs(ay2 - by1) < eps or abs(by2 - ay1) < eps:
                        wy = ay2 if abs(ay2 - by1) < eps else by2
                        ox1 = max(ax1, bx1)
                        ox2 = min(ax2, bx2)
                        if ox2 > ox1:
                            mid_x = (ox1 + ox2) / 2
                            ax.plot([mid_x - dw / 2, mid_x + dw / 2], [wy, wy],
                                    color="red", linewidth=3, zorder=4)

    # Windows
    if show_windows:
        for window in windows:
            rid = window["room"]
            if rid not in room_map:
                continue
            r = room_map[rid]
            ww = window.get("width", 1.0)
            wall = window["wall"]

            if wall == "south":
                wx = r["x"] + r["w"] / 2
                ax.plot([wx - ww / 2, wx + ww / 2], [r["y"], r["y"]],
                        color="blue", linewidth=3, zorder=4)
            elif wall == "north":
                wx = r["x"] + r["w"] / 2
                wy = r["y"] + r["h"]
                ax.plot([wx - ww / 2, wx + ww / 2], [wy, wy],
                        color="blue", linewidth=3, zorder=4)
            elif wall == "west":
                wy = r["y"] + r["h"] / 2
                ax.plot([r["x"], r["x"]], [wy - ww / 2, wy + ww / 2],
                        color="blue", linewidth=3, zorder=4)
            elif wall == "east":
                wx = r["x"] + r["w"]
                wy = r["y"] + r["h"] / 2
                ax.plot([wx, wx], [wy - ww / 2, wy + ww / 2],
                        color="blue", linewidth=3, zorder=4)

    if show_legend and (show_doors or show_windows):
        handles = []
        if show_doors:
            handles.append(Line2D([0], [0], color="brown", lw=3.5, label="Exterior door"))
            handles.append(Line2D([0], [0], color="red", lw=3, label="Interior door"))
        if show_windows:
            handles.append(Line2D([0], [0], color="blue", lw=3, label="Window"))
        ax.legend(handles=handles, loc="upper right", fontsize=8, framealpha=0.9)

    ax.grid(True, alpha=0.2, linestyle="--")
    ax.set_xlabel("x (metres)")
    ax.set_ylabel("y (metres)")
    plt.tight_layout()

    if output_path:
        output_path = Path(output_path)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(output_path, dpi=dpi, bbox_inches="tight")
        print(f"[render] Saved to {output_path}")

    return fig


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python render.py <plan.json> [output.png|output.svg]")
        sys.exit(1)

    with open(sys.argv[1], encoding="utf-8") as f:
        plan = json.load(f)

    output = sys.argv[2] if len(sys.argv) > 2 else sys.argv[1].replace(".json", ".png")
    fig = render_plan(plan, output, title=Path(sys.argv[1]).stem)
    plt.close(fig)
