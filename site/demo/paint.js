// Paints the display list of smallcast's own drawing code on a canvas, by the rules of the shaders of the `ui` package.
import { SIZE, half } from './session.js'
import { symbol, tile } from './icons.js'

const WEIGHTS = [400, 500, 600, 700, 400, 300, 400]
const MONO = 4
const SANS_FONTS = '-apple-system, BlinkMacSystemFont, Inter, system-ui, sans-serif'
const MONO_FONTS = 'ui-monospace, "SF Mono", Menlo, "DejaVu Sans Mono", monospace'
export const font = (size, face) => `${WEIGHTS[face] ?? 400} ${size}px ${face === MONO ? MONO_FONTS : SANS_FONTS}`

const QUAD = { hole: 1, gradient: 5 }
const FLAG = { squircle: 1, overlay: 4, clip: 32, field: 64 }
const RUN = { banded: 8, clip: 64, overlay: 128 }
const NO_CLIP = 0xffffffff
const STEPS = 8

const toByte = l => Math.round(255 * (l <= .0031308 ? l * 12.92 : 1.055 * l ** (1 / 2.4) - .055))
const toLight = b => b <= 10.31475 ? b / 255 / 12.92 : ((b / 255 + .055) / 1.055) ** 2.4
const css = ([r, g, b]) => `rgb(${toByte(Math.min(r, 1))},${toByte(Math.min(g, 1))},${toByte(Math.min(b, 1))})`
// The app blends in linear light and a canvas does not, so what is seen through is worked out here and painted solid.
const over = (back, [r, g, b, a]) => [r + back[0] * (1 - a), g + back[1] * (1 - a), b + back[2] * (1 - a)]
const light = hex => [1, 3, 5].map(i => toLight(parseInt(hex.slice(i, i + 2), 16)))

const shapes = new Map()
/** A rectangle with round corners, or with the softer corners that the app gives its rows and cards. */
function outline(w, h, radii, soft) {
  const key = `${w} ${h} ${radii} ${soft}`
  let path = shapes.get(key)
  if (path) return path
  if (shapes.size > 500) shapes.clear()
  path = new Path2D()
  const least = Math.min(w, h) / 2, r = Math.min(radii[0], least)
  if (!soft || r <= 1.5 || r >= least * .95) path.roundRect(0, 0, w, h, radii.map(x => Math.min(x, least)))
  else {
    const t = Math.min(Math.max((r / least - .55) / .4, 0), 1), power = 2 / (2.7 - .7 * t * t * (3 - 2 * t))
    const corner = (x, y, sx, sy, back) => {
      for (let i = 0; i <= STEPS; i++) {
        const a = (back ? STEPS - i : i) / STEPS * Math.PI / 2
        path.lineTo(x + sx * r * Math.cos(a) ** power, y + sy * r * Math.sin(a) ** power)
      }
    }
    corner(w - r, h - r, 1, 1, false)
    corner(r, h - r, -1, 1, true)
    corner(r, r, -1, -1, false)
    corner(w - r, r, 1, -1, true)
    path.closePath()
  }
  shapes.set(key, path)
  return path
}

const load = src => {
  const image = new Image()
  image.src = src
  return { image, ready: image.decode() }
}

