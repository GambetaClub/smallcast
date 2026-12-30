// Draws what smallcast's own code says is in its list, and tells it what the visitor does.
import { session, KEY, MOD } from './session.js'

const WIDTH = 760
const NARROW = 620
const ROW = 48
const SAID_MS = 1800
const MAC = /Mac|iP(hone|ad|od)/.test(navigator.platform)

const el = (tag, name, ...inside) => {
  const e = document.createElement(tag)
  if (name) e.className = name
  e.append(...inside)
  return e
}
const at = file => new URL(file, import.meta.url)

const sheet = () => new Promise((loaded, failed) => {
  const link = el('link')
  Object.assign(link, { rel: 'stylesheet', href: at('demo.css'), onload: loaded, onerror: failed })
  document.head.append(link)
})

const get = async file => {
  const answer = await fetch(at(file))
  if (!answer.ok) throw Error(`${file}: ${answer.status}`)
  return answer
}

const picture = async file => {
  const image = new Image()
  image.src = at(file)
  await image.decode()
}

// Browsers round the clock, so a search that took no time only took less than one step of it.
const step = () => {
  const from = performance.now()
  let now = from
  while (now === from) now = performance.now()
  return now - from
}

const colours = look => {
  const say = shade => Object.entries(shade).map(([name, colour]) => `--sc-${name}:${colour}`).join(';')
  return `.sc{${say(look.dark)}}@media(prefers-color-scheme:light){.sc{${say(look.light)}}}body:has(#blood:checked) .sc{${say(look.blood)}}`
}

