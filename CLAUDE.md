# CLAUDE.md

Notes for Claude Code (and other coding agents) working in this repository.
Read [CONTRIBUTING.md](CONTRIBUTING.md) first; everything there applies.

## Project

jellyfin-twitch-proxy gives Jellyfin an M3U tuner and an XMLTV guide for a
list of Twitch channels and plays them through streamlink. It polls the
Twitch Helix API for the live status and starts the Jellyfin task "Refresh
Guide" when it changes. License: AGPL-3.0-or-later (GPL-3.0 before 1.0).

## Layout

- `src/jellyfin_twitch_proxy/`: the package.
  - `__main__.py`: command line (`run`, `health`, `check`), logging, signals.
  - `config.py`: settings from environment variables (`JTP_*`, Twitch and
    Jellyfin variables, `*_FILE` for secrets, old 0.x names).
  - `channels.py`: channel name check and the `channels.txt` store.
  - `fetch.py`: JSON over urllib; the transport is replaceable in tests.
  - `twitch.py`: Helix client (app access token, streams, users).
  - `jellyfin.py`: finds and starts the RefreshGuide task.
  - `monitor.py`: poll loop, thread-safe state, `Snapshot` for readers.
  - `guide.py`: M3U playlist and XMLTV guide (pure functions).
  - `streaming.py`: one streamlink process per viewer, `--stdout` to the response.
  - `web.py`: standard library HTTP server, routes, web page HTML and CSS.
  - `favicon.svg`: icon, also used in the README.
- `tests/`: unittest; `tests/support.py` fakes the Twitch and Jellyfin APIs.
- `.github/workflows/`: tests (Python 3.11, 3.13, 3.14) and the Docker image.

## Commands

```sh
PYTHONPATH=src python3 -m unittest discover -s tests
PYTHONPATH=src python3 -m jellyfin_twitch_proxy check
PYTHONPATH=src JTP_VERBOSE=1 python3 -m jellyfin_twitch_proxy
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

## Docs

- When behaviour changes, update `README.md` and `README.de.md` together.
- Add an entry under `## [Unreleased]` in `CHANGELOG.md`.
- Style: plain sentences, no em or en dashes, no bold labels at the start of
  list items, no "not X but Y" phrasing.

## Releases

- Work happens on `next`; `main` gets it through a pull request.
- A `v*` tag publishes the Docker image `ghcr.io/jamdevlab/jellyfin-twitch-proxy`
  (tags VERSION, MAJOR.MINOR, latest). The tag must match `__version__` in
  `src/jellyfin_twitch_proxy/__init__.py`.
- Version examples also appear in the READMEs, `docker-compose.yml` and the
  bug report template.
- Pushing, merging, tagging and releasing need the maintainer's explicit go.

## Status

- 1.0.0 is a rewrite of the 0.x Flask version. It passes the unit tests and
  a local run with a fake streamlink; it still needs a test with a real
  Jellyfin and real Twitch channels before the release.
