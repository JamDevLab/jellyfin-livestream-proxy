# Konfiguration

[English](CONFIGURATION.md) · **Deutsch**

## Einstellungen

Alle Einstellungen sind Umgebungsvariablen. Geheimnisse können auch aus einer
Datei kommen, mit der Endung `_FILE`, zum Beispiel
`TWITCH_CLIENT_SECRET_FILE=/run/secrets/twitch`.
`python -m jellyfin_livestream_proxy check` zeigt die aktiven Einstellungen ohne
Geheimnisse.

| Variable | Standard | Bedeutung |
|----------|----------|-----------|
| `TWITCH_CLIENT_ID`, `TWITCH_CLIENT_SECRET` | leer | Twitch-Anwendung für Live-Status, Titel, Namen und Logos. Die Namen `CLIENT_ID` und `CLIENT_SECRET` aus Version 0.x funktionieren weiter. |
| `JELLYFIN_URL`, `JELLYFIN_API_KEY` | leer | Jellyfin-Adresse und API-Schlüssel für die automatische Programm-Aktualisierung. |
| `JLP_WEB_PASSWORD` | leer | Passwort für die Webseite (HTTP Basic Auth, beliebiger Benutzername, mindestens 8 Zeichen). |
| `JLP_ACCESS_TOKEN` | leer | Wenn gesetzt, brauchen Playlist, Programm und Streams `?token=...`. Die URLs auf der Webseite enthalten es. Mindestens 16 Buchstaben, Ziffern, `-` oder `_`. |
| `JLP_BASE_URL` | aus der Anfrage | Adresse, über die Jellyfin die Streams abruft, zum Beispiel hinter einem Reverse Proxy: `https://twitch.example.lan`. |
| `JLP_POLL_INTERVAL` | `120` | Sekunden zwischen zwei Abfragen des Live-Status (30 bis 3600). |
| `JLP_QUALITY` | `best` | streamlink-Qualität, zum Beispiel `720p60,720p,best`. |
| `JLP_STREAMLINK_ARGS` | leer | Zusätzliche streamlink-Optionen, zum Beispiel `--twitch-low-latency`. |
| `JLP_STATUS_IN_NAME` | `1` | 🔴 oder ⚫ vor dem Kanalnamen anzeigen. |
| `JLP_REFRESH_CHANNEL` | `0` | Einen Kanal "Refresh guide" anlegen, der beim Öffnen die Programm-Aktualisierung startet. |
| `JLP_PORT`, `JLP_BIND` | `5000`, `0.0.0.0` | Port und Adresse des Webservers. |
| `JLP_DATA` | `data` (`/data` in Docker) | Ordner für `channels.txt`. |
| `JLP_VERBOSE` | `0` | Ausführlicheres Log. |
| `TZ` | UTC | Zeitzone für die Uhrzeiten auf der Webseite. |

Die Kanalliste ist die Datei `channels.txt` im Datenordner, ein Twitch-Name
pro Zeile. Die Webseite bearbeitet sie; bei gestopptem Proxy geht das auch
von Hand.

## Ohne Twitch-API

Bleiben `TWITCH_CLIENT_ID` und `TWITCH_CLIENT_SECRET` leer, liefert der Proxy
trotzdem Playlist, Programm und Streams. Dann fehlt:

- der Live-Status in den Kanalnamen und auf der Webseite (dort als unbekannt)
- Streamtitel, Kategorien, Zuschauerzahlen, Kanallogos und Anzeigenamen
- das Live-Vorschaubild, die Kategorie-Bilder und der letzte Titel offline
- die automatische Programm-Aktualisierung in Jellyfin, weil der Proxy keine
  Änderung bemerkt
- die Offline-Prüfung: ein offline Kanal startet streamlink, das dann
  "No playable streams found" meldet

Im Programm steht dann der Kanalname als Sendung.

## Programm-Kategorien

Jede Sendung bekommt ihre Twitch-Kategorie, zum Beispiel `Just Chatting`.
Einige Kategorien bekommen zusätzlich einen Namen aus Jellyfins
Standardlisten, damit die Programmfilter sie finden: `Sports`, `Fitness &
Health` und Sportspiele als Sport, `Politics` als Nachrichten, `Science &
Technology` und `Travel & Outdoors` als Dokumentation. In Jellyfin (Dashboard →
Live-TV → TV-Programmdaten-Anbieter → XMLTV) lassen sich weitere
Twitch-Kategorien zu den Listen für Sport, Nachrichten, Kinder oder Filme
hinzufügen.

## Image-Tags

| Tag | Bedeutung |
|-----|-----------|
| `latest`, `1`, `1.1`, `1.1.0` | Releases (Versions-Tags). |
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
- Update von Version 0.x: Projekt und Image heißen jetzt
  `jellyfin-livestream-proxy` statt `jellyfin-twitch-proxy`, also das Image in
  der Compose-Datei ändern; das alte Image bekommt keine Updates mehr. Die URLs
  für Playlist und Programm (`/m3u`, `/xmltv`) und die alten Variablennamen
  funktionieren weiter. Die Streams
  laufen jetzt nur noch über den Web-Port, die Ports 8888 bis 8892 können
  weg. Einen Ordner auf `/data` einbinden und die Kanäle neu anlegen, das
  alte Image hat sie im Container gespeichert.

Die Kanalliste lässt sich auf der Webseite auch importieren und herunterladen (Importieren und exportieren).
