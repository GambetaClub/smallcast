// The numbers are in the page without this file. It adds the tabs and the race.
(() => {
  const section = document.querySelector('#speed'), root = section?.querySelector('.vs');
  if (!root) return;
  const still = matchMedia('(prefers-reduced-motion: reduce)');
  const slow = +root.dataset.slow, REST = 450;
  const pick = root.querySelector('.vs-pick'), tabs = root.querySelector('.vs-tabs'), go = root.querySelector('.vs-go');
  const panes = [...root.querySelectorAll('.vs-pane')], status = root.querySelector('[role=status]');
  const table = root.querySelector('.vs-lanes');

  const chosen = () => tabs.querySelector(':checked');
  const line = () => {
    const { offsetLeft: x, offsetTop: y, offsetWidth: w, offsetHeight: h } = chosen().parentElement;
    tabs.style.setProperty('--at', `translate(${x}px, ${y + h}px) scaleX(${w})`);
  };
  const turn = () => {
    for (const pane of panes) pane.classList.toggle('vs-shown', pane.dataset.tab === chosen().value);
    go.style.visibility = chosen().value === 'Speed' ? '' : 'hidden';
    line();
  };

  const rows = [...table.querySelectorAll('tr[data-race]')].map(row => ({
    row, leg: +row.dataset.race,
    lanes: [...row.querySelectorAll('.vs-lane')].map(cell => {
      const bar = cell.querySelector('i');
      return { cell, bar, digits: cell.querySelector('b'), wide: parseFloat(bar.style.width), value: +cell.dataset.value, places: +cell.dataset.digits, best: cell.classList.contains('vs-best') };
    }),
  }));
  // A screen reader always gets the measured value, never the running one.
  for (const { lanes } of rows) for (const { cell } of lanes) {
    const shown = cell.querySelector('.vs-number'), read = document.createElement('span');
    read.className = 'vs-vh';
    read.textContent = shown.textContent;
    shown.setAttribute('aria-hidden', 'true');
    cell.append(read);
  }
  let clock = 0;
  const legs = [...new Set(rows.map(r => r.leg))].sort((a, b) => a - b).map(leg => {
    const mine = rows.filter(r => r.leg === leg), start = clock += REST;
    clock += Math.max(...mine.flatMap(r => r.lanes.map(l => l.value))) * slow;
    return { rows: mine, start };
  });

  let raf = 0, begun = 0, spoken = false, ran = still.matches, seen = false;
  const put = (lane, ms) => {
    const done = ms >= lane.value;
    lane.bar.style.width = `${done ? lane.wide : lane.wide * ms / lane.value}%`;
    lane.digits.textContent = (done ? lane.value : ms).toFixed(lane.places);
    lane.cell.classList.toggle('vs-best', done && lane.best);
    return done;
  };
  const draw = now => {
    for (const { rows, start } of legs) for (const { row, lanes } of rows) {
      const ms = Math.max(0, (now - start) / slow), done = lanes.map(lane => put(lane, ms));
      row.classList.toggle('vs-wait', now < start);
      row.classList.toggle('vs-run', !done.every(Boolean));
    }
  };
  const stop = () => { cancelAnimationFrame(raf); raf = 0; draw(Infinity); };
  const say = () => {
    status.textContent = `Race over. ${rows.map(({ row }) => `${row.querySelector('th').textContent}: ${row.querySelector('.vs-word').textContent}.`).join(' ')}`;
  };
  const frame = now => {
    begun ||= now;
    draw(now - begun);
    if (now - begun < clock) { raf = requestAnimationFrame(frame); return; }
    raf = 0;
    if (spoken) say();
  };
  const race = aloud => {
    if (still.matches) return;
    ran = true;
    if (chosen().value !== 'Speed') { tabs.querySelector('[value=Speed]').checked = true; turn(); }
    cancelAnimationFrame(raf);
    begun = 0;
    spoken = aloud;
    status.textContent = '';
    draw(0);
    raf = requestAnimationFrame(frame);
  };

  const calm = () => {
    root.classList.toggle('vs-moves', !still.matches);
    go.hidden = still.matches;
    if (still.matches) { ran = true; stop(); }
  };
  pick.hidden = false;
  root.classList.add('vs-on');
  section.tabIndex = -1;
  calm();
  turn();
  still.addEventListener('change', calm);
  tabs.addEventListener('change', () => { if (raf) stop(); tabs.classList.add('vs-slide'); turn(); });
  new ResizeObserver(() => { tabs.classList.remove('vs-slide'); line(); }).observe(tabs);

  go.addEventListener('click', () => race(true));
  section.addEventListener('keydown', e => {
    if (e.key.toLowerCase() !== 'r' || e.metaKey || e.ctrlKey || e.altKey || still.matches) return;
    e.preventDefault();
    go.classList.add('vs-down');
    if (!e.repeat) race(true);
  });
  const lift = () => go.classList.remove('vs-down');
  addEventListener('keyup', lift);
  addEventListener('blur', lift);

  // The bars wait at zero only while nobody can see them, and the race starts by itself once.
  new IntersectionObserver(([e]) => {
    const was = seen;
    seen = e.isIntersecting;
    if (!seen) { if (raf) stop(); if (!ran) draw(0); }
    else if (!was && !ran && !document.hidden) race(false);
  }, { rootMargin: '0px 0px -25% 0px' }).observe(table);
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) { if (raf) stop(); }
    else if (seen && !ran) race(false);
  });
})();
