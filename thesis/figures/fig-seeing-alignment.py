"""Draw idealized, unit-area profiles for the Chapter 2 registration example."""

from io import StringIO
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


def gaussian(position: np.ndarray, center: float, width: float) -> np.ndarray:
    """Return a Gaussian profile normalized to unit integrated intensity."""
    return np.exp(-0.5 * ((position - center) / width) ** 2) / (
        np.sqrt(2 * np.pi) * width
    )


def main() -> None:
    plt.rcParams.update(
        {"font.size": 10, "svg.fonttype": "none", "svg.hashsalt": "seeing"}
    )
    x = np.linspace(-6, 6, 1201)
    fig, axes = plt.subplots(1, 2, figsize=(7.1, 3.25), sharex=True, sharey=True)
    for ax, centers, title in zip(
        axes, [(-1.1, 1.1), (0.0, 0.0)], ["Before alignment", "After translation"]
    ):
        narrow = gaussian(x, centers[0], 0.65)
        broad = gaussian(x, centers[1], 1.25)
        ax.plot(x, narrow, color="#176D79", lw=1.5, label="Narrow input")
        ax.plot(x, broad, color="#A05227", ls="--", lw=1.5, label="Broad input")
        ax.plot(
            x, (narrow + broad) / 2, color="#202A35", lw=2.2, label="Equal-weight mean"
        )
        ax.set(
            title=title,
            xlim=(-5, 5),
            ylim=(0, 0.68),
            xlabel="Position (arbitrary units)",
        )
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("Intensity (arbitrary units)")
    fig.legend(
        *axes[0].get_legend_handles_labels(), loc="lower center", ncol=3, frameon=False
    )
    fig.subplots_adjust(left=0.11, right=0.98, bottom=0.29, top=0.88, wspace=0.16)
    svg = StringIO()
    fig.savefig(svg, format="svg", metadata={"Date": None})
    output = Path(__file__).with_name("fig-seeing-alignment.svg")
    output.write_text(
        "\n".join(line.rstrip() for line in svg.getvalue().splitlines()) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    plt.close(fig)


if __name__ == "__main__":
    main()
