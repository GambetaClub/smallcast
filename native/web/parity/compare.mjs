// The WebAssembly of the website and the launcher of the Mac on the same data: node compare.mjs <native program> <folder of home.sh> <world.json>
import { spawnSync } from 'node:child_process'
import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { gunzipSync } from 'node:zlib'
import { session, KEY } from '../../../site/demo/session.js'

const [program, made, worldPath] = process.argv.slice(2)
const world = readFileSync(worldPath)
const { made_ms, apps } = JSON.parse(world)

const typed = [
  '', 'n', 'no', 'not', 'note', 'notes', 'NOTES', ' notes ', 'mn', 'hn', 'bug', 'ooo', 'cw', 'cfu', 'tr', 'docs', 'plan', 'plan 2027', 'floor', 'garden', 'trip', 'paking notes', 'calender',
  'cal', 'mail', 'prev', 'blue', 'wifi', 'wi-fi', 'password', 'dark mode', 'lock', 'screen', 'show', 'clip', 'create', 'trash', 'week', 'zzzz', 'é', '日本', '🔒',
  ':png', ':pdf', ':rtf plan', ':newest', ':img floor', ':newest notes', '/', '/doc', '/tri', '/zzz',
  '1280*0.75', '1280 * 0.75', '2^10', 'sqrt(2)', '(3+4)*5', '10/3', '0.1+0.2', '15% of 80', 'sin(1)', 'ln(10)', 'log(1000)', 'exp(1)', '2^0.5', 'pi*2', '1/0', '7 mod 3', '1e3+1',
]
const list = (name, ...then) => [name, '<enter>', ...then]
const cases = [
  ...typed.map(text => [text]),
  [...'notes'].map((_, i, all) => all.slice(0, i + 1).join('')),
  ['notes', '<down>', '<down>', '<up>'], ['notes', '<up>'], ['plan', ...Array(12).fill('<down>')],
  ['Meeting notes', '<enter>'], ['1280*0.75', '<enter>'],
  list('Show Clipboard History'), list('Show Clipboard History', 'train'), list('Show Clipboard History', 'plan'), list('Show Clipboard History', 'zzz'), list('Show Clipboard History', '<down>', '<enter>'),
  list('Search Snippets'), list('Search Snippets', 'notes'), list('Search Quicklinks'), list('Search Quicklinks', 'rel'),
  list('Find Files'), list('Find Files', 'plan'), list('Find Files', ':pdf'), list('Find Files', '/'), list('Find Screenshots'), list('Search Skills'),
]

const lines = cases.flatMap(steps => ['start', ...steps])
const native = spawnSync(program, [join(made, 'home'), String(made_ms), ...apps.map(a => a.name)], { input: lines.join('\n') + '\n', encoding: 'utf8', maxBuffer: 1 << 28 })
if (native.status !== 0) { console.error(native.stderr); process.exit(1) }
const expected = native.stdout.trim().split('\n').map(line => JSON.parse(line))

const wasm = new WebAssembly.Module(gunzipSync(readFileSync(new URL('../../../site/demo/smallcast.wasm.gz', import.meta.url))))
const keys = { '<down>': KEY.ArrowDown, '<up>': KEY.ArrowUp, '<enter>': KEY.Enter }
const actual = []
for (const steps of cases) {
  const app = await session(wasm, world, () => 0)
  const say = () => {
    const s = app.state()
    actual.push([[s.query, s.label, s.message, String(s.selected)], ...s.rows.map(r => r.slice(0, 4))])
  }
  say()
  // A key goes to what is drawn, as in the window of the Mac.
  for (const step of steps) { app.frame(); keys[step] ? app.key(keys[step]) : app.query(step); say() }
}

let failed = expected.length === actual.length ? 0 : 1, rows = 0
lines.forEach((line, i) => {
  rows += expected[i]?.length - 1
  if (JSON.stringify(expected[i]) === JSON.stringify(actual[i])) return
  failed++
  console.log(`FAIL ${JSON.stringify(line)}\n  Mac ${JSON.stringify(expected[i])}\n  web ${JSON.stringify(actual[i])}`)
})
console.log(`${typed.length} searches and ${cases.length - typed.length} longer runs, ${lines.length} lists, ${rows} rows: ${failed} differ`)
process.exit(failed ? 1 : 0)
