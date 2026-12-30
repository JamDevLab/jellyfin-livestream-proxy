# Changelog

[English](CHANGELOG.md) · **Deutsch**

Alle wichtigen Änderungen stehen hier. Das Format folgt
[Keep a Changelog](https://keepachangelog.com/de/1.1.0/), die Versionsnummern
folgen [Semantic Versioning](https://semver.org/lang/de/).

## [Unreleased]

## [1.3.3] - 2026-12-30

### Sicherheit

- Mit `JLP_ACCESS_TOKEN`, aber ohne `JLP_WEB_PASSWORD` zeigt die Webseite das Token nicht mehr jedem, der sie öffnet. Hänge `?token=...` selbst an die URLs an oder setze ein Web-Passwort. In Jellyfin eingetragene URLs funktionieren weiter.

### Behoben

- Der Aktualisieren-Kanal startet höchstens eine Aktualisierung pro Minute. Ein Player, der ihn ständig neu versucht, überlastet Jellyfin und Twitch nicht mehr.

## [1.3.2] - 2026-12-25

### Behoben

- Der Import einer langen Kanalliste scheitert nicht mehr mit „Too large“.
- Das Zugriffstoken steht mit `JLP_VERBOSE=1` nicht mehr im Protokoll, und `check` zeigt von zusätzlichen Streamlink-Optionen nur die Namen, nicht die Werte.
- Eine fehlgeschlagene Sendeplan-Abfrage für einen Kanal verwirft nicht mehr Titel und Bilder der anderen.
- Eine `channels.txt` mit Byte Order Mark (zum Beispiel aus dem Windows-Editor) behält ihren ersten Kanal.
- Steuerzeichen in einem Streamtitel machen den Programmführer nicht mehr unlesbar.

## [1.3.1] - 2026-12-14

### Neu

- `JLP_SCHEDULE=0` schaltet die geplanten Streams aus dem Twitch-Sendeplan ab.

### Geändert

- Die Meldung nach einer Aktion auf der Webseite blendet sich nach einigen Sekunden aus.
- Die Beitragsvereinbarung (CLA) entfällt: Beiträge werden unter der Projektlizenz AGPL-3.0-or-later angenommen.

## [1.3.0] - 2026-12-05

### Neu

- Geplante Streams aus dem Twitch-Sendeplan stehen für die nächsten 7 Tage im Programm, dazwischen "Offline".
- Die Jellyfin-Karte auf der Webseite zeigt die nächste geplante Programm-Aktualisierung.
- Das Social-Preview-Bild nutzt die Kurzform JLP.

## [1.2.0] - 2026-12-05

### Neu

- `JLP_PICTURE` wählt das Sendungsbild: Live-Vorschau (Standard), Kategoriebild, Kanallogo oder keins.

### Geändert

- Die Jellyfin-Programm-Aktualisierung läuft 65 Minuten nach einer Änderung noch einmal, weil Jellyfin ein geladenes Programm eine Stunde aufhebt, und in jedem Fall alle 6 Stunden. Neue Kanäle und Statuswechsel kommen so innerhalb von etwa einer Stunde ins Programm, und lange Streams laufen nicht mehr aus dem Programm.

## [1.1.1] - 2026-12-05

### Behoben

- Das Programm gibt jedes Bild zusätzlich als `still`-Bild aus (die Live-Vorschau auch als `backdrop`), damit Jellyfins Reiter „Programme“ es zeigt.
- Kanalnamen auf der Webseite brechen nicht mehr in mehrere Zeilen um.

## [1.1.0] - 2026-12-05

### Neu

- Das Programm zeigt bei Live-Kanälen das Live-Vorschaubild und, wenn es
  keines gibt, das Bild der Kategorie.
- Offline Kanäle zeigen ihren letzten Titel und ihre letzte Kategorie, im
  Programm und auf der Webseite.
- Sendungen in Sports, Politics, Science & Technology und einigen weiteren
  Twitch-Kategorien bekommen zusätzlich ein Jellyfin-Genre (Sport,
  Nachrichten, Dokumentation), damit Jellyfins Programmfilter sie finden.
- Die Doku erklärt, was ohne Twitch-API funktioniert und was dann fehlt.

## [1.0.0] - 2026-12-05

Eine Neufassung. Die Playlist- und Programm-URLs von Version 0.x und die alten
Variablennamen funktionieren weiter, Jellyfin muss also nicht neu eingerichtet
werden.

### Neu

- Live-Status in den Kanalnamen (🔴 live, ⚫ offline), Streamtitel, Spiel und
  Zuschauerzahl im Programm und auf der Webseite.
- Neue Webseite mit Live-Status, Zuschauern, Kanalreihenfolge, Log-Seite und
  Kopier-Knöpfen für die Jellyfin-URLs. Kanäle lassen sich per Name, `@name`
  oder twitch.tv-Link hinzufügen.
- Optionales Passwort für die Webseite (`JLP_WEB_PASSWORD`) und optionaler
  Token für Playlist, Programm und Streams (`JLP_ACCESS_TOKEN`).
- Einstellungen für Qualität, zusätzliche streamlink-Optionen, Abfrageintervall,
  Basis-URL und den Aktualisieren-Kanal; Geheimnisse können aus `*_FILE`-Dateien
  kommen.
- Befehle `check` und `health`, ein Docker-Healthcheck und ein Image für amd64
  und arm64, veröffentlicht bei Versions-Tags.
- Tests, CI, Dependabot (wöchentlich für streamlink), Issue-Vorlagen und
  deutsche Dokumentation.
- Die Webseite gibt es auf Deutsch und Englisch (Browsersprache oder
  Umschalter im Menü), sie funktioniert auf dem Handy ohne seitliches
  Scrollen und lässt sich hinter HTTPS als App (PWA) installieren.
- Kanalliste importieren (eingefügt oder als Textdatei) und als
  `channels.txt` herunterladen.
- Compose-Dateien mit schreibgeschütztem, gehärtetem Container; die CI prüft
  das Image mit denselben Einstellungen. Release-Workflow mit Notizen aus dem
  Changelog, Image-Tag für die Hauptversion, SBOM und Provenance.
- Image-Tag `edge`, gebaut bei jedem Push auf main, damit ein streamlink-Update
  vor dem nächsten Release bei den Nutzern ankommt.
- Screenshots, Icons und Social Preview werden per Skript in `tools/`
  erzeugt; Verhaltenskodex, Beitragsvereinbarung und Hinweise zu fremden
  Komponenten.

### Geändert

- Umbenannt von jellyfin-twitch-proxy in jellyfin-livestream-proxy (Repository,
  Docker-Image `ghcr.io/jamdevlab/jellyfin-livestream-proxy`, Python-Paket),
  weil Twitch andere Projekte bittet, seinen Namen nicht zu verwenden.
  Einstellungen nutzen das Präfix `JLP_`.

- Alle Streams laufen über den Web-Port. streamlink schreibt in die
  HTTP-Antwort, die Ports 8888 bis 8892 und die Weiterleitung fallen weg, und
  der Proxy funktioniert auch hinter einem Reverse Proxy.
- Jeder Zuschauer bekommt einen eigenen streamlink-Prozess, der endet, wenn die
  Wiedergabe endet. Vorher liefen die Prozesse bis zum Stopp des Containers.
- Die Programm-Aktualisierung in Jellyfin sucht die Aufgabe „Refresh Guide“ über
  ihren Schlüssel und schickt den API-Key im Header `Authorization` statt im
  alten Header `X-Emby-Token`.
- Die Kanalliste liegt in `/data/channels.txt`; dort ein Volume einhängen.
- Der Container läuft als Nicht-root-Benutzer; das Basis-Image Python 3.14 ist
  per Digest gepinnt.
- Nur noch Standardbibliothek und streamlink; Flask, requests, python-dotenv und
  pytz werden nicht mehr gebraucht.
- Lizenz von GPL-3.0 auf AGPL-3.0-or-later geändert, wie bei den anderen
  JamDevLab-Projekten.

### Behoben

- Das Öffnen eines Streams stürzte ab, weil die Portnummer zu einem Text addiert
  wurde.
- Aktuelle streamlink-Versionen kennen die Option `--twitch-disable-ads` nicht
  mehr, deshalb startete streamlink nicht.
- Kanalnamen werden geprüft und sind damit sicher in URLs, Playlist, Programm
  und auf der streamlink-Kommandozeile.
- Das Programm löscht und schreibt nicht mehr bei jeder Anfrage eine gemeinsame
  Datei neu.

[Unreleased]: https://github.com/JamDevLab/jellyfin-livestream-proxy/compare/v1.3.3...HEAD
[1.3.3]: https://github.com/JamDevLab/jellyfin-livestream-proxy/compare/v1.3.2...v1.3.3
[1.3.2]: https://github.com/JamDevLab/jellyfin-livestream-proxy/compare/v1.3.1...v1.3.2
[1.3.1]: https://github.com/JamDevLab/jellyfin-livestream-proxy/compare/v1.3.0...v1.3.1
[1.3.0]: https://github.com/JamDevLab/jellyfin-livestream-proxy/compare/v1.2.0...v1.3.0
[1.2.0]: https://github.com/JamDevLab/jellyfin-livestream-proxy/compare/v1.1.1...v1.2.0
[1.1.1]: https://github.com/JamDevLab/jellyfin-livestream-proxy/compare/v1.1.0...v1.1.1
[1.1.0]: https://github.com/JamDevLab/jellyfin-livestream-proxy/compare/v1.0.0...v1.1.0
[1.0.0]: https://github.com/JamDevLab/jellyfin-livestream-proxy/releases/tag/v1.0.0