export async function mount(frame) {
  const [wasm, bytes] = await Promise.all([
    get('smallcast.wasm').then(r => r.arrayBuffer()), get('world.json').then(r => r.arrayBuffer()),
    sheet(), ...['Notes.webp', 'rtf.webp', 'pdf.webp'].map(picture),
  ])
  const world = new Uint8Array(bytes)
  const { pictures } = JSON.parse(new TextDecoder().decode(world))
  const began = performance.now()
  const clock = () => performance.now() - began
  const app = await session(wasm, world, clock)
  const look = app.look()
  const grain = step()
  const digits = Math.min(Math.max(Math.round(-Math.log10(grain)), 0), 2)

  document.head.append(el('style', '', colours(look)))
  const field = el('input')
  Object.assign(field, { type: 'text', autocomplete: 'off', spellcheck: false, enterKeyHint: 'go' })
  for (const [name, value] of Object.entries({
    role: 'combobox', 'aria-label': 'Search in smallcast', 'aria-expanded': 'true', 'aria-controls': 'sc-list', 'aria-autocomplete': 'list', 'aria-describedby': 'sc-about', autocapitalize: 'none', autocorrect: 'off',
  })) field.setAttribute(name, value)
  const chip = el('button', 'sc-chip')
  chip.type = 'button'
  const list = el('ul', 'sc-list')
  Object.assign(list, { id: 'sc-list', role: 'listbox', ariaLabel: 'Results', tabIndex: -1 })
  const empty = el('div', 'sc-empty', el('p'), el('p'))
  const left = el('div', 'sc-hints'), right = el('div', 'sc-hints')
  const pill = el('p', 'sc-pill'), question = el('p', 'sc-question')
  const beside = el('div', 'sc-beside')
  const footer = el('div', 'sc-footer', left, right)
  footer.ariaHidden = 'true'
  pill.ariaHidden = 'true'
  question.role = 'alert'
  const below = document.querySelector('.below')
  const about = el('span', '', 'This is smallcast’s own search, compiled for the browser, on invented data. Click the field and type.')
  about.id = 'sc-about'
  const took = el('p', 'sc-took')
  const said = el('p', 'sc-said')
  const heard = el('p', 'sc-heard')
  heard.role = 'status'

  const panel = el('div', 'sc', el('div', 'sc-main', el('div', 'sc-search', chip, field), list, empty, footer), beside, pill, question, heard)
  panel.role = 'group'
  panel.ariaLabel = 'smallcast, live, on invented data'

  const shape = (name, side) => {
    const box = el('span', side)
    box.innerHTML = look.shapes[name] ?? ''
    return box
  }
  const image = (file, name) => {
    const i = el('img', name)
    Object.assign(i, { src: at(file), alt: '', draggable: false })
    return i
  }
  const tile = (mark, inside) => {
    const [, from, to] = look.tiles[mark]
    const t = el('span', `sc-tile sc-${mark}`, inside)
    t.style.backgroundImage = `linear-gradient(${from}, ${to})`
    return t
  }
  const icon = (kind, of, title) => {
    if (kind === 'shape') return shape(of, 'sc-shape')
    if (kind === 'tile') return tile(of, look.tiles[of][0] ? shape(look.tiles[of][0], 'sc-glyph') : '=')
    if (kind === 'picture') return image(pictures[of], 'sc-thumb')
    if (kind === 'file') return image(`${of}.webp`, 'sc-file')
    // Only the icon that the pictures of the README show; the other apps get a letter.
    return title === 'Notes' ? image('Notes.webp', 'sc-app') : tile('Image', title[0])
  }
  const row = ([title, subtitle, badge, keyword, mark, kind, of], i) => {
    const words = el('span', 'sc-words', el('span', 'sc-name', title))
    if (subtitle) words.append(el('span', 'sc-sub', subtitle))
    const li = el('li', '', el('span', 'sc-icon', icon(kind, of, title)), words)
    if (keyword) li.append(el('kbd', 'sc-keyword', keyword))
    li.append(shape(mark, 'sc-kind'))
    Object.assign(li, { id: `sc-${i}`, role: 'option', ariaLabel: [title, subtitle, badge].filter(Boolean).join(', ') })
    return li
  }
  const hints = all => all.map(([keys, label]) => el('span', '', el('kbd', '', keys), label))

  let now, drawn = [], timer, hush
  // Until the first click the wheel and the finger scroll the page, not the list.
  const use = () => panel.classList.add('sc-used')

  const keep = (box, value, fill) => {
    const text = JSON.stringify(value)
    if (box.shown === text) return
    box.shown = text
    box.replaceChildren(...fill())
  }

  function draw(still) {
    const s = now = app.state()
    if (field.value !== s.query) field.value = s.query
    field.placeholder = s.placeholder
    chip.hidden = !s.label
    chip.textContent = `${s.label}  ✕`
    chip.ariaLabel = `Leave ${s.label}`
    s.rows.forEach((r, i) => {
      const text = JSON.stringify(r)
      if (drawn[i] === text) return
      drawn[i] = text
      list.children[i] ? list.children[i].replaceWith(row(r, i)) : list.append(row(r, i))
    })
    while (list.children.length > s.rows.length) list.lastChild.remove()
    drawn.length = s.rows.length
    list.querySelector('[aria-selected=true]')?.setAttribute('aria-selected', 'false')
    list.children[s.selected]?.setAttribute('aria-selected', 'true')
    if (s.rows.length) field.setAttribute('aria-activedescendant', `sc-${s.selected}`)
    else field.removeAttribute('aria-activedescendant')
    list.hidden = !s.rows.length
    empty.hidden = !list.hidden
    empty.firstChild.textContent = s.title
    empty.lastChild.textContent = s.hint
    keep(left, s.left, () => hints(s.left))
    keep(right, s.right, () => hints(s.right))
    panel.classList.toggle('sc-split', Boolean(s.preview))
    keep(beside, s.preview, () => {
      if (!s.preview) return []
      const [path, ...facts] = s.preview
      return path ? [el('div', 'sc-large', image(pictures[path])), ...facts.map(f => el('p', '', f))] : ['No selection']
    })
    question.textContent = s.question
    question.hidden = !s.question
    if (!still) {
      const top = s.selected * ROW
      list.scrollTop = Math.min(Math.max(list.scrollTop, top + ROW - (list.clientHeight - 12)), top)
    }
    if (s.outcome || s.message) tell(s.outcome || s.message, s.outcome)
    else if (!still) quiet()
    clearTimeout(timer)
    if (s.tick !== null) timer = setTimeout(() => { app.tick(); draw(true) }, Math.max(s.tick - clock(), 0) + 1)
  }

  function quiet() {
    clearTimeout(hush)
    pill.hidden = true
    said.replaceChildren(about)
  }

  function tell(text, outcome) {
    pill.textContent = `✓ ${text}`
    pill.hidden = false
    heard.textContent = text
    said.textContent = outcome ? `On your Mac: ${text[0].toLowerCase()}${text.slice(1)}. Nothing opens here.` : `On your Mac: “${text}”. Your clipboard here is as it was.`
    clearTimeout(hush)
    hush = setTimeout(() => { pill.hidden = !now.message }, SAID_MS)
  }

  function search(text) {
    const ms = app.query(text)
    took.textContent = `smallcast’s search took ${ms > 0 ? ms.toFixed(digits) : `less than ${grain.toFixed(digits)}`} ms in your browser`
    draw()
  }

  field.addEventListener('input', () => { search(field.value) })
  field.addEventListener('focus', () => {
    if (!panel.classList.contains('sc-used')) field.select()
    use()
  })
  field.addEventListener('keydown', e => {
    if (e.isComposing || e.altKey || e.shiftKey) return
    const mods = (e.metaKey ? MOD.cmd : 0) | (e.ctrlKey ? MOD.ctrl : 0)
    const letter = MAC && mods === MOD.ctrl && 'npjku'.includes(e.key) && e.key.charCodeAt(0)
    const code = letter || (mods === 0 || (mods === MOD.cmd && e.key === 'Enter')) && KEY[e.key] || MAC && mods === MOD.cmd && e.key === 'Backspace' && !field.value && KEY.Delete
    // Delete alone, and everything else, edits the text or belongs to the browser.
    if (!code || (e.key === 'Delete' && !mods)) return
    e.preventDefault()
    app.key(code, mods)
    draw()
    if (code === KEY.Escape) field.blur()
  })

  let last = ''
  list.addEventListener('pointermove', e => {
    const place = `${e.clientX} ${e.clientY}`
    const li = e.target.closest('li')
    // A list that moves under a still pointer selects nothing.
    if (e.pointerType !== 'mouse' || place === last || !li) return
    last = place
    const i = [...list.children].indexOf(li)
    if (i === now.selected) return
    app.point(i)
    draw(true)
  })
  list.addEventListener('click', e => {
    const li = e.target.closest('li')
    if (!li) return
    use()
    app.click([...list.children].indexOf(li))
    draw()
  })
  chip.addEventListener('click', () => { app.leaveList(); draw(); field.focus({ preventScroll: true }) })
  panel.addEventListener('mousedown', e => { if (e.target !== field) e.preventDefault() })
  panel.addEventListener('pointerup', e => { if (e.pointerType === 'mouse' && e.target !== chip) field.focus({ preventScroll: true }) })

  let finger = false
  const tries = [['notes'], ['1280*0.75'], ['/tri', 'Folders'], [':png'], ['', 'Clipboard']].map(([text, name = text]) => {
    const b = el('button', '', name)
    b.type = 'button'
    b.addEventListener('pointerdown', e => { finger = e.pointerType === 'touch' })
    b.addEventListener('click', () => {
      use()
      app.open(name === 'Clipboard')
      text ? search(text) : draw()
      frame.scrollIntoView({ block: 'nearest' })
      if (finger) return
      field.focus({ preventScroll: true })
      field.setSelectionRange(text.length, text.length)
    })
    return b
  })
  const row2 = el('div', 'sc-tries', ...tries)
  row2.role = 'group'
  row2.ariaLabel = 'Searches to try'

  const fit = () => {
    const wide = frame.clientWidth
    const base = wide < NARROW ? wide : WIDTH
    panel.style.width = `${base}px`
    panel.style.transform = `scale(${wide / base})`
  }
  fit()
  new ResizeObserver(fit).observe(frame)

  app.query('notes')
  frame.append(panel)
  draw()
  below.replaceChildren(el('div', '', said, took), row2)
  frame.classList.add('alive')
  performance.mark('smallcast-ready')
}
