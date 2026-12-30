// Gives smallcast's own panel its input, keeps the tabs in step with it and opens the windows that it asks for.
import { session, KEY, MOD } from './session.js'
import { painter, font } from './paint.js'
import { desk } from './windows.js'

/** What a tab does, as a person would: type, go down to the row of that name, press Return, and go on from there. */
const VIEWS = [
  { tab: 'v1', shows: s => s.view === 'list' && s.mode === 'All' },
  { tab: 'v2', shows: s => s.mode === 'Clipboard', type: 'clipboard', run: 'Show Clipboard History' },
  { tab: 'v3', shows: s => s.mode === 'Files', type: 'find files', run: 'Find Files', then: ['plan'] },
  { tab: 'v4', shows: s => s.mode === 'Snippets', type: 'snippets', run: 'Search Snippets' },
  { tab: 'v5', shows: s => s.view === 'monitor' || s.view === 'processes', type: 'system monitor', run: 'System Monitor' },
  { tab: 'v6', shows: s => s.view === 'preferences', type: 'preferences', run: 'Open Preferences', then: [KEY.ArrowDown, KEY.ArrowDown], until: ['blood', KEY.ArrowRight] },
]
const LETTER_MS = 42, KEY_MS = 150, BEGIN_MS = 220, SAID_MS = 6000
// Reload, a new window and their like stay with the browser.
const COMMANDS = 'eco,'
const ROLE = { heading: 5, button: 7, field: 8, switch: 9 }, STATE = { on: 1, selected: 4, choice: 16 }

const mac = /mac|iphone|ipad/i.test(navigator.userAgentData?.platform || navigator.platform)
const still = matchMedia('(prefers-reduced-motion: reduce)'), touch = matchMedia('(hover: none)'), light = matchMedia('(prefers-color-scheme: light)')
const at = file => new URL(file, import.meta.url).href
const el = (tag, name, props = {}, ...inside) => {
  const e = Object.assign(document.createElement(tag), props)
  if (name) e.className = name
  e.append(...inside)
  return e
}
const set = (e, all) => { for (const [name, value] of Object.entries(all)) value === null ? e.removeAttribute(name) : e.setAttribute(name, value) }
const pause = ms => new Promise(done => setTimeout(done, ms))

const get = async file => {
  const answer = await fetch(at(file))
  if (!answer.ok) throw Error(`${file}: ${answer.status}`)
  return answer
}
const sheet = () => new Promise((loaded, failed) => {
  document.head.append(Object.assign(document.createElement('link'), { rel: 'stylesheet', href: at('demo.css'), onload: loaded, onerror: () => failed(Error('demo.css')) }))
})

// Browsers round the clock, so a search that took no time only took less than one step of it.
const grain = (() => {
  const from = performance.now()
  let now = from
  while (now === from) now = performance.now()
  return now - from
})()
const digits = Math.min(Math.max(Math.round(-Math.log10(grain)), 0), 2)

