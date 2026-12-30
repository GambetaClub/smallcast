// node site/versus.mjs writes the speed section of index.html from versus.json. With --check it only compares them.
import { readFileSync, writeFileSync } from 'node:fs';

const at = name => new URL(name, import.meta.url);
const data = JSON.parse(readFileSync(at('./versus.json'), 'utf8'));
const apps = Object.keys(data.apps);
const tabs = ['Speed', 'Memory', 'Size'];
const months = 'January February March April May June July August September October November December'.split(' ');
const speed = 'https://github.com/GambetaClub/smallcast/blob/main/docs/speed.md';
const across = 16;

const need = (ok, text) => { if (!ok) { console.error(`versus.json: ${text}`); process.exit(1); } };
const fits = (v, digits) => typeof v === 'number' && v > 0 && Number(v.toFixed(digits)) === v;
need(data.slow > 0, 'slow has to be a number above 0');
need(apps.length === 2, 'apps has to hold two apps');
for (const m of data.measures) {
  need(tabs.includes(m.tab), `${m.label}: no tab ${m.tab}`);
  need(['lower', 'higher'].includes(m.better), `${m.label}: better has to be lower or higher`);
  need(m.reads === 'amount' || m.better === 'lower', `${m.label}: a speed is better when lower`);
  need(!m.race || m.unit === 'ms', `${m.label}: only ms can race`);
  need(/^\d{4}-\d\d-\d\d$/.test(m.date), `${m.label}: no date`);
  for (const app of apps) {
    need(fits(m[app]?.value, m.digits), `${m.label}: the value of ${app} is not above 0 with at most ${m.digits} decimals`);
    need(m[app].version, `${m.label}: no version of ${app}`);
  }
}
for (const app of apps) need(fits(data.appears[app], data.appears.digits), `appears: the value of ${app}`);
for (const r of data.rewrite.rows) for (const v of [r.before, r.after].flat()) need(fits(v, r.digits), `rewrite, ${r.label}: ${v}`);

const list = parts => parts.length < 2 ? parts.join('') : `${parts.slice(0, -1).join(', ')} and ${parts.at(-1)}`;
const upper = text => text[0].toUpperCase() + text.slice(1);
const show = (v, digits, unit) => `${v.toFixed(digits)}&nbsp;${unit}`;
const day = date => { const [y, m, d] = date.split('-').map(Number); return { d, rest: `${months[m - 1]} ${y}` }; };
const days = dates => {
  const all = [...new Set(dates)].sort().map(day);
  return list(all.map((x, i) => x.rest === all[i + 1]?.rest ? `${x.d}` : `${x.d} ${x.rest}`));
};
const link = (href, text) => `<a class="vs-link" href="${href}">${text}</a>`;

const times = ratio => {
  const whole = Math.round(ratio), off = ratio - whole, name = whole === 2 ? 'twice' : `${whole} times`;
  if (Math.abs(off) <= .03 * whole) return `about ${name}`;
  if (off < 0 && off >= -.2) return `almost ${name}`;
  if (off > 0 && off <= .2) return `more than ${name}`;
  return `${(Math.floor(ratio * 10) / 10).toFixed(1)} times`;
};
const gap = (a, b, m) => show(Math.abs(a - b), m.digits, m.unit);
const fast = (good, bad, m) => bad / good < 1.7 ? `${gap(good, bad, m)} sooner` : `${times(bad / good)} as fast`;
const less = (good, bad, m) => {
  const share = good / bad, percent = Math.floor((1 - share) * 100 + 1e-9);
  if (percent < 1) return `${gap(good, bad, m)} less`;
  if (Math.abs(share - .5) <= .02) return 'about half';
  if (share > .4 && share < .5) return 'less than half';
  return `${percent}% less`;
};
const more = (good, bad, m) => {
  const percent = Math.floor((good / bad - 1) * 100 + 1e-9);
  if (percent < 1) return `${gap(good, bad, m)} more`;
  return good / bad < 1.7 ? `${percent}% more` : `${times(good / bad)} as much`;
};

const winner = m => {
  const [a, b] = apps.map(app => m[app].value);
  return a === b ? null : apps[(a < b) === (m.better === 'lower') ? 0 : 1];
};
const verdict = m => {
  const best = winner(m);
  if (!best) return 'the same for both';
  const good = m[best].value, bad = m[apps.find(app => app !== best)].value;
  return `${best}, ${(m.better === 'higher' ? more : m.reads === 'speed' ? fast : less)(good, bad, m)}`;
};

const order = [...data.measures].sort((a, b) => tabs.indexOf(b.tab) - tabs.indexOf(a.tab));
const wins = app => order.filter(m => winner(m) === app).map(m => m.says);
const even = order.filter(m => !winner(m)).map(m => `${m.label[0].toLowerCase()}${m.label.slice(1)}`);
const name = app => app === apps[0] ? app : link(data.apps[app], app);
const lead = () => {
  const [mine, theirs] = apps.map(wins);
  const tie = even.length ? ` They are equal on ${even.length === 1 ? 'one measure' : `${even.length} measures`}: ${even.join('; ')}.` : '';
  if (mine.length && theirs.length) return `${name(apps[0])} ${list(mine)}, while ${name(apps[1])} ${list(theirs)}.${tie}`;
  if (!mine.length && !theirs.length) return `${name(apps[0])} and ${name(apps[1])} are equal on all of these measures.`;
  const [all, none] = mine.length ? apps : [apps[1], apps[0]];
  return `${name(all)} ${list(wins(all))}. ${name(none)} is better on none of these measures.${tie}`;
};

