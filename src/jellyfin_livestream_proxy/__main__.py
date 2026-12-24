# SPDX-License-Identifier: AGPL-3.0-or-later
"""Command line: ``python -m jellyfin_livestream_proxy [run|health|check]``."""

from __future__ import annotations

import argparse
import logging
import signal
import sys
import threading
import urllib.request

from . import __version__, config as config_mod
from .channels import ChannelStore
from .jellyfin import JellyfinClient
from .monitor import Monitor
from .twitch import TwitchClient
from .web import App, LogBuffer, make_server

log = logging.getLogger("jellyfin_livestream_proxy")


def _setup_logging(verbose: bool) -> LogBuffer:
    buffer = LogBuffer()
    console = logging.StreamHandler(sys.stderr)
    console.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%Y-%m-%d %H:%M:%S"))
    root = logging.getLogger()
    root.handlers[:] = [console, buffer]
    root.setLevel(logging.DEBUG if verbose else logging.INFO)
    return buffer


def run(cfg: config_mod.Config) -> int:
    logs = _setup_logging(cfg.verbose)
    store = ChannelStore(cfg.channels_file)
    twitch = TwitchClient(cfg.twitch_client_id, cfg.twitch_client_secret) if cfg.twitch_enabled else None
    jellyfin = JellyfinClient(cfg.jellyfin_url, cfg.jellyfin_api_key) if cfg.jellyfin_enabled else None
    monitor = Monitor(store, twitch, jellyfin, cfg.poll_interval, schedule=cfg.schedule)
    try:
        server = make_server(App(cfg, monitor, logs))
    except OSError as exc:
        log.error("cannot listen on %s:%s: %s", cfg.bind, cfg.port, exc)
        return 1

    log.info("jellyfin-livestream-proxy %s on http://%s:%s, %d channels in %s",
             __version__, cfg.bind, cfg.port, len(store.list()), cfg.channels_file)
    if twitch is None:
        log.warning("TWITCH_CLIENT_ID and TWITCH_CLIENT_SECRET are not set: no live status, names or logos")
    if jellyfin is None:
        log.info("JELLYFIN_URL and JELLYFIN_API_KEY are not set: the guide is not refreshed automatically")
    if cfg.web_password == "":
        log.info("the web page has no password (set JLP_WEB_PASSWORD to add one)")

    def stop(*_):
        monitor.stop()
        threading.Thread(target=server.shutdown, daemon=True).start()

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    monitor.start()
    server.serve_forever()
    server.server_close()
    log.info("stopped")
    return 0


def health(cfg: config_mod.Config) -> int:
    url = f"http://127.0.0.1:{cfg.port}/healthz"
    try:
        with urllib.request.urlopen(url, timeout=5) as response:
            return 0 if response.status == 200 else 1
    except OSError:
        return 1


def check(cfg: config_mod.Config) -> int:
    store = ChannelStore(cfg.channels_file)
    print(f"jellyfin-livestream-proxy {__version__}")
    print(f"web page:      http://{cfg.bind}:{cfg.port}  password: {'yes' if cfg.web_password else 'no'}")
    print(f"channels file: {cfg.channels_file} ({len(store.list())} channels)")
    print(f"Twitch API:    {'set' if cfg.twitch_enabled else 'not set (no live status)'}")
    print(f"Jellyfin:      {cfg.jellyfin_url or 'not set (no automatic guide refresh)'}")
    print(f"access token:  {'set' if cfg.access_token else 'not set (anyone who reaches the port can watch)'}")
    print(f"base URL:      {cfg.base_url or 'from the request'}")
    # names only: a value can be a secret, e.g. --twitch-api-header=Authorization=...
    extra = " ".join(a.split("=", 1)[0] for a in cfg.streamlink_args if a.startswith("-"))
    print(f"quality:       {cfg.quality}  extra streamlink args: {extra or 'none'}")
    print(f"poll interval: {cfg.poll_interval} s")
    print(f"guide picture: {cfg.picture}  planned streams: {'on' if cfg.schedule else 'off'}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="jellyfin-livestream-proxy",
        description="Watch Twitch channels as Live TV in Jellyfin. Settings come from environment "
                    "variables, see the README.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("command", nargs="?", default="run", choices=("run", "health", "check"),
                        help="run the server (default), check that it answers (for Docker), "
                             "or show the settings")
    args = parser.parse_args(argv)
    try:
        cfg = config_mod.load()
    except config_mod.ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return {"run": run, "health": health, "check": check}[args.command](cfg)


if __name__ == "__main__":
    sys.exit(main())
