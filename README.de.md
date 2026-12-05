<p align="center">
  <img src="src/jellyfin_twitch_proxy/favicon.svg" width="96" alt="jellyfin-twitch-proxy Symbol">
</p>

<h1 align="center">jellyfin-twitch-proxy</h1>

<p align="center">Twitch-Kanäle als Live-TV in Jellyfin schauen, mit Live-Status und TV-Programm.</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-AGPL--3.0-5B3FA0" alt="Lizenz: AGPL-3.0"></a>
  <img src="https://img.shields.io/badge/python-3.11%2B-5B3FA0" alt="Python 3.11+">
  <img src="https://img.shields.io/badge/dependencies-streamlink-5B3FA0" alt="Abhängigkeiten: streamlink">
  <img src="https://img.shields.io/badge/docker-ready-2496ED" alt="Docker">
</p>

<p align="center"><a href="README.md">English</a> | Deutsch</p>

`jellyfin-twitch-proxy` stellt Jellyfin einen M3U-Tuner und ein XMLTV-Programm
für eine Liste von Twitch-Kanälen bereit. In Jellyfin erscheinen sie unter
Live-TV wie normale Fernsehsender. Der Kanalname zeigt, ob gerade gestreamt
wird, das Programm zeigt Streamtitel und Spiel, und Jellyfin aktualisiert das
Programm von selbst, wenn ein Kanal live geht oder endet. Die Wiedergabe
läuft über [streamlink](https://streamlink.github.io/), alle Streams über
einen einzigen Port.

## Funktionen

- M3U-Playlist und XMLTV-Programm für Jellyfin (auch für andere IPTV-Player nutzbar)
- Live-Status im Kanalnamen (🔴 live, ⚫ offline), Streamtitel, Spiel und Kanallogo
- Jellyfin aktualisiert sein Programm automatisch, wenn ein Kanal live geht oder endet
- Webseite zum Hinzufügen, Entfernen und Sortieren der Kanäle, mit Live-Status, Zuschauern und Log
- Ein Port für alles; jeder Zuschauer bekommt einen eigenen streamlink-Prozess, der mit der Wiedergabe endet
- Optionales Passwort für die Webseite und optionales Token für Playlist, Programm und Streams
- Docker-Image für amd64 und arm64, läuft ohne Root-Rechte
- Python 3.11+, Standardbibliothek plus streamlink

## Schnellstart

Mit Docker Compose. Das Image liegt in der GitHub Container Registry
(`ghcr.io/jamdevlab/jellyfin-twitch-proxy`), ein Klon ist nicht nötig:

```sh
mkdir jellyfin-twitch-proxy && cd jellyfin-twitch-proxy
mkdir data
curl -fsSLO https://raw.githubusercontent.com/JamDevLab/jellyfin-twitch-proxy/main/docker-compose.yml
# Variablen in docker-compose.yml ausfüllen (siehe unten)
docker compose up -d
```

`http://<host>:5096` öffnen, Kanäle hinzufügen und die beiden URLs in
Jellyfin eintragen (siehe [Jellyfin einrichten](#jellyfin-einrichten)).
Aktualisieren mit `docker compose pull && docker compose up -d`.

Die `docker-compose.yml` sieht so aus:

```yaml
services:
  jellyfin-twitch-proxy:
    image: ghcr.io/jamdevlab/jellyfin-twitch-proxy:latest   # oder feste Version, z. B. :1.0.0
    restart: unless-stopped
    user: "1000:1000"                    # Besitzer von ./data (id -u, id -g)
    ports:
      - "5096:5000"                      # Webseite, Playlist, Programm und Streams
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

Ohne Docker (braucht Python 3.11 oder neuer):

```sh
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
PYTHONPATH=src .venv/bin/python -m jellyfin_twitch_proxy
```

## Twitch einrichten

Live-Status, Streamtitel, Namen und Logos kommen aus der Twitch-API. Ohne sie
lassen sich die Kanäle trotzdem abspielen, zeigen aber keinen Status.

1. Die [Twitch-Entwicklerkonsole](https://dev.twitch.tv/console/apps) öffnen
   und anmelden.
2. Register Your Application wählen. Beliebiger Name, `http://localhost` als
   OAuth Redirect URL und "Other" als Kategorie. Client-Typ ist
   Confidential.
3. Die Anwendung mit Manage öffnen. Die Client ID in `TWITCH_CLIENT_ID`
   kopieren, mit New Secret ein Secret erzeugen und in
   `TWITCH_CLIENT_SECRET` kopieren.

Der Proxy nutzt nur ein App-Token. Er meldet sich nie bei einem Twitch-Konto
an.

## Jellyfin einrichten

1. In Jellyfin unter Dashboard → Live-TV → Tuner-Geräte einen M3U-Tuner
   hinzufügen und die M3U-URL von der Webseite einfügen
   (`http://<host>:5096/playlist.m3u`).
2. Unter TV-Programmdaten-Anbieter XMLTV hinzufügen und die Programm-URL
   einfügen (`http://<host>:5096/guide.xml`). Die Kanäle zuordnen, falls
   Jellyfin danach fragt.
3. Für die automatische Programm-Aktualisierung unter Dashboard →
   API-Schlüssel einen Schlüssel anlegen und `JELLYFIN_URL` und
   `JELLYFIN_API_KEY` setzen.

Nach einer Änderung der Kanalliste oder des Live-Status startet der Proxy die
Jellyfin-Aufgabe "TV-Programm aktualisieren" (Refresh Guide). Jellyfin liest
danach Playlist und Programm neu ein.

## Einstellungen

Alle Einstellungen sind Umgebungsvariablen. Geheimnisse können auch aus einer
Datei kommen, mit der Endung `_FILE`, zum Beispiel
`TWITCH_CLIENT_SECRET_FILE=/run/secrets/twitch`.
`python -m jellyfin_twitch_proxy check` zeigt die aktiven Einstellungen ohne
Geheimnisse.

| Variable | Standard | Bedeutung |
|----------|----------|-----------|
| `TWITCH_CLIENT_ID`, `TWITCH_CLIENT_SECRET` | leer | Twitch-Anwendung für Live-Status, Titel, Namen und Logos. Die Namen `CLIENT_ID` und `CLIENT_SECRET` aus Version 0.x funktionieren weiter. |
| `JELLYFIN_URL`, `JELLYFIN_API_KEY` | leer | Jellyfin-Adresse und API-Schlüssel für die automatische Programm-Aktualisierung. |
| `JTP_WEB_PASSWORD` | leer | Passwort für die Webseite (HTTP Basic Auth, beliebiger Benutzername, mindestens 8 Zeichen). |
| `JTP_ACCESS_TOKEN` | leer | Wenn gesetzt, brauchen Playlist, Programm und Streams `?token=...`. Die URLs auf der Webseite enthalten es. Mindestens 16 Buchstaben, Ziffern, `-` oder `_`. |
| `JTP_BASE_URL` | aus der Anfrage | Adresse, über die Jellyfin die Streams abruft, zum Beispiel hinter einem Reverse Proxy: `https://twitch.example.lan`. |
| `JTP_POLL_INTERVAL` | `120` | Sekunden zwischen zwei Abfragen des Live-Status (30 bis 3600). |
| `JTP_QUALITY` | `best` | streamlink-Qualität, zum Beispiel `720p60,720p,best`. |
| `JTP_STREAMLINK_ARGS` | leer | Zusätzliche streamlink-Optionen, zum Beispiel `--twitch-low-latency`. |
| `JTP_STATUS_IN_NAME` | `1` | 🔴 oder ⚫ vor dem Kanalnamen anzeigen. |
| `JTP_REFRESH_CHANNEL` | `0` | Einen Kanal "Refresh guide" anlegen, der beim Öffnen die Programm-Aktualisierung startet. |
| `JTP_PORT`, `JTP_BIND` | `5000`, `0.0.0.0` | Port und Adresse des Webservers. |
| `JTP_DATA` | `data` (`/data` in Docker) | Ordner für `channels.txt`. |
| `JTP_VERBOSE` | `0` | Ausführlicheres Log. |
| `TZ` | UTC | Zeitzone für die Uhrzeiten auf der Webseite. |

Die Kanalliste ist die Datei `channels.txt` im Datenordner, ein Twitch-Name
pro Zeile. Die Webseite bearbeitet sie; bei gestopptem Proxy geht das auch
von Hand.

## Sicherheit

Der Proxy ist für das Heimnetz gedacht. Den Port bitte nicht aus dem Internet
erreichbar machen. Wenn andere Personen ihn erreichen können,
`JTP_WEB_PASSWORD` und `JTP_ACCESS_TOKEN` setzen, damit nur Jellyfin Playlist
und Streams nutzen kann. Sicherheitsprobleme bitte wie in
[SECURITY.md](SECURITY.md) beschrieben melden.

## Fehlersuche

- Ein Kanal spielt nicht: die Seite Log öffnen. "No playable streams found"
  heißt, der Kanal ist offline. Andere streamlink-Fehler verschwinden meist
  mit einer neueren streamlink-Version, also das Image aktualisieren.
- Die Kanalnamen zeigen keinen Status: die Twitch-Variablen fehlen oder sind
  falsch; die Webseite zeigt die Fehlermeldung von Twitch.
- Jellyfin zeigt einen alten Status: die Jellyfin-Karte auf der Webseite
  prüfen oder den Knopf "Refresh Jellyfin guide now" nutzen. Jellyfin
  braucht ein paar Sekunden für die Aufgabe.
- Update von Version 0.x: die URLs für Playlist und Programm (`/m3u`,
  `/xmltv`) und die alten Variablennamen funktionieren weiter. Die Streams
  laufen jetzt nur noch über den Web-Port, die Ports 8888 bis 8892 können
  weg. Einen Ordner auf `/data` einbinden und die Kanäle neu anlegen, das
  alte Image hat sie im Container gespeichert.

## Mitmachen

Tests starten mit:

```sh
PYTHONPATH=src python3 -m unittest discover -s tests
```

Mehr in [CONTRIBUTING.md](CONTRIBUTING.md).

## Mit KI entwickelt

Version 1.0 wurde mit Hilfe eines KI-Programmierassistenten (Claude von
Anthropic) neu geschrieben. Der Assistent hat den Großteil von Code, Tests und
Dokumentation geschrieben. Der Maintainer hat die Arbeit gesteuert und die
Entscheidungen getroffen.

## Lizenz

jellyfin-twitch-proxy steht unter der AGPL-3.0-or-later, siehe
[LICENSE](LICENSE). Versionen vor 1.0 wurden unter der GPL-3.0
veröffentlicht. [streamlink](https://streamlink.github.io/) steht unter der
BSD-2-Clause-Lizenz und ist im Docker-Image installiert.

### Rechtlicher Hinweis

Dieses Projekt steht in keiner Verbindung zu Twitch oder Jellyfin und wird
von ihnen weder unterstützt noch gesponsert. Twitch ist eine Marke der Twitch
Interactive, Inc. Der Name beschreibt nur, womit die Software arbeitet.

Der Proxy ist dafür gedacht, öffentlich verfügbare Streams selbst im eigenen
Heimnetz anzusehen. Er nimmt keine Streams auf, speichert sie nicht und macht
sie nicht öffentlich zugänglich. Für eine Nutzung im Einklang mit dem Gesetz
und den Nutzungsbedingungen von Twitch bist du selbst verantwortlich. Die
Software wird ohne jede Gewährleistung bereitgestellt.
