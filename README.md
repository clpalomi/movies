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

## Automatic posters

Save your activated OMDb key as the repository Actions secret `OMDB_API_KEY`.
Leave the poster override empty in the editor. The add workflow looks up the
new entry by optional IMDb ID or by title and release year. It stores only the
poster URL. A missing key or service outage still lets the movie be saved.

To fill gaps, sign in as clpalomi and choose **Actions → Fill missing posters →
Run workflow** on main. Existing posters are skipped. Check the log for unmatched
titles. Add an IMDb ID for ambiguous or translated titles and rerun. No commit
is made if nothing changes or the backfill fails. Run after pending additions
finish to avoid competing pushes. Visitors load images directly from the image host.

If OMDb rejects the key, follow the activation link in the OMDb email, then
update the repository secret with the key alone. Start a new **Fill missing
posters** run on main. If the request limit is reached, wait for the quota to
reset. Never paste the key into a workflow input, issue, or tracked file.
