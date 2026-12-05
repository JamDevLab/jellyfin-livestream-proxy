# SPDX-License-Identifier: AGPL-3.0-or-later
"""Runs the web page with made-up demo data for the screenshots. No network access.

Usage: PYTHONPATH=src python3 tools/demo_server.py PORT
The channel names are real public Twitch channels; titles, games, viewer
numbers and the round logos are invented.
"""

import logging
import sys
import tempfile
from pathlib import Path
from urllib.parse import quote

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tests"))

from support import FakeTransport, channel_info, stream_info, twitch_transport  # noqa: E402  (test fakes, after the path change)

from jellyfin_livestream_proxy.channels import ChannelStore  # noqa: E402
from jellyfin_livestream_proxy.config import Config  # noqa: E402
from jellyfin_livestream_proxy.jellyfin import JellyfinClient  # noqa: E402
from jellyfin_livestream_proxy.monitor import Monitor  # noqa: E402
from jellyfin_livestream_proxy.twitch import TwitchClient  # noqa: E402
from jellyfin_livestream_proxy.web import App, LogBuffer, make_server  # noqa: E402

LIVE = {
    "nasa": stream_info("Space station live: views of Earth", "Science & Technology", viewers=4210),
    "twitch": stream_info("Community meetup and Q&A", "Just Chatting", viewers=1385),
}
LAST = {"twitchgaming": channel_info("Weekly game showcase", "Games + Demos")}
USERS = {"nasa": ("NASA", "#0b3d91"), "twitchgaming": ("TwitchGaming", "#6441a5"), "twitch": ("Twitch", "#9146ff")}


def logo(text: str, color: str) -> str:
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 40 40"><circle cx="20" cy="20" r="20" '
           f'fill="{color}"/><text x="20" y="26" font-family="sans-serif" font-size="16" font-weight="700" '
           f'fill="#fff" text-anchor="middle">{text[0]}</text></svg>')
    return "data:image/svg+xml," + quote(svg)


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 5099
    logs = LogBuffer()
    logging.basicConfig(level=logging.INFO, handlers=[logs])
    store = ChannelStore(Path(tempfile.mkdtemp()) / "channels.txt")
    for name in USERS:
        store.add(name)
    users = {k: {"display_name": n, "profile_image_url": logo(n, c)} for k, (n, c) in USERS.items()}
    twitch = TwitchClient("demo", "demo", twitch_transport(live=LIVE, users=users, channels=LAST))
    jf = FakeTransport()  # a Jellyfin that accepts the guide refresh
    jf.route("GET", "/ScheduledTasks", (200, [{"Key": "RefreshGuide", "Id": "t"}]))
    jf.route("POST", "/ScheduledTasks/Running/t", (204, None))
    monitor = Monitor(store, twitch, JellyfinClient("http://jellyfin:8096", "demo", jf), 60)
    monitor.poll()
    config = Config(twitch_client_id="demo", twitch_client_secret="demo", base_url="http://192.168.1.20:5096",
                    jellyfin_url="http://jellyfin:8096", jellyfin_api_key="demo")
    logging.getLogger("jellyfin_livestream_proxy").info("demo server started with %d channels", len(USERS))
    make_server(App(config, monitor, logs), "127.0.0.1", port).serve_forever()


if __name__ == "__main__":
    main()
