// Minimal headless Chrome over the DevTools protocol (CDP), no npm packages.
// Shared by make-icons.mjs and make-screenshots.mjs. The profile lives in .tools/ (git-ignored).
import fs from 'node:fs';
import path from 'node:path';
import { spawn } from 'node:child_process';

const BROWSERS = [process.env.CHROME, '/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'];
export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

export async function openChrome(root) {
  const browser = BROWSERS.find((b) => b && fs.existsSync(b));
  if (!browser) throw new Error('No Chrome/Chromium found (set the CHROME environment variable).');
  const profile = path.join(root, '.tools', 'chrome-tools');
  fs.mkdirSync(profile, { recursive: true });
  const port = 9300 + Math.floor(Math.random() * 500);
  const chrome = spawn(browser, ['--headless=new', `--remote-debugging-port=${port}`, `--user-data-dir=${profile}`,
    '--no-first-run', '--disable-gpu', '--hide-scrollbars', 'about:blank'], { stdio: 'ignore' });
  process.on('exit', () => chrome.kill());
  let targets;
  for (let i = 0; i < 50 && !targets; i++) {
    try { targets = await (await fetch(`http://127.0.0.1:${port}/json`)).json(); } catch { await sleep(200); }
  }
  if (!targets) throw new Error('Chrome did not start');
  const ws = new WebSocket(targets.find((t) => t.type === 'page').webSocketDebuggerUrl);
  await new Promise((r) => ws.addEventListener('open', r));
  let id = 0;
  const pending = new Map();
  ws.addEventListener('message', (m) => {
    const d = JSON.parse(m.data);
    if (d.id && pending.has(d.id)) {
      const [res, rej] = pending.get(d.id);
      pending.delete(d.id);
      d.error ? rej(new Error(d.error.message)) : res(d.result);
    }
  });
  const cdp = (method, params = {}) => new Promise((res, rej) => {
    const n = ++id;
    pending.set(n, [res, rej]);
    ws.send(JSON.stringify({ id: n, method, params }));
  });
  await cdp('Page.enable');
  return cdp;
}

export async function screenshot(cdp, file, { width, height, scale = 1, mobile = false, transparent = false }) {
  await cdp('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: scale, mobile });
  if (transparent) await cdp('Emulation.setDefaultBackgroundColorOverride', { color: { r: 0, g: 0, b: 0, a: 0 } });
  const { data } = await cdp('Page.captureScreenshot', { format: 'png' });
  fs.mkdirSync(path.dirname(file), { recursive: true });
  fs.writeFileSync(file, Buffer.from(data, 'base64'));
}
