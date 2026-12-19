#!/usr/bin/env python3
"""
Plot number of MaCh3-related PhD theses per year.

The thesis list is downloaded automatically from the MaCh3 GitHub Wiki
("Theses using MaCh3" section), so nothing needs to be pasted in by hand:

    https://github.com/mach3-software/MaCh3/wiki/14.-MaCh3-in-the-Field

Usage:
    python mach3_theses_per_year.py
"""

import html
import re
import subprocess
import sys
from collections import Counter
from urllib.request import Request, urlopen

# Attempt to import matplotlib, install if not found
try:
    import matplotlib.pyplot as plt
    import matplotlib as mpl
    from matplotlib.ticker import MaxNLocator
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "matplotlib"])
    import matplotlib.pyplot as plt
    import matplotlib as mpl
    from matplotlib.ticker import MaxNLocator


# ----------------------------------------------------------------------
# MaCh3-inspired style
# Keep this identical to the publication plot for consistency
# ----------------------------------------------------------------------

MACH3_BLUE = "#428BC5"       # Main MaCh3 blue
MACH3_NAVY = "#002B45"       # Dark navy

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

    # Grid
    "grid.color": MACH3_NAVY,
    "grid.alpha": 0.18,

    # Figure
    "figure.facecolor": "white",
    "axes.facecolor": "white",

    # Font sizes
    "axes.titlesize": 17,
    "axes.titleweight": "bold",
    "axes.labelsize": 13,
    "xtick.labelsize": 10,
    "ytick.labelsize": 11,
})


# ----------------------------------------------------------------------
# MaCh3 Wiki
# ----------------------------------------------------------------------

# The human-readable wiki page. The raw Markdown source lives at the
# same path on raw.githubusercontent.com, which is easier to parse.
WIKI_PAGE_URL = "https://github.com/mach3-software/MaCh3/wiki/14.-MaCh3-in-the-Field"
WIKI_RAW_URL = (
    "https://raw.githubusercontent.com/wiki/"
    "mach3-software/MaCh3/14.-MaCh3-in-the-Field.md"
)

SECTION_START = r"^#{1,3}\s*Theses using MaCh3\b.*$"
SECTION_END = r"^#{1,2}\s+\S"          # next top-level heading

HEADERS = {"User-Agent": "Mozilla/5.0 (MaCh3 thesis plotter)"}


def download(url):
    request = Request(url, headers=HEADERS)
    with urlopen(request, timeout=20) as response:
        return response.read().decode("utf-8")


def html_to_markdown_like(page):
    """Very small HTML -> Markdown-ish converter (headings and list items only)."""
    # Only keep the wiki body if we can find it
    body = re.search(r'<div[^>]*id="wiki-body"[^>]*>(.*?)</div>\s*</div>', page, re.S)
    if body:
        page = body.group(1)

    page = re.sub(r"<h([1-6])[^>]*>", lambda m: "\n" + "#" * int(m.group(1)) + " ", page)
    page = re.sub(r"</h[1-6]>", "\n", page)
    page = re.sub(r"<li[^>]*>", "\n* ", page)
    page = re.sub(r"</li>", "\n", page)
    page = re.sub(r"<[^>]+>", "", page)
    return html.unescape(page)


def get_wiki_text():
    """Get the wiki page as Markdown-like text (raw source preferred)."""
    print("Downloading MaCh3 thesis list from the wiki...")
    print(WIKI_PAGE_URL)

    try:
        return download(WIKI_RAW_URL)
    except Exception as exc:
        print(f"  Raw Markdown download failed ({exc}); trying the HTML page instead.")

    return html_to_markdown_like(download(WIKI_PAGE_URL))


def clean_entry(entry):
    """Strip Markdown formatting from a bullet entry."""
    # [text](url) -> text
    entry = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", entry)
    entry = entry.replace("**", "").replace("*", "")
    return entry.strip()


