// Films and photographs pages for the demo video (docs/spec.md, Video script), in headless Chromium.
//
//   node video/capture.mjs film URL DIR     the DevTools screencast of the page at 1920x1080, until
//                                           SIGTERM or SIGINT: DIR/f#####.jpg, and DIR/times.json
//                                           with each frame's wall-clock time in seconds
//   node video/capture.mjs still URL PNG    one screenshot at 1920x1080 CSS pixels, twice as many
//                                           device pixels (so a shot can zoom in), once the page
//                                           has loaded and settled
import { chromium } from 'playwright';
import { mkdirSync, rmSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

const [mode, url, out] = process.argv.slice(2);
const VIEWPORT = { width: 1920, height: 1080 };

async function film() {
  rmSync(out, { recursive: true, force: true });
  mkdirSync(out, { recursive: true });
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: VIEWPORT, deviceScaleFactor: 1 });
  await page.goto(url);
  const cdp = await page.context().newCDPSession(page);
  const times = [];
  let filming = true;
  cdp.on('Page.screencastFrame', async ({ data, metadata, sessionId }) => {
    if (filming) {
      writeFileSync(join(out, `f${String(times.length).padStart(6, '0')}.jpg`), Buffer.from(data, 'base64'));
      times.push(metadata.timestamp);
    }
    await cdp.send('Page.screencastFrameAck', { sessionId }).catch(() => {});
  });
  await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 90, maxWidth: 1920, maxHeight: 1080, everyNthFrame: 2 }); // about 30 fps, the video's rate
  console.log(`filming ${url} into ${out}`);
  const stop = async () => {
    filming = false;
    await cdp.send('Page.stopScreencast').catch(() => {});
    writeFileSync(join(out, 'times.json'), JSON.stringify(times));
    const span = times.length ? times.at(-1) - times[0] : 0;
    console.log(`filmed ${times.length} frames over ${span.toFixed(1)} s`);
    await browser.close();
    process.exit(0);
  };
  process.on('SIGTERM', stop);
  process.on('SIGINT', stop);
}

async function still() {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: VIEWPORT, deviceScaleFactor: 2 });
  await page.goto(url, { waitUntil: 'networkidle' });
  await page.evaluate(() => document.fonts.ready);
  await page.waitForTimeout(800); // the page draws once its lines and the replay file are in
  await page.screenshot({ path: out });
  await browser.close();
  console.log(`photographed ${url} into ${out}`);
}

if (mode === 'film' && url && out) await film();
else if (mode === 'still' && url && out) await still();
else {
  console.error('usage: node video/capture.mjs film URL DIR | still URL PNG');
  process.exit(2);
}
