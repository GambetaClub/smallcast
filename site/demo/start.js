// The stills stay until the live panel has drawn its first frame, and for good when it cannot load.
const shots = document.querySelector('#app .shots')
let begun = false, button

const start = pressed => {
  if (begun) return
  begun = true
  import('./demo.js').then(demo => demo.mount(shots, pressed))
    .catch(error => console.info('smallcast stays a picture.', error)).finally(() => button?.remove())
}

if (!shots || typeof WebAssembly !== 'object' || typeof DecompressionStream !== 'function') console.info('smallcast stays a picture in this browser.')
else if (navigator.connection?.saveData) {
  button = Object.assign(document.createElement('button'), { type: 'button', className: 'try-launcher', textContent: 'Try smallcast' })
  button.addEventListener('click', () => {
    button.disabled = true
    button.textContent = 'Opening…'
    start(true)
  }, { once: true })
  shots.append(button)
} else {
  shots.addEventListener('click', () => start(true), { once: true })
  const idle = window.requestIdleCallback ?? (run => setTimeout(run, 200)), begin = () => idle(() => start(false), { timeout: 2000 })
  const near = new IntersectionObserver(([entry]) => {
    if (!entry.isIntersecting) return
    near.disconnect()
    if (document.readyState === 'complete') begin()
    else addEventListener('load', begin, { once: true })
  }, { rootMargin: '300px' })
  near.observe(shots)
}
