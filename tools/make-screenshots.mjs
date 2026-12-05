// Takes the README screenshots from the demo server (tools/demo_server.py) in English and German:
// docs/screenshots/<lang>/desktop.png and phone.png. Usage: node tools/make-screenshots.mjs
// Needs Chrome (see tools/cdp.mjs) and python3; no network access.
import path from 'node:path';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';
import { openChrome, screenshot, sleep } from './cdp.mjs';

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..');
const PORT = 5099;
const server = spawn('python3', ['tools/demo_server.py', String(PORT)], {
  cwd: ROOT, env: { ...process.env, PYTHONPATH: 'src' }, stdio: 'inherit',
});
process.on('exit', () => server.kill());

const SHOTS = [
  { file: 'desktop.png', width: 1100, height: 900, scale: 1, mobile: false },
  { file: 'phone.png', width: 390, height: 844, scale: 2, mobile: true },
];

try {
  for (let i = 0; i < 50; i++) {
    try { await fetch(`http://127.0.0.1:${PORT}/healthz`); break; } catch { await sleep(200); }
  }
  const cdp = await openChrome(ROOT);
  await cdp('Emulation.setEmulatedMedia', { features: [{ name: 'prefers-color-scheme', value: 'dark' }] });
  for (const lang of ['en', 'de']) {
    for (const shot of SHOTS) {
      await cdp('Emulation.setDeviceMetricsOverride',
        { width: shot.width, height: shot.height, deviceScaleFactor: shot.scale, mobile: shot.mobile });
      await cdp('Page.navigate', { url: `http://127.0.0.1:${PORT}/?lang=${lang}` });
      await sleep(800);
      await screenshot(cdp, path.join(ROOT, 'docs', 'screenshots', lang, shot.file), shot);
      console.log(`Wrote docs/screenshots/${lang}/${shot.file}`);
    }
  }
} catch (e) {
  console.error(e.message);
  process.exitCode = 1;
}
process.exit();
