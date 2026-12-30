# SPDX-License-Identifier: AGPL-3.0-or-later
"""Texts of the web page in English and German.

Only the HTML pages are translated. Playlist, guide and plain-text answers
stay English, because Jellyfin and scripts read them.
"""

from __future__ import annotations

LANGS = ("en", "de")

TEXTS: dict[str, dict[str, str]] = {
    "en": {
        "tab.channels": "Channels",
        "tab.log": "Log",
        "switch": "Deutsch",
        "msg.added": "Added {c}.",
        "msg.removed": "Removed {c}.",
        "msg.invalid": "That is not a Twitch channel name. Use the name from the channel URL, "
                       "for example twitch.tv/<b>name</b>.",
        "msg.refreshed": "Jellyfin is refreshing the guide.",
        "msg.refresh-failed": "Jellyfin did not start the guide refresh. See the log.",
        "msg.imported": "Imported {n} new channels.",
        "msg.skipped": "{n} lines were not channel names and were skipped.",
        "never": "never",
        "card.channels": "Channels",
        "card.live": "Live now",
        "card.twitch": "Twitch API",
        "card.jellyfin": "Jellyfin",
        "state.ok": "ok",
        "state.error": "error",
        "state.unset": "not set up",
        "twitch.unset": "Without it there is no live status.",
        "jellyfin.unset": "The guide is not refreshed automatically.",
        "last.check": "last check {t}",
        "last.refresh": "last refresh {t}",
        "next.refresh": "next refresh {t}",
        "pill.live": "live",
        "pill.offline": "offline",
        "pill.unknown": "unknown",
        "viewers": "{n} viewers",
        "watching": "{n} watching here",
        "last": "Last stream: {t}",
        "move.up": "Move {c} up",
        "move.down": "Move {c} down",
        "remove": "Remove {c}",
        "th.channel": "Channel",
        "th.status": "Status",
        "th.now": "Now",
        "th.actions": "Actions",
        "empty": "No channels yet. Add one above.",
        "add.title": "Add a channel",
        "add.label": "Twitch channel",
        "add.placeholder": "Channel name or twitch.tv link",
        "add.button": "Add",
        "jf.hint": "In Jellyfin, add the first URL under Live TV → Tuner Devices (M3U Tuner) and the "
                   "second under TV Guide Data Providers (XMLTV).",
        "jf.token": "The URLs need your access token: append ?token=… yourself. This page shows it only "
                    "when JLP_WEB_PASSWORD is set.",
        "jf.m3u": "M3U tuner URL",
        "jf.xmltv": "XMLTV guide URL",
        "jf.refresh": "Refresh Jellyfin guide now",
        "copy": "Copy",
        "copied": "Copied",
        "io.title": "Import and export",
        "io.hint": "Paste channel names or twitch.tv links, one per line, or pick a text file. "
                   "New channels are added to the end; existing ones stay.",
        "io.label": "Channel list",
        "io.file": "Text file",
        "io.import": "Import",
        "io.export": "Download channel list",
        "log.hint": "Newest first, last {n} lines.",
        "log.empty": "Nothing logged yet.",
        "footer.source": "Source code",
        "offline.title": "Not reachable",
        "offline.text": "The proxy server cannot be reached. Check that it is running and that "
                        "this device is on the same network.",
        "offline.retry": "Try again",
    },
    "de": {
        "tab.channels": "Kanäle",
        "tab.log": "Log",
        "switch": "English",
        "msg.added": "{c} hinzugefügt.",
        "msg.removed": "{c} entfernt.",
        "msg.invalid": "Das ist kein Twitch-Kanalname. Nimm den Namen aus der Kanal-URL, "
                       "zum Beispiel twitch.tv/<b>name</b>.",
        "msg.refreshed": "Jellyfin aktualisiert das Programm.",
        "msg.refresh-failed": "Jellyfin hat die Programm-Aktualisierung nicht gestartet. Siehe Log.",
        "msg.imported": "{n} neue Kanäle importiert.",
        "msg.skipped": "{n} Zeilen waren keine Kanalnamen und wurden übersprungen.",
        "never": "nie",
        "card.channels": "Kanäle",
        "card.live": "Gerade live",
        "card.twitch": "Twitch-API",
        "card.jellyfin": "Jellyfin",
        "state.ok": "ok",
        "state.error": "Fehler",
        "state.unset": "nicht eingerichtet",
        "twitch.unset": "Ohne sie gibt es keinen Live-Status.",
        "jellyfin.unset": "Das Programm wird nicht automatisch aktualisiert.",
        "last.check": "letzte Abfrage {t}",
        "last.refresh": "zuletzt aktualisiert {t}",
        "next.refresh": "nächste Aktualisierung {t}",
        "pill.live": "live",
        "pill.offline": "offline",
        "pill.unknown": "unbekannt",
        "viewers": "{n} Zuschauer",
        "watching": "{n} schauen hier",
        "last": "Letzter Stream: {t}",
        "move.up": "{c} nach oben",
        "move.down": "{c} nach unten",
        "remove": "{c} entfernen",
        "th.channel": "Kanal",
        "th.status": "Status",
        "th.now": "Läuft gerade",
        "th.actions": "Aktionen",
        "empty": "Noch keine Kanäle. Füge oben einen hinzu.",
        "add.title": "Kanal hinzufügen",
        "add.label": "Twitch-Kanal",
        "add.placeholder": "Kanalname oder twitch.tv-Link",
        "add.button": "Hinzufügen",
        "jf.hint": "In Jellyfin die erste URL unter Live-TV → Tuner-Geräte (M3U-Tuner) eintragen und "
                   "die zweite unter TV-Programmdaten-Anbieter (XMLTV).",
        "jf.token": "Die URLs brauchen dein Zugriffstoken: Hänge ?token=… selbst an. Diese Seite zeigt es nur, "
                    "wenn JLP_WEB_PASSWORD gesetzt ist.",
        "jf.m3u": "M3U-Tuner-URL",
        "jf.xmltv": "XMLTV-Programm-URL",
        "jf.refresh": "Jellyfin-Programm jetzt aktualisieren",
        "copy": "Kopieren",
        "copied": "Kopiert",
        "io.title": "Importieren und exportieren",
        "io.hint": "Kanalnamen oder twitch.tv-Links einfügen, einer pro Zeile, oder eine Textdatei "
                   "wählen. Neue Kanäle kommen ans Ende, vorhandene bleiben.",
        "io.label": "Kanalliste",
        "io.file": "Textdatei",
        "io.import": "Importieren",
        "io.export": "Kanalliste herunterladen",
        "log.hint": "Neueste zuerst, letzte {n} Zeilen.",
        "log.empty": "Noch nichts geloggt.",
        "footer.source": "Quellcode",
        "offline.title": "Nicht erreichbar",
        "offline.text": "Der Proxy-Server ist nicht erreichbar. Prüfe, ob er läuft und ob dieses "
                        "Gerät im selben Netz ist.",
        "offline.retry": "Erneut versuchen",
    },
}


def pick(cookie: str | None, accept_language: str | None) -> str:
    """The language for a request: the cookie first, then the browser setting, else English."""
    if cookie in LANGS:
        return cookie
    ranked = []
    for position, part in enumerate((accept_language or "").split(",")):
        tag, _, params = part.strip().partition(";")
        quality = 1.0
        if params.strip().startswith("q="):
            try:
                quality = float(params.strip()[2:])
            except ValueError:
                quality = 0.0
        ranked.append((-quality, position, tag.split("-")[0].strip().lower()))
    for quality, _, lang in sorted(ranked):
        if quality < 0 and lang in LANGS:
            return lang
    return "en"


def t(lang: str, key: str, **values) -> str:
    return TEXTS[lang][key].format(**values) if values else TEXTS[lang][key]


def number(lang: str, value: int) -> str:
    """1,234 in English, 1.234 in German."""
    text = f"{value:,}"
    return text.replace(",", ".") if lang == "de" else text
