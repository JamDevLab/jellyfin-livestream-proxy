// Renders the PNG app icons from src/jellyfin_livestream_proxy/assets/favicon.svg.
// Usage: node tools/make-icons.mjs   (needs Chrome, see tools/cdp.mjs)
// icon-192/512: the icon as is, transparent corners. maskable and apple-touch-icon: full square in the
// accent colour with the icon inside the safe zone, because Android and iOS cut their own shape.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { openChrome, screenshot, sleep } from './cdp.mjs';

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const DIR = path.join(ROOT, 'src', 'jellyfin_livestream_proxy', 'assets');
const svg = `data:image/svg+xml;base64,${fs.readFileSync(path.join(DIR, 'favicon.svg')).toString('base64')}`;
const ACCENT = '#5B3FA0';

const ICONS = [
  { file: 'icon-192.png', size: 192, padded: false },
  { file: 'icon-512.png', size: 512, padded: false },
  { file: 'icon-maskable-512.png', size: 512, padded: true },
  { file: 'apple-touch-icon.png', size: 180, padded: true },
];

const cdp = await openChrome(ROOT);
const { frameTree } = await cdp('Page.getFrameTree');
for (const icon of ICONS) {
  // padded: the motif fills 80 % (the maskable safe zone); the rounded corners vanish in the background
  const inner = icon.padded ? Math.round(icon.size * 0.8) : icon.size;
  const html = `<!doctype html><html><head><style>html,body{margin:0;width:${icon.size}px;height:${icon.size}px;
    overflow:hidden;background:${icon.padded ? ACCENT : 'transparent'};display:grid;place-items:center}</style></head>
    <body><img src="${svg}" width="${inner}" height="${inner}"></body></html>`;
  await cdp('Page.setDocumentContent', { frameId: frameTree.frame.id, html });
  await sleep(300);
  await screenshot(cdp, path.join(DIR, icon.file), { width: icon.size, height: icon.size, transparent: !icon.padded });
  console.log(`Wrote ${icon.file}`);
}
process.exit();