export async function mount(shots, pressed) {
  const canvas = el('canvas')
  const field = el('input', 'sc-field', { type: 'text', autocomplete: 'off', spellcheck: false, enterKeyHint: 'go' })
  set(field, { autocapitalize: 'none', autocorrect: 'off', 'aria-describedby': 'sc-about' })
  const about = el('p', 'sc-unseen', { id: 'sc-about', textContent: 'smallcast’s own panel, compiled for the browser, on invented data. Type to search, use the arrow keys to move and Return to choose.' })
  const heard = el('p', 'sc-unseen', { role: 'status' })
  const list = el('div', 'sc-read', { id: 'sc-list' })
  const glass = el('div', 'sc-glass', {}, list, field)
  const said = el('span'), took = el('span')
  const foot = el('p', 'sc-foot', {}, said, took)
  const root = el('div', 'live', { role: 'group', ariaLabel: 'smallcast, live, on invented data' }, canvas, glass, about, heard, foot)
  set(canvas, { 'aria-hidden': 'true' })

  const [wasm, bytes] = await Promise.all([
    get('smallcast.wasm.gz').then(r => new Response(r.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer()), get('world.json').then(r => r.arrayBuffer()),
    // Text is measured before it is drawn, so the page's own face has to be here first.
    sheet(), ...(mac ? [] : [400, 500, 600].map(w => document.fonts.load(`${w} 16px Inter`))),
  ])
  shots.append(root)
  const world = new Uint8Array(bytes), { pictures } = JSON.parse(new TextDecoder().decode(world))
  const files = Object.fromEntries(['Notes', 'rtf', 'pdf', 'ics'].map(name => [name, at(`${name}.webp`)]))
  const began = performance.now(), clock = () => performance.now() - began

  let now, quiet = still.matches, seen = true, dead = false, moving = false, scheduled = false, timer, hover = null
  let turn = 0, acting = false, chosen = false, byKey = false, hush, spoken = 0
  let pen, frames = 0
  const app = await session(wasm, world, clock, {
    reduced: quiet, measure: (...text) => pen.measure(...text),
    paint: frame => { frames++; pen.draw(frame, now?.shade ?? 'dark', document.activeElement !== field) },
    // The painter needs the measures of the app, and the app needs the painter to measure its first text.
    ready: look => { pen = painter(canvas, look, Object.values(pictures).map(at), files, () => { if (now) paint(true) }) },
  })
  const look = app.look()

  function fail(error) {
    if (dead) return
    dead = true
    clearTimeout(timer)
    console.error(error)
    root.remove()
    shots.classList.remove('live-on')
  }

  function paint(all = false) {
    if (dead) return
    try { moving = app.frame(all) } catch (error) { return fail(error) }
    if (moving) request()
  }
  function request() {
    if (scheduled || dead || !seen || document.hidden) return
    scheduled = true
    requestAnimationFrame(() => {
      scheduled = false
      if (dead || !seen || document.hidden) return
      if (hover) {
        const [x, y] = hover
        hover = null
        return act(() => app.move(x, y))
      }
      paint()
    })
  }

  /** Does something to the app, draws what came of it and tells the page. */
  function act(what) {
    if (dead) return
    try {
      const answer = what()
      paint()
      const shade = now?.shade
      now = app.state()
      if (now.shade !== shade) {
        recolour()
        paint(true)
      }
      follow()
      return answer
    } catch (error) { fail(error) }
  }

  function follow() {
    layField()
    read()
    if (now.outcome || now.news.length) tell(now)
    const words = now.question || now.error || now.message
    if (words && words !== heard.textContent) heard.textContent = words
    if (!acting) mark()
    clearTimeout(timer)
    if (now.tick !== null && seen && !document.hidden) timer = setTimeout(() => act(app.tick), Math.max(now.tick - clock(), 0) + 1)
  }

  function recolour() {
    for (const [name, colour] of Object.entries(look[now.shade])) root.style.setProperty(`--sc-${name}`, colour)
    // This page is dark, so System begins as that. Once a visitor picks a theme, it follows their own system.
    if (now.shade !== 'dark' && !chosen) {
      chosen = true
      app.system(light.matches, quiet)
    }
  }

  const composing = () => field.matches('.sc-composing')
  function layField() {
    const f = now.field, listed = now.view === 'list'
    field.classList.toggle('sc-off', !f)
    if (f) {
      const [text, name, [x, y, w, h]] = f, [search, label, pad, tall] = look.type, big = h >= tall
      field.style.cssText = `left:${x}px;top:${y}px;width:${w}px;height:${h}px;padding:0 ${big ? 0 : pad}px;font:${font(big ? search : label, 0)};font-variant-numeric:inherit`
      if (!composing() && field.value !== text) field.value = text
      set(field, { 'aria-label': listed ? 'Search in smallcast' : name })
    } else {
      field.value = ''
      set(field, { 'aria-label': 'smallcast. Escape goes back.' })
    }
    set(field, listed
      ? { role: 'combobox', 'aria-expanded': String(now.rows.length > 0), 'aria-controls': 'sc-list', 'aria-autocomplete': 'list' }
      : { role: null, 'aria-expanded': null, 'aria-controls': null, 'aria-autocomplete': null, 'aria-activedescendant': null })
    if (listed) set(field, { 'aria-activedescendant': now.rows.length ? `sc-${now.selected}` : null })
  }

  /** The canvas is only a picture, so a screen reader gets the same things in the same places. */
  function read() {
    const listed = now.view === 'list'
    set(list, listed ? { role: 'listbox', 'aria-label': now.label || 'Results' } : { role: 'group', 'aria-label': now.view })
    const text = JSON.stringify(listed ? [now.rows, now.title, now.hint] : now.nodes)
    list.style.transform = listed ? `translateY(${look.measures.search - now.offset}px)` : ''
    if (list.shown !== text) {
      list.shown = text
      list.replaceChildren(...(listed ? options() : now.nodes.map(node)))
    }
    if (!listed) return
    list.querySelector('[aria-selected=true]')?.setAttribute('aria-selected', 'false')
    list.querySelector(`#sc-${now.selected}`)?.setAttribute('aria-selected', 'true')
  }
  function options() {
    if (!now.rows.length) return [el('p', '', { textContent: [now.title, now.hint].filter(Boolean).join('. ') })]
    const groups = []
    now.rows.forEach(([title, subtitle, badge, keyword, section, top, h], i) => {
      const words = [title, subtitle, badge, keyword && !subtitle.includes(keyword) && keyword].filter(Boolean).join(', ')
      const option = el('div', '', { id: `sc-${i}`, role: 'option', ariaLabel: words, ariaSelected: 'false' })
      option.style.cssText = `top:${top}px;height:${h}px`
      if (section || !groups.length) groups.push(el('div', '', { role: 'group', ariaLabel: section || now.label }))
      groups.at(-1).append(option)
    })
    return groups
  }
  function node([role, name, value, flags, [x, y, w, h]]) {
    const pressed = role === ROLE.button || role === ROLE.switch
    const e = el(pressed ? 'button' : 'span', '', { textContent: [name, value].filter(Boolean).join(', ') })
    if (role === ROLE.field) e.hidden = true
    if (role === ROLE.heading) set(e, { role: 'heading', 'aria-level': '3' })
    if (role === ROLE.switch) set(e, { role: 'switch', 'aria-checked': String(Boolean(flags & STATE.on)) })
    if (flags & STATE.choice) set(e, { 'aria-pressed': String(Boolean(flags & STATE.selected)) })
    if (pressed) {
      Object.assign(e, { type: 'button', tabIndex: -1 })
      e.addEventListener('click', event => { event.stopPropagation(); press(x + w / 2, y + h / 2) })
    }
    e.style.cssText = `left:${x}px;top:${y}px;width:${w}px;height:${h}px`
    return e
  }

  const windows = desk({
    from: root, quiet: () => quiet, touch: () => touch.matches,
    focus: () => { if (!touch.matches) field.focus({ preventScroll: true }) },
    picture: path => pictures[path] && at(pictures[path]),
  })
  function tell({ outcome, news }) {
    const opened = news.some(([what, of]) => windows.open(what, of))
    const text = outcome && outcome[0].toLowerCase() + outcome.slice(1)
    said.textContent = !text || opened ? '' : `On your Mac: ${text}. Nothing opens here.`
    if (outcome) heard.textContent = opened ? outcome : said.textContent
    foot.classList.toggle('sc-told', Boolean(said.textContent))
    clearTimeout(hush)
    hush = setTimeout(() => { said.textContent = ''; foot.classList.remove('sc-told') }, SAID_MS)
  }

  function search(text) {
    const ms = act(() => app.query(text))
    if (ms === undefined) return
    took.textContent = `smallcast’s search took ${ms > 0 ? ms.toFixed(digits) : `less than ${grain.toFixed(digits)}`} ms in your browser`
  }

  // Tabs and panel follow each other. A tab's typing ends as soon as the visitor does anything.
  const tabs = VIEWS.map(view => [view, document.getElementById(view.tab)]).filter(([, tab]) => tab)
  function mark() {
    const tab = tabs.find(([view]) => view.shows(now))?.[1]
    if (!tab || tab.checked) return
    tab.checked = true
    tab.dispatchEvent(new Event('change', { bubbles: true }))
  }
  function* typing(text) {
    for (let i = 1; i <= text.length; i++) { search(text.slice(0, i)); yield LETTER_MS }
  }
  function* steps({ type, run, then = [], until }) {
    act(app.open)
    yield BEGIN_MS
    if (!type) return
    yield* typing(type)
    if (!run) return
    yield KEY_MS
    const row = now.rows.findIndex(([title]) => title === run)
    while (now.selected < row) { key(KEY.ArrowDown); yield KEY_MS }
    key(KEY.Enter)
    yield KEY_MS
    for (const next of then) {
      if (typeof next === 'string') yield* typing(next)
      else { key(next); yield KEY_MS }
    }
    for (let i = 0; until && now.shade !== until[0] && i < 4; i++) { key(until[1]); yield KEY_MS * 3 }
  }
  async function show(view, quick) {
    const mine = ++turn
    acting = true
    for (const wait of steps(view)) {
      if (quick) continue
      await pause(wait)
      if (mine !== turn) return
    }
    acting = false
    mark()
  }
  /** `fresh` is for a letter: what the tab has typed so far goes, and the visitor's own word begins. */
  function interrupt(fresh) {
    if (!acting) return
    turn++
    acting = false
    if (fresh) act(app.open)
    mark()
  }
  // Not on "change": from a list without a tab of its own, Search is already chosen and still has to answer.
  for (const [view, tab] of tabs) tab.addEventListener('click', () => { if (!dead && (acting || !view.shows(now))) show(view, quiet) })

  // What the page says that smallcast answers can be tried in the panel.
  for (const dt of document.querySelectorAll('.asks dt')) {
    const ask = el('button', 'ask', { type: 'button', title: 'Try it in the panel', textContent: dt.textContent })
    ask.addEventListener('click', () => {
      if (dead) return
      shots.scrollIntoView({ behavior: quiet ? 'auto' : 'smooth', block: 'center' })
      if (!touch.matches) field.focus({ preventScroll: true })
      show({ type: ask.textContent }, quiet)
    })
    dt.replaceChildren(ask)
  }

  const key = (code, mods = 0) => act(() => app.key(code, mods))
  function press(x, y, mods = 0) {
    act(() => { app.move(x, y); app.down(x, y, mods) })
    act(() => app.up(x, y, mods))
  }
  const point = e => {
    const box = canvas.getBoundingClientRect(), { width, height } = look.measures
    return [(e.clientX - box.left) * width / box.width, (e.clientY - box.top) * height / box.height]
  }

  root.addEventListener('pointermove', e => { if (e.pointerType !== 'touch') { hover = point(e); request() } })
  root.addEventListener('pointerleave', e => { if (e.pointerType !== 'touch') { hover = [-1, -1]; request() } })
  glass.addEventListener('mousedown', e => { if (e.target !== field) e.preventDefault() })
  glass.addEventListener('pointerdown', e => {
    interrupt(false)
    if (e.pointerType === 'touch' || e.target === field) return
    field.focus({ preventScroll: true })
    if (e.button === 0 || e.button === 2) press(...point(e), e.button === 2 ? MOD.right : 0)
  })
  // A tap on a row must not call up the keyboard of a phone. A tap on the field does.
  glass.addEventListener('click', e => {
    if (e.target === field || !(e.pointerType === 'touch' || !e.pointerType && touch.matches)) return
    press(...point(e))
    act(() => app.move(-1, -1))
  })
  glass.addEventListener('contextmenu', e => { if (e.target !== field) e.preventDefault() })
  glass.addEventListener('wheel', e => {
    // The page keeps its wheel until the panel is in use, and gets it back at the end of a list.
    if (document.activeElement !== field || e.ctrlKey) return
    const unit = e.deltaMode === 1 ? 16 : 1
    act(() => app.move(...point(e)))
    const before = frames
    act(() => app.scroll(-e.deltaX * unit, -e.deltaY * unit))
    if (frames > before) e.preventDefault()
  }, { passive: false })

  field.addEventListener('keydown', e => {
    if (e.isComposing || e.keyCode === 229) return
    const cmd = mac ? e.metaKey : e.ctrlKey, letter = e.key.length === 1 ? e.key.toLowerCase() : ''
    const mods = (cmd && MOD.cmd) | (e.shiftKey && MOD.shift) | (e.altKey && MOD.alt) | (mac && e.ctrlKey && MOD.ctrl)
    if (e.key !== 'Tab' && !['Shift', 'Meta', 'Control', 'Alt'].includes(e.key)) interrupt(Boolean(letter) && !cmd)
    if (e.key === 'Tab') return
    if (e.key === 'Escape' && now.view === 'list' && now.mode === 'All' && !now.query) return field.blur()
    const listed = now.view === 'list', empty = !field.value
    let code
    if (['Enter', 'Escape', 'ArrowUp', 'ArrowDown'].includes(e.key)) code = !listed || !e.altKey && !e.shiftKey ? KEY[e.key] : 0
    else if (['PageUp', 'PageDown'].includes(e.key)) code = listed ? 0 : KEY[e.key]
    else if (['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(e.key)) code = !listed && empty && KEY[e.key]
    else if (e.key === 'Backspace') code = empty && KEY.Backspace
    else if (mac && mods === MOD.ctrl && 'npjku'.includes(letter)) code = letter.charCodeAt(0)
    else if (cmd && letter && COMMANDS.includes(letter) && field.selectionStart === field.selectionEnd) code = letter.charCodeAt(0)
    if (!code) return
    e.preventDefault()
    key(code, mods)
  })
  field.addEventListener('compositionstart', () => { interrupt(true); field.classList.add('sc-composing') })
  field.addEventListener('compositionend', () => { field.classList.remove('sc-composing'); layField() })
  field.addEventListener('beforeinput', () => interrupt(true))
  field.addEventListener('input', () => {
    if (now.view === 'list') search(field.value)
    else act(() => app.edit(field.value))
  })
  // A ring only for who comes with the Tab key: a text field always counts as :focus-visible.
  document.addEventListener('keydown', e => { byKey = e.key === 'Tab' }, true)
  document.addEventListener('pointerdown', () => { byKey = false }, true)
  field.addEventListener('focus', () => { root.classList.toggle('key-focus', byKey); paint(true) })
  field.addEventListener('blur', () => { root.classList.remove('key-focus'); paint(true) })

  const fit = () => {
    glass.style.transform = `scale(${root.clientWidth / look.measures.width})`
    if (pen.resize(root.clientWidth, devicePixelRatio) && now) paint(true)
  }
  const wake = () => { if (now) { act(app.tick); paint(true) } }
  fit()
  new ResizeObserver(fit).observe(root)
  addEventListener('resize', fit)
  new IntersectionObserver(([entry]) => {
    const was = seen
    seen = entry.isIntersecting
    seen && !was ? wake() : seen || clearTimeout(timer)
  }, { rootMargin: '80px' }).observe(shots)
  document.addEventListener('visibilitychange', () => { document.hidden ? clearTimeout(timer) : wake() })
  still.addEventListener('change', () => { quiet = still.matches; act(() => app.system(chosen && light.matches, quiet)) })
  light.addEventListener('change', () => { if (chosen) act(() => app.system(light.matches, quiet)) })

  await show((tabs.find(([, tab]) => tab.checked) ?? tabs[0])?.[0] ?? VIEWS[0], true)
  took.textContent = ''
  // The stills give way in one frame, once every drawing of the first one is there.
  while (pen.waiting && !dead) await pause(10)
  if (dead) return
  paint(true)
  requestAnimationFrame(() => {
    shots.classList.add('live-on')
    performance.mark('smallcast-ready')
  })
  if (pressed && !touch.matches) field.focus({ preventScroll: true })
}
