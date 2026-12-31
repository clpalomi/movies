import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import posters


@patch.dict(os.environ, {"OMDB_API_KEY": "test"})
class PosterTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "movies.json"
        self.movies = [{"title": "Keep", "poster": "posters/manual.jpg"},
                       {"title": "A", "imdb_id": "tt1234567", "rating": 8},
                       {"title": "B & C", "year": 2024, "notes": "Keep me"}]
        self.path.write_text(json.dumps(self.movies))
        self.url = "https://m.media-amazon.com/images/M/test.jpg"

    def response(self):
        return io.BytesIO(json.dumps(dict(Response="True", Year="2024",
                                          imdbID="tt1234567", Poster=self.url)).encode())

    @patch("posters.urlopen")
    def test_backfill(self, fetch):
        fetch.side_effect = [self.response(), self.response()]
        self.assertEqual(posters.fill(self.path), 0)
        queries = [parse_qs(urlsplit(c.args[0]).query) for c in fetch.call_args_list]
        self.assertEqual(queries[0]["i"], ["tt1234567"])
        self.assertEqual(queries[1]["t"], ["B & C"])
        self.assertEqual(queries[1]["y"], ["2024"])
        for movie in self.movies[1:]:
            movie["poster"] = self.url
        self.assertEqual(json.loads(self.path.read_text()), self.movies)
        self.assertEqual(posters.fill(self.path), 0)
        self.assertEqual(fetch.call_count, 2)

    @patch("posters.urlopen")
    def test_latest(self, fetch):
        fetch.return_value = self.response()
        self.assertEqual(posters.fill(self.path, latest=True), 0)
        self.movies[-1]["poster"] = self.url
        self.assertEqual(json.loads(self.path.read_text()), self.movies)

    @patch("posters.urlopen")
    def test_failure(self, fetch):
        fetch.side_effect = [self.response(), TimeoutError(), TimeoutError()]
        self.assertEqual(posters.fill(self.path), 1)
        self.assertEqual(posters.fill(self.path, latest=True), 0)
        self.assertEqual(json.loads(self.path.read_text()), self.movies)

    @patch("posters.urlopen")
    def test_unavailable(self, fetch):
        fetch.side_effect = [io.BytesIO(b'{"Response":"False","Error":"Movie not found!"}'),
                             io.BytesIO(b'{"Response":"True","Year":"2024","Poster":"N/A"}')]
        self.assertEqual(posters.fill(self.path), 0)
        self.assertEqual(json.loads(self.path.read_text()), self.movies)

    @patch("posters.urlopen")
    def test_http_errors(self, fetch):
        from urllib.error import HTTPError
        for reason, message in [("Invalid API key!", "Activate"), ("Request limit reached!", "quota")]:
            body = io.BytesIO(json.dumps({"Error": reason}).encode())
            fetch.side_effect = HTTPError("https://example.org/?apikey=private", 401, "", {}, body)
            with self.assertRaisesRegex(posters.LookupFailed, message) as caught:
                posters.lookup(self.movies[1], "private")
            self.assertNotIn("private", str(caught.exception))

    @patch.dict(os.environ, {"OMDB_API_KEY": " https://www.omdbapi.com/?apikey=sample\n"})
    @patch("posters.urlopen")
    def test_example_url(self, fetch):
        fetch.return_value = self.response()
        self.assertEqual(posters.fill(self.path, latest=True), 0)
        self.assertEqual(parse_qs(urlsplit(fetch.call_args.args[0]).query)["apikey"], ["sample"])

    @patch.dict(os.environ, {"TMDB_API_KEY": "sample"})
    @patch("posters.lookup", side_effect=posters.LookupFailed("OMDb offline"))
    @patch("posters.tmdb")
    def test_fallback(self, api, lookup):
        row = {"id": 1, "title": "B & C", "release_date": "2024-01-01", "poster_path": "/one.jpg"}
        api.side_effect = [{"results": [row]}, {"posters": [{"file_path": "/two.jpg"}]}]
        self.assertEqual(posters.fill(self.path, latest=True), 0)
        movie = json.loads(self.path.read_text())[-1]
        self.assertTrue(movie["poster"].endswith("/one.jpg"))
        self.assertEqual(len(movie["poster_options"]), 2)

    @patch("posters.tmdb")
    def test_uncertain_match(self, api):
        api.return_value = {"results": [{"title": "B", "poster_path": "/one.jpg"}]}
        auto, options = posters.candidates({"title": "B"}, "test")
        self.assertIsNone(auto)
        self.assertEqual(len(options), 1)

    def test_change(self):
        request = dict(self.movies[0], replacement=self.url)
        posters.change(self.movies, request)
        self.assertEqual(self.movies[0]["poster"], self.url)
        with self.assertRaises(ValueError):
            posters.change(self.movies, request)
