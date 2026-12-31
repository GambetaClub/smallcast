// The symbols that macOS gives the app and a browser does not have, drawn by hand on a grid of 16 points.
// Most are from Switchblade's website (MIT, see THIRD_PARTY_NOTICES). "|" parts a drawing, and "#" fills instead of draws.
const dot = (x, y, r = .85) => `#M${x - r} ${y}a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0Z`
const ring = (x, y, r) => `M${x - r} ${y}a${r} ${r} 0 1 0 ${2 * r} 0a${r} ${r} 0 1 0 ${-2 * r} 0Z`
const box = (x, y, w, h, r) => `M${x + r} ${y}h${w - 2 * r}a${r} ${r} 0 0 1 ${r} ${r}v${h - 2 * r}a${r} ${r} 0 0 1 ${-r} ${r}h${2 * r - w}a${r} ${r} 0 0 1 ${-r} ${-r}v${2 * r - h}a${r} ${r} 0 0 1 ${r} ${-r}Z`

export const SYMBOLS = {
  'chevron.left': 'M10 3.2L5.4 8L10 12.8',
  'chevron.right': 'M6 3.2L10.6 8L6 12.8',
  'arrow.triangle.branch': `M4.4 5.2V10.8M4.4 9.4C4.4 7.4 11.6 8.8 11.6 5.6|${ring(4.4, 3.6, 1.5)}|${ring(4.4, 12.4, 1.5)}|${ring(11.6, 4, 1.5)}`,
  'arrow.triangle.2.circlepath': 'M13 6.4A5.2 5.2 0 0 0 3.4 5.4M3.2 2.8V5.6H6M3 9.6A5.2 5.2 0 0 0 12.6 10.6M12.8 13.2V10.4H10',
  'checkmark.circle': `${ring(8, 8, 5.8)}|M5.4 8.3L7.2 10.1L10.6 6`,
  'checkmark.circle.fill': `#${ring(8, 8, 6.2)}M5.1 7.6L4.2 8.5L7.3 11.4L11.9 6L10.9 5.2L7.2 9.6Z`,
  'bolt.fill': '#M9.4 1.4L3.4 9H7.4L6.6 14.6L12.6 7H8.6Z',
  'doc.on.clipboard': 'M5.5 2.875H5A2 2 0 0 0 3 4.875V12.375A2 2 0 0 0 5 14.375H11A2 2 0 0 0 13 12.375V4.875A2 2 0 0 0 11 2.875H10.5M6.5 1.625H9.5A1 1 0 0 1 10.5 2.625V3.125A1 1 0 0 1 9.5 4.125H6.5A1 1 0 0 1 5.5 3.125V2.625A1 1 0 0 1 6.5 1.625ZM6 7.875H10M6 10.625H8.5',
  'doc.text': 'M4.4 1.8H9.2L12.8 5.4V12.6A1.6 1.6 0 0 1 11.2 14.2H4.8A1.6 1.6 0 0 1 3.2 12.6V3.4A1.6 1.6 0 0 1 4.8 1.8M5.8 8H10.2M5.8 10.8H10.2',
  'text.quote': 'M3 4H13M6.4 8H13M6.4 12H13M3 7.4V12.6',
  'folder': 'M2 4.6A1.6 1.6 0 0 1 3.6 3H6.2L7.8 4.8H12.4A1.6 1.6 0 0 1 14 6.4V11.4A1.6 1.6 0 0 1 12.4 13H3.6A1.6 1.6 0 0 1 2 11.4Z',
  'folder.fill': '#M2 4.6A1.6 1.6 0 0 1 3.6 3H6.2L7.8 4.8H12.4A1.6 1.6 0 0 1 14 6.4V11.4A1.6 1.6 0 0 1 12.4 13H3.6A1.6 1.6 0 0 1 2 11.4Z',
  'magnifyingglass': `${ring(6.8, 6.8, 4.4)}|M10.2 10.2L13.8 13.8`,
  'internaldrive': `M3.7 4.4A1.4 1.4 0 0 1 5 3.6H11A1.4 1.4 0 0 1 12.3 4.4L14 8.6V11A1.4 1.4 0 0 1 12.6 12.4H3.4A1.4 1.4 0 0 1 2 11V8.6ZM2.2 8.6H13.8M4.4 10.5H8|${dot(11.4, 10.5, .8)}`,
  'square.and.arrow.down': 'M8 1.8V9.6M5.2 6.8L8 9.6L10.8 6.8M5 5.4H4.2A1.6 1.6 0 0 0 2.6 7V12.4A1.6 1.6 0 0 0 4.2 14H11.8A1.6 1.6 0 0 0 13.4 12.4V7A1.6 1.6 0 0 0 11.8 5.4H11',
  'link': 'M6.842 8.568A3 3 0 0 0 11.359 8.884L13.303 6.939A3 3 0 0 0 9.061 2.697L8 3.757M9.158 7.432A3 3 0 0 0 4.641 7.116L2.697 9.061A3 3 0 0 0 6.939 13.303L8 12.243',
  'globe': `${ring(8, 8, 6)}|M2.2 8H13.8M8 2C5 5 5 11 8 14C11 11 11 5 8 2`,
  'cpu': 'M5.625 4.2H10.375A1.425 1.425 0 0 1 11.8 5.625V10.375A1.425 1.425 0 0 1 10.375 11.8H5.625A1.425 1.425 0 0 1 4.2 10.375V5.625A1.425 1.425 0 0 1 5.625 4.2ZM7.288 6.575H8.713A0.712 0.712 0 0 1 9.425 7.288V8.713A0.712 0.712 0 0 1 8.713 9.425H7.288A0.712 0.712 0 0 1 6.575 8.713V7.288A0.712 0.712 0 0 1 7.288 6.575ZM6.575 2.063V4.2M6.575 11.8V13.938M2.063 6.575H4.2M11.8 6.575H13.938M9.425 2.063V4.2M9.425 11.8V13.938M2.063 9.425H4.2M11.8 9.425H13.938',
  'equal': 'M3 6H13M3 10H13',
  'network': `${ring(8, 8, 6)}|M2.2 8H13.8M8 2C5 5 5 11 8 14C11 11 11 5 8 2`,
  'gearshape': `${ring(8, 8, 2.1)}|M8 1.8V3.6M8 12.4V14.2M1.8 8H3.6M12.4 8H14.2M3.6 3.6L4.9 4.9M11.1 11.1L12.4 12.4M12.4 3.6L11.1 4.9M4.9 11.1L3.6 12.4|${ring(8, 8, 4.4)}`,
  'power': 'M10.894 4.361A4.7 4.7 0 1 1 5.106 4.361M8 1.485V6.89',
  'circle.lefthalf.filled': `${ring(8, 8, 5.8)}|#M8 2.2A5.8 5.8 0 0 0 8 13.8Z`,
  'calendar': `M4.5 3.25H11.5A2 2 0 0 1 13.5 5.25V12A2 2 0 0 1 11.5 14H4.5A2 2 0 0 1 2.5 12V5.25A2 2 0 0 1 4.5 3.25ZM2.5 6.75H13.5M5.5 1.75V4.25M10.5 1.75V4.25|${dot(5.5, 10.375, 0.85)}|${dot(8, 10.375, 0.85)}|${dot(10.5, 10.375, 0.85)}`,
  'envelope': `${box(1.8, 3.4, 12.4, 9.2, 1.8)}|M2.4 4.6L8 9L13.6 4.6`,
  'music.note': `M6.4 11.6V3.6L12.6 2.4V10.2|${dot(4.8, 11.8, 1.8)}|${dot(11, 10.4, 1.8)}`,
  'location.fill': '#M14 2L2 7.2L7.6 8.4L8.8 14Z',
  'person.crop.circle': `${ring(8, 8, 6)}|${ring(8, 6.6, 2)}|M4.2 12.4C5 10.6 6.4 10 8 10S11 10.6 11.8 12.4`,
  'return': 'M12.6 3.6V8.2A1.6 1.6 0 0 1 11 9.8H3.4M6.2 6.8L3.2 9.8L6.2 12.8',
  'arrow.down.circle': `${ring(8, 8, 5.8)}|M8 5V11M5.4 8.6L8 11.1L10.6 8.6`,
  'chart.bar': `${box(2.4, 8.4, 2.8, 5, .8)}|${box(6.6, 5.4, 2.8, 8, .8)}|${box(10.8, 2.6, 2.8, 10.8, .8)}`,
  'command': 'M5.8 5.8H10.2V10.2H5.8ZM5.8 5.8H4.2A1.7 1.7 0 1 1 5.8 4.2ZM10.2 5.8V4.2A1.7 1.7 0 1 1 11.8 5.8ZM10.2 10.2H11.8A1.7 1.7 0 1 1 10.2 11.8ZM5.8 10.2V11.8A1.7 1.7 0 1 1 4.2 10.2Z',
  'doc': 'M4.8 1.8H9.2L12.8 5.4V12.6A1.6 1.6 0 0 1 11.2 14.2H4.8A1.6 1.6 0 0 1 3.2 12.6V3.4A1.6 1.6 0 0 1 4.8 1.8ZM9 2V5.6H12.6',
  'exclamationmark.triangle': `M8 2.6L14 13H2ZM8 6.6V9.4|${dot(8, 11.2, .8)}`,
  'exclamationmark.triangle.fill': '#M8 1.8L14.8 13.6H1.2ZM7.2 6V10H8.8V6ZM7.2 11V12.5H8.8V11Z',
  'externaldrive': `${box(2, 5, 12, 6, 1.8)}|${dot(11.4, 8, .8)}`,
  'photo': `${box(1.8, 3, 12.4, 10, 1.8)}|M2.2 11.4L6 7.6L9.2 10.8L11 9L13.8 11.6|${dot(10.6, 6, 1)}`,
  'slider.horizontal.3': `M2 4H8.6M12.2 4H14M2 8H4M7.6 8H14M2 12H8.6M12.2 12H14|${ring(10.4, 4, 1.8)}|${ring(5.8, 8, 1.8)}|${ring(10.4, 12, 1.8)}`,
  'sparkles': '#M6.4 3L7.8 7L11.8 8.4L7.8 9.8L6.4 13.8L5 9.8L1 8.4L5 7ZM12.2 1.8L12.9 3.7L14.8 4.4L12.9 5.1L12.2 7L11.5 5.1L9.6 4.4L11.5 3.7Z',
  'star': 'M8 2.2L9.8 6L13.9 6.5L10.9 9.4L11.6 13.5L8 11.5L4.4 13.5L5.1 9.4L2.1 6.5L6.2 6Z',
  'arrow.up.forward.app': `${box(2.4, 2.4, 11.2, 11.2, 3)}|M6.2 9.8L9.8 6.2M6.8 6.2H9.8V9.2`,
  'arrow.clockwise': 'M13 8.4A5 5 0 1 1 10.9 4.2M8.3 1.6L11 4.2L8.4 6.9',
  'eye': `M1.6 8C3 5.4 5.3 4 8 4S13 5.4 14.4 8C13 10.6 10.7 12 8 12S3 10.6 1.6 8Z|${ring(8, 8, 2)}`,
  'eye.slash': `M1.6 8C3 5.4 5.3 4 8 4S13 5.4 14.4 8C13 10.6 10.7 12 8 12S3 10.6 1.6 8Z|${ring(8, 8, 2)}|M3.2 2.8L12.8 13.2`,
  'xmark.circle': `${ring(8, 8, 5.8)}|M6 6L10 10M10 6L6 10`,
  'bolt.slash.fill': '#M9.4 1.4L3.4 9H7.4L6.6 14.6L12.6 7H8.6Z|M2.8 2.8L13.2 13.2',
  'doc.on.doc': `${box(2.4, 2, 7.6, 9.4, 1.8)}|M12.2 5.2A1.6 1.6 0 0 1 13.6 6.8V12.4A1.8 1.8 0 0 1 11.8 14.2H7.4A1.6 1.6 0 0 1 5.9 13.6`,
  'textformat': 'M1.8 12.4L5.2 3.8L8.6 12.4M3 9.6H7.4M14 7.4V12.4M14 10A2.3 2.4 0 1 1 9.5 10A2.3 2.4 0 0 1 14 10',
  'trash': 'M2.25 4.25H13.75M6 4.25V3A1.25 1.25 0 0 1 7.25 1.75H8.75A1.25 1.25 0 0 1 10 3V4.25M3.75 4.25V12.75A1.5 1.5 0 0 0 5.25 14.25H10.75A1.5 1.5 0 0 0 12.25 12.75V4.25M6.75 7V11.5M9.25 7V11.5',
  'terminal': `${box(1.8, 2.8, 12.4, 10.4, 2)}|M4.6 6L6.8 8L4.6 10M8.4 10.2H11.2`,
  'square.and.pencil': 'M8 3H4.4A1.8 1.8 0 0 0 2.6 4.8V11.6A1.8 1.8 0 0 0 4.4 13.4H11.2A1.8 1.8 0 0 0 13 11.6V8M12.4 1.8L14.2 3.6L8.4 9.4L6 10L6.6 7.6Z',
  'pencil': 'M10.6 2.8L13.2 5.4L5.4 13.2L2.4 13.6L2.8 10.6Z',
  'safari': `${ring(8, 8, 6)}|#M10.8 5.2L9 9L5.2 10.8L7 7Z`,
  'play.fill': '#M4.4 2.8A.8 .8 0 0 1 5.6 2.1L13.2 7.3A.8 .8 0 0 1 13.2 8.7L5.6 13.9A.8 .8 0 0 1 4.4 13.2Z',
  'plus': 'M8 3V13M3 8H13',
  'curlybraces': 'M6 2.6C4 2.6 4.6 5 4.4 6.4C4.3 7.4 3.6 8 2.6 8C3.6 8 4.3 8.6 4.4 9.6C4.6 11 4 13.4 6 13.4M10 2.6C12 2.6 11.4 5 11.6 6.4C11.7 7.4 12.4 8 13.4 8C12.4 8 11.7 8.6 11.6 9.6C11.4 11 12 13.4 10 13.4',
  'scissors': `${ring(4.2, 4.4, 1.9)}|${ring(4.2, 11.6, 1.9)}|M5.8 5.6L13.6 11.6M5.8 10.4L13.6 4.4`,
  'text.line.first.and.arrowtriangle.forward': '#M2 2.6L5.4 4.6L2 6.6Z|M8 4.6H14M2.4 9H14M2.4 12.6H14',
  'list.bullet': `M6 4H13.4M6 8H13.4M6 12H13.4|${dot(3, 4, .9)}|${dot(3, 8, .9)}|${dot(3, 12, .9)}`,
  'number': 'M6 2.6L4.6 13.4M11.4 2.6L10 13.4M2.8 5.8H13.4M2.4 10.2H13',
  'arrow.up.right.square': `${box(2.4, 2.4, 11.2, 11.2, 2)}|M6 10L10 6M6.8 6H10V9.2`,
  'arrow.up.arrow.down': 'M5 13V3M2.4 5.6L5 3L7.6 5.6M11 3V13M8.4 10.4L11 13L13.6 10.4',
  'doc.plaintext': 'M4.8 1.8H11.2A1.6 1.6 0 0 1 12.8 3.4V12.6A1.6 1.6 0 0 1 11.2 14.2H4.8A1.6 1.6 0 0 1 3.2 12.6V3.4A1.6 1.6 0 0 1 4.8 1.8ZM5.8 5.2H10.2M5.8 8H10.2M5.8 10.8H8.4',
  'gear': `${ring(8, 8, 4.4)}|${ring(8, 8, 1.6)}|M8 1.8V3.6M8 12.4V14.2M1.8 8H3.6M12.4 8H14.2M3.6 3.6L4.9 4.9M11.1 11.1L12.4 12.4M12.4 3.6L11.1 4.9M4.9 11.1L3.6 12.4`,
  'hourglass': 'M4 2H12M4 14H12M5 2V4.6L8 8L11 4.6V2M5 14V11.4L8 8L11 11.4V14',
  'link.badge.plus': 'M6.2 8.6A3 3 0 0 0 10.4 8.9L12.6 6.7A3 3 0 0 0 8.4 2.5L7.6 3.3M8.6 7.4A3 3 0 0 0 4.4 7.1L2.4 9.1A3 3 0 0 0 5.6 13.3M11.6 10.2V14.2M9.6 12.2H13.6',
  'photo.on.rectangle': `${box(1.6, 2, 9.8, 7.8, 1.6)}|M2 8.4L4.8 5.8L7.4 8.6|M13 5.4A1.6 1.6 0 0 1 14.4 7V12.4A1.6 1.6 0 0 1 12.8 14H6.2A1.6 1.6 0 0 1 4.6 12.4|${dot(8.4, 4.8, .8)}`,
  'textformat.size.larger': 'M1.6 12.8L5.8 3.2L10 12.8M3 9.6H8.6M10.8 6.6L12.8 4.6L14.8 6.6',
  'textformat.size.smaller': 'M2.6 12.8L5.8 5.4L9 12.8M3.7 10.4H7.9M10.8 5L12.8 7L14.8 5',
  'xmark.bin': 'M2.6 3.6H13.4M4 3.6L4.8 12.8A1.5 1.5 0 0 0 6.3 14.2H9.7A1.5 1.5 0 0 0 11.2 12.8L12 3.6M6.4 7L9.6 10.4M9.6 7L6.4 10.4',
}

