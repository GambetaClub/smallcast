// The small windows that open on the page when a visitor runs something. All that they show is made up and drawn here.
// How they are picked up, thrown and put away is from Switchblade's website (MIT, see THIRD_PARTY_NOTICES).
import { flick, motion, weight } from './motion.js'

const EDGE = 8, OPENING_STEP = 30
const el = (tag, name, props = {}, ...inside) => {
  const e = Object.assign(document.createElement(tag), props)
  if (name) e.className = name
  e.append(...inside)
  return e
}
const drawing = path => new DOMParser().parseFromString(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 12 12" aria-hidden="true"><path d="${path}"/></svg>`, 'image/svg+xml').documentElement
const last = path => path.split('/').pop()

const TEXTS = {
  'call-notes.rtf': 'Call on Tuesday\n\nPresent: Ana, Tom, me\n\nThe list has to stay readable on a small screen.\nTom sends the floor plan today.\nNext call on Friday at 10.',
  'plan-2027.rtf': 'Plan for 2027\n\nSpring: the garden wall\nSummer: two weeks by the sea\nAutumn: learn to bake bread\nWinter: read all that was bought in spring',
  'garden-notes.rtf': 'Garden\n\nThe roses want more sun. The mint wants less of everything.\nWater early, before nine.\nSow the beans after the last frost.',
  'garden-plan.pdf': 'Garden plan\n\nNorth side: ferns, moss, a bench\nSouth side: tomatoes, basil, beans\nBy the door: rosemary, so that it is close to the kitchen',
  'ferry-notes.pdf': 'Ferry\n\nLeaves at 9:40 from platform 2, then the bus to the port.\nTickets are on the phone.\nSit on the left for the lighthouse.',
  'packing-notes.pdf': 'To pack\n\nRain coat\nCharger and the short cable\nBook, the thin one\nTwo lemons, for no reason that anybody remembers',
  'trip-plan.ics': 'Trip to the coast\n\nFriday 9:40, train from platform 2\nSaturday 11:00, walk to the lighthouse\nSunday 17:20, back home',
}
const NOTE = 'To do today:\nanswer Ana, water the mint, ship the small thing first.'

function writing(name, title, text) {
  const area = el('textarea', 'sc-text', { spellcheck: false, value: text, ariaLabel: name })
  return {
    title, body: area, focus: area,
    /** Puts `more` where the cursor stands, as the paste of the app does. */
    paste(more) { area.setRangeText(more, area.selectionStart, area.selectionEnd, 'end'); area.scrollTop = area.scrollHeight },
  }
}

function picture(src, title) {
  const image = el('img', '', { src, alt: `${title}, a made-up picture`, draggable: false })
  let zoom = 1
  const button = (label, by) => {
    const b = el('button', '', { type: 'button', textContent: label })
    b.addEventListener('click', () => { zoom = by ? Math.min(4, Math.max(.5, zoom * by)) : 1; image.style.transform = `scale(${zoom})` })
    return b
  }
  return { title, body: el('div', 'sc-picture', {}, el('figure', '', {}, image), el('div', 'sc-buttons', {}, button('Smaller', 1 / 1.4), button('Actual size', 0), button('Larger', 1.4))) }
}

const DAYS = [['Mon', 'Plan the week'], ['Tue', 'Call with Ana', 'Dentist'], ['Wed', 'Garden'], ['Thu', 'Lunch with Tom'], ['Fri', 'Train at 9:40']]

/** A page for an address that nobody has: the visitor's own words come back in it, as text. */
function page(address) {
  let url
  try { url = new URL(address) } catch { url = new URL('https://example.com/') }
  const words = [...url.searchParams.values()].filter(Boolean), about = last(decodeURIComponent(url.pathname)).replaceAll('-', ' ') || url.host
  const hit = (where, title, text) => el('div', 'sc-hit', {}, el('small', '', { textContent: where }), el('strong', '', { textContent: title }), el('p', '', { textContent: text }))
  const inside = url.host.startsWith('calendar.')
    ? el('div', 'sc-week', {}, ...DAYS.map(([day, ...events]) => el('div', '', {}, el('h4', '', { textContent: day }), ...events.map(textContent => el('p', '', { textContent })))))
    : el('div', 'sc-hits', {}, ...words.length
      ? [hit(url.host, words.at(-1), `The first page that would come up for “${words.join(', ')}”.`), hit(url.host, `More about ${words.at(-1)}`, 'smallcast put your words into the address above.')]
      : [hit(url.host, about[0].toUpperCase() + about.slice(1), 'A page that does not exist, at the address that smallcast would open.')])
  return { title: url.host, body: el('div', 'sc-web', {}, el('p', 'sc-address', { textContent: address }), inside) }
}

/** Opens windows over the page. `from` is the panel, out of which they come. */
export function desk({ from, focus, quiet, touch, picture: pictureAt }) {
  const open = new Map()
  let layer, top = 0, count = 0, copied = ''

  const moves = motion({
    quiet,
    room({ node: { offsetWidth: width, offsetHeight: height } }) {
      const wide = document.documentElement.clientWidth, tall = innerHeight
      return { width, height, left: EDGE, top: EDGE, right: Math.max(EDGE, wide - width - EDGE), bottom: Math.max(EDGE, tall - Math.min(height, tall - 2 * EDGE) - EDGE) }
    },
    draw({ node }, { x, y, turn, sx, sy, fade }) {
      const level = Math.abs(turn) < .001 && Math.abs(sx - 1) + Math.abs(sy - 1) < .0001
      node.style.transform = `translate(${x.toFixed(2)}px,${y.toFixed(2)}px)${level ? '' : ` rotate(${turn.toFixed(3)}deg) scale(${sx.toFixed(4)},${sy.toFixed(4)})`}`
      node.style.opacity = fade < 1 ? fade.toFixed(3) : ''
    },
    gone(w) { w.keep ? w.node.hidden = true : w.node.remove() },
  })

  const toward = (w, by) => {
    const box = from.getBoundingClientRect(), { offsetWidth: width, offsetHeight: height } = w.node
    return { x: (box.left + box.width / 2 - w.x - width / 2) * by, y: (box.top + box.height / 2 - w.y - height / 2) * by }
  }
  const raise = w => {
    if (w.node.classList.contains('front')) return
    for (const other of open.values()) other.node.classList.toggle('front', other === w)
    w.node.style.zIndex = ++top
  }
  const shown = w => !w.node.hidden && !w.leaving
  const enter = w => (touch() ? w.node : w.focus ?? w.node).focus({ preventScroll: true })
  const topmost = all => all.filter(shown).sort((a, b) => b.node.style.zIndex - a.node.style.zIndex)[0]

  function vanish(w, keep) {
    const inside = w.node.contains(document.activeElement)
    if (!keep) open.delete(w.name)
    Object.assign(w, { leaving: true, keep })
    w.node.inert = true
    w.node.classList.remove('front', 'held')
    // Minimized, a window goes into the panel. Closed, it drops.
    moves.hide(w, keep
      ? { ...toward(w, 1), scale: .1, turn: 0, fade: [.5, .95] }
      : { x: 0, y: 34, scale: .8, turn: w.x + w.node.offsetWidth / 2 < innerWidth / 2 ? -2.5 : 2.5, fade: [.1, .85] }, keep)
    if (!inside) return
    const other = topmost([...open.values()])
    if (other) { raise(other); enter(other) } else focus()
  }

  function appear(w) {
    const minimized = w.node.hidden
    w.leaving = false
    w.node.hidden = false
    w.node.inert = false
    if (minimized) moves.put(w, w.x, w.y)
    const way = toward(w, minimized ? 1 : .45)
    moves.show(w, minimized ? { ...way, scale: .1, turn: 0, fade: [.5, .95] }
      : { ...way, scale: .5, turn: Math.max(-5, Math.min(5, way.x * .04)), fade: [.55, 1] })
    raise(w)
    enter(w)
  }

  function drag(w, handle) {
    handle.addEventListener('pointerdown', e => {
      if (e.button || w.held || w.leaving || e.target.closest('button')) return
      handle.setPointerCapture(e.pointerId)
      w.node.classList.add('held')
      moves.grab(w, e.clientX - w.x - w.node.offsetWidth / 2, e.clientY - w.y - w.node.offsetHeight / 2)
      const grab = [e.clientX - w.x, e.clientY - w.y], trail = []
      const move = m => {
        if (m.pointerId !== e.pointerId || !w.held) return
        const seen = m.getCoalescedEvents?.() ?? []
        for (const s of seen.length ? seen : [m]) trail.push([s.timeStamp, s.clientX, s.clientY])
        if (trail.length > 240) trail.splice(0, 120)
        moves.drag(w, m.clientX - grab[0], m.clientY - grab[1])
      }
      const drop = m => {
        if (m.pointerId !== e.pointerId) return
        for (const [name, run] of listening) handle.removeEventListener(name, run)
        w.node.classList.remove('held')
        // Closing a window takes it out of the hand that was holding it.
        if (w.held) moves.toss(w, m.type === 'pointerup' && !quiet() ? flick(trail, m.timeStamp) : [0, 0])
      }
      const listening = [['pointermove', move], ['pointerup', drop], ['pointercancel', drop]]
      for (const [name, run] of listening) handle.addEventListener(name, run)
    })
  }

  function make(name, content) {
    if (!layer) {
      layer = document.body.appendChild(el('div', 'desk'))
      layer.addEventListener('paste', e => {
        const w = [...open.values()].find(one => one.paste && one.node.contains(e.target))
        if (!copied || !w) return
        e.preventDefault()
        w.paste(copied)
      })
      addEventListener('resize', () => { for (const w of open.values()) if (shown(w)) moves.settle(w) })
      document.addEventListener('pointerdown', e => { if (!e.target.closest('.win')) for (const w of open.values()) w.node.classList.remove('front') }, true)
    }
    const w = { name, ...weight(), leaving: false, ...content }
    const close = () => vanish(w, false)
    const light = (kind, label, mark, run) => {
      const b = el('button', kind, { type: 'button', ariaLabel: `${label} ${w.title}` }, drawing(mark))
      b.addEventListener('click', run)
      return b
    }
    const header = el('header', '', {}, el('div', 'lights', {}, light('shut', 'Close', 'M4 4L8 8M8 4L4 8', close), light('mini', 'Minimize', 'M3.4 6H8.6', () => vanish(w, true))), el('b', '', { textContent: w.title }))
    w.node = el('div', 'win', { tabIndex: -1, role: 'dialog', ariaLabel: w.title }, header, el('div', 'body', {}, w.body))
    w.node.addEventListener('pointerdown', () => raise(w), true)
    w.node.addEventListener('focusin', () => raise(w))
    w.node.addEventListener('keydown', e => { if (e.key === 'Escape') { e.stopPropagation(); close() } })
    drag(w, header)
    layer.append(w.node)
    open.set(name, w)
    const box = from.getBoundingClientRect(), step = count++ % 6 * OPENING_STEP
    moves.put(w, box.left + Math.max(0, box.width * .42) + step, Math.max(box.top, 0) + 64 + step)
    return w
  }

  // What was copied in the panel can be pasted in these windows, until the visitor copies something for real.
  const forget = () => { copied = '' }
  for (const copy of ['copy', 'cut']) document.addEventListener(copy, forget)
  addEventListener('blur', forget)

  const message = () => writing('Message', 'New message', '')
  /** What each kind of window is called, and what is in it. */
  const kinds = {
    app: of => ({ Notes: ['notes', () => writing('Note', 'Notes', NOTE)], TextEdit: ['text', message], Preview: ['picture floor-plan.png', () => picture(pictureAt('/Users/you/Documents/floor-plan.png'), 'floor-plan.png')] })[of],
    file: of => {
      const name = last(of), src = pictureAt(of)
      if (src) return [`picture ${name}`, () => picture(src, name)]
      if (Object.hasOwn(TEXTS, name)) return [`file ${name}`, () => ({ title: name, body: el('pre', 'sc-page', { tabIndex: 0, textContent: TEXTS[name] }) })]
    },
    web: of => [`web ${of}`, () => page(of)],
  }

  function bring(name, content) {
    const w = open.get(name)
    if (w && shown(w)) { raise(w); enter(w) } else appear(w ?? make(name, content()))
    return open.get(name)
  }

  return {
    /** Does on the page what has happened on the invented Mac, and says whether a window opened for it. */
    hear(what, of) {
      if (what === 'copy') { copied = of; return false }
      if (what === 'hide' || what === 'quit') {
        const w = open.get(kinds.app(of)?.[0])
        if (w && shown(w)) vanish(w, what === 'hide')
        else if (w && what === 'quit') { open.delete(w.name); w.node.remove() }
        return false
      }
      if (what === 'paste') {
        // Into the text that was in front, as on the Mac, or into a new message.
        const w = topmost([...open.values()].filter(one => one.paste))
        bring(w?.name ?? 'text', message).paste(of)
        return true
      }
      const found = kinds[what]?.(of)
      if (found) bring(...found)
      return Boolean(found)
    },
  }
}
