import { Session, drawn } from "./session.mjs";
import { statusOf } from "./sessions.mjs";

const BASE = {
  show_snippets_inline: false, show_quicklinks_inline: false, check_updates_on_launch: false,
  enable_recommendations: false, screenshot_dirs: ["/a"],
  backup: { enabled: false, include_analytics: false, remote: "git@example.com:sam/backup.git", branch: "main" },
};
const CONNECTED = {
  initialized: true, remote: BASE.backup.remote, branch: "main", dirty_count: 0, ahead: 0, behind: 0, last_synced_ms: null, last_error: null,
};
const withBackup = (backup) => ({ ...BASE, backup: { ...BASE.backup, ...backup } });

const isOn = (label) => (v) => v.screen.find((t) => t[0] === "switch" && t[1] === label)[2];
const typedIn = (label) => (v) => v.screen.find((t) => t[0] === "field" && t[1] === label)[2];
const button = (...labels) => (v) => v.screen.filter((t) => t[0] === "button" && labels.includes(t[1])).map((t) => [t[1], t[3]]);
const sent = (...names) => (v) => v.calls.filter((c) => names.includes(c[0]));
const says = (start) => (v) => v.screen.find((t) => t[0] === "text" && t[1].startsWith(start))?.[1] ?? null;

const answer = (s, name, value, reply) => s.answer(s.pending(name)[0], value, reply);
const fail = (s, name) => s.fail(s.pending(name)[0], "disk full");
const connected = async (s, status = CONNECTED) => {
  await s.open(false);
  await answer(s, "backup_status", status);
};

