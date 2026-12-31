# Movies I watched

A static watch log for movies.claudiopalominos.com. The library and blog read
`data/movies.json` directly. Run `python3 -m http.server 8000` from the repository
root for local development. No database, login service or site build is required.

## Log a movie

1. Open `/admin.html` directly. Enter a title, release year and watch date.
   Optional posters can use an HTTPS URL or a file you commit to `posters/`.
   All submitted information, including notes and locations, will be public.
2. Select **Copy movie for GitHub**, then **Open GitHub Actions**.
3. Sign in. Choose **Run workflow** on **main**,
   paste the single JSON object and confirm. Check the run before submitting again.

The unlinked editor is publicly readable. It has no credentials or upload API.
The workflow checks the original actor and the person requesting any rerun.
Protect main and restrict repository write access. Anyone who can change the
workflow or directly commit the catalog can bypass these workflow checks.

The workflow must be on the default branch with Actions enabled. Its temporary
GitHub token needs permission to write contents and push to main. It requests a
Pages rebuild for branch-based Pages sites because bot commits don't trigger
one automatically. Check the run for warnings. Custom deployments may require
a separate publish step. No GitHub credentials belong in the site.

The script rejects duplicate title, year and watch date combinations. A different
date records a rewatch. If another commit wins a concurrent push, rerun the failed
job on the latest main. To edit or delete a movie, edit the array on GitHub.

For protected branches or a local alternative, save the copied object outside
the repository and run `python3 scripts/add_movie.py < /tmp/movie.json` from the
root with Python 3.10+. Review the diff and commit through your usual pull request.

## Future options

- For one-click submissions, have a trusted server authenticate the owner and
  dispatch the same workflow using a narrowly scoped GitHub App. Keep signing
  keys server-side. The existing Cloudflare OMDb worker is independent of saves.
- For several reviewers, start with pull requests and validated author IDs.
  For private histories or independent accounts, separate films from watch
  events and add authenticated per-user access rules in Supabase or another
  backend. Export only public entries into the static catalog.

## Automatic posters and manual changes

Store the activated OMDb key as `OMDB_API_KEY` and the TMDB v3 API key as
`TMDB_API_KEY` in GitHub Actions repository secrets. Both workflows run only
for clpalomi on main. Manual posters take priority, followed by OMDb and then
TMDB. TMDB can also supply alternatives for films that already have a poster.
Uncertain TMDB results stay in the public catalog as preview options only.

1. Run **Fill missing posters** with Change empty to fill gaps and refresh
   cached options. Wait for Pages to rebuild, then open `/admin.html#posters`.
2. Select a film. Turn off Missing only to replace an existing poster.
   Check the title and year on the preview. For a different match, search
   TMDB and paste a public HTTPS image address.
3. For your own file, preview it and follow Upload to GitHub to commit that
   file under `posters/` on main. Use a unique filename with no spaces.
4. Copy the poster change and paste it into Change in **Fill missing posters**.
   Confirm on main. The workflow rejects stale or ambiguous selections.

Only publish images you have permission to use. Remote hosts receive image
requests. This product uses the TMDB API but is not endorsed or certified by TMDB.
