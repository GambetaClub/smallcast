// Decided in docs/adr/0004: only the new app has these, so a session is compared without them.
export const ADDED = ["show.monitor", "show.processes"];

export class Difference extends Error {}

export function same(what, want, got) {
  const [a, b] = [JSON.stringify(want), JSON.stringify(got)];
  if (a !== b) throw new Difference(`${what}\n  old  ${a?.slice(0, 1200)}\n  ours ${b?.slice(0, 1200)}`);
}

// The old app cuts a pair of surrogates in half here, which shows as a broken character.
const whole = (text) => text.toWellFormed().replace("\ufffd…", "…");
const GLYPHS = { snippet: "Snippet", quicklink: "Quicklink", clipboard: "Clipboard", skill: "Skill", calc: "Calc" };

const drawings = new Map();
function sameMark(mark, drawing) {
  for (const [name, drawn] of drawings) if ((name === mark) !== (drawn === drawing)) throw new Difference(`${mark} is drawn like ${name}`);
  drawings.set(mark, drawing);
}

// The original writes an age when it draws the row and leaves it until the row changes.
export const ageless = (text) => text.replace(/\d+[smhd] ago$/, "some time ago");

export function sameRow(old, ours, exact = true) {
  const [title, subtitle, badge, keyword, mark, [icon, of]] = ours;
  const time = exact ? (text) => text : ageless;
  same("row", [whole(old.title), time(old.subtitle), old.badge, old.keyword], [title, time(subtitle), badge, keyword]);
  sameMark(mark, old.mark);
  const [kind, ...rest] = old.icon;
  if (kind === "app" || kind === "picture") same("icon", [kind, rest[0]], [icon, of]);
  else if (kind === "file") same("icon", "file", icon);
  else if (kind === "command") same("icon", "command", icon === "folder" ? "command" : icon);
  else same("icon", ["kind", `Mark.${GLYPHS[rest.join(" ")]}`], [icon, of]);
}
