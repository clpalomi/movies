"""Fill missing OMDb poster URLs without exposing the key to the site."""
import argparse
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen


class LookupFailed(Exception):
    pass


def lookup(movie, key):
    imdb = movie.get("imdb_id")
    if not imdb and not movie.get("year"):
        return None
    query = {"i": imdb} if imdb else {"t": movie["title"], "y": movie["year"]}
    params = urlencode(dict(query, apikey=key, type="movie"))
    try:
        with urlopen("https://www.omdbapi.com/?" + params, timeout=10) as response:
            data = json.load(response)
    except (OSError, ValueError):
        # Request exceptions may contain the full URL, including the key.
        raise LookupFailed from None
    if not isinstance(data, dict):
        raise LookupFailed
    if data.get("Response") != "True":
        if data.get("Error") in ("Movie not found!", "Incorrect IMDb ID."):
            return None
        raise LookupFailed
    if imdb and data.get("imdbID") != imdb:
        return None
    if not imdb and str(movie["year"]) != data.get("Year"):
        return None
    poster = data.get("Poster")
    if isinstance(poster, str) and re.fullmatch(
        r"https://(?:m\.media-amazon\.com|images(?:-na)?\.ssl-images-amazon\.com|ia\.media-imdb\.com)/images/[^\s?#]+",
        poster,
    ):
        return poster
    return None


def fill(path, latest=False):
    movies = json.loads(path.read_text(encoding="utf-8"))
    targets = movies[-1:] if latest else movies
    missing = [m for m in targets if not m.get("poster") or m["poster"] == "N/A"]
    if not missing:
        print("No missing posters.")
        return 0
    key = os.getenv("OMDB_API_KEY")
    if not key:
        print("::warning::Set OMDB_API_KEY in GitHub Actions secrets.")
        return 0 if latest else 1
    count = 0
    for movie in missing:
        try:
            poster = lookup(movie, key)
        except LookupFailed:
            print("::warning::OMDb unavailable. Check the API key and quota, then retry.")
            return 0 if latest else 1
        if poster:
            movie["poster"] = poster
            count += 1
        else:
            print("No matching poster for", json.dumps(movie["title"]), movie.get("year", ""))
    if count:
        path.write_text(json.dumps(movies, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Added {count} of {len(missing)} missing posters.")
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--latest", action="store_true", help="Only process the appended entry")
    args = parser.parse_args()
    sys.exit(fill(Path("data/movies.json"), args.latest))
