"""
Pull your Spotify listening data for a personal Wrapped-style project.

Creates a timestamped folder under ./spotify_data/ containing JSON snapshots of:
  - your profile
  - top artists and top tracks for short, medium and long term
  - your 50 most recently played tracks
  - your saved (liked) tracks

Requires these environment variables:
  SPOTIPY_CLIENT_ID
  SPOTIPY_CLIENT_SECRET
  SPOTIPY_REDIRECT_URI   (e.g. http://127.0.0.1:8888/callback)
"""

import json
import os
from datetime import datetime, timezone
from pathlib import Path

import spotipy
from spotipy.oauth2 import SpotifyOAuth

SCOPES = "user-top-read user-read-recently-played user-library-read"
TIME_RANGES = ["short_term", "medium_term", "long_term"]
DATA_ROOT = Path("spotify_data")


def get_client() -> spotipy.Spotify:
    auth = SpotifyOAuth(
        client_id=os.environ["SPOTIPY_CLIENT_ID"],
        client_secret=os.environ["SPOTIPY_CLIENT_SECRET"],
        redirect_uri=os.environ["SPOTIPY_REDIRECT_URI"],
        scope=SCOPES,
        cache_path=".spotify_token_cache",  # keeps you logged in between runs
        open_browser=True,
    )
    return spotipy.Spotify(auth_manager=auth)


def save_json(folder: Path, name: str, data) -> None:
    path = folder / name
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    print(f"  saved {path}")


def fetch_all_saved_tracks(sp: spotipy.Spotify) -> list:
    """Saved tracks are paginated, so walk every page."""
    items, offset = [], 0
    while True:
        page = sp.current_user_saved_tracks(limit=50, offset=offset)
        items.extend(page["items"])
        if page["next"] is None:
            break
        offset += 50
    return items


def main() -> None:
    sp = get_client()

    me = sp.me()
    print(f"Logged in as {me['display_name']} ({me['id']})")

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    folder = DATA_ROOT / stamp
    folder.mkdir(parents=True, exist_ok=True)
    print(f"Saving snapshot to {folder}/")

    save_json(folder, "profile.json", me)

    for tr in TIME_RANGES:
        artists = sp.current_user_top_artists(time_range=tr, limit=50)["items"]
        save_json(folder, f"top_artists_{tr}.json", artists)

        tracks = sp.current_user_top_tracks(time_range=tr, limit=50)["items"]
        save_json(folder, f"top_tracks_{tr}.json", tracks)

    recent = sp.current_user_recently_played(limit=50)["items"]
    save_json(folder, "recently_played.json", recent)

    saved = fetch_all_saved_tracks(sp)
    save_json(folder, "saved_tracks.json", saved)

    print("Done.")


if __name__ == "__main__":
    main()