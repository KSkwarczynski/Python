#!/usr/bin/env python3

"""
Plot MaCh3 release tags as a function of time, with colour coding:

Major release  : X.0.0
Minor release  : X.Y.0 (Y>0)
Patch release  : X.Y.Z (Z>0)

The release table is downloaded automatically from the MaCh3 GitHub Wiki
("Release Notes" / History page), so nothing needs to be typed in by hand:

    https://github.com/mach3-software/MaCh3/wiki/0.1.-History

Output:
    mach3_release_timeline.png
"""

import html
import re
import sys
import subprocess
from datetime import datetime
from urllib.request import Request, urlopen

# ----------------------------------------------------------------------
# Matplotlib
# ----------------------------------------------------------------------

try:
    import matplotlib.pyplot as plt
    import matplotlib as mpl
except ModuleNotFoundError:
    print("matplotlib not found. Installing...")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "matplotlib"])
    import matplotlib.pyplot as plt
    import matplotlib as mpl

from matplotlib.lines import Line2D


# ----------------------------------------------------------------------
# MaCh3-inspired style
# Same typography/style as the publication and thesis plots
# ----------------------------------------------------------------------

MACH3_NAVY = "#002B45"

mpl.rcParams.update({
    # Typography
    "font.family": "serif",
    "font.serif": [
        "DejaVu Serif",
        "Times New Roman",
        "Times",
    ],

    # General text
    "text.color": MACH3_NAVY,
    "axes.labelcolor": MACH3_NAVY,
    "axes.titlecolor": MACH3_NAVY,

    # Axes
    "axes.edgecolor": MACH3_NAVY,
    "axes.linewidth": 1.2,

    # Ticks
    "xtick.color": MACH3_NAVY,
    "ytick.color": MACH3_NAVY,

    # Figure
    "figure.facecolor": "white",
    "axes.facecolor": "white",

    # Grid
    "grid.color": MACH3_NAVY,
    "grid.alpha": 0.18,

    # Font sizes
    "axes.titlesize": 17,
    "axes.titleweight": "bold",
    "axes.labelsize": 13,
    "xtick.labelsize": 10,
    "ytick.labelsize": 9,
})


# ----------------------------------------------------------------------
# MaCh3 Wiki
# ----------------------------------------------------------------------

WIKI_PAGE_URL = "https://github.com/mach3-software/MaCh3/wiki/0.1.-History"
WIKI_RAW_URL = (
    "https://raw.githubusercontent.com/wiki/"
    "mach3-software/MaCh3/0.1.-History.md"
)

# The wiki also lists the very early pre-1.0 tags (v0.0.0, v0.0.2, v0.0.4).
# They were left out of the original plot; set to True to include them.
INCLUDE_PRE_1_0 = False

HEADERS = {"User-Agent": "Mozilla/5.0 (MaCh3 release timeline plotter)"}


def download(url):
    request = Request(url, headers=HEADERS)
    with urlopen(request, timeout=20) as response:
        return response.read().decode("utf-8")


def html_table_to_markdown(page):
    """Turn the rows of an HTML table into '| a | b | c |' lines."""
    lines = []
    for row in re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.S):
        cells = re.findall(r"<t[dh][^>]*>(.*?)</t[dh]>", row, re.S)
        cells = [html.unescape(re.sub(r"<[^>]+>", "", c)).strip() for c in cells]
        cells = [" ".join(c.split()) for c in cells]
        if cells:
            lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def get_wiki_text():
    """Get the wiki page as Markdown-table text (raw source preferred)."""
    print("Downloading MaCh3 release table from the wiki...")
    print(WIKI_PAGE_URL)

    try:
        return download(WIKI_RAW_URL)
    except Exception as exc:
        print(f"  Raw Markdown download failed ({exc}); trying the HTML page instead.")

    return html_table_to_markdown(download(WIKI_PAGE_URL))


def fetch_releases():
    """
    Parse the release table.

    Rows look like:
        | [v2.8.0](https://.../tag/v2.8.0) | * Major: ... <br> * Minor: ... | 21-12-2026 |

    Only the first cell (version) and the last cell (date) are used, since
    the feature descriptions can contain other version numbers.
    Planned releases with placeholder dates (XX-XX-2027) are skipped.

    Returns a list of (tag, "dd-mm-YYYY") tuples.
    """
    text = get_wiki_text()

    releases = []
    skipped = []

    for line in text.splitlines():
        line = line.strip()

        if not line.startswith("|"):
            continue

        cells = [c.strip() for c in line.strip("|").split("|")]
        if len(cells) < 3:
            continue

        # First cell: version, possibly wrapped in a Markdown link
        first = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", cells[0])
        first = first.replace("*", "").strip()

        if not re.fullmatch(r"v\d+\.\d+\.\d+", first):
            continue

        # Last cell: release date
        date = cells[-1].strip()

        if not re.fullmatch(r"\d{2}-\d{2}-\d{4}", date):
            skipped.append((first, date))      # e.g. planned: XX-XX-2027
            continue

        releases.append((first, date))

    if skipped:
        print("Skipped releases without a concrete date: "
              + ", ".join(tag for tag, _ in skipped))

    if not releases:
        raise RuntimeError(
            "No releases were found. "
            "The structure of the MaCh3 Wiki may have changed."
        )

    return releases