const row = m => {
  const best = winner(m);
  const peers = data.measures.filter(x => x.tab === m.tab && x.unit === m.unit).flatMap(x => apps.map(app => x[app].value));
  const max = Math.max(...peers);
  const cell = app => {
    const v = m[app].value, win = app === best ? ' vs-best' : '';
    let picture = `<span class="vs-track" aria-hidden="true"><i style="width:${+(v / max * 100).toFixed(3)}%"></i></span>`;
    if (m.tab !== 'Speed') {
      const block = blockOf(m), lines = Math.ceil(v / block / across - 1e-9), full = Math.floor(v / block / across + 1e-9), part = +((v / block / across - full) * 100).toFixed(3), rest = Number.isInteger(v / block) && part > 0 ? `calc(${part}% - 1px)` : `${part}%`;
      picture = `<i class="vs-blocks" aria-hidden="true" style="--lines:${lines};--full:${full};--rest:${rest}"></i>`;
    }
    return `            <td class="vs-lane${win}" role="cell" data-value="${v}" data-digits="${m.digits}"><span class="vs-app" aria-hidden="true">${app}</span>${picture}<span class="vs-number"><b>${v.toFixed(m.digits)}</b>&nbsp;${m.unit}</span></td>`;
  };
  return `          <tr role="row"${m.race ? ` data-race="${m.race}"` : ''}>
            <th role="rowheader" scope="row">${m.label}${m.better === 'higher' ? ' (more is better)' : ''}</th>
${apps.map(cell).join('\n')}
            <td class="vs-word" role="cell">${verdict(m)}</td>
          </tr>`;
};
const blockOf = m => {
  const max = Math.max(...data.measures.filter(x => x.tab === m.tab).flatMap(x => apps.map(app => x[app].value)));
  let block = 1;
  for (const step of [2, 2.5, 2]) if (max / block > 120) block *= step;
  while (max / block > 120) block *= 10;
  return block;
};
const hint = tab => {
  const rows = data.measures.filter(m => m.tab === tab), low = rows.every(m => m.better === 'lower');
  if (tab !== 'Speed') return `One block is ${blockOf(rows[0])} ${rows[0].unit}.${low ? ' Fewer is better.' : ''}`;
  const own = rows.filter(m => m.unit !== 'ms').map(m => m.label.split(',')[0].toLowerCase());
  return `<span class="vs-slow">Slow motion, ${data.slow} times slower. </span>${low ? 'Shorter is better. ' : ''}All rows in ms share one scale${own.length ? `; ${list(own)} has its own` : ''}.`;
};
const pane = tab => `      <div class="vs-pane" data-tab="${tab}">
        <table class="vs-table vs-${tab === 'Speed' ? 'lanes' : 'grid'}" role="table" aria-labelledby="vs-name-${tab.toLowerCase()}">
          <caption><span class="vs-name" id="vs-name-${tab.toLowerCase()}">${tab}</span><span class="vs-hint">${hint(tab)}</span></caption>
          <thead class="vs-vh" role="rowgroup"><tr role="row"><th role="columnheader" scope="col">Measure</th>${apps.map(a => `<th role="columnheader" scope="col">${a}</th>`).join('')}<th role="columnheader" scope="col">Better</th></tr></thead>
          <tbody role="rowgroup">
${data.measures.filter(m => m.tab === tab).map(row).join('\n')}
          </tbody>
        </table>
      </div>`;

const newest = app => data.measures.map(m => m[app].version).sort((a, b) => a.localeCompare(b, 'en', { numeric: true })).at(-1);
const tested = () => {
  const sets = new Map();
  for (const m of data.measures) {
    const key = JSON.stringify([...apps.map(app => m[app].version), m.date]);
    sets.set(key, [...(sets.get(key) ?? []), m]);
  }
  const dates = new Set(data.measures.map(m => m.date));
  const start = `Measured on one Mac, ${data.mac}${dates.size === 1 ? `, on ${days(dates)}` : ''}.`;
  return [start, ...[...sets].reverse().map(([key, rows]) => {
    const [a, b, date] = JSON.parse(key);
    const whole = rows.every(m => data.measures.every(x => x.group !== m.group || rows.includes(x)));
    const what = sets.size === 1 ? 'all numbers' : list([...new Set(rows.map(m => whole ? m.group : `“${m.label}”`))]);
    const old = b !== newest(apps[1]) ? ', the version at the time of the test. Newer versions were not timed' : '';
    return `${upper(what)}: ${apps[0]} ${a} and ${apps[1]} ${b}${dates.size > 1 ? `, on ${days([date])}` : ''}${old}.`;
  })].join(' ');
};
const appears = () => {
  const x = data.appears, open = data.measures.find(m => m.race === 1), [a, b] = apps.map(app => x[app]);
  const late = apps.filter(app => open[app].value > x[app]);
  const both = `${show(a, x.digits, x.unit)} for ${apps[0]} and ${show(b, x.digits, x.unit)} for ${apps[1]}`;
  const first = a === b ? `The panel appeared equally soon in both, after ${show(a, x.digits, x.unit)}` : `The panel of ${apps[a < b ? 0 : 1]} was the first to appear, ${gap(a, b, x)} sooner: ${both}`;
  return `${first}.${late.length ? ` ${list(late)} finished drawing it after that.` : ''}`;
};

