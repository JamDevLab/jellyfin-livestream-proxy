# Changelog

**English** · [Deutsch](CHANGELOG.de.md)

All notable changes are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [1.0.0] - 2026-12-05

A rewrite. The playlist and guide URLs of version 0.x and the old variable
names still work, so Jellyfin needs no new setup.

### Added

- Live status in the channel names (🔴 live, ⚫ offline), stream title, game
  and viewer count in the guide and on the web page.
- New web page with live status, viewers, channel order, a log page and copy
  buttons for the Jellyfin URLs. Channels can be added by name, `@name` or
  twitch.tv link.
- Optional password for the web page (`JTP_WEB_PASSWORD`) and an optional
  token for playlist, guide and streams (`JTP_ACCESS_TOKEN`).
- Settings for quality, extra streamlink options, poll interval, base URL and
  the refresh channel; secrets can come from `*_FILE` files.
- `check` and `health` commands, a Docker healthcheck and an image for amd64
  and arm64, published on version tags.
- Tests, CI, Dependabot (weekly for streamlink), issue templates and German
  documentation.

### Changed

- All streams go through the web port. streamlink writes to the HTTP
  response, so the ports 8888 to 8892 and the redirect are gone, and the
  proxy also works behind a reverse proxy.
- Every viewer gets an own streamlink process, which stops when playback
  stops. Before, processes kept running until the container stopped.
- The Jellyfin guide refresh looks up the "Refresh Guide" task by its key
  and sends the API key in the `Authorization` header in place of the
  legacy `X-Emby-Token` header.
- The channel list is stored in `/data/channels.txt`; mount a volume there.
- The container runs as a non-root user; Python 3.14 base image pinned by
  digest.
- Only the standard library and streamlink are used; Flask, requests,
  python-dotenv and pytz are no longer needed.
- License changed from GPL-3.0 to AGPL-3.0-or-later, like the other
  JamDevLab projects.

### Fixed

- Opening a stream crashed, because the port number was added to a string.
- Current streamlink versions no longer have the option `--twitch-disable-ads`,
  so streamlink refused to start.
- Channel names are checked, so they are safe in URLs, the playlist, the
  guide and the streamlink command line.
- The guide no longer deletes and rewrites a shared file for every request.

[Unreleased]: https://github.com/JamDevLab/jellyfin-twitch-proxy/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/JamDevLab/jellyfin-twitch-proxy/releases/tag/v1.0.0
