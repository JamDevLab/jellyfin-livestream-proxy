# SPDX-License-Identifier: AGPL-3.0-or-later
"""Start the "Refresh Guide" task in Jellyfin, so it reads the playlist and guide again."""

from __future__ import annotations

import logging
import urllib.parse

from .fetch import HttpError, Transport, urllib_transport

log = logging.getLogger(__name__)

TASK_KEY = "RefreshGuide"


class JellyfinClient:
    def __init__(self, url: str, api_key: str, transport: Transport = urllib_transport):
        self._url = url.rstrip("/")
        self._api_key = api_key
        self._transport = transport
        self._task_id = ""

    def _headers(self) -> dict:
        # The Authorization header is the current way to send an API key;
        # X-Emby-Token is the legacy one.
        quoted = self._api_key.replace('"', "")
        return {"Authorization": f'MediaBrowser Client="jellyfin-livestream-proxy", Token="{quoted}"'}

    def _find_task(self) -> str:
        status, data = self._transport(
            "GET", f"{self._url}/ScheduledTasks?isHidden=false", self._headers(), None)
        if status in (401, 403):
            raise HttpError(status, "Jellyfin rejected the API key")
        if status != 200 or not isinstance(data, list):
            raise HttpError(status, "Jellyfin: cannot list the scheduled tasks")
        for task in data:
            if isinstance(task, dict) and task.get("Key") == TASK_KEY and task.get("Id"):
                return str(task["Id"])
        raise HttpError(404, f"Jellyfin: no scheduled task with the key {TASK_KEY}")

    def refresh_guide(self) -> None:
        """Start the guide refresh. Raises HttpError when Jellyfin says no."""
        for attempt in (1, 2):
            if not self._task_id:
                self._task_id = self._find_task()
            task = urllib.parse.quote(self._task_id, safe="")
            status, _ = self._transport(
                "POST", f"{self._url}/ScheduledTasks/Running/{task}", self._headers(), b"")
            if status in (200, 204):
                log.info("Jellyfin: guide refresh started")
                return
            if status == 404 and attempt == 1:
                self._task_id = ""  # the id changed, look it up again
                continue
            if status in (401, 403):
                raise HttpError(status, "Jellyfin rejected the API key")
            raise HttpError(status, "Jellyfin: could not start the guide refresh")
