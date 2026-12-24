<div align="center">

<img src="src/jellyfin_livestream_proxy/assets/favicon.svg" width="96" alt="jellyfin-livestream-proxy icon">

# jellyfin-livestream-proxy

### Twitch channels as Live TV in Jellyfin

**English** · [Deutsch](README.de.md)

[![Release](https://img.shields.io/github/v/release/JamDevLab/jellyfin-livestream-proxy)](https://github.com/JamDevLab/jellyfin-livestream-proxy/releases)
[![License: AGPL-3.0-or-later](https://img.shields.io/badge/license-AGPL--3.0--or--later-blue)](LICENSE)
[![CI](https://github.com/JamDevLab/jellyfin-livestream-proxy/actions/workflows/ci.yml/badge.svg)](https://github.com/JamDevLab/jellyfin-livestream-proxy/actions/workflows/ci.yml)
[![Docker](https://img.shields.io/badge/docker-ghcr.io-blue)](https://github.com/JamDevLab/jellyfin-livestream-proxy/pkgs/container/jellyfin-livestream-proxy)

</div>

`jellyfin-livestream-proxy` gives Jellyfin an M3U tuner and an XMLTV guide for a
list of Twitch channels. In Jellyfin they show up under Live TV like normal
TV channels. The channel name shows whether the stream is live, the guide
shows the stream title and the game, and Jellyfin refreshes the guide by
itself when a channel goes live or offline. It is meant for people who run
Jellyfin at home and want to watch a few Twitch channels on the TV.

<p align="center">
  <img src="docs/screenshots/en/desktop.png" width="68%" alt="Web page with three channels, two of them live">
  <img src="docs/screenshots/en/phone.png" width="24%" alt="The same page on a phone">
</p>

## Features

- M3U playlist and XMLTV guide for Jellyfin, also usable in other IPTV players.
- Live status in the channel name (🔴 live, ⚫ offline), stream title, category and channel logo.
- Guide with the live preview image, the category picture and, for offline channels, the last title; Twitch categories such as Sports appear in Jellyfin's guide filters.
- Planned streams from the channel's Twitch schedule show up in the guide for the next 7 days.
- Jellyfin refreshes its guide automatically when a channel goes live or offline.
- Web page in English and German to add, sort, import and export channels, with live status, viewers and a log.
- Works on the phone and can be installed as an app (PWA) when it runs behind HTTPS.
- One port for everything; every viewer gets an own streamlink process that stops when playback stops.
- Optional password for the web page and an optional token for playlist, guide and streams.
- Docker image for amd64 and arm64, runs as a non-root user on a read-only file system.

## Privacy

No telemetry and no cloud service. The proxy only talks to the Twitch API, to
the Twitch streams you open and to your own Jellyfin. The web page lets your
browser load the channel logos from Twitch. The channel list stays in
`channels.txt` on your server.

## Quick start

With Docker Compose. The image is published on the GitHub Container Registry
(`ghcr.io/jamdevlab/jellyfin-livestream-proxy`), so you need no clone:

```sh
mkdir jellyfin-livestream-proxy && cd jellyfin-livestream-proxy
mkdir data
curl -fsSLO https://raw.githubusercontent.com/JamDevLab/jellyfin-livestream-proxy/main/docker-compose.yml
# fill in the variables in docker-compose.yml (see below)
docker compose up -d
```

Open `http://<host>:5096`, add your channels (for example `nasa`) and copy the
two URLs into Jellyfin (see [Set up Jellyfin](#set-up-jellyfin)). The
`docker-compose.yml`:

```yaml
# jellyfin-livestream-proxy: Twitch channels as Live TV in Jellyfin.
# Setup:  mkdir data, set the variables below, then: docker compose up -d
# Update: docker compose pull && docker compose up -d     Logs: docker compose logs -f
# Web page: http://<host>:5096 (add channels there).
# To build the image from a clone of the repository: docker-compose.dev.yml.
services:
  jellyfin-livestream-proxy:
    image: ghcr.io/jamdevlab/jellyfin-livestream-proxy:latest   # or :1.3.2 (fixed) or :edge (newest build)
    restart: unless-stopped
    user: "1000:1000"                    # owner of ./data (id -u, id -g)
    # Hardening: no root, no extra rights, read-only file system except /data and /tmp
    cap_drop: [ALL]
    security_opt: ["no-new-privileges:true"]
    read_only: true
    tmpfs: [/tmp]
    ports:
      - "5096:5000"                      # web page, playlist, guide and streams
    environment:
      TZ: Europe/Berlin
      # Twitch app from https://dev.twitch.tv/console (live status, names, logos)
      TWITCH_CLIENT_ID: ""
      TWITCH_CLIENT_SECRET: ""
      # Jellyfin refreshes its guide when a channel goes live or offline
      JELLYFIN_URL: http://192.168.1.10:8096
      JELLYFIN_API_KEY: ""
      # JLP_WEB_PASSWORD: change-me-please   # protects the web page, at least 8 characters
      # JLP_ACCESS_TOKEN: a-long-random-string  # protects playlist, guide and streams
    volumes:
      - ./data:/data
```

Without Docker (needs Python 3.11 or newer):

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
PYTHONPATH=src .venv/bin/python -m jellyfin_livestream_proxy
```

All settings and the troubleshooting tips are in
[docs/CONFIGURATION.md](docs/CONFIGURATION.md).

## Set up Twitch

Live status, titles, names, logos and pictures come from the Twitch API. The
proxy also works without it: the channels play, but the playlist and guide only
show the channel names, Jellyfin's guide is not refreshed automatically and an
offline channel only shows an error when you open it. Details in
[docs/CONFIGURATION.md](docs/CONFIGURATION.md#without-the-twitch-api).

1. Open the [Twitch developer console](https://dev.twitch.tv/console/apps) and log in.
2. Choose Register Your Application. Use any name, `http://localhost` as OAuth
   redirect URL and "Other" as category. The client type is Confidential.
3. Open the application with Manage. Copy the Client ID to `TWITCH_CLIENT_ID`,
   create a secret with New Secret and copy it to `TWITCH_CLIENT_SECRET`.

The proxy only uses an app access token. It never logs in to a Twitch account.

## Set up Jellyfin

1. In Jellyfin, open Dashboard → Live TV → Tuner Devices, add an M3U Tuner and
   paste the M3U URL from the web page (`http://<host>:5096/playlist.m3u`).
2. Under TV Guide Data Providers, add XMLTV and paste the guide URL
   (`http://<host>:5096/guide.xml`). Map the channels if Jellyfin asks.
3. For the automatic guide refresh, create an API key under Dashboard → API
   Keys and set `JELLYFIN_URL` and `JELLYFIN_API_KEY`.
   Jellyfin reads the guide at most once an hour, so a new channel can take
   up to an hour to appear in the guide.
4. Optional: turn on "Allow stream sharing" in the M3U tuner, so several
   devices watching the same channel share one stream from Twitch.

## Use it on the phone

The web page adapts to small screens, so you can manage the channels from the
sofa. To install it as an app, the page must be opened over HTTPS (browsers
allow apps only on secure addresses). Put it behind a reverse proxy with
HTTPS that stays inside your home network, set `JLP_WEB_PASSWORD` and choose
"Install app" or "Add to Home Screen" in the browser. Over plain `http://` the
page works the same; you can still save it as a home screen bookmark.

## Security

The proxy is meant for your home network. Do not make the port reachable from
the internet. If other people can reach it, set `JLP_WEB_PASSWORD` and
`JLP_ACCESS_TOKEN`, so only Jellyfin can use the playlist and the streams.
Both also protect against DNS rebinding, where a web page open in your browser
reaches devices in your home network.
To report a security problem, see [SECURITY.md](SECURITY.md).

## Development

```sh
PYTHONPATH=src python3 -m unittest discover -s tests   # tests, no network needed
python3 -m pip install -r requirements-dev.txt && python3 -m ruff check .
docker compose -f docker-compose.dev.yml up -d --build  # image from this clone
node tools/make-screenshots.mjs && node tools/make-social.mjs  # screenshots, social preview
node tools/make-icons.mjs                               # PNG icons from the SVG
```

The code is in `src/jellyfin_livestream_proxy/`, the web page texts in `i18n.py`.
A release is a tag `vX.Y.Z` that matches `__version__`; GitHub Actions then
runs the tests, publishes the image and creates the release from the
changelog ([CHANGELOG.md](CHANGELOG.md)).

## Contributing

Issues and pull requests are welcome. Please read
[CONTRIBUTING.md](CONTRIBUTING.md) first; contributions are accepted under the
project license (AGPL-3.0-or-later).

## AI assistance

This project was developed with the help of AI tools (Claude by Anthropic).
The maintainer set the requirements, made the design decisions and reviewed
and tested the results. The code is covered by automated tests
(`PYTHONPATH=src python3 -m unittest discover -s tests`) but has not been
independently audited. Review it yourself, or have it reviewed, before using
it with API keys and passwords on a network that others can reach. Please
report bugs as an issue and security vulnerabilities privately (see
[SECURITY.md](SECURITY.md)).

## License

Copyright (C) 2026 JamDevLab

jellyfin-livestream-proxy is licensed under the GNU Affero General Public License
v3.0 or later (AGPL-3.0-or-later), see [LICENSE](LICENSE). Versions before 1.0
were published under GPL-3.0. Third-party components in the Docker image,
such as [streamlink](https://streamlink.github.io/) (BSD-2-Clause), are listed
in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

Twitch is a trademark of Twitch Interactive, Inc. This project is not
affiliated with or endorsed by Twitch or Jellyfin. Before version 1.0 it was
called `jellyfin-twitch-proxy`; it was renamed because Twitch asks other
projects not to use "Twitch" in their name. Twitch is the only supported platform.

The proxy is meant for watching publicly available streams yourself, in your
own home network. It does not record or store streams and does not make them
available to the public. You are responsible for using it in line with the
law and with the terms of service of Twitch. The software comes without any
warranty.
