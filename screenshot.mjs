// Usage: node screenshot.mjs <url> [label] [--mobile]
// Saves full-page screenshots to "./temporary screenshots/screenshot-N[-label].png".
import puppeteer from 'puppeteer';
import { mkdirSync, readdirSync } from 'node:fs';

const args = process.argv.slice(2);
const mobile = args.includes('--mobile');
const [url = 'http://localhost:3000', label] = args.filter(a => a !== '--mobile');
const dir = './temporary screenshots';
mkdirSync(dir, { recursive: true });
const n = 1 + Math.max(0, ...readdirSync(dir).map(f => +(f.match(/^screenshot-(\d+)/)?.[1] ?? 0)));
const out = `${dir}/screenshot-${n}${label ? '-' + label : ''}.png`;

const browser = await puppeteer.launch();
const page = await browser.newPage();
await page.setViewport(mobile ? { width: 390, height: 844, deviceScaleFactor: 2, isMobile: true } : { width: 1440, height: 900 });
await page.goto(url, { waitUntil: 'networkidle0' });
await page.evaluate(async () => { for (let y = 0; y < document.body.scrollHeight; y += 600) { scrollTo(0, y); await new Promise(r => setTimeout(r, 60)); } scrollTo(0, 0); });
await new Promise(r => setTimeout(r, 500));
await page.screenshot({ path: out, fullPage: true });
await browser.close();
console.log('Saved', out);
