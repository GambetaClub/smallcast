(() => {
  const icon = document.querySelector('.icon'), key = icon?.querySelector('.key');
  if (!key) return;
  const still = matchMedia('(prefers-reduced-motion: reduce)');
  let timer, pressed = false;
  const up = () => icon.classList.remove('shut', 'set');

  const press = () => {
    pressed = true;
    clearTimeout(timer);
    icon.classList.remove('set');
    icon.classList.add('shut');
    timer = setTimeout(up, 260);
    const r = icon.getBoundingClientRect();
    document.dispatchEvent(new CustomEvent('smallcast:press', { detail: { x: r.left + scrollX + r.width / 2, y: r.top + scrollY + r.height / 2 } }));
  };

  // The spring back has to start from the very bottom. The timer is for when nothing moves.
  key.addEventListener('transitionend', () => {
    if (!pressed || !icon.classList.contains('shut')) return;
    clearTimeout(timer);
    up();
  });
  icon.addEventListener('click', press);
  icon.addEventListener('keydown', e => { if (e.repeat && e.key === 'Enter') e.preventDefault(); });
  const TAKEN = 'a, button, input, textarea, select, summary, label, pre, canvas, iframe, [contenteditable], [role=application], .desk, .shots, .frame';
  addEventListener('keydown', e => {
    if (e.key !== 'Enter' || e.repeat || e.defaultPrevented || e.isComposing || e.metaKey || e.ctrlKey || e.altKey || e.shiftKey) return;
    if (!e.target.closest?.(TAKEN)) press();
  });

  if (still.matches || document.hidden) return;
  // Before the first paint the key starts down. After it, it goes down in view, so nothing jumps.
  icon.classList.add('shut');
  icon.classList.toggle('set', !performance.getEntriesByType('paint').length);
  Promise.allSettled([...icon.querySelectorAll('img')].map(img => img.decode()))
    .then(() => { if (!pressed) timer = setTimeout(up, 260); });
})();
