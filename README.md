<p align="center">
  <img src="src/jellyfin_twitch_proxy/favicon.svg" width="96" alt="jellyfin-twitch-proxy icon">
</p>

<h1 align="center">jellyfin-twitch-proxy</h1>

<p align="center">Watch the Twitch channels you follow as Live TV in Jellyfin, with live status and a TV guide.</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-AGPL--3.0-5B3FA0" alt="License: AGPL-3.0"></a>
  <img src="https://img.shields.io/badge/python-3.11%2B-5B3FA0" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/dependencies-streamlink-5B3FA0" alt="dependencies: streamlink">
  <img src="https://img.shields.io/badge/docker-ready-2496ED" alt="Docker">
</p>

<p align="center">English | <a href="README.de.md">Deutsch</a></p>

`jellyfin-twitch-proxy` gives Jellyfin an M3U tuner and an XMLTV guide for a
list of Twitch channels. In Jellyfin they show up under Live TV like normal
TV channels. The channel name shows whether the stream is live, the guide
shows the stream title and the game, and Jellyfin refreshes the guide by
itself when a channel goes live or offline. Playback uses
[streamlink](https://streamlink.github.io/), and all streams go through one
port.

## Features

- M3U playlist and XMLTV guide for Jellyfin (also usable in other IPTV players)
- Live status in the channel name (🔴 live, ⚫ offline), stream title, game and channel logo
- Jellyfin refreshes its guide automatically when a channel goes live or offline
- Web page to add, remove and sort channels, with live status, viewers and a log
- One port for everything; every viewer gets an own streamlink process that stops when playback stops
- Optional password for the web page and an optional token for playlist, guide and streams
- Docker image for amd64 and arm64, runs as a non-root user
- Python 3.11+, standard library plus streamlink

## Quick start

With Docker Compose. The image is published on the GitHub Container Registry
(`ghcr.io/jamdevlab/jellyfin-twitch-proxy`), so you need no clone:

```sh
mkdir jellyfin-twitch-proxy && cd jellyfin-twitch-proxy
mkdir data
curl -fsSLO https://raw.githubusercontent.com/JamDevLab/jellyfin-twitch-proxy/main/docker-compose.yml
# fill in the variables in docker-compose.yml (see below)
docker compose up -d
```

Open `http://<host>:5096`, add your channels and copy the two URLs into
Jellyfin (see [Set up Jellyfin](#set-up-jellyfin)). To update, run
`docker compose pull && docker compose up -d`.

The `docker-compose.yml` looks like this:

```yaml
services:
  jellyfin-twitch-proxy:
    image: ghcr.io/jamdevlab/jellyfin-twitch-proxy:latest   # or a fixed version, e.g. :1.0.0
    restart: unless-stopped
    user: "1000:1000"                    # owner of ./data (id -u, id -g)
    ports:
      - "5096:5000"                      # web page, playlist, guide and streams
    environment:
      TZ: Europe/Berlin
      TWITCH_CLIENT_ID: ""
      TWITCH_CLIENT_SECRET: ""
      JELLYFIN_URL: http://192.168.1.10:8096
      JELLYFIN_API_KEY: ""
      # JTP_WEB_PASSWORD: change-me-please
      # JTP_ACCESS_TOKEN: a-long-random-string
    volumes:
      - ./data:/data
```

Without Docker (needs Python 3.11 or newer):

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
PYTHONPATH=src .venv/bin/python -m jellyfin_twitch_proxy
```

## Set up Twitch

The live status, the stream titles, the names and the logos come from the
Twitch API. Without it the channels still play, but they show no status.

1. Open the [Twitch developer console](https://dev.twitch.tv/console/apps)
   and log in.
2. Choose Register Your Application. Use any name, `http://localhost` as
   OAuth redirect URL and "Other" as category. The client type is
   Confidential.
3. Open the application with Manage. Copy the Client ID to
   `TWITCH_CLIENT_ID`, create a secret with New Secret and copy it to
   `TWITCH_CLIENT_SECRET`.

The proxy only uses an app access token. It never logs in to a Twitch
account.

## Set up Jellyfin

1. In Jellyfin, open Dashboard → Live TV → Tuner Devices, add an M3U Tuner
   and paste the M3U URL from the web page
   (`http://<host>:5096/playlist.m3u`).
2. Under TV Guide Data Providers, add XMLTV and paste the guide URL
   (`http://<host>:5096/guide.xml`). Map the channels if Jellyfin asks.
3. For the automatic guide refresh, create an API key under Dashboard → API
   Keys and set `JELLYFIN_URL` and `JELLYFIN_API_KEY`.

After a change of the channel list or the live status the proxy starts the
Jellyfin task "Refresh Guide". Jellyfin then reads the playlist and the guide
again.

## Settings

All settings are environment variables. Secrets can also be read from a file
with the suffix `_FILE`, for example `TWITCH_CLIENT_SECRET_FILE=/run/secrets/twitch`.
`python -m jellyfin_twitch_proxy check` shows the active settings without
secrets.

| Variable | Default | Meaning |
|----------|---------|---------|
| `TWITCH_CLIENT_ID`, `TWITCH_CLIENT_SECRET` | empty | Twitch application for live status, titles, names and logos. The names `CLIENT_ID` and `CLIENT_SECRET` of version 0.x still work. |
| `JELLYFIN_URL`, `JELLYFIN_API_KEY` | empty | Jellyfin address and API key for the automatic guide refresh. |
| `JTP_WEB_PASSWORD` | empty | Password for the web page (HTTP basic auth, any user name, at least 8 characters). |
| `JTP_ACCESS_TOKEN` | empty | When set, the playlist, the guide and the streams need `?token=...`. The URLs on the web page contain it. At least 16 letters, digits, `-` or `_`. |
| `JTP_BASE_URL` | from the request | Address that Jellyfin uses for the streams, for example behind a reverse proxy: `https://twitch.example.lan`. |
| `JTP_POLL_INTERVAL` | `120` | Seconds between two checks of the live status (30 to 3600). |
| `JTP_QUALITY` | `best` | streamlink quality, for example `720p60,720p,best`. |
| `JTP_STREAMLINK_ARGS` | empty | Extra streamlink options, for example `--twitch-low-latency`. |
| `JTP_STATUS_IN_NAME` | `1` | Show 🔴 or ⚫ in front of the channel name. |
| `JTP_REFRESH_CHANNEL` | `0` | Add a channel "Refresh guide" that starts the guide refresh when you open it. |
| `JTP_PORT`, `JTP_BIND` | `5000`, `0.0.0.0` | Port and address of the web server. |
| `JTP_DATA` | `data` (`/data` in Docker) | Folder for `channels.txt`. |
| `JTP_VERBOSE` | `0` | More log output. |
| `TZ` | UTC | Time zone for the times on the web page. |

The channel list is the file `channels.txt` in the data folder, one Twitch
name per line. The web page edits it, and you can also edit it by hand while
the proxy is stopped.

## Security

The proxy is meant for your home network. Do not make the port reachable from
the internet. If other people can reach it, set `JTP_WEB_PASSWORD` and
`JTP_ACCESS_TOKEN`, so only Jellyfin can use the playlist and the streams.
To report a security problem, see [SECURITY.md](SECURITY.md).

## Troubleshooting

- A channel does not play: open the Log page. "No playable streams found"
  means the channel is offline. Other streamlink errors usually go away with
  a newer streamlink version, so update the image.
- The channel names show no status: the Twitch variables are missing or
  wrong; the web page shows the error from Twitch.
- Jellyfin shows an old status: check the Jellyfin card on the web page, or
  use the button "Refresh Jellyfin guide now". Jellyfin may need a few
  seconds to finish the task.
- Updating from version 0.x: the playlist and guide URLs (`/m3u`,
  `/xmltv`) and the old variable names still work. The streams now use the
  web port only, so the ports 8888 to 8892 can go. Mount a folder on `/data`
  and add your channels again, the old image kept them inside the container.

## Contributing

Run the tests with:

```sh
PYTHONPATH=src python3 -m unittest discover -s tests
```

More in [CONTRIBUTING.md](CONTRIBUTING.md).

## Developed with AI

Version 1.0 was rewritten with the help of an AI coding assistant (Claude by
Anthropic). The assistant wrote most of the code, tests and documentation.
The maintainer directed the work and made the design decisions.

## License

jellyfin-twitch-proxy is licensed under AGPL-3.0-or-later, see
[LICENSE](LICENSE). Versions before 1.0 were published under GPL-3.0.
[streamlink](https://streamlink.github.io/) is licensed under the BSD
2-Clause license and is installed in the Docker image.

### Legal note

This project is not affiliated with, endorsed or sponsored by Twitch or
Jellyfin. Twitch is a trademark of Twitch Interactive, Inc. The name is
used only to describe what the software works with.

The proxy is meant for watching publicly available streams yourself, in your
own home network. It does not record or store streams and does not make them
available to the public. You are responsible for using it in line with the
law and with the terms of service of Twitch. The software comes without any
warranty.
