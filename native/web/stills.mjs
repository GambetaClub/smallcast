// Takes the seven stills of the website from the live panel, each the first frame that it draws: node stills.mjs <address of the page>
// Needs cwebp and Playwright, by NODE_PATH. On a Mac the text is in the system font, elsewhere in the page's Inter.
import { execFileSync } from 'node:child_process'
import { mkdtempSync, rmSync } from 'node:fs'
import { createRequire } from 'node:module'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'

const { chromium } = createRequire(import.meta.url)('playwright')
const out = fileURLToPath(new URL('../../site/pictures/', import.meta.url)), work = mkdtempSync(join(tmpdir(), 'stills-'))
const browser = await chromium.launch()
await Promise.all([1, 2, 3, 4, 5, 6, 7].map(async n => {
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 }, deviceScaleFactor: 2, reducedMotion: 'reduce' })
  // System Monitor reads again after a second, which would be its second frame.
  await page.addInitScript(() => { const later = setTimeout; window.setTimeout = (run, ms, ...rest) => ms > 500 ? 0 : later(run, ms, ...rest) })
  await page.addInitScript(tab => document.addEventListener('DOMContentLoaded', () => { document.getElementById(tab).checked = true }), `v${n}`)
  await page.goto(process.argv[2])
  await page.addStyleTag({ content: `html, body { background: none !important } body *, body *::before { visibility: hidden !important }
    .shots { position: fixed !important; inset: 0 auto auto 0 !important; width: 750px }
    .live, .live canvas, .live::before { visibility: visible !important }` })
  await page.locator('.live-on').waitFor({ state: 'attached', timeout: 10_000 })
  const png = join(work, `${n}.png`)
  await page.locator('.live').screenshot({ path: png, omitBackground: true })
  execFileSync('cwebp', ['-quiet', '-lossless', '-z', '9', png, '-o', join(out, `view-${n}.webp`)])
}))
await browser.close()
rmSync(work, { recursive: true })
