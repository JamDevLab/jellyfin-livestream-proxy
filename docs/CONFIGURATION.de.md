# Konfiguration

[English](CONFIGURATION.md) · **Deutsch**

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

## Image-Tags

| Tag | Bedeutung |
|-----|-----------|
| `latest`, `1`, `1.0`, `1.0.0` | Releases, vor der Veröffentlichung von Hand getestet. |
| `edge` | Neuester Stand des main-Branches. Bekommt streamlink-Updates zuerst, etwa wenn Twitch seinen Player geändert hat und das letzte Release nicht mehr geht, ist aber nicht von Hand getestet. |

## Fehlersuche

- Ein Kanal spielt nicht: die Seite Log öffnen. "No playable streams found"
  heißt, der Kanal ist offline. Andere streamlink-Fehler verschwinden meist
  mit einer neueren streamlink-Version, also das Image aktualisieren.
- Die Kanalnamen zeigen keinen Status: die Twitch-Variablen fehlen oder sind
  falsch; die Webseite zeigt die Fehlermeldung von Twitch.
- Jellyfin zeigt einen alten Status: die Jellyfin-Karte auf der Webseite
  prüfen oder den Knopf "Jellyfin-Programm jetzt aktualisieren" nutzen. Jellyfin
  braucht ein paar Sekunden für die Aufgabe.
- Update von Version 0.x: die URLs für Playlist und Programm (`/m3u`,
  `/xmltv`) und die alten Variablennamen funktionieren weiter. Die Streams
  laufen jetzt nur noch über den Web-Port, die Ports 8888 bis 8892 können
  weg. Einen Ordner auf `/data` einbinden und die Kanäle neu anlegen, das
  alte Image hat sie im Container gespeichert.

Die Kanalliste lässt sich auf der Webseite auch importieren und herunterladen (Importieren und exportieren).
