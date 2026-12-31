// The only way in and out of smallcast.wasm, which is smallcast's own Blood code. The comparison in native/web/parity uses it too.
export const KEY = {
  Enter: 13, Escape: 27, Backspace: 127, ArrowUp: 63232, ArrowDown: 63233, ArrowLeft: 63234, ArrowRight: 63235,
  Delete: 63272, Home: 63273, End: 63275, PageUp: 63276, PageDown: 63277,
}
export const MOD = { cmd: 1, shift: 2, alt: 4, ctrl: 8, repeat: 16, right: 0x10000 }
const EVENT = { move: 3, down: 4, up: 5, scroll: 6, key: 7 }
/** Bytes of one item of each part of a frame, from the `ui` package's gpu/abi.blood. */
export const SIZE = { quads: 80, strokes: 64, runs: 64, icons: 48, images: 64, tris: 64, clips: 32 }

const { exp, log, log2, log10, sin, cos, tan, pow } = Math
const word = new DataView(new ArrayBuffer(4))

export function half(n) {
  const e = (n >> 10) & 31, sign = n & 0x8000 ? -1 : 1
  return sign * ((n & 1023) + (e ? 1024 : 0)) * 2 ** ((e || 1) - 25)
}
function toHalf(x) {
  word.setFloat32(0, x)
  const n = word.getUint32(0), sign = n >>> 16 & 0x8000, e = (n >>> 23 & 255) - 112
  if (e >= 31) return sign | 0x7c00
  if (e < -10) return sign
  const m = n & 0x7fffff | 0x800000, cut = e > 0 ? 13 : 14 - e, kept = e > 0 ? e << 10 | m >>> 13 & 1023 : m >>> cut
  const rest = m & (1 << cut) - 1, middle = 1 << cut - 1
  return sign | kept + Number(rest > middle || rest === middle && kept & 1)
}

/** `ready` gets the look before the first text is measured. `paint` gets each new frame and may keep nothing of it. */
export async function session(source, world, clock, { measure = text => text.length * 7, paint = () => {}, ready = () => {}, reduced = false } = {}) {
  let said = ''
  const decoder = new TextDecoder(), encoder = new TextEncoder()
  const bytes = (at, size) => new Uint8Array(wasm.memory.buffer, at >>> 0, size)
  const env = {
    exp, log, log2, log10, sin, cos, tan, pow, __extendhfsf2: half, __truncsfhf2: toHalf,
    blood_ui_measure_text: (_host, at, size, points, face) => measure(decoder.decode(bytes(at, size)), points, Number(face)),
    // Zero says that there are none, and the library then uses its own. The app never gets the clipboard of the visitor.
    ...Object.fromEntries(['font_metrics', 'clipboard_read', 'clipboard_write', 'ime_commit', 'ime_preedit'].map(name => [`blood_ui_${name}`, () => 0n])),
    sc_take: (at, size) => { said = decoder.decode(bytes(at, size)) },
    sc_paint(...parts) {
      const frame = {}
      Object.entries(SIZE).forEach(([name, size], i) => { frame[name] = new DataView(wasm.memory.buffer, parts[i * 2] >>> 0, parts[i * 2 + 1] * size) })
      frame.text = (at, size) => decoder.decode(bytes(parts[14] + at, size))
      paint(frame)
    },
  }
  const made = await WebAssembly.instantiate(source, { env })
  const wasm = (made.instance ?? made).exports
  wasm.__wasm_call_ctors()

  const lend = (data, use) => {
    const at = wasm.blood_alloc(data.length || 1, 16) >>> 0
    bytes(at, data.length).set(data)
    const answer = use(at, data.length)
    wasm.blood_free(at, data.length || 1)
    return answer
  }
  const hear = say => { say(); return JSON.parse(said) }
  ready(hear(wasm.sc_look))
  const id = lend(world, (at, size) => wasm.sc_start(at, size, Number(reduced)))
  if (!id) throw Error('The invented data cannot be read')
  const send = (kind, mods, a, b) => wasm.sc_event(id, clock(), kind, mods, Math.round(a), Math.round(b))
  const at = (kind, x, y, mods = 0) => send(kind, mods, x * 16, y * 16)

  return {
    look: () => hear(wasm.sc_look),
    state: () => hear(() => wasm.sc_state(id)),
    /** Milliseconds in the search alone. */
    query(text) {
      const ms = lend(encoder.encode(text), (at, size) => {
        const now = clock(), from = performance.now()
        wasm.sc_query(id, now, at, size)
        return performance.now() - from
      })
      wasm.sc_settle(id, clock())
      return ms
    },
    edit: text => lend(encoder.encode(text), (at, size) => wasm.sc_edit(id, clock(), at, size)),
    open: () => wasm.sc_open(id, clock()),
    key: (code, mods = 0) => send(EVENT.key, mods, code, 0),
    move: (x, y) => at(EVENT.move, x, y),
    down: (x, y, mods) => at(EVENT.down, x, y, mods),
    up: (x, y, mods) => at(EVENT.up, x, y, mods),
    scroll: (x, y) => at(EVENT.scroll, x, y),
    tick: () => wasm.sc_tick(id, clock()),
    system: (light, still) => wasm.sc_system(id, clock(), Number(light), Number(still)),
    /** Paints what has changed, or all of it, and says whether something still moves. */
    frame: (all = false) => wasm.sc_frame(id, clock(), Number(all)) === 1,
  }
}
