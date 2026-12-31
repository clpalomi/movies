"""Fill missing posters and prepare TMDB previews without exposing the key to the site."""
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


def tmdb(endpoint, key, **params):
    url = "https://api.themoviedb.org/3/" + endpoint + "?" + urlencode(dict(params, api_key=key))
    try:
        with urlopen(url, timeout=12) as response:
            result = json.load(response)
    except HTTPError as error:
        raise LookupFailed(f"TMDB HTTP {error.code}. Check TMDB_API_KEY and quota.") from None
    except (OSError, ValueError):
        raise LookupFailed("Could not read TMDB response.") from None
    if not isinstance(result, dict):
        raise LookupFailed("Unexpected TMDB response.")
    return result


def candidates(movie, key):
    """Only auto-select an IMDb match or a unique exact title and year."""
    imdb = movie.get("imdb_id")
    year = movie.get("year")
    if imdb and re.fullmatch(r"tt[0-9]+", imdb):
        results = tmdb("find/" + imdb, key, external_source="imdb_id").get("movie_results", [])
        exact = results
    else:
        params = {"query": movie["title"]}
        if year:
            params["primary_release_year"] = year
        results = tmdb("search/movie", key, **params).get("results", [])
        exact = [r for r in results if year and (r.get("release_date") or "")[:4] == str(year)
                 and movie["title"].casefold() in {r.get(k, "").casefold() for k in ("title", "original_title")}]
    match = exact[0] if len(exact) == 1 else None
    options = []

    def add(row, path):
        if not isinstance(path, str) or not re.fullmatch(r"/[A-Za-z0-9_-]+\.jpg", path):
            return
        url = "https://image.tmdb.org/t/p/w500" + path
        if not any(option["url"] == url for option in options):
            options.append({"url": url, "title": row["title"], "year": (row.get("release_date") or "")[:4]})

    if match:
        add(match, match.get("poster_path"))
        images = tmdb(f"movie/{int(match['id'])}/images", key).get("posters", [])
        for image in images[:8]:
            add(match, image.get("file_path"))
    automatic = options[0]["url"] if options else None
    for row in results[:8]:
        add(row, row.get("poster_path"))
    return automatic, options[:8]


def change(movies, request):
    matches = [m for m in movies if all(m.get(k) == request.get(k)
               for k in ("title", "year", "watched_date", "poster"))]
    if len(matches) != 1:
        raise ValueError("Ambiguous or stale selection. Refresh the admin page.")
    movie = matches[0]
    url = request["replacement"]
    if url.startswith("posters/"):
        if not re.fullmatch(r"posters/[\w.-]+\.(?:jpe?g|png|webp)", url, re.I) or not Path(url).is_file():
            raise ValueError("Commit the image to posters/ first. Use a simple filename.")
    elif not re.fullmatch(r"https://[^\s]+", url) or not urlsplit(url).hostname or urlsplit(url).username:
        raise ValueError("Expected a public HTTPS image URL.")
    movie["poster"] = url


def fill(path, latest=False):
    movies = json.loads(path.read_text(encoding="utf-8"))
    targets = movies[-1:] if latest else movies
    key = os.getenv("OMDB_API_KEY", "").strip()
    if key.startswith(("https://", "http://", "apikey=")):
        key = parse_qs(key.partition("?")[2] if "?" in key else key).get("apikey", [""])[0]
    second = os.getenv("TMDB_API_KEY", "").strip()
    if not second:
        print("::warning::TMDB_API_KEY missing. Alternative previews unavailable.")
    changed = False
    count = 0
    for movie in targets:
        current = movie.get("poster")
        missing = not current or current == "N/A"
        poster = None
        if missing and key:
            try:
                poster = lookup(movie, key)
            except LookupFailed as error:
                print(f"::warning::{error}")
                key = ""
        if second:
            try:
                fallback, options = candidates(movie, second)
                if options and options != movie.get("poster_options"):
                    movie["poster_options"] = options
                    changed = True
                poster = poster or fallback
            except LookupFailed as error:
                print(f"::warning::{error}")
                second = ""
        if missing and poster:
            movie["poster"] = poster
            count += 1
            changed = True
        elif missing and not (key or second):
            print("::warning::No poster provider available.")
            return 0 if latest else 1
    if changed:
        save(path, movies)
    print(f"Added {count} posters.")
    return 0


def save(path, movies):
    path.write_text(json.dumps(movies, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--latest", action="store_true")
    args = parser.parse_args()
    path = Path("data/movies.json")
    request = os.getenv("POSTER_CHANGE", "").strip()
    if request:
        movies = json.loads(path.read_text(encoding="utf-8"))
        change(movies, json.loads(request))
        save(path, movies)
    else:
        sys.exit(fill(path, args.latest))
