// The pictures stay until the live panel has drawn its first list, and for good when it cannot load.
const frame = document.querySelector('.frame')

const start = () => import('./demo.js').then(demo => demo.mount(frame)).catch(error => console.info('smallcast stays a picture.', error))

if (typeof WebAssembly === 'object' && !navigator.connection?.saveData) {
  const near = new IntersectionObserver(([entry]) => {
    if (!entry.isIntersecting) return
    near.disconnect()
    if (document.readyState === 'complete') start()
    else addEventListener('load', start, { once: true })
  }, { rootMargin: '400px' })
  near.observe(frame)
}
