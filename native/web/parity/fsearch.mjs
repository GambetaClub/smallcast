#!/usr/bin/env node
// Stands in for fsearch: every word has to be in the name, and the score is always the same.
import { readdirSync, statSync } from 'node:fs'
import { join } from 'node:path'

const [query] = process.argv.slice(2)
const root = query.match(/in:"([^"]*)"/)[1]
const words = query.replace(/in:"[^"]*"/, '').split(' ').filter(Boolean)
const option = name => words.find(w => w.startsWith(`${name}:`))?.slice(name.length + 1)
const folders = option('kind') === 'dir'
const extensions = option('ext')?.split(',')
const unit = { h: 3600, d: 86400 }
const window = option('mtime')?.match(/<(\d+)(.)/)
const oldest = window ? Date.now() - window[1] * unit[window[2]] * 1000 : 0
const wanted = words.filter(w => !/^(kind|ext|limit|mtime):/.test(w)).map(w => w.toLowerCase())

const hits = []
const walk = dir => {
  for (const e of readdirSync(dir, { withFileTypes: true })) {
    if (e.name.startsWith('.') || e.name === 'Library') continue
    const path = join(dir, e.name), name = e.name.toLowerCase(), s = statSync(path)
    if (e.isDirectory()) walk(path)
    if (e.isDirectory() !== folders || s.mtimeMs < oldest || !wanted.every(w => name.includes(w))) continue
    if (extensions && !extensions.includes(name.split('.').pop())) continue
    hits.push({ path, score: 1, mtime: Math.floor(s.mtimeMs / 1000) })
  }
}
walk(root)
console.log(JSON.stringify({ hits }))
