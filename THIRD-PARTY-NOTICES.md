# Third-party notices / Fremde Komponenten

**English:** jellyfin-livestream-proxy includes the following third-party components in the Docker image. All licenses are compatible with the AGPL-3.0. The full license texts ship inside the image, in `/usr/local/lib/python3.*/site-packages/*.dist-info/`. Versions change with Dependabot updates; `pip list` in the container shows the exact ones.

**Deutsch:** jellyfin-livestream-proxy enthält im Docker-Image die folgenden fremden Komponenten. Alle Lizenzen sind mit der AGPL-3.0 vereinbar. Die vollständigen Lizenztexte liegen im Image unter `/usr/local/lib/python3.*/site-packages/*.dist-info/`. Die Versionen ändern sich mit Dependabot-Updates; `pip list` im Container zeigt die genauen.

| Komponente / Component | Version (1.0.0) | Lizenz / License | Copyright |
|---|---|---|---|
| [Python](https://www.python.org/) (base image `python:3.14-slim`, Debian) | 3.14 | PSF-2.0 (Debian packages: various free licenses) | Python Software Foundation |
| [streamlink](https://github.com/streamlink/streamlink) | 8.6.3 | BSD-2-Clause | Streamlink Team |
| [requests](https://github.com/psf/requests) | 2.34 | Apache-2.0 | Kenneth Reitz |
| [urllib3](https://github.com/urllib3/urllib3) | 2.8 | MIT | Andrey Petrov and contributors |
| [certifi](https://github.com/certifi/python-certifi) | 2026.11 | MPL-2.0 | Kenneth Reitz |
| [charset-normalizer](https://github.com/jawah/charset_normalizer) | 3.5 | MIT | Ahmed Tahri |
| [idna](https://github.com/kjd/idna) | 3.21 | BSD-3-Clause | Kim Davies |
| [lxml](https://lxml.de/) | 6.2 | BSD-3-Clause | lxml contributors (bundles libxml2/libxslt, MIT) |
| [isodate](https://github.com/gweis/isodate) | 0.7 | BSD-3-Clause | Gerhard Weis |
| [pycountry](https://github.com/pycountry/pycountry) | 26.2 | LGPL-2.1-only | Christian Theune and contributors |
| [pycryptodome](https://www.pycryptodome.org/) | 4.7 | BSD-2-Clause, Unlicense, MIT | Helder Eijs and contributors |
| [PySocks](https://github.com/Anorov/PySocks) | 1.7 | BSD-3-Clause | Anorov |
| [trio](https://github.com/python-trio/trio), [outcome](https://github.com/python-trio/outcome), [sniffio](https://github.com/python-trio/sniffio) | 0.35, 1.3, 1.3 | MIT OR Apache-2.0 | Trio contributors |
| [trio-websocket](https://github.com/python-trio/trio-websocket) | 0.12 | MIT | Hyperion Gray |
| [websocket-client](https://github.com/websocket-client/websocket-client) | 1.9 | Apache-2.0 | engn33r and contributors |
| [wsproto](https://github.com/python-hyper/wsproto), [h11](https://github.com/python-hyper/h11) | 1.3, 0.16 | MIT | Benno Rice, Nathaniel J. Smith and contributors |
| [attrs](https://www.attrs.org/) | 26.1 | MIT | Hynek Schlawack and contributors |
| [sortedcontainers](https://grantjenks.com/docs/sortedcontainers/) | 2.4 | Apache-2.0 | Grant Jenks |

Apache-2.0: <https://www.apache.org/licenses/LICENSE-2.0>. MPL-2.0: <https://mozilla.org/MPL/2.0/>. LGPL-2.1: <https://www.gnu.org/licenses/old-licenses/lgpl-2.1.html>.
