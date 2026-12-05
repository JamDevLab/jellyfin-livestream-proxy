# Contributing

## Development

- Python >= 3.11, standard library only, plus streamlink (`requirements.txt`).
  Please do not add further dependencies.
- Run the tests before every commit:

  ```sh
  PYTHONPATH=src python3 -m unittest discover -s tests
  ```

  The tests need no network, no Twitch account and no streamlink; they use
  fakes for the Twitch and Jellyfin APIs and a small script in place of
  streamlink.
- Run it locally with `PYTHONPATH=src python3 -m jellyfin_twitch_proxy` and
  open http://127.0.0.1:5000.
- Code, comments, commit messages and issues are in English. The docs have an
  English and a German version; keep both in sync.
- Keep commits small, with a clear message each.
- Core logic changes need a test.
- Add an entry under `## [Unreleased]` in `CHANGELOG.md`.

## Reporting a problem

Open an issue with the version, how you run it and the log output (the Log
page or `docker compose logs`). Never paste the Twitch client secret, the
Jellyfin API key, the web password or the access token.
