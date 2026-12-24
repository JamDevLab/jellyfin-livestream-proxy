<div align="center">

<img src="src/jellyfin_livestream_proxy/assets/favicon.svg" width="96" alt="jellyfin-livestream-proxy Symbol">

# jellyfin-livestream-proxy

### Twitch-Kanäle als Live-TV in Jellyfin

[English](README.md) · **Deutsch**

[![Release](https://img.shields.io/github/v/release/JamDevLab/jellyfin-livestream-proxy)](https://github.com/JamDevLab/jellyfin-livestream-proxy/releases)
[![Lizenz: AGPL-3.0-or-later](https://img.shields.io/badge/license-AGPL--3.0--or--later-blue)](LICENSE)
[![CI](https://github.com/JamDevLab/jellyfin-livestream-proxy/actions/workflows/ci.yml/badge.svg)](https://github.com/JamDevLab/jellyfin-livestream-proxy/actions/workflows/ci.yml)
[![Docker](https://img.shields.io/badge/docker-ghcr.io-blue)](https://github.com/JamDevLab/jellyfin-livestream-proxy/pkgs/container/jellyfin-livestream-proxy)

</div>

`jellyfin-livestream-proxy` stellt Jellyfin einen M3U-Tuner und ein XMLTV-Programm
für eine Liste von Twitch-Kanälen bereit. In Jellyfin erscheinen sie unter
Live-TV wie normale Fernsehsender. Der Kanalname zeigt, ob der Stream live
ist, das Programm zeigt Streamtitel und Spiel, und Jellyfin aktualisiert das
Programm von selbst, wenn ein Kanal live geht oder endet. Gedacht ist es für
alle, die Jellyfin zu Hause betreiben und ein paar Twitch-Kanäle auf dem
Fernseher schauen möchten.

<p align="center">
  <img src="docs/screenshots/de/desktop.png" width="68%" alt="Webseite mit drei Kanälen, zwei davon live">
  <img src="docs/screenshots/de/phone.png" width="24%" alt="Dieselbe Seite auf dem Handy">
</p>

## Funktionen

- M3U-Playlist und XMLTV-Programm für Jellyfin, auch in anderen IPTV-Playern nutzbar.
- Live-Status im Kanalnamen (🔴 live, ⚫ offline), Streamtitel, Kategorie und Kanallogo.
- Programm mit Live-Vorschaubild, Kategorie-Bild und bei offline Kanälen dem letzten Titel; Twitch-Kategorien wie Sport erscheinen in Jellyfins Programmfiltern.
- Geplante Streams aus dem Twitch-Sendeplan des Kanals stehen für die nächsten 7 Tage im Programm.
- Jellyfin aktualisiert sein Programm automatisch, wenn ein Kanal live geht oder endet.
- Webseite auf Deutsch und Englisch zum Hinzufügen, Sortieren, Importieren und Exportieren von Kanälen, mit Live-Status, Zuschauern und Log.
- Funktioniert auf dem Handy und lässt sich als App (PWA) installieren, wenn sie hinter HTTPS läuft.
- Ein Port für alles; jeder Zuschauer bekommt einen eigenen streamlink-Prozess, der mit der Wiedergabe endet.
- Optionales Passwort für die Webseite und optionaler Token für Playlist, Programm und Streams.
- Docker-Image für amd64 und arm64, läuft als Nicht-root-Benutzer auf einem schreibgeschützten Dateisystem.

## Datenschutz

Keine Telemetrie und kein Cloud-Dienst. Der Proxy spricht nur mit der
Twitch-API, mit den Twitch-Streams, die du öffnest, und mit deinem eigenen
Jellyfin. Die Webseite lässt deinen Browser die Kanallogos von Twitch laden.
Die Kanalliste bleibt in `channels.txt` auf deinem Server.

## Schnellstart

Mit Docker Compose. Das Image liegt in der GitHub Container Registry
(`ghcr.io/jamdevlab/jellyfin-livestream-proxy`), ein Klon ist nicht nötig:

```sh
mkdir jellyfin-livestream-proxy && cd jellyfin-livestream-proxy
mkdir data
curl -fsSLO https://raw.githubusercontent.com/JamDevLab/jellyfin-livestream-proxy/main/docker-compose.yml
# die Variablen in docker-compose.yml ausfüllen (siehe unten)
docker compose up -d
```

`http://<host>:5096` öffnen, Kanäle anlegen (zum Beispiel `nasa`) und die
beiden URLs in Jellyfin eintragen (siehe [Jellyfin einrichten](#jellyfin-einrichten)).
Die `docker-compose.yml`:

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

Ohne Docker (braucht Python 3.11 oder neuer):

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
PYTHONPATH=src .venv/bin/python -m jellyfin_livestream_proxy
```

Alle Einstellungen und Tipps zur Fehlersuche stehen in
[docs/CONFIGURATION.de.md](docs/CONFIGURATION.de.md).

## Twitch einrichten

Live-Status, Titel, Namen, Logos und Bilder kommen aus der Twitch-API. Der
Proxy funktioniert auch ohne sie: Die Kanäle spielen, aber Playlist und
Programm zeigen nur die Kanalnamen, Jellyfins Programm wird nicht automatisch
aktualisiert, und ein offline Kanal meldet erst beim Öffnen einen Fehler.
Details in [docs/CONFIGURATION.de.md](docs/CONFIGURATION.de.md#ohne-twitch-api).

1. Die [Twitch-Entwicklerkonsole](https://dev.twitch.tv/console/apps) öffnen und anmelden.
2. Register Your Application wählen. Beliebiger Name, `http://localhost` als
   OAuth Redirect URL und "Other" als Kategorie. Client-Typ ist Confidential.
3. Die Anwendung mit Manage öffnen. Die Client ID in `TWITCH_CLIENT_ID`
   kopieren, mit New Secret ein Secret erzeugen und in `TWITCH_CLIENT_SECRET` kopieren.

Der Proxy nutzt nur ein App-Token. Er meldet sich nie bei einem Twitch-Konto an.

## Jellyfin einrichten

1. In Jellyfin unter Dashboard → Live-TV → Tuner-Geräte einen M3U-Tuner
   hinzufügen und die M3U-URL von der Webseite einfügen (`http://<host>:5096/playlist.m3u`).
2. Unter TV-Programmdaten-Anbieter XMLTV hinzufügen und die Programm-URL
   einfügen (`http://<host>:5096/guide.xml`). Die Kanäle zuordnen, falls Jellyfin fragt.
3. Für die automatische Programm-Aktualisierung unter Dashboard →
   API-Schlüssel einen Schlüssel anlegen und `JELLYFIN_URL` und `JELLYFIN_API_KEY` setzen.
   Jellyfin liest das Programm höchstens einmal pro Stunde, ein neuer Kanal
   kann also bis zu einer Stunde brauchen, bis er im Programm erscheint.
4. Optional: im M3U-Tuner "Allow stream sharing" (Stream-Freigabe) einschalten, damit
   mehrere Geräte auf demselben Kanal einen gemeinsamen Stream von Twitch nutzen.

## Auf dem Handy nutzen

Die Webseite passt sich kleinen Bildschirmen an, so lassen sich die Kanäle
auch vom Sofa aus verwalten. Zum Installieren als App muss die Seite über
HTTPS geöffnet werden (Browser erlauben Apps nur auf sicheren Adressen). Dazu
die Seite hinter einen Reverse Proxy mit HTTPS stellen, der im Heimnetz
bleibt, `JLP_WEB_PASSWORD` setzen und im Browser "App installieren" oder "Zum
Startbildschirm" wählen. Über einfaches `http://` funktioniert die Seite
genauso; sie lässt sich dann als Lesezeichen auf dem Startbildschirm ablegen.

## Sicherheit

Der Proxy ist für das Heimnetz gedacht. Den Port bitte nicht aus dem Internet
erreichbar machen. Wenn andere Personen ihn erreichen können,
`JLP_WEB_PASSWORD` und `JLP_ACCESS_TOKEN` setzen, damit nur Jellyfin Playlist
und Streams nutzen kann. Beides schützt auch vor DNS-Rebinding, bei dem eine
im Browser geöffnete Webseite Geräte im Heimnetz erreicht. Sicherheitsprobleme bitte wie in
[SECURITY.md](SECURITY.md) beschrieben melden.

## Entwicklung

```sh
PYTHONPATH=src python3 -m unittest discover -s tests   # Tests, ohne Netz
python3 -m pip install -r requirements-dev.txt && python3 -m ruff check .
docker compose -f docker-compose.dev.yml up -d --build  # Image aus diesem Klon
node tools/make-screenshots.mjs && node tools/make-social.mjs  # Screenshots, Social Preview
node tools/make-icons.mjs                               # PNG-Icons aus dem SVG
```

Der Code liegt in `src/jellyfin_livestream_proxy/`, die Texte der Webseite in
`i18n.py`. Ein Release ist ein Tag `vX.Y.Z`, der zu `__version__` passt;
GitHub Actions führt dann die Tests aus, veröffentlicht das Image und legt
das Release aus dem Changelog an ([CHANGELOG.de.md](CHANGELOG.de.md)).

## Mitwirken

Issues und Pull Requests sind willkommen. Bitte zuerst
[CONTRIBUTING.md](CONTRIBUTING.md) lesen; Beiträge werden unter der
Projektlizenz (AGPL-3.0-or-later) angenommen.

## KI-Unterstützung

Dieses Projekt wurde mit Hilfe von KI-Werkzeugen (Claude von Anthropic)
entwickelt. Anforderungen, Designentscheidungen sowie Prüfung und Test der
Ergebnisse liegen beim Maintainer. Der Code ist durch automatische Tests
abgedeckt (`PYTHONPATH=src python3 -m unittest discover -s tests`), aber
nicht unabhängig geprüft. Prüfe ihn selbst oder lass ihn prüfen, bevor du ihn
mit API-Schlüsseln und Passwörtern in einem Netz nutzt, das andere erreichen
können. Fehler bitte als Issue, Sicherheitslücken privat melden (siehe
[SECURITY.md](SECURITY.md)).

## Lizenz

Copyright (C) 2026 JamDevLab

jellyfin-livestream-proxy steht unter der GNU Affero General Public License v3.0
oder später (AGPL-3.0-or-later), siehe [LICENSE](LICENSE). Versionen vor 1.0
wurden unter der GPL-3.0 veröffentlicht. Fremde Komponenten im Docker-Image,
etwa [streamlink](https://streamlink.github.io/) (BSD-2-Clause), stehen in
[THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).

Twitch ist eine Marke der Twitch Interactive, Inc. Dieses Projekt steht in
keiner Verbindung zu Twitch oder Jellyfin und wird von ihnen nicht unterstützt.
Vor Version 1.0 hieß es `jellyfin-twitch-proxy`; es wurde umbenannt, weil Twitch
andere Projekte bittet, "Twitch" nicht im Namen zu tragen. Unterstützt wird nur Twitch.

Der Proxy ist dafür gedacht, öffentlich verfügbare Streams selbst im eigenen
Heimnetz anzusehen. Er nimmt keine Streams auf, speichert sie nicht und macht
sie nicht öffentlich zugänglich. Für eine Nutzung im Einklang mit dem Gesetz
und den Nutzungsbedingungen von Twitch bist du selbst verantwortlich. Die
Software wird ohne jede Gewährleistung bereitgestellt.
