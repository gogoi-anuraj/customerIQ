"""Shared look for the charts in the notebooks."""

import matplotlib.pyplot as plt

BLUE = "#257de0"
ORANGE = "#f47230"
GREY = "#c2c2c2"
INK = "#191919"
SOFT_INK = "#666666"


def use_style() -> None:
    plt.rcParams.update({
        "figure.figsize": (9, 4.2),
        "figure.dpi": 110,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.spines.left": False,
        "axes.edgecolor": GREY,
        "axes.grid": True,
        "axes.grid.axis": "y",
        "axes.axisbelow": True,
        "grid.color": "#e7e7e7",
        "grid.linewidth": 0.8,
        "axes.titlelocation": "left",
        "axes.titlesize": 13,
        "axes.titleweight": "bold",
        "axes.titlepad": 14,
        "axes.labelcolor": SOFT_INK,
        "xtick.color": SOFT_INK,
        "ytick.color": SOFT_INK,
        "text.color": INK,
        "lines.linewidth": 2,
        "lines.markersize": 6,
    })