const change = r => {
  const after = [r.after].flat(), low = Math.min(...after), high = Math.max(...after);
  if (low !== high && r.before / high >= 1.7) {
    const [a, b] = [high, low].map(v => Math.round(r.before / v));
    return a === b ? `about ${a} times less` : `about ${a} to ${b} times less`;
  }
  if (high === r.before && low === high) return 'the same';
  if (high <= r.before) return (r.reads === 'speed' ? fast : less)(high, r.before, r);
  if (low < r.before) return 'not clearly changed';
  return `${gap(low, r.before, r)} ${r.reads === 'speed' ? 'slower' : 'more'}`;
};
const rewritten = data.rewrite.rows.filter(r => Math.max(...[r.after].flat()) < r.before).length;
const worse = data.rewrite.rows.filter(r => Math.min(...[r.after].flat()) > r.before);
const count = ['none', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight'];
const total = data.rewrite.rows.length;
const result = `It got better in ${rewritten === total ? `all ${count[total] ?? total}` : `${count[rewritten] ?? rewritten} of ${count[total] ?? total}`} rows.${worse.map(r => ` ${r.label} got worse: ${change(r)}.`).join('')}`;
const past = r => `            <tr role="row">
              <th role="rowheader" scope="row">${r.label}${r.detail ? `<small>${r.detail}</small>` : ''}</th>
              <td role="cell">${r.about ? 'about ' : ''}${show(r.before, r.digits, r.unit)}</td>
              <td role="cell">${[r.after].flat().map(v => v.toFixed(r.digits)).join(' to ')} ${r.unit}</td>
              <td role="cell">${change(r)}</td>
            </tr>`;

const html = `<h2 id="speed-title">Next to ${apps[1]}</h2>
<p>${lead()}</p>
<div class="vs" data-slow="${data.slow}">
    <div class="vs-pick" hidden>
      <fieldset class="vs-tabs">
        <legend class="vs-vh">Choose what to compare</legend>
${tabs.map((tab, i) => `        <label><input type="radio" name="versus" value="${tab}"${i ? '' : ' checked'}>${tab}</label>`).join('\n')}
      </fieldset>
      <button class="vs-go" type="button" aria-keyshortcuts="R" hidden>Race <kbd aria-hidden="true">↵</kbd></button>
    </div>
    <div class="vs-panes">
${tabs.map(pane).join('\n')}
    </div>
    <p class="vs-vh" role="status"></p>
    <p class="vs-fine">${tested()}</p>
    <p class="vs-fine">${apps[1]} does more than ${apps[0]}. The two apps searched different sets of files, so typing and processor time are not an exact comparison. ${appears()} ${link(`${speed}#next-to-switchblade`, 'How it was measured')}.</p>

    <div class="vs-past">
      <h3 id="vs-past">What the rewrite changed</h3>
      <p>smallcast used to be a ${link('https://github.com/GambetaClub/smallcast-tauri', 'Tauri app')}. Then it was rewritten in ${link('https://github.com/anomalyco/blood', 'Blood')}. ${result}</p>
      <table class="vs-table" role="table" aria-labelledby="vs-past">
          <thead role="rowgroup"><tr role="row"><td role="cell"></td><th role="columnheader" scope="col">Before (Tauri)</th><th role="columnheader" scope="col">After (Blood)</th><th role="columnheader" scope="col">Change</th></tr></thead>
          <tbody role="rowgroup">
${data.rewrite.rows.map(past).join('\n')}
          </tbody>
      </table>
      <p class="vs-fine">Measured on the same Mac on ${days(data.rewrite.dates)}, in another test than the one above, so the numbers differ. ${link(speed, 'All results')}.</p>
    </div>
</div>
`;

const page = readFileSync(at('./index.html'), 'utf8');
const section = /(<section class="col" id="speed"[^>]*>)[\s\S]*?(<\/section>)/;
need(section.test(page), 'index.html has no speed section');
const next = page.replace(section, (all, open, close) => `${open}\n${html}    ${close}`);

if (!process.argv.includes('--check')) writeFileSync(at('./index.html'), next);
else if (next === page) console.log('index.html agrees with versus.json');
else { console.error('index.html does not agree with versus.json. Run node site/versus.mjs'); process.exit(1); }