/** Each is a fault in the old screen: `old` is what it does, `native` what the new one does with the same steps. */
export const cases = (pool) => {
  const [first, second] = pool.filter((m) => m.state.train_examples >= 20 && m.state.trained_at_ms > 0);
  const model = (v) => {
    const numbers = v.screen.find((t) => /^(Trained|Last training)/.test(t[1]))[1].match(/\d+/g).slice(-2).map(Number);
    return [first, second].findIndex((m) => m.state.train_examples === numbers[0] && Object.keys(m.state.items).length === numbers[1]);
  };
  return [
    {
      name: "a failed save also takes back another switch flipped meanwhile",
      async steps(s) {
        await s.open(false);
        await s.press("Include snippets in search");
        await s.press("Include quicklinks in search");
        await answer(s, "set_show_quicklinks_inline", null);
        await fail(s, "set_show_snippets_inline");
      },
      look: isOn("Include quicklinks in search"), old: false, native: true,
    },
    {
      name: "a switch flipped twice whose saves both fail shows what was never saved",
      async steps(s) {
        await s.open(false);
        await s.press("Include snippets in search");
        await s.press("Include snippets in search");
        await fail(s, "set_show_snippets_inline");
        await fail(s, "set_show_snippets_inline");
      },
      look: isOn("Include snippets in search"), old: true, native: false,
    },
    {
      name: "a second click on Launch at login repeats the first",
      async steps(s) {
        await s.open(false);
        await s.press("Launch at login");
        await s.press("Launch at login");
      },
      look: sent("enable", "disable"), old: [["enable", null], ["enable", null]], native: [["enable", null], ["disable", null]],
    },
    {
      name: "Launch at login does not move until the system has answered",
      async steps(s) {
        await s.open(false);
        await s.press("Launch at login");
      },
      look: isOn("Launch at login"), old: false, native: true,
    },
    {
      name: "every switch is off and dead until the system says whether the app starts at login",
      config: { ...BASE, show_snippets_inline: true },
      steps: (s) => s.open(),
      look: isOn("Include snippets in search"), old: false, native: true,
    },
    {
      name: "a late answer about starting at login takes back the click made since",
      async steps(s) {
        await s.open();
        await s.press("Launch at login");
        await answer(s, "enable", null);
        await answer(s, "is_enabled", false);
      },
      look: isOn("Launch at login"), old: false, native: true,
    },
    {
      name: "an address keeps the space pasted after it, which git refuses",
      async steps(s) {
        await connected(s, { ...CONNECTED, initialized: false, remote: null });
        await s.type("Remote URL", "git@example.com:sam/new.git ");
        await s.leave();
      },
      look: sent("set_backup_remote"), old: [["set_backup_remote", "git@example.com:sam/new.git "]], native: [["set_backup_remote", "git@example.com:sam/new.git"]],
    },
    {
      name: "a blank address can be connected to",
      config: withBackup({ remote: "" }),
      async steps(s) {
        await connected(s, { ...CONNECTED, initialized: false, remote: null });
        await s.type("Remote URL", "  ");
        await s.leave();
      },
      look: button("Connect"), old: [["Connect", true]], native: [["Connect", false]],
    },
    {
      name: "an emptied branch stays empty on screen though main is saved",
      async steps(s) {
        await connected(s);
        await s.type("Branch", "work");
        await s.leave();
        await s.type("Branch", "");
        await s.leave();
      },
      look: typedIn("Branch"), old: "", native: "main",
    },
    {
      name: "leaving a field that was not changed writes the settings again",
      async steps(s) {
        await s.open(false);
        await s.old.do(() => s.old.find("Screenshot folders").focus());
        await s.step({ do: "leave" }, () => s.old.blur());
      },
      look: sent("set_screenshot_dirs"), old: [["set_screenshot_dirs", ["/a"]]], native: [],
    },
    {
      name: "closing the screen loses what was typed last",
      async steps(s) {
        await s.open(false);
        await s.type("Screenshot folders", "/a, /b");
        await s.close();
      },
      look: sent("set_screenshot_dirs", "close"), old: [["close", null]], native: [["set_screenshot_dirs", ["/a", "/b"]], ["close", null]],
    },
    {
      // tauri-plugin-dialog 2.7.0 (src/init-iife.js) replaces window.confirm with an async function, and a promise counts as yes.
      name: "a force push starts before the question is answered, even if the answer is no",
      async steps(s) {
        await connected(s);
        s.old.confirm = async () => false;
        await s.press("Force push");
        s.native({ do: "answer", name: "confirm", nth: 0, value: false });
      },
      look: (v) => sent("confirm", "backup_force_push")(v).map((c) => c[0]), old: ["confirm", "backup_force_push"], native: ["confirm"],
    },
    {
      name: "a switch flipped while the backup status is read again goes back",
      async steps(s) {
        await connected(s);
        await s.press("Sync now");
        await answer(s, "backup_sync", null);
        await s.press("Enable git backup");
        await answer(s, "backup_status", CONNECTED);
      },
      look: isOn("Enable git backup"), old: false, native: true,
    },
    {
      name: "a sync still running when the screen is opened again can be started twice",
      async steps(s) {
        await connected(s);
        await s.press("Sync now");
        await s.close();
        await connected(s);
      },
      look: button("Sync now", "Syncing…"), old: [["Sync now", true]], native: [["Syncing…", false]],
    },
    {
      name: "a new address is ignored once connected: every backup still goes to the old one",
      async steps(s) {
        await connected(s);
        await s.type("Remote URL", "git@example.com:sam/new.git");
        await s.leave();
      },
      look: button("Connect", "Sync now"), old: [["Sync now", true]], native: [["Connect", true], ["Sync now", true]],
    },
    {
      name: "an address that could not be saved is not saved again before connecting",
      async steps(s) {
        await connected(s, { ...CONNECTED, initialized: false, remote: null });
        await s.type("Remote URL", "git@example.com:sam/new.git");
        await s.leave();
        await fail(s, "set_backup_remote");
        await s.press("Connect");
      },
      look: (v) => sent("set_backup_remote", "backup_init")(v).map((c) => c[0]),
      old: ["set_backup_remote", "backup_init"], native: ["set_backup_remote", "set_backup_remote", "backup_init"],
    },
    {
      name: "the backup settings are missing until git has answered, for good if it fails",
      async steps(s) {
        await s.open(false);
        await fail(s, "backup_status");
      },
      look: (v) => v.screen.some((t) => t[1] === "Enable git backup"), old: false, native: true,
    },
    {
      name: "an older model status that comes late replaces the new model",
      config: { ...BASE, enable_recommendations: true },
      async steps(s) {
        await s.open(false);
        await s.press("Retrain now");
        await answer(s, "recommend_train", second, statusOf(second));
        await answer(s, "recommend_status", first, statusOf(first));
      },
      look: model, old: 0, native: 1,
    },
    {
      name: "switching the ranking off and on again allows a second training beside the first",
      config: { ...BASE, enable_recommendations: true },
      async steps(s) {
        await s.open(false);
        await s.press("Retrain now");
        await s.press("Smart palette ranking");
        await s.press("Smart palette ranking");
      },
      look: button("Retrain now", "Training…"), old: [["Retrain now", true]], native: [["Training…", false]],
    },
    {
      name: "a second click on Choose files opens a second dialog",
      async steps(s) {
        await s.open(false);
        await s.press("Choose files…");
        await s.press("Choose files…");
      },
      look: (v) => sent("choose_files")(v).length, old: 2, native: 1,
    },
    {
      name: "if a later file fails nothing says what the files before it added, and trying again adds it twice",
      async steps(s) {
        await s.open(false);
        await s.press("Choose files…");
        await answer(s, "choose_files", ["/tmp/a.json", "/tmp/b.json"]);
        await answer(s, "import_from_file", { snippets: 3, quicklinks: 0, skipped: 1 });
        await fail(s, "import_from_file");
      },
      look: says("✓ Imported"), old: null, native: "✓ Imported 3 snippet(s), 0 quicklink(s), skipped 1.",
    },
    {
      name: "Open Raycast only looks in /Applications, wherever Raycast was found",
      async steps(s) {
        await s.open(false);
        await answer(s, "detect_raycast", { installed: true, path: "/Users/sam/Applications/Raycast.app" });
        await s.press("Open Raycast");
      },
      look: sent("execute_app"), old: [["execute_app", "/Applications/Raycast.app"]], native: [["execute_app", "/Users/sam/Applications/Raycast.app"]],
    },
  ];
};

export async function show(c) {
  const s = new Session(c.config ?? BASE);
  await c.steps(s);
  const view = { calls: s.old.calls.map((x) => [x.name, x.raw]), screen: drawn(s.old.screen() ?? []) };
  await s.old.end();
  return { steps: s.steps, old: c.look(view) };
}
