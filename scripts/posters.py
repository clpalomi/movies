"""Fill missing OMDb poster URLs without exposing the key to the site."""
import argparse
import json
import os
import re
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlencode, urlsplit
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
        try:
            response = urlopen("https://www.omdbapi.com/?" + params, timeout=10)
        except HTTPError as error:
            # OMDb also returns JSON for authentication and quota errors.
            response = error
        with response:
            status = getattr(response, "status", 200)
            try:
                data = json.load(response)
            except ValueError:
                raise LookupFailed(f"Invalid OMDb response (HTTP {status}).") from None
    except OSError:
        raise LookupFailed("Could not connect to OMDb. Retry later.") from None
    if not isinstance(data, dict):
        raise LookupFailed("Unexpected OMDb response.")
    if data.get("Response") != "True" or status != 200:
        reason = str(data.get("Error", "")).lower()
        if "limit" in reason or status == 429:
            raise LookupFailed("OMDb request limit reached. Retry after quota reset.")
        if "api key" in reason or status == 401:
            raise LookupFailed("OMDb rejected the key. Activate it by email and check OMDB_API_KEY.")
        if reason in ("movie not found!", "incorrect imdb id.", "too many results."):
            return None
        raise LookupFailed(f"OMDb request failed (HTTP {status}).")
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
    key = os.getenv("OMDB_API_KEY", "").strip()
    # Accept the example URL from the activation email without visiting it.
    if key.startswith(("https://", "http://", "apikey=")):
        key = parse_qs(key.partition("?")[2] if "?" in key else key).get("apikey", [""])[0]
    if not key:
        print("::warning::Set OMDB_API_KEY in GitHub Actions secrets.")
        return 0 if latest else 1
    count = 0
    for movie in missing:
        try:
            poster = lookup(movie, key)
        except LookupFailed as error:
            print(f"::warning::{error}")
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
