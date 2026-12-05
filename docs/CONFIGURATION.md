# Configuration

**English** · [Deutsch](CONFIGURATION.de.md)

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

## Image tags

| Tag | Meaning |
|-----|---------|
| `latest`, `1`, `1.0`, `1.0.0` | Releases, tested by hand before they are published. |
| `edge` | Newest build of the main branch. It gets streamlink updates first, for example when Twitch changed its player and the last release stopped working, but it is not tested by hand. |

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

The channel list can also be imported and downloaded on the web page (Import and export).
