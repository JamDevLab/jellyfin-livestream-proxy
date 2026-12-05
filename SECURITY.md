# Security Policy

**Supported:** only the latest release ([Releases](https://github.com/JamDevLab/jellyfin-livestream-proxy/releases)). Please update first.

**Reporting:** please **do not** open a public issue; report privately via <https://github.com/JamDevLab/jellyfin-livestream-proxy/security/advisories/new> (Security → Report a vulnerability). Please include:

- version (bottom of the web page) and how you run it (Docker or Python)
- description, impact and steps to reproduce
- relevant settings (`python -m jellyfin_livestream_proxy check`, it shows no secrets)

Hobby project: I try to reply within about 7 days, with no guaranteed deadlines.

**Background:** the proxy is meant for a home network. The web page can be protected with `JLP_WEB_PASSWORD`, the playlist, the guide and the streams with `JLP_ACCESS_TOKEN`. Secrets come only from environment variables or files and are never written to the log.

---

# Sicherheitsrichtlinie

**Unterstützt:** nur das neueste Release ([Releases](https://github.com/JamDevLab/jellyfin-livestream-proxy/releases)). Bitte vorher aktualisieren.

**Melden:** bitte **nicht** als öffentliches Issue, sondern privat über <https://github.com/JamDevLab/jellyfin-livestream-proxy/security/advisories/new> (Security → Report a vulnerability). Bitte angeben:

- Version (unten auf der Webseite) und Betriebsart (Docker oder Python)
- Beschreibung, Auswirkung und Schritte zum Nachstellen
- relevante Einstellungen (`python -m jellyfin_livestream_proxy check`, zeigt keine Geheimnisse)

Hobbyprojekt: Antwort nach Möglichkeit innerhalb von etwa 7 Tagen, keine garantierten Fristen.

**Hintergrund:** Der Proxy ist für das Heimnetz gedacht. Die Webseite lässt sich mit `JLP_WEB_PASSWORD` schützen, Playlist, Programm und Streams mit `JLP_ACCESS_TOKEN`. Geheimnisse kommen nur aus Umgebungsvariablen oder Dateien und landen nie im Log.