// Plain tiles for the invented apps: a symbol and two colours. None is the icon of a real app.
export const TILES = {
  Calculator: ['equal', '#5b6472', '#3a414c'],
  Calendar: ['calendar', '#d8575f', '#a5333f'],
  Contacts: ['person.crop.circle', '#a98a63', '#7a5f3f'],
  Mail: ['envelope', '#4f8fe0', '#2c62b4'],
  Maps: ['location.fill', '#4fae7c', '#2c7f57'],
  Music: ['music.note', '#d8567f', '#a02f5b'],
  Photos: ['photo', '#c98b3c', '#965f1e'],
  Preview: ['magnifyingglass', '#5a9fb8', '#35708a'],
  Reminders: ['checkmark.circle', '#7c78d8', '#514da8'],
  TextEdit: ['doc.text', '#7d8592', '#525966'],
  'Paper Desk': ['doc.on.doc', '#8a7ac0', '#5a4b90'],
  'Picture Box': ['photo', '#4d9d95', '#2c6b66'],
  'Plain Reader': ['text.quote', '#b5785a', '#83503a'],
  Weather: ['globe', '#56a2d6', '#2f74a8'],
}

const made = new Map()
function parts(name) {
  let all = made.get(name)
  if (!all) {
    all = (SYMBOLS[name] ?? '').split('|').filter(Boolean).map(p => p[0] === '#' ? [new Path2D(p.slice(1)), true] : [new Path2D(p), false])
    made.set(name, all)
  }
  return all
}

/** Draws a symbol around the middle of the canvas `c`, as large as the text of `size` points. */
export function symbol(c, name, size, ink) {
  const k = size / 12.6
  c.save()
  c.scale(k, k)
  c.translate(-8, -8)
  c.lineWidth = name.startsWith('chevron') ? 1.7 : 1.3
  c.lineCap = c.lineJoin = 'round'
  c.fillStyle = c.strokeStyle = ink
  for (const [path, filled] of parts(name)) filled ? c.fill(path, 'evenodd') : c.stroke(path)
  c.restore()
}

export function tile(c, name, x, y, side) {
  const [mark, from, to] = TILES[name] ?? ['command', '#5b6472', '#3a414c'], room = side * .8, edge = side * .1
  const paint = c.createLinearGradient(0, y + edge, 0, y + edge + room)
  paint.addColorStop(0, from)
  paint.addColorStop(1, to)
  c.save()
  c.beginPath()
  c.roundRect(x + edge, y + edge, room, room, room * .24)
  c.fillStyle = paint
  c.fill()
  c.translate(x + side / 2, y + side / 2)
  symbol(c, mark, side * .42, '#fff')
  c.restore()
}