# ----------------------------------------------------------------------
# Download release table
# ----------------------------------------------------------------------

data = fetch_releases()

if not INCLUDE_PRE_1_0:
    data = [(tag, date) for tag, date in data if not tag.startswith("v0.")]

print(f"Found {len(data)} releases.")


# ----------------------------------------------------------------------
# 📦 Helpers
# ----------------------------------------------------------------------

def classify_release(tag):
    """
    Classify semantic version into Major / Minor / Patch.
    """
    version = tag.lstrip("v")
    major, minor, patch = map(int, version.split("."))

    if minor == 0 and patch == 0:
        return "major"
    elif patch == 0:
        return "minor"
    else:
        return "patch"


# Keep the ORIGINAL release colours
color_map = {
    "major": "#d62728",  # red
    "minor": "#1f77b4",  # blue
    "patch": "#2ca02c",  # green
}

# Keep the ORIGINAL marker shapes
marker_map = {
    "major": "s",   # square
    "minor": "o",   # circle
    "patch": ".",   # small dot
}


# ----------------------------------------------------------------------
# 📅 Convert + sort by date
# ----------------------------------------------------------------------

parsed = []

for tag, date in data:
    try:
        parsed.append((tag, datetime.strptime(date, "%d-%m-%Y")))
    except ValueError:
        print(f"Warning: could not parse date '{date}' for {tag}; skipping.")

parsed.sort(key=lambda x: x[1])

tags = [p[0] for p in parsed]
dates = [p[1] for p in parsed]
yvals = list(range(1, len(tags) + 1))


# ----------------------------------------------------------------------
# 📊 Plot
# ----------------------------------------------------------------------

fig, ax = plt.subplots(figsize=(11, 6))

for tag, date, y in zip(tags, dates, yvals):
    rtype = classify_release(tag)

    # Keep the ORIGINAL marker sizes
    ax.scatter(
        date,
        y,
        color=color_map[rtype],
        marker=marker_map[rtype],
        s=70 if rtype == "major" else 40,
        zorder=3,
    )


# ----------------------------------------------------------------------
# Connecting line
# ----------------------------------------------------------------------

ax.plot(
    dates,
    yvals,
    color=MACH3_NAVY,
    linewidth=1,
    alpha=0.25,
    zorder=1,
)


# ----------------------------------------------------------------------
# Labels
# ----------------------------------------------------------------------

ax.set_yticks(yvals)
ax.set_yticklabels(tags)

ax.set_xlabel("Date", labelpad=8)
ax.set_ylabel("Release Tag", labelpad=8)

ax.set_title(
    "MaCh3 Release History",
    pad=15,
    fontweight="bold",
)


# ----------------------------------------------------------------------
# Grid
# ----------------------------------------------------------------------

ax.grid(
    True,
    linestyle="--",
    linewidth=0.8,
    alpha=0.18,
)


# ----------------------------------------------------------------------
# Cleaner axes
# ----------------------------------------------------------------------

ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)

ax.spines["left"].set_linewidth(1.2)
ax.spines["bottom"].set_linewidth(1.2)


# ----------------------------------------------------------------------
# Custom legend
# Keep ORIGINAL legend marker styling
# ----------------------------------------------------------------------

legend_elements = [
    Line2D(
        [0],
        [0],
        marker="s",
        color="w",
        label="Major",
        markerfacecolor=color_map["major"],
        markersize=10,
    ),

    Line2D(
        [0],
        [0],
        marker="o",
        color="w",
        label="Minor",
        markerfacecolor=color_map["minor"],
        markersize=8,
    ),

    Line2D(
        [0],
        [0],
        marker=".",
        color=color_map["patch"],
        label="Patch",
        markersize=12,
    ),
]

ax.legend(
    handles=legend_elements,
    title="Release Type",
    frameon=False,
    loc="upper left",
    fontsize=10,
    title_fontsize=11,
)


# ----------------------------------------------------------------------
# Layout
# ----------------------------------------------------------------------

plt.tight_layout()


# ----------------------------------------------------------------------
# Save
# ----------------------------------------------------------------------

plt.savefig(
    "mach3_release_timeline.png",
    dpi=300,
    bbox_inches="tight",
    facecolor="white",
)

print("Saved → mach3_release_timeline.png")
