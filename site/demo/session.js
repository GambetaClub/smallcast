// The only way in and out of smallcast.wasm, which is smallcast's own Blood code. The comparison in native/web/parity uses it too.
export const KEY = { ArrowDown: 1, ArrowUp: 2, Enter: 3, Escape: 4, Delete: 5 }
export const MOD = { cmd: 1, ctrl: 2 }

const { exp, log, log2, log10, sin, cos, tan, pow } = Math

export async function session(source, world, clock) {
  let said = ''
  const decoder = new TextDecoder(), encoder = new TextEncoder()
  const env = { exp, log, log2, log10, sin, cos, tan, pow, sc_take: (at, size) => { said = decoder.decode(new Uint8Array(wasm.memory.buffer, at >>> 0, size)) } }
  const made = await WebAssembly.instantiate(source, { env })
  const wasm = (made.instance ?? made).exports
  wasm.__wasm_call_ctors()

  const lend = (bytes, use) => {
    const at = wasm.blood_alloc(bytes.length || 1, 16) >>> 0
    new Uint8Array(wasm.memory.buffer).set(bytes, at)
    const answer = use(at, bytes.length)
    wasm.blood_free(at, bytes.length || 1)
    return answer
  }
  const id = lend(world, wasm.sc_start)
  if (!id) throw Error('The invented data cannot be read')
  const hear = say => { say(); return JSON.parse(said) }

  return {
    look: () => hear(wasm.sc_look),
    state: () => hear(() => wasm.sc_state(id)),
    /** Milliseconds in the search alone. */
    query: text => lend(encoder.encode(text), (at, size) => {
      const now = clock(), from = performance.now()
      wasm.sc_query(id, now, at, size)
      return performance.now() - from
    }),
    open: clipboard => wasm.sc_open(id, clock(), Number(clipboard)),
    key: (code, mods = 0) => wasm.sc_key(id, clock(), code, mods),
    point: row => wasm.sc_point(id, clock(), row),
    click: row => wasm.sc_click(id, clock(), row),
    leaveList: () => wasm.sc_leave_list(id, clock()),
    tick: () => wasm.sc_tick(id, clock()),
  }
}
