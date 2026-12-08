# Contributing / Mitwirken

**English** · [Deutsch](#deutsch)

## English

Thanks for helping out! For larger changes, please open an issue first so we can agree on the idea.

### Development

- Requirements and commands: see [Development](README.md#development).
- Python 3.11 or newer, standard library only, plus streamlink (`requirements.txt`). Please do not add further dependencies.
- The tests need no network, no Twitch account and no streamlink; they use fakes for the Twitch and Jellyfin APIs and a small script in place of streamlink.
- Run it locally with `PYTHONPATH=src python3 -m jellyfin_livestream_proxy` and open http://127.0.0.1:5000.
- Run `PYTHONPATH=src python3 -m unittest discover -s tests` before opening a pull request. Core logic gets a unit test.
- UI strings: `src/jellyfin_livestream_proxy/i18n.py` (English and German).
- If your change affects the look, update the screenshots (see the README, section Development).
- Add changes to `CHANGELOG.md` (English) and `CHANGELOG.de.md` (German).

### License of contributions

Contributions are accepted under the project license, [AGPL-3.0-or-later](LICENSE) (inbound = outbound). You keep your copyright and grant no extra rights beyond that license. You wrote the contribution yourself or have the right to submit it. If you used AI tools, you reviewed the result and say so in the pull request.

## Deutsch

Danke, dass du mithelfen möchtest! Bitte öffne bei größeren Änderungen zuerst ein Issue, damit wir die Idee abstimmen können.

### Entwicklung

- Voraussetzungen und Befehle: siehe [Entwicklung](README.de.md#entwicklung).
- Python 3.11 oder neuer, nur Standardbibliothek plus streamlink (`requirements.txt`). Bitte keine weiteren Abhängigkeiten hinzufügen.
- Die Tests brauchen kein Netz, kein Twitch-Konto und kein streamlink; sie nutzen Attrappen für die Twitch- und Jellyfin-API und ein kleines Skript statt streamlink.
- Lokal starten mit `PYTHONPATH=src python3 -m jellyfin_livestream_proxy`, dann http://127.0.0.1:5000 öffnen.
- Vor dem Pull Request `PYTHONPATH=src python3 -m unittest discover -s tests` ausführen. Kernlogik bekommt einen Unit-Test.
- Oberflächentexte: `src/jellyfin_livestream_proxy/i18n.py` (Englisch und Deutsch).
- Wenn sich das Aussehen ändert, die Screenshots neu erzeugen (siehe README, Abschnitt Entwicklung).
- Änderungen in `CHANGELOG.md` (Englisch) und `CHANGELOG.de.md` (Deutsch) eintragen.

### Lizenz der Beiträge

Beiträge werden unter der Projektlizenz [AGPL-3.0-or-later](LICENSE) angenommen (inbound = outbound). Das Urheberrecht bleibt bei dir, über diese Lizenz hinaus räumst du keine Rechte ein. Du hast den Beitrag selbst geschrieben oder hast das Recht, ihn einzureichen. Wenn du KI-Werkzeuge genutzt hast, hast du das Ergebnis geprüft und kennzeichnest das im Pull Request.
