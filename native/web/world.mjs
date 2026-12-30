// Writes the invented home folder down as the one file that the website loads: node world.mjs <folder of home.sh> <out>
import { readFileSync, readdirSync, statSync, writeFileSync } from 'node:fs'
import { join, relative } from 'node:path'

const [made, out] = process.argv.slice(2)
const home = join(made, 'home')
const data = join(home, 'Library/Application Support/smallcast-blood')
const HOME = '/Users/you'

const walk = dir => readdirSync(dir, { withFileTypes: true }).flatMap(e => {
  const path = join(dir, e.name)
  return e.isDirectory() ? [path, ...walk(path)] : [path]
})
const plain = readdirSync(home).filter(name => !name.startsWith('.') && name !== 'Library' && name !== 'Applications')
const things = plain.flatMap(name => [join(home, name), ...walk(join(home, name))]).map(path => {
  const s = statSync(path)
  return { path: join(HOME, relative(home, path)), size: s.size, modified_ms: Math.floor(s.mtimeMs), kind: s.isDirectory() ? 'dir' : 'file' }
})
const saved = path => JSON.parse(readFileSync(join(data, path), 'utf8'))
const apps = ['Calculator', 'Calendar', 'Contacts', 'Mail', 'Maps', 'Music', 'Notes', 'Photos', 'Preview', 'Reminders', 'TextEdit', 'Weather']
const pictures = Object.fromEntries(things.filter(t => t.path.endsWith('.png')).map(t => {
  const bytes = readFileSync(join(home, relative(HOME, t.path)))
  return [t.path, readdirSync(join(made, 'pictures')).find(name => bytes.equals(readFileSync(join(made, 'pictures', name)))).replace('.png', '.svg')]
}))

writeFileSync(out, JSON.stringify({
  made_ms: Math.floor(statSync(join(data, 'clipboard.json')).mtimeMs), home: HOME, pictures, things,
  snippets: saved('workspaces/default/snippets.json'), quicklinks: saved('workspaces/default/quicklinks.json'), clipboard: saved('clipboard.json'), recents: saved('recents.json'),
  apps: apps.map(name => ({ name, path: `/System/Applications/${name}.app` })),
}))
