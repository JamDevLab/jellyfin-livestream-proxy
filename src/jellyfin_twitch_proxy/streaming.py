# SPDX-License-Identifier: AGPL-3.0-or-later
"""Runs streamlink for one viewer and hands the MPEG-TS data to the caller.

Every viewer gets an own streamlink process that writes to its stdout; the
web server copies that to the HTTP response. When the viewer stops, the
process is stopped too. So all streams go through the one web port.
"""

from __future__ import annotations

import logging
import subprocess
import sys
import threading
from typing import Iterator, Sequence

log = logging.getLogger(__name__)

CHUNK = 64 * 1024


def command(login: str, quality: str, extra: Sequence[str]) -> list[str]:
    return [sys.executable, "-m", "streamlink", "--stdout", "--loglevel", "warning",
            *extra, f"https://www.twitch.tv/{login}", quality]


class StreamError(Exception):
    """streamlink ended before it sent any data (offline channel, network error)."""


def _log_stderr(login: str, pipe, lines: list[str]) -> None:
    for raw in iter(pipe.readline, b""):
        text = raw.decode("utf-8", "replace").rstrip()
        if text:
            lines.append(text)
            del lines[:-20]
            log.info("streamlink %s: %s", login, text)
    pipe.close()


class StreamProcess:
    """Context manager: ``with StreamProcess(cmd, login) as chunks: ...``."""

    def __init__(self, cmd: list[str], login: str):
        self._cmd = cmd
        self._login = login
        self._proc: subprocess.Popen | None = None
        self._stderr: list[str] = []

    def __enter__(self) -> Iterator[bytes]:
        self._proc = subprocess.Popen(self._cmd, stdin=subprocess.DEVNULL,
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        reader = threading.Thread(target=_log_stderr, name=f"streamlink-{self._login}",
                                  args=(self._login, self._proc.stderr, self._stderr), daemon=True)
        reader.start()
        first = self._proc.stdout.read1(CHUNK)
        if not first:
            self._proc.wait(timeout=10)
            reader.join(timeout=2)  # let it log the last error line
            reason = self._stderr[-1] if self._stderr else f"exit code {self._proc.returncode}"
            self._stop()
            raise StreamError(reason)
        return self._chunks(first)

    def _chunks(self, first: bytes) -> Iterator[bytes]:
        yield first
        while True:
            data = self._proc.stdout.read1(CHUNK)
            if not data:
                return
            yield data

    def _stop(self) -> None:
        proc = self._proc
        if proc is None:
            return
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        if proc.stdout:
            proc.stdout.close()

    def __exit__(self, *exc) -> None:
        self._stop()
