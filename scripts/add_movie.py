"""Append one watch event from stdin, preserving existing JSON formatting."""
import json
import re
import sys
from datetime import date
from pathlib import Path


def validate(movie):
    if not isinstance(movie, dict):
        raise ValueError("Expected one movie object")
    allowed = {"imdb_id", "title", "year", "watched_date", "director", "genres", "tags",
               "rating", "poster", "location", "notes", "blog"}
    if movie.keys() - allowed:
        raise ValueError("Unexpected movie fields")
    for key in ("title", "watched_date", "poster", "location", "notes"):
        if key in movie and not isinstance(movie[key], str):
            raise ValueError(f"Expected text for {key}")
    if not movie.get("title", "").strip():
        raise ValueError("Missing title")
    if type(movie.get("year")) is not int or not 1870 <= movie["year"] <= 9999:
        raise ValueError("Invalid release year")
    watched = movie.get("watched_date", "")
    if date.fromisoformat(watched).isoformat() != watched:
        raise ValueError("Use YYYY-MM-DD")
    for key in ("director", "genres", "tags"):
        items = movie.get(key, [])
        if not isinstance(items, list) or not all(isinstance(i, str) for i in items):
            raise ValueError(f"Expected a list of strings for {key}")
    rating = movie.get("rating", 0)
    if type(rating) not in (int, float) or not 0 <= rating <= 10:
        raise ValueError("Invalid rating")
    if "imdb_id" in movie and not re.fullmatch(r"tt[0-9]{7,10}", str(movie["imdb_id"])):
        raise ValueError("Expected IMDb ID such as tt13238346")
    if "poster" in movie and not movie["poster"].startswith(("https://", "posters/")):
        raise ValueError("Expected HTTPS or a posters/ path")
    if "blog" in movie and movie["blog"] != {"enabled": True, "body": movie.get("notes", "")}:
        raise ValueError("Expected a blog based on notes")


def key(movie):
    return movie["title"].strip().casefold(), movie.get("year"), movie.get("watched_date")


if __name__ == "__main__":
    movie = json.load(sys.stdin)
    validate(movie)
    path = Path("data/movies.json")
    source = path.read_text(encoding="utf-8")
    movies = json.loads(source)
    if not isinstance(movies, list):
        raise ValueError("Expected a movie array")
    if any(key(existing) == key(movie) for existing in movies):
        raise ValueError("Already logged this title and year on that date")
    prefix = source.rstrip()[:-1].rstrip()
    entry = json.dumps(movie, indent=2, ensure_ascii=False).replace("\n", "\n  ")
    result = prefix + ("," if movies else "") + "\n  " + entry + "\n]\n"
    json.loads(result)
    path.write_text(result, encoding="utf-8")
