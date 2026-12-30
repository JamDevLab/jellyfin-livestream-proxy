# Configuration

**English** · [Deutsch](CONFIGURATION.de.md)

## Settings

All settings are environment variables. Secrets can also be read from a file
with the suffix `_FILE`, for example `TWITCH_CLIENT_SECRET_FILE=/run/secrets/twitch`.
`python -m jellyfin_livestream_proxy check` shows the active settings without
secrets.

| Variable | Default | Meaning |
|----------|---------|---------|
| `TWITCH_CLIENT_ID`, `TWITCH_CLIENT_SECRET` | empty | Twitch application for live status, titles, names and logos. The names `CLIENT_ID` and `CLIENT_SECRET` of version 0.x still work. |
| `JELLYFIN_URL`, `JELLYFIN_API_KEY` | empty | Jellyfin address and API key for the automatic guide refresh. |
| `JLP_WEB_PASSWORD` | empty | Password for the web page (HTTP basic auth, any user name, at least 8 characters). |
| `JLP_ACCESS_TOKEN` | empty | When set, the playlist, the guide and the streams need `?token=...`. The URLs on the web page contain it only when `JLP_WEB_PASSWORD` is set. At least 16 letters, digits, `-` or `_`. |
| `JLP_BASE_URL` | from the request | Address that Jellyfin uses for the streams, for example behind a reverse proxy: `https://twitch.example.lan`. |
| `JLP_POLL_INTERVAL` | `120` | Seconds between two checks of the live status (30 to 3600). |
| `JLP_QUALITY` | `best` | streamlink quality, for example `720p60,720p,best`. |
| `JLP_STREAMLINK_ARGS` | empty | Extra streamlink options, for example `--twitch-low-latency`. |
| `JLP_STATUS_IN_NAME` | `1` | Show 🔴 or ⚫ in front of the channel name. |
| `JLP_REFRESH_CHANNEL` | `0` | Add a channel "Refresh guide" that starts the guide refresh when you open it. |
| `JLP_PICTURE` | `preview` | Programme picture in the guide: `preview` (live preview, else the category picture), `category` (always the category picture), `logo` (channel logo) or `none`. |
| `JLP_SCHEDULE` | `1` | Read the planned streams from the Twitch schedule of each channel and show them in the guide. `0` turns it off and saves one Twitch request per channel and hour. |
| `JLP_PORT`, `JLP_BIND` | `5000`, `0.0.0.0` | Port and address of the web server. |
| `JLP_DATA` | `data` (`/data` in Docker) | Folder for `channels.txt`. |
| `JLP_VERBOSE` | `0` | More log output. |
| `TZ` | UTC | Time zone for the times on the web page. |

The channel list is the file `channels.txt` in the data folder, one Twitch
name per line. The web page edits it, and you can also edit it by hand while
the proxy is stopped.

## Without the Twitch API

Leave `TWITCH_CLIENT_ID` and `TWITCH_CLIENT_SECRET` empty and the proxy still
serves the playlist, the guide and the streams. What is missing then:

- live status in the channel names and on the web page (shown as unknown)
- stream titles, categories, viewer numbers, channel logos and display names
- the live preview, the category pictures, the last title of offline channels and the planned streams
- the automatic guide refresh in Jellyfin, since the proxy notices no change
- the offline check: an offline channel starts streamlink, which then reports
  "No playable streams found"

The guide then shows the channel name as the programme.

## Guide categories

Every programme gets its Twitch category, for example `Just Chatting`. A few
categories also get a name from Jellyfin's default lists, so its guide filters
show them: `Sports` and `Fitness & Health` and sports games as Sports,
`Politics` as News, `Science & Technology` and `Travel & Outdoors` as
Documentary. In Jellyfin (Dashboard → Live TV → TV Guide Data Providers →
XMLTV) you can add more Twitch category names to the Sports, News, Kids or
Movie lists.

## Guide refresh

Jellyfin keeps a downloaded XMLTV guide for one hour and uses that copy for
every refresh in between. With `JELLYFIN_URL` and `JELLYFIN_API_KEY` set, the
proxy starts the Jellyfin task "Refresh Guide" when a channel goes live or
offline and when you add or remove a channel, again 65 minutes later so the
change gets past that cache, and every 6 hours in any case. A new channel or a
status change can therefore take up to about an hour to show in the guide,
while the channel list shows it at once. The guide covers the next 12 hours;
the end time of a live programme is that horizon, since Twitch does not know
when a stream ends.

Planned streams come from the Twitch schedule of each channel (Creator
Dashboard → Settings → Stream → Schedule) and are read once an hour. The
guide shows them for the next 7 days with their title and category, and
"Offline" in the gaps. A channel without a schedule only has "Offline". The
web page shows the next planned refresh on the Jellyfin card.

The live preview is the picture Twitch had when Jellyfin last read the guide,
so it is at most about 6 hours old.

## Image tags

| Tag | Meaning |
|-----|---------|
| `latest`, `1`, `1.3`, `1.3.2` | Releases (version tags). |
| `edge` | Newest build of the main branch. It gets streamlink updates first, for example when Twitch changed its player and the last release stopped working, but it is not tested by hand. |

## Troubleshooting

- A channel does not play: open the Log page. "No playable streams found"
  means the channel is offline. Other streamlink errors usually go away with
  a newer streamlink version, so update the image.
- The channel names show no status: the Twitch variables are missing or
  wrong; the web page shows the error from Twitch.
- Jellyfin shows an old status or a new channel has no guide: Jellyfin reads
  the guide at most once an hour (see Guide refresh), so wait for the
  follow-up refresh. Check the Jellyfin card on the web page for errors.
- Updating from version 0.x: the project and the image were renamed from
  `jellyfin-twitch-proxy` to `jellyfin-livestream-proxy`, so change the
  image in your compose file; the old image gets no updates. The playlist and
  guide URLs (`/m3u`, `/xmltv`) and the old variable names still work. The streams now use the
  web port only, so the ports 8888 to 8892 can go. Mount a folder on `/data`
  and add your channels again, the old image kept them inside the container.

The channel list can also be imported and downloaded on the web page (Import and export).
