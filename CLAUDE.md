# CLAUDE.md

Notes for Claude Code (and other coding agents) working in this repository.
Read [CONTRIBUTING.md](CONTRIBUTING.md) first; everything there applies.

## Project

jellyfin-livestream-proxy gives Jellyfin an M3U tuner and an XMLTV guide for a
list of Twitch channels and plays them through streamlink. It polls the
Twitch Helix API for the live status and starts the Jellyfin task "Refresh
Guide" when it changes. License: AGPL-3.0-or-later (GPL-3.0 before 1.0).
Profile: docker-service (JamDevLab playbook, `~/workspace/01-opensource-playbook`).

## Layout

- `src/jellyfin_livestream_proxy/`: the package.
  - `__main__.py`: command line (`run`, `health`, `check`), logging, signals.
  - `config.py`: settings from environment variables (`JLP_*`, Twitch and
    Jellyfin variables, `*_FILE` for secrets, old 0.x names).
  - `channels.py`: channel name check and the `channels.txt` store.
  - `fetch.py`: JSON over urllib; the transport is replaceable in tests.
  - `twitch.py`: Helix client (app access token, streams, users).
  - `jellyfin.py`: finds and starts the RefreshGuide task.
  - `monitor.py`: poll loop, thread-safe state, `Snapshot` for readers. Channel
    info and box art are extras: their errors only log, the live status stays.
  - `guide.py`: M3U playlist and XMLTV guide (pure functions); `GENRES` maps
    Twitch categories to Jellyfin's default category names.
  - `streaming.py`: one streamlink process per viewer, `--stdout` to the response.
  - `web.py`: standard library HTTP server, routes, web page HTML, the CSS
    (colour tokens in `:root` of `CSS`, the only place for design values),
    the web app manifest and the service worker.
  - `i18n.py`: all web page texts in English and German (same keys in both).
  - `assets/`: `favicon.svg` (icon source, also in the README) and the PNG
    icons made from it by `tools/make-icons.mjs`.
- `tests/`: unittest; `tests/support.py` fakes the Twitch and Jellyfin APIs.
- `.github/workflows/`: `ci.yml` (tests on Python 3.11 and 3.14, ruff, Docker
  smoke test with the compose hardening), `docker.yml` and `release.yml` on
  `v*` tags, both run `ci.yml` first.
- `tools/`: `demo_server.py` (made-up data for public channels such as
  `nasa`), `make-screenshots.mjs`, `make-social.mjs` (playbook copy plus the
  option `nameBesideIcon`; edit only its CONFIG block), `make-icons.mjs`, `release-notes.sh`. The `.mjs` scripts
  drive headless Chrome over CDP (`tools/cdp.mjs`), no npm packages.
- `docs/`: `CONFIGURATION.md`/`.de.md` (settings, troubleshooting),
  screenshots per language, social preview.

## Commands

```sh
PYTHONPATH=src python3 -m unittest discover -s tests
PYTHONPATH=src python3 -m jellyfin_livestream_proxy check
PYTHONPATH=src JLP_VERBOSE=1 python3 -m jellyfin_livestream_proxy
.venv/bin/ruff check .                     # pip install -r requirements-dev.txt
node tools/make-screenshots.mjs && node tools/make-social.mjs   # after UI changes
```

Run the whole suite before you call a change done.

## Rules

- Standard library plus streamlink only. Do not add other dependencies.
- Tests never touch the network, Twitch, Jellyfin or a real streamlink, and
  never bind the real port 5000; use port 0, the fakes and a small Python
  script in place of streamlink.
- Every channel name goes through `channels.normalize` before it reaches a
  URL, the playlist, the guide or a command line.
- No passwords, tokens, client secrets or API keys in any file or log line.
- Keep the URLs of 0.x working (`/m3u`, `/xmltv`, `/proxy/<name>`,
  `timestream`) and the old variable names `CLIENT_ID`, `CLIENT_SECRET`.
- The project must not grow features that record, store or publicly
  rebroadcast streams.
- Code, comments, commit messages and docs in English, plus the German
  `README.de.md`. Small commits with clear messages. No AI `Co-Authored-By`
  trailers; the README credits the AI help instead.
- Core logic changes need a test.
- Web page texts go into `i18n.py` in both languages. Playlist, guide and
  plain-text answers stay English (Jellyfin and the tests read them).
- `/manifest.webmanifest`, `/sw.js`, `/offline.html` and the icons are served
  without the web password (they hold no secrets; browsers fetch the manifest
  without credentials). The service worker must never handle streams,
  playlist, guide or POSTs; it only answers failed page loads offline.
- Example channel names: `nasa`, `twitchgaming`, `twitch` (real, official
  channels). Titles and numbers in demos are made up.

## Docs

- When behaviour changes, update `README.md` and `README.de.md` (and
  `docs/CONFIGURATION*.md`) together in the same commit.
- Add an entry under `## [Unreleased]` in `CHANGELOG.md` and `CHANGELOG.de.md`.
- The compose block in both READMEs is a copy of `docker-compose.yml`.
- Style: plain sentences, no em or en dashes, no bold labels at the start of
  list items, no "not X but Y" phrasing.

## Releases

- Work happens on `next`; `main` gets it through a pull request.
- A `v*` tag publishes the Docker image `ghcr.io/jamdevlab/jellyfin-livestream-proxy`
  (tags VERSION, MAJOR.MINOR, MAJOR, latest) and creates the GitHub release
  from the changelog. Every push to `main` publishes the tag `edge`. The tag must match `__version__` in
  `src/jellyfin_livestream_proxy/__init__.py`.
- Version examples also appear in the READMEs, `docker-compose.yml` and the
  bug report template.
- Pushing, merging, tagging and releasing need the maintainer's explicit go.

## Status

- 1.0.0 is a rewrite of the 0.x Flask version. It passes the unit tests and
  a local run with a fake streamlink; it still needs a test with a real
  Jellyfin and real Twitch channels before the release.

## Exceptions to the playbook

- No release files and no `SHA256SUMS.txt`: the product is the Docker image,
  which carries SBOM and provenance instead.
- No `pyproject.toml` version: the version lives in `__init__.py`
  (`__version__`); `pyproject.toml` only configures ruff.
- Feature lists without bold keywords (house style of this repo, see Docs).
- Renamed from jellyfin-twitch-proxy before 1.0 (Twitch asks third parties
  not to use its name). Do not bring "Twitch" back into names of the repo,
  image, package or app; describing it ("for Twitch") is fine. The old image
  `ghcr.io/jamdevlab/jellyfin-twitch-proxy` stays frozen at 0.x.
