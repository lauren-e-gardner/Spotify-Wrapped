"""
Make charts from a Spotify data snapshot created by pull_spotify.py.

Usage:
  python make_charts.py                      # uses the newest folder in spotify_data/
  python make_charts.py spotify_data/<stamp> # or pick a specific snapshot

Charts are saved as PNG files in charts/<stamp>/.
Requires: pip install matplotlib
"""

import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

import matplotlib.pyplot as plt

# One hue for every bar: each chart has a single series, so color carries no meaning.
BAR = "#1DB954"
TEXT = "#222222"
MUTED = "#6B6B6B"
GRID = "#E5E5E5"


def latest_snapshot() -> Path:
    folders = sorted(p for p in Path("spotify_data").iterdir() if p.is_dir())
    if not folders:
        sys.exit("No snapshots found in spotify_data/. Run pull_spotify.py first.")
    return folders[-1]


def load(folder: Path, name: str):
    with open(folder / name, encoding="utf-8") as f:
        return json.load(f)


def truncate(text: str, limit: int = 42) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


def clean_axes(ax, axis: str) -> None:
    for side in ("top", "right", "left" if axis == "x" else "bottom"):
        ax.spines[side].set_visible(False)
    ax.spines["left" if axis == "x" else "bottom"].set_color(MUTED)
    if axis == "x":
        ax.yaxis.grid(False)
        ax.tick_params(axis="y", length=0)
    else:
        ax.xaxis.grid(False)
        ax.tick_params(axis="x", length=0)
    ax.set_axisbelow(True)


def hbar(labels, values, title, subtitle, xlabel, outpath: Path) -> None:
    fig, ax = plt.subplots(figsize=(9, 0.5 * len(labels) + 2))
    positions = range(len(labels))
    ax.barh(positions, values, color=BAR, height=0.65)
    ax.set_yticks(list(positions))
    ax.set_yticklabels(labels, color=TEXT)
    ax.invert_yaxis()  # rank 1 at the top
    clean_axes(ax, "x")
    ax.xaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_xlabel(xlabel, color=MUTED)
    for i, v in enumerate(values):
        ax.text(v, i, f" {v}", va="center", color=MUTED, fontsize=9)
    fig.suptitle(title, x=0.02, ha="left", fontsize=16, fontweight="bold", color=TEXT)
    ax.set_title(subtitle, loc="left", fontsize=10, color=MUTED)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(outpath, dpi=150)
    plt.close(fig)
    print(f"  wrote {outpath}")


def vbar(labels, values, title, subtitle, ylabel, outpath: Path) -> None:
    fig, ax = plt.subplots(figsize=(10, 5))
    positions = range(len(labels))
    ax.bar(positions, values, color=BAR, width=0.65)
    ax.set_xticks(list(positions))
    ax.set_xticklabels(labels, color=TEXT)
    clean_axes(ax, "y")
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_ylabel(ylabel, color=MUTED)
    for i, v in enumerate(values):
        ax.text(i, v, f"{v}", ha="center", va="bottom", color=MUTED, fontsize=9)
    fig.suptitle(title, x=0.02, ha="left", fontsize=16, fontweight="bold", color=TEXT)
    ax.set_title(subtitle, loc="left", fontsize=10, color=MUTED)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(outpath, dpi=150)
    plt.close(fig)
    print(f"  wrote {outpath}")


def main() -> None:
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else latest_snapshot()
    out = Path("charts") / folder.name
    out.mkdir(parents=True, exist_ok=True)
    print(f"Reading {folder}/ and writing charts to {out}/")

    top_artists = load(folder, "top_artists_long_term.json")
    top_tracks = load(folder, "top_tracks_long_term.json")
    saved = load(folder, "saved_tracks.json")

    # 1. Top artists: how many of your top 50 tracks each artist appears on.
    artist_counts = Counter()
    for track in top_tracks:
        for artist in track["artists"]:
            artist_counts[artist["name"]] += 1
    top10_artists = artist_counts.most_common(10)
    hbar(
        [name for name, _ in top10_artists],
        [count for _, count in top10_artists],
        "Top artists",
        "Artists with the most songs in your top 50 tracks",
        "Songs in your top 50 tracks",
        out / "01_top_artists.png",
    )

    # 2. Top tracks: your ranking order. Spotify has removed some track fields
    # (such as popularity) for Development Mode apps, so bars use a count that
    # doesn't depend on them: how many of your top 50 tracks share each album.
    top10_tracks = top_tracks[:10]
    if all("popularity" in t for t in top10_tracks):
        track_values = [t["popularity"] for t in top10_tracks]
        track_xlabel = "Popularity (0–100)"
        track_subtitle = "Ranked by your listening. Bars show Spotify's 0–100 popularity score."
    else:
        album_counts = Counter(
            t.get("album", {}).get("name", "Unknown") for t in top_tracks
        )
        track_values = [album_counts[t.get("album", {}).get("name", "Unknown")] for t in top10_tracks]
        track_xlabel = "Tracks from the same album in your top 50"
        track_subtitle = "Ranked by your listening. Bars count how many of your top 50 tracks share the album."
    hbar(
        [truncate(f"{t['name']} – {t['artists'][0]['name']}") for t in top10_tracks],
        track_values,
        "Top tracks",
        track_subtitle,
        track_xlabel,
        out / "02_top_tracks.png",
    )

    # 3. Genres: how many of your top 50 artists are tagged with each genre.
    genre_counts = Counter(g for artist in top_artists for g in artist.get("genres", []))
    top10_genres = genre_counts.most_common(10)
    if top10_genres:
        hbar(
            [genre for genre, _ in top10_genres],
            [count for _, count in top10_genres],
            "Top genres",
            "Artists can have several genres, so counts can overlap",
            "Artists tagged with this genre",
            out / "03_top_genres.png",
        )
    else:
        print("  skipped genres: no genre data in the artist list")

    # 4. Saved tracks added per month, last 12 months with data.
    months = Counter(s["added_at"][:7] for s in saved if s.get("added_at"))
    recent_months = sorted(months)[-12:]
    if recent_months:
        labels = [datetime.strptime(m, "%Y-%m").strftime("%b %y") for m in recent_months]
        vbar(
            labels,
            [months[m] for m in recent_months],
            "Saved tracks by month",
            "Songs you added to your library each month",
            "Tracks saved",
            out / "04_saved_by_month.png",
        )

    print("Done.")


if __name__ == "__main__":
    main()