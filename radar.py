"""
True underground freshness — new releases from micro-labels, synced to a private playlist.

Uses Spotify OAuth for search/scrape; playlist list/create/update use raw requests.

Environment variables:
  SPOTIPY_CLIENT_ID
  SPOTIPY_CLIENT_SECRET
  SPOTIPY_REDIRECT_URI

OAuth scopes: playlist-modify-private, playlist-read-private, user-read-private.
"""

from __future__ import annotations

import os
import sys

import requests
from spotipy import Spotify
from spotipy.oauth2 import SpotifyOAuth

TARGET_LABELS = [
    "Amulanga",
    "Souksonic",
    "Ruvenzori",
    "Melody Of the Soul",
    "Kiksuya Records",
    "Keyfound",
    "Shanti Radio",
]

ALBUM_SEARCH_LIMIT = 10
TRACKS_PAGE = 50
PLAYLIST_NAME = "KSV_DASHBOARD_2026"
URI_CHUNK = 100  # Spotify Web API max URIs per playlist write request


def format_artists(track: dict) -> str:
    parts: list[str] = []
    for a in track.get("artists") or []:
        if a is None:
            continue
        n = a.get("name")
        if n:
            parts.append(n)
    return ", ".join(parts) if parts else "(unknown artist)"


def track_uri(track: dict) -> str | None:
    tid = track.get("id")
    if not tid:
        return None
    u = track.get("uri")
    if u and isinstance(u, str):
        return u
    return f"spotify:track:{tid}"


def iter_album_tracks(sp: Spotify, album_id: str):
    offset = 0
    while True:
        try:
            page = sp.album_tracks(album_id, limit=TRACKS_PAGE, offset=offset)
        except Exception:
            return
        items = page.get("items") or []
        if not items:
            break
        for row in items:
            yield row
        if len(items) < TRACKS_PAGE:
            break
        offset += TRACKS_PAGE


def scrape_label_freshness(
    label: str,
    sp: Spotify,
    track_uris: list[str],
    seen_track_ids: set[str],
) -> None:
    print()
    print(label)
    print("-" * len(label))

    q = f'label:"{label}" tag:new'

    try:
        result = sp.search(q=q, type="album", limit=ALBUM_SEARCH_LIMIT)
    except Exception as exc:
        print(f"  (search failed: {exc})")
        return

    albums_page = result.get("albums") if result else None
    albums = (albums_page or {}).get("items") or []

    if not albums:
        print("  (no new albums from this search)")
        return

    printed_any = False

    for album in albums:
        if album is None:
            continue
        aid = album.get("id")
        if not aid:
            continue

        for track in iter_album_tracks(sp, aid):
            if track is None:
                continue
            tid = track.get("id")
            if not tid or tid in seen_track_ids:
                continue

            uri = track_uri(track)
            if not uri:
                continue

            seen_track_ids.add(tid)
            track_uris.append(uri)

            tname = track.get("name") or "(unknown track)"
            artists = format_artists(track)
            url = f"https://open.spotify.com/track/{tid}"
            print(f"  {tname} - {artists} - {url}")
            printed_any = True

    if not printed_any:
        print("  (no tracks extracted from matching albums)")


def json_auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def json_write_headers(token: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }


def fail_if_spotify_error(r: requests.Response, context: str) -> None:
    """If status is 400+, print Spotify error JSON (or body) and exit."""
    if r.status_code < 400:
        return
    print(f"{context} — HTTP {r.status_code}", file=sys.stderr)
    try:
        print(r.json())
    except ValueError:
        print(r.text)
    sys.exit(1)


def find_playlist_id_raw(token: str, exact_name: str) -> str | None:
    """Paginate GET /v1/me/playlists until a matching name is found or pages end."""
    headers = json_auth_headers(token)
    next_url: str | None = "https://api.spotify.com/v1/me/playlists"
    params: dict[str, int] | None = {"limit": 50, "offset": 0}

    while next_url:
        r = requests.get(next_url, headers=headers, params=params, timeout=60)
        fail_if_spotify_error(r, "GET /v1/me/playlists")
        data = r.json()
        for pl in data.get("items") or []:
            if pl is None:
                continue
            if pl.get("name") == exact_name:
                pid = pl.get("id")
                if pid:
                    return pid
        next_url = data.get("next")
        params = None

    return None


def create_playlist_raw(token: str) -> str:
    """
    Create a playlist for the current user via POST /v1/me/playlists
    (replaces deprecated POST /v1/users/{id}/playlists for new apps).
    """
    url = "https://api.spotify.com/v1/me/playlists"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
    }
    r = requests.post(
        url,
        headers=headers,
        json={
            "name": PLAYLIST_NAME,
            "public": False,
            "collaborative": True,
        },
        timeout=60,
    )
    if r.status_code >= 400:
        print("Playlist create failed.", file=sys.stderr)
        print(f"  POST URL = {url}", file=sys.stderr)
        try:
            print(r.json())
        except ValueError:
            print(r.text)
        sys.exit(1)
    body = r.json()
    pid = body.get("id")
    if not pid:
        print("Create playlist response missing id:", body)
        sys.exit(1)
    return pid


def inject_tracks_raw(playlist_id: str, uris: list[str], token: str) -> list[int]:
    """
    Add tracks via POST /v1/playlists/{id}/items (Spotify Web API base: api.spotify.com).
    Max URI_CHUNK URIs per request. Each POST sends {"uris", "position"} with position=i (chunk start).
    """
    print(f"Track URI count before playlist write: {len(uris)}")
    if not uris:
        print("Skipping playlist track request: track_uris is empty (no HTTP call).")
        return []

    url = f"https://api.spotify.com/v1/playlists/{playlist_id}/items"
    headers = json_write_headers(token)
    statuses: list[int] = []

    for i in range(0, len(uris), URI_CHUNK):
        chunk = uris[i : i + URI_CHUNK]
        payload = {"uris": chunk, "position": i}
        r = requests.post(
            url,
            headers=headers,
            json=payload,
            timeout=60,
        )
        fail_if_spotify_error(r, "POST /v1/playlists/.../items")
        statuses.append(r.status_code)

    return statuses


def main() -> None:
    client_id = os.environ.get("SPOTIPY_CLIENT_ID")
    client_secret = os.environ.get("SPOTIPY_CLIENT_SECRET")
    redirect_uri = os.environ.get("SPOTIPY_REDIRECT_URI")

    if not client_id or not client_secret:
        print(
            "Missing credentials. Set SPOTIPY_CLIENT_ID and SPOTIPY_CLIENT_SECRET.",
            file=sys.stderr,
        )
        sys.exit(1)
    if not redirect_uri:
        print(
            "Missing SPOTIPY_REDIRECT_URI (must match your Spotify app redirect URI).",
            file=sys.stderr,
        )
        sys.exit(1)

    auth = SpotifyOAuth(
        client_id=client_id,
        client_secret=client_secret,
        redirect_uri=redirect_uri,
        scope="playlist-modify-private playlist-read-private user-read-private",
        cache_path=".cache-clean",
        open_browser=False,
        show_dialog=True,
    )
    sp = Spotify(auth_manager=auth)

    print("True underground freshness — tag:new albums → tracks\n")

    track_uris: list[str] = []
    seen_track_ids: set[str] = set()

    for label in TARGET_LABELS:
        try:
            scrape_label_freshness(label, sp, track_uris, seen_track_ids)
        except Exception as exc:
            print(f'\n"{label}" failed unexpectedly: {exc}\n', file=sys.stderr)

    if not track_uris:
        print("\nNo tracks scraped; playlist not updated.")
        return

    cached = sp.auth_manager.get_cached_token()
    if not cached or not cached.get("access_token"):
        print(
            "No cached OAuth token (access_token). Complete browser login and retry.",
            file=sys.stderr,
        )
        sys.exit(1)
    token = cached["access_token"]

    playlist_id = find_playlist_id_raw(token, PLAYLIST_NAME)
    if playlist_id is None:
        playlist_id = create_playlist_raw(token)

    http_statuses = inject_tracks_raw(playlist_id, track_uris, token)
    codes = ", ".join(str(s) for s in http_statuses)
    print(f"Playlist Web API update succeeded (HTTP {codes}).")

    n = len(track_uris)
    link = f"https://open.spotify.com/playlist/{playlist_id}"
    print()
    print(f"Success: {PLAYLIST_NAME} now has {n} track(s).")
    print(f"Open playlist: {link}")


if __name__ == "__main__":
    main()