/** `look` is what `sc_look` says, `pictures` the files of the numbers after its drawings, and `ask` wants another frame. */
export function painter(canvas, look, pictures, files, ask) {
  const c = canvas.getContext('2d')
  const { width, height } = look.measures
  const kept = new Map()
  let scale = 0, shade = 'dark', waiting = 0

  // An SVG stays sharp at any size, so each drawing is one image for each colour of the text.
  function picture(key, src) {
    let one = kept.get(key)
    if (!one) {
      kept.set(key, one = load(src()))
      waiting++
      one.ready.catch(error => console.error(`${key}: ${error}`)).then(() => { if (!--waiting) ask() })
    }
    return one.image.complete && one.image.naturalWidth ? one.image : null
  }
  const drawing = id => {
    const [name, svg] = look.shapes[id - 1] ?? []
    if (!svg) return picture(id, () => pictures[id - look.shapes.length - 1])
    const ink = name.endsWith(' glyph') ? '#ffffff' : look[shade].ink
    return picture(`${id} ${ink}`, () => `data:image/svg+xml,${encodeURIComponent(svg.replaceAll('currentColor', ink).replaceAll('var(--bg-solid)', look[shade].back).replace('<svg ', '<svg width="64" height="64" '))}`)
  }

  const widths = new Map()
  function measure(text, size, face) {
    const key = `${face} ${size} ${text}`
    let w = widths.get(key)
    if (w === undefined) {
      if (widths.size > 6000) widths.clear()
      c.font = font(size, face)
      w = c.measureText(text).width
      widths.set(key, w)
    }
    return w
  }

  function draw(frame, from, caret) {
    const { quads, strokes, runs, icons, images, tris, clips } = frame
    shade = from
    const laid = [[0, 0, width, height, light(look[shade].back)]]
    const four = (d, p) => [0, 4, 8, 12].map(i => d.getFloat32(p + i, true))
    const halves = (d, p) => [0, 2, 4, 6].map(i => half(d.getUint16(p + i, true)))
    const under = ([x, y, w, h]) => laid.findLast(([bx, by, bw, bh]) => x >= bx - .01 && y >= by - .01 && x + w <= bx + bw + .01 && y + h <= by + bh + .01)?.[4] ?? laid[0][4]
    const enter = (slot, plain) => {
      c.save()
      if (slot === NO_CLIP) return
      const at = slot === undefined ? -1 : slot * SIZE.clips
      const box = at < 0 ? plain : four(clips, at)
      if (!box || !box.some(Boolean)) return
      const radii = at < 0 ? [0] : four(clips, at + 16)
      c.beginPath()
      c.roundRect(...box, radii)
      c.clip()
    }

    function quad(p) {
      const kind = quads.getUint32(p + 32, true), flags = quads.getUint32(p + 36, true)
      if (kind === QUAD.hole || flags & FLAG.field && !caret) return
      const box = four(quads, p), [x, y, w, h] = box
      const fill = halves(quads, p + 56), second = halves(quads, p + 64), shadow = halves(quads, p + 72), line = half(quads.getUint16(p + 48, true))
      const radii = halves(quads, p + 40), path = outline(w, h, radii, flags & FLAG.squircle), back = under(box)
      enter(flags & FLAG.clip ? flags >>> 16 : undefined, four(quads, p + 16))
      c.translate(x, y)
      if (kind === QUAD.gradient) {
        const paint = c.createLinearGradient(0, 0, shadow[0] > .5 ? 0 : w, shadow[0] > .5 ? h : 0)
        // Over text the canvas has to blend. Elsewhere the app's own blend is known.
        const seen = ([r, g, b, a]) => flags & FLAG.overlay
          ? css(a ? [r / a, g / a, b / a] : [back[0], back[1], back[2]]).replace(')', `,${a > .7 ? 1 : a})`) : css(over(back, [r, g, b, a]))
        paint.addColorStop(0, seen(fill))
        paint.addColorStop(1, seen(second))
        c.fillStyle = paint
        c.fill(path)
        if (!(flags & FLAG.overlay)) laid.push([...box, over(back, fill.map((v, i) => (v + second[i]) / 2))])
      } else {
        const filled = over(back, fill)
        if (fill[3] > .0005) {
          c.fillStyle = css(filled)
          if (shadow[0] > .01 && shadow[3] > .001) {
            c.shadowColor = `rgba(0,0,0,${shadow[3]})`
            c.shadowBlur = shadow[0] * scale
            c.shadowOffsetY = shadow[1] * scale
          }
          c.fill(path)
          c.shadowColor = 'transparent'
          laid.push([...box, filled])
        }
        if (line > .01 && second[3] > .001) {
          const ring = new Path2D(path)
          ring.addPath(outline(w - 2 * line, h - 2 * line, radii.map(r => Math.max(r - line, 0)), flags & FLAG.squircle), new DOMMatrix([1, 0, 0, 1, line, line]))
          c.fillStyle = css(over(filled, second))
          c.fill(ring, 'evenodd')
        }
      }
      c.restore()
    }

    // Under a curve the ink fades with the height above the baseline, so all its triangles share one gradient.
    function hill(list) {
      let top = Infinity, foot = 0, most = [0, 0, 0, 0]
      const path = new Path2D()
      for (const p of list) {
        const at = [0, 8, 16].map(i => [tris.getFloat32(p + i, true), tris.getFloat32(p + i + 4, true)])
        at.forEach(([x, y], i) => {
          i ? path.lineTo(x, y) : path.moveTo(x, y)
          foot = Math.max(foot, y)
          if (y < top) { top = y; most = halves(tris, p + 24 + i * 8) }
        })
        path.closePath()
      }
      const back = laid[0][4], paint = c.createLinearGradient(0, top, 0, foot)
      for (let i = 0; i <= STEPS; i++) paint.addColorStop(i / STEPS, css(over(back, most.map(v => v * (1 - i / STEPS)))))
      enter(tris.getUint32(list[0] + 48, true))
      c.fillStyle = paint
      c.fill(path)
      c.restore()
    }

    function curve(list) {
      const p = list[0], ink = halves(strokes, p + 40), path = new Path2D()
      let last = ''
      for (const q of list) {
        const [x0, y0, cx, cy] = four(strokes, q), [x1, y1] = four(strokes, q + 16)
        if (last !== `${x0} ${y0}`) path.moveTo(x0, y0)
        path.quadraticCurveTo(cx, cy, x1, y1)
        last = `${x1} ${y1}`
      }
      enter(strokes.getUint32(p + 48, true))
      c.strokeStyle = css(over(laid[0][4], ink))
      c.lineWidth = strokes.getFloat32(p + 24, true) * 2
      c.lineCap = c.lineJoin = 'round'
      c.stroke(path)
      c.restore()
    }

    function image(p) {
      const [x, y, w, h] = four(images, p), flags = images.getUint32(p + 60, true)
      const one = drawing(images.getUint32(p + 56, true))
      if (!one) return
      enter(flags & FLAG.clip ? flags >>> 16 : undefined, four(images, p + 16))
      c.drawImage(one, x, y, w, h)
      c.restore()
    }

    function text(p) {
      const [x, y, w, h] = four(runs, p), align = runs.getUint8(p + 43), side = align & 3
      const size = runs.getUint16(p + 40, true) / 16
      const [r, g, b, a] = [44, 45, 46, 47].map(i => runs.getUint8(p + i))
      enter(align & RUN.clip ? runs.getUint32(p + 16, true) : undefined, four(runs, p + 16))
      c.font = font(size, runs.getUint8(p + 42))
      c.textAlign = ['left', 'center', 'right'][side]
      c.fillStyle = `rgba(${r},${g},${b},${a / 255})`
      // Text stands on a whole pixel, as on the Mac: half its box and half a capital letter below the top.
      const line = Math.round((y + runs.getFloat32(p + 52, true) + h / 2 + size * .355) * scale) / scale
      c.fillText(frame.text(runs.getUint32(p + 32, true), runs.getUint32(p + 36, true)), x + runs.getFloat32(p + 48, true) + w * side / 2, line)
      c.restore()
    }

    function icon(p) {
      const [x, y, w, h] = four(icons, p), kind = icons.getUint8(p + 42), name = frame.text(icons.getUint32(p + 32, true), icons.getUint32(p + 36, true))
      const [r, g, b, a] = [44, 45, 46, 47].map(i => icons.getUint8(p + i))
      enter(kind & RUN.clip ? icons.getUint32(p + 16, true) : undefined, four(icons, p + 16))
      if ((kind & 3) === 0) {
        c.translate(x + w / 2, y + h / 2)
        symbol(c, name, icons.getUint16(p + 40, true) / 16 || h, `rgba(${r},${g},${b},${a / 255})`)
      } else {
        const last = name.split('/').pop(), app = last.endsWith('.app') ? last.slice(0, -4) : ''
        const file = files[app || last.split('.').pop()]
        if (file) {
          const one = picture(file, () => file)
          if (one) c.drawImage(one, x, y, w, h)
        } else tile(c, app, x, y, w)
      }
      c.restore()
    }

    // What stands over the rest has a higher band, and the overlay comes after all of them.
    const jobs = []
    const add = (data, size, run, level) => { for (let p = 0; p < data.byteLength; p += size) jobs.push([level(p), run, p]) }
    const banded = flags => (flags & FLAG.overlay ? 256 : 0) + (flags >>> 8 & 255)
    add(quads, SIZE.quads, quad, p => banded(quads.getUint32(p + 36, true)))
    add(tris, SIZE.tris, hill, p => banded(tris.getUint32(p + 52, true)))
    add(strokes, SIZE.strokes, curve, p => banded(strokes.getUint32(p + 56, true)))
    add(images, SIZE.images, image, p => banded(images.getUint32(p + 60, true)))
    add(runs, SIZE.runs, text, p => (runs.getUint8(p + 43) & RUN.overlay ? 256 : 0) + (runs.getUint8(p + 43) & RUN.banded ? runs.getUint32(p + 20, true) : 0))
    add(icons, SIZE.icons, icon, p => (icons.getUint8(p + 42) & RUN.overlay ? 256 : 0) + (icons.getUint8(p + 42) >> 2 & 15 | icons.getUint8(p + 43) & 240))
    const order = [quad, hill, curve, image, text, icon]
    jobs.sort((a, b) => a[0] - b[0] || order.indexOf(a[1]) - order.indexOf(b[1]) || a[2] - b[2])

    c.setTransform(scale, 0, 0, scale, 0, 0)
    c.clearRect(0, 0, width, height)
    // Nothing of the window shows past its round corners.
    c.save()
    c.beginPath()
    c.roundRect(0, 0, width, height, look.measures.radius)
    c.clip()
    // Pieces of one curve, or of the hill under it, are painted in one go, so that their ends do not show.
    const number = (d, p) => d.getFloat32(p, true)
    const same = (a, b) => a[1] === hill
      ? Math.abs(number(tris, b[2]) - number(tris, a[2])) <= Math.abs(number(tris, a[2] + 8) - number(tris, a[2])) + .01
      : [24, 40, 44, 48].every(i => strokes.getUint32(a[2] + i, true) === strokes.getUint32(b[2] + i, true))
    for (let i = 0; i < jobs.length; i++) {
      const [level, run, at] = jobs[i]
      if (run !== hill && run !== curve) { run(at); continue }
      const list = [at]
      while (jobs[i + 1]?.[1] === run && jobs[i + 1][0] === level && same(jobs[i], jobs[i + 1])) list.push(jobs[++i][2])
      run(list)
    }
    c.restore()
  }

  return {
    draw, measure,
    get waiting() { return waiting > 0 },
    resize(w, ratio) {
      const next = Math.min(w / width * ratio, 4)
      if (next === scale || !next) return false
      scale = next
      canvas.width = Math.round(width * scale)
      canvas.height = Math.round(height * scale)
      return true
    },
  }
}
