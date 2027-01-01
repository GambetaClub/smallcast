// Takes the pictures of the README from the website, so both look the same: node render.mjs <address of the page>
// Needs cwebp, img2webp, magick and Playwright, by NODE_PATH. Run it on a Mac, where the text is in the system font.
import { execFileSync } from 'node:child_process'
import { mkdtempSync, rmSync } from 'node:fs'
import { createRequire } from 'node:module'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'

const { chromium } = createRequire(import.meta.url)('playwright')
const out = fileURLToPath(new URL('../assets/', import.meta.url)), work = mkdtempSync(join(tmpdir(), 'readme-'))
const browser = await chromium.launch()

const open = async (width, height, css) => {
  const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: 2, reducedMotion: 'reduce' })
  page.setDefaultTimeout(10_000)
  await page.goto(process.argv[2])
  await page.locator('.live-on').waitFor({ state: 'attached' })
  await page.addStyleTag({ content: css })
  await page.evaluate(() => document.fonts.ready)
  return page
}
const save = (png, name) => execFileSync('cwebp', ['-quiet', '-lossless', '-z', '9', png, '-o', join(out, `${name}.webp`)])
const round = (png, width, height) => execFileSync('magick', [png, '(', '-size', `${width * 2}x${height * 2}`, 'xc:none', '-fill', 'white',
  '-draw', `roundrectangle 0,0 ${width * 2 - 1},${height * 2 - 1} 32,32`, ')', '-compose', 'DstIn', '-composite', png])

const hero = async (width, name) => {
  const page = await open(width, 1200, '.bar, .get, .pick, .says { display: none !important } .show { padding-top: 44px !important }')
  await page.locator('.ink.on').waitFor({ state: 'attached' })
  await page.waitForTimeout(1500)
  const { y, height } = await page.locator('.shots').boundingBox(), tall = Math.round(y + height + 44), png = join(work, `${name}.png`)
  await page.screenshot({ path: png, clip: { x: 0, y: 0, width, height: tall } })
  round(png, width, tall)
  save(png, name)
}

const versus = async (width, name) => {
  const page = await open(width, 1600, `.top > :not(main), main > :not(#speed), #speed > :not(.vs), .vs > :not(.vs-panes), .ink { display: none !important }
    #speed { padding: 28px 0 !important } .vs, .vs-panes { margin: 0 !important } .top::before { content: none !important }
    .vs-on .vs-panes { display: block !important } .vs-on .vs-pane { visibility: visible !important; opacity: 1 !important }
    .vs-on .vs-pane + .vs-pane { margin-top: 36px !important } .vs-on .vs-name { display: block !important }`)
  const { height } = await page.locator('#speed').boundingBox(), tall = Math.round(height), png = join(work, `${name}.png`)
  await page.screenshot({ path: png, clip: { x: 0, y: 0, width, height: tall } })
  round(png, width, tall)
  save(png, name)
}

const button = async (look, css) => {
  const page = await open(900, 900, `html, body { background: none !important } body * { visibility: hidden } .ink, .top::before { display: none !important } .cta { visibility: visible !important; ${css} }`)
  const png = join(work, `${look}.png`), { x, y, width, height } = await page.locator('.cta').boundingBox()
  await page.screenshot({ path: png, omitBackground: true, clip: { x: x - 2, y: y - 2, width: width + 4, height: height + 5 } })
  save(png, `download-${look}`)
}

const film = async () => {
  const page = await open(900, 1200, `html, body { background: none !important } body *, body *::before { visibility: hidden !important }
    .live, .live canvas, .live::before, .live input { visibility: visible !important }`)
  const field = page.locator('.live input'), frames = []
  const take = async ms => {
    await page.waitForTimeout(120)
    const png = join(work, `film-${frames.length}.png`)
    await page.locator('.live').screenshot({ path: png, omitBackground: true })
    frames.push([png, ms])
  }
  for (const typed of ['18% of 240', 'plan :pdf', '/trips']) {
    for (let n = 1; n <= typed.length; n++) {
      await field.fill(typed.slice(0, n))
      await take(n === typed.length ? 1900 : 130)
    }
  }
  // The finished sum comes first, as a paused animation shows only its first picture.
  const first = '18% of 240'.length - 1, order = [...frames.slice(first), ...frames.slice(0, first)]
  execFileSync('img2webp', ['-loop', '0', ...order.flatMap(([png, ms]) => ['-lossless', '-m', '6', '-d', `${ms}`, png]), '-o', join(out, 'answers.webp')])
}

const social = async () => {
  const page = await open(1280, 640, '.bar nav, .get, .pick, .says { display: none !important } .hero { padding-top: 12px !important } .show { padding-top: 36px !important }')
  await page.locator('.ink.on').waitFor({ state: 'attached' })
  await page.waitForTimeout(1500)
  const png = join(work, 'social.png')
  await page.screenshot({ path: png })
  execFileSync('magick', [png, '-resize', '50%', '-strip', '-define', 'png:compression-level=9', join(out, 'social-preview.png')])
}

await Promise.all([
  hero(900, 'hero'), hero(430, 'hero-narrow'), versus(900, 'versus'), versus(430, 'versus-narrow'), film(), social(),
  button('dark', ''), button('light', 'background: #17090c !important; color: #F1F2F4 !important; box-shadow: none !important'),
])
await browser.close()
rmSync(work, { recursive: true })