def fetch_theses():
    """
    Returns a list of dicts: {"author", "title", "year", "raw"}.

    Thesis entries look like:
        - Author Name, [Thesis title](link), (**2025**)
    """
    text = get_wiki_text()

    start = re.search(SECTION_START, text, re.MULTILINE)
    if not start:
        raise RuntimeError(
            "Could not find the 'Theses using MaCh3' section. "
            "The structure of the MaCh3 Wiki may have changed."
        )

    rest = text[start.end():]
    end = re.search(SECTION_END, rest, re.MULTILINE)
    section = rest[:end.start()] if end else rest

    # Collect bullet entries. A long entry can be wrapped over several
    # lines in the Markdown source, so lines that follow a bullet are
    # joined onto it until a blank line or the next bullet.
    raw_entries = []
    current = None

    for line in section.splitlines():
        line = line.strip()

        # Bullet points: "- ", "* " or "+ "
        bullet = re.match(r"^[-*+]\s+(.*)$", line)

        if bullet:
            if current is not None:
                raw_entries.append(current)
            current = bullet.group(1)
        elif line and current is not None and not line.startswith("!"):
            current += " " + line          # wrapped continuation line
        else:
            if current is not None:
                raw_entries.append(current)
            current = None

    if current is not None:
        raw_entries.append(current)

    theses = []

    for raw_entry in raw_entries:
        entry = clean_entry(raw_entry)

        # The year is written as (2025) after cleaning; take the last one
        years = re.findall(r"\((\d{4})\)", entry)
        if not years:
            continue
        year = int(years[-1])

        # "Author, Title, (year)"
        body = re.sub(r"[,\s]*\(\d{4}\)\s*$", "", entry)
        author, _, title = body.partition(", ")

        theses.append({
            "author": author.strip(),
            "title": title.strip(),
            "year": year,
            "raw": entry,
        })

    if not theses:
        raise RuntimeError(
            "No theses were found. The structure of the MaCh3 Wiki may have changed."
        )

    return theses


# ----------------------------------------------------------------------
# Download and count
# ----------------------------------------------------------------------

theses = fetch_theses()

print()
print(f"Found {len(theses)} theses.")
print("-" * 80)
for t in theses:
    print(f"{t['year']}: {t['author']} - {t['title']}")
print("-" * 80)

counts = Counter(t["year"] for t in theses)

# Build continuous year range
min_year = min(counts)
max_year = max(counts)

all_years = list(range(min_year, max_year + 1))
values = [counts.get(y, 0) for y in all_years]


# ----------------------------------------------------------------------
# Plot
# ----------------------------------------------------------------------

fig, ax = plt.subplots(figsize=(9, 5))

# Main MaCh3-style curve
ax.plot(
    all_years,
    values,
    color=MACH3_BLUE,
    linewidth=3.0,
    marker="o",
    markersize=7,
    markerfacecolor="white",
    markeredgecolor=MACH3_BLUE,
    markeredgewidth=2.0,
    zorder=3,
)

# Add value labels above non-zero points
for year, value in zip(all_years, values):
    if value > 0:
        ax.annotate(
            str(value),
            (year, value),
            xytext=(0, 9),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=10,
            fontweight="bold",
            color=MACH3_NAVY,
        )

# Title and labels
ax.set_title(
    "Number of PhD Theses Using MaCh3 per Year",
    pad=15,
    fontweight="bold",
)

ax.set_xlabel("Year", labelpad=8)
ax.set_ylabel("Number of Theses", labelpad=8)

# X-axis
ax.set_xticks(all_years)
ax.tick_params(axis="x", rotation=45)

# Y-axis
ax.set_ylim(bottom=0)
ax.yaxis.set_major_locator(MaxNLocator(integer=True))

# Subtle horizontal grid
ax.grid(
    True,
    axis="y",
    linestyle="--",
    linewidth=0.8,
    alpha=0.18,
)

# Remove top and right spines
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)

# Keep left and bottom spines subtle
ax.spines["left"].set_linewidth(1.2)
ax.spines["bottom"].set_linewidth(1.2)

plt.tight_layout()


# ----------------------------------------------------------------------
# Save to PNG
# ----------------------------------------------------------------------

output_file = "mach3_theses_per_year.png"

plt.savefig(
    output_file,
    dpi=300,
    bbox_inches="tight",
    facecolor="white",
)

print()
print(f"Plot saved as {output_file}")


# ----------------------------------------------------------------------
# Print table
# ----------------------------------------------------------------------

print("\nTheses per year:")
for y in all_years:
    print(f"{y}: {counts.get(y, 0)}")
