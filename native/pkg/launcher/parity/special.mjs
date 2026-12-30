import { ADDED, Difference, same } from "./compare.mjs";
import { Old } from "./old.mjs";
import { Random, World } from "./world.mjs";

const NOW = 1_798_500_000_000;
const QUIET = ["get_active_theme", "recommend_score", "plugin:updater|check"];

class Case {
  constructor(ours, commands) {
    this.ours = ours;
    this.now = NOW;
    this.calls = [];
    this.requests = [];
    this.events = { old: [], ours: [] };
    this.world = new World(new Random(1), NOW);
    Object.assign(this.world, { commands, snippets: [], quicklinks: [], apps: [], clipboard: [], settings: { show_snippets: true, show_quicklinks: true, recommend: false } });
  }

  async start(recents = []) {
    this.old = new Old({ now: NOW, recents: Object.fromEntries(recents.map((r) => [r.key, r.at_ms])), record: (call) => this.record(call) });
    await this.old.mount();
    this.take(await this.ours.ask({ op: "new", session: "session-0", recents, now: NOW, without: ADDED }));
    await this.lists();
  }

  record(call) {
    const { command, args, resolve } = call;
    if (command === "analytics_record") {
      if (!args.kind.startsWith("perf_")) this.events.old.push(args);
      return resolve();
    }
    if (command === "recommend_score") return resolve(args.inputs.filter(({ key }) => this.scores?.[key]).map(({ key }) => ({ key, score: this.scores[key], has_history: true })));
    if (["hide_palette", "hide_and_paste"].includes(command)) resolve();
    this.calls.push({ ...call, open: !QUIET.includes(command) || this.manual });
  }

  take(state) {
    this.state = state;
    for (const r of state.requests) (r.is === "Record" ? this.events.ours : this.requests).push({ ...r, open: true });
  }

  async tell(input) {
    this.take(await this.ours.ask({ op: "step", input, now: this.now }));
  }

  async both(act, input) {
    await act();
    await this.tell(input);
    this.seen = this.old.see();
  }

  async open(clipboard = false) {
    await this.both(() => this.old.act(() => this.old.emit(clipboard ? "clipboard:show" : "palette:show")), { is: "Opened", session: "session", clipboard });
  }

  hide() { return this.both(() => this.old.act(() => window.dispatchEvent(new window.Event("blur"))), { is: "Hidden" }); }
  type(text) { return this.both(() => this.old.type(text), { is: "Query", text }); }
  key(key, mods = {}) { return this.both(() => this.old.key(key, mods), { is: "Key", key, ...mods }); }
  chip() { return this.both(() => this.old.click(document.querySelector(".filter-chip")), { is: "ChipClosed" }); }
  back() { return this.both(() => this.old.key("Escape", {}, document.querySelector(".palette")), { is: "Back" }); }

  async wait(ms) {
    const end = this.now + ms;
    while (this.now < end) {
      const next = Math.min(this.state.tick ?? end, end);
      const by = next - this.now;
      this.now = next;
      await this.both(() => this.old.wait(by), { is: "Tick" });
    }
  }

  async old_gets(command, answer, at = -1) {
    const call = this.calls.filter((c) => c.open && c.command === command).at(at);
    if (!call) throw new Difference(`the original has no open ${command}`);
    call.open = false;
    await this.old.act(() => (answer instanceof Error ? call.reject(answer.message) : call.resolve(answer)));
    this.seen = this.old.see();
  }

  async ours_get(name, input, at = -1) {
    const request = this.requests.filter((r) => r.open && r.is === name).at(at);
    if (!request) throw new Difference(`ours has no open ${name}`);
    request.open = false;
    await this.tell({ number: request.number, ...(input instanceof Error ? { is: "Failed", why: input.message } : input) });
  }

  async rows(list, rows, at = -1) {
    const [command, name, is, key] = {
      clipboard: ["list_clipboard", "LoadClipboard", "Clipboard", "clipboard"], files: ["search_files", "SearchFiles", "Files", "files"],
      screenshots: ["search_screenshots", "LoadScreenshots", "Files", "files"],
    }[list];
    await this.old_gets(command, rows, at);
    await this.ours_get(name, rows instanceof Error ? rows : { is, lists: { [key]: rows } }, at);
  }

  async lists(at = -1, world = this.world) {
    const settings = this.calls.filter((c) => c.open && c.command === "get_settings").at(at);
    settings.open = false;
    settings.resolve(world.config());
    await this.old_gets("list_palette", world.palette(), at);
    await this.ours_get("LoadLists", { is: "Lists", lists: { snippets: world.snippets, quicklinks: world.quicklinks, apps: world.apps }, ...world.settings }, at);
  }

  async lists_again() {
    await this.open();
    await this.lists();
  }

  async run(name) {
    await this.type(name);
    const row = Math.max(0, this.seen.rows.findIndex((r) => r.title === name));
    await this.both(() => this.old.click(this.old.rowAt(row)), { is: "Clicked", row });
  }

  called(command) { return this.calls.filter((c) => c.command === command).length; }
  asked(name) { return this.requests.filter((r) => r.is === name).length; }
  titles() { return [this.seen.rows.map((r) => r.title), this.state.rows.map((r) => r[0])]; }

  differ(what, old, ours, [gotOld, gotOurs]) {
    same(`${what}: the original no longer does this`, old, gotOld);
    same(what, ours, gotOurs);
  }
}

const app = (name) => ({ name, path: `/Applications/${name}.app` });
const time = new Date(NOW - 5000).toISOString();
const snippet = (id, name, more = {}) => ({ id, name, text: `text of ${name}`, created_at: time, updated_at: time, sensitive: false, ...more });
const quicklink = (id, name, url) => ({ id, name, url, open_in: "default_browser", created_at: time, updated_at: time });
const clip = (id, text) => ({ id, text, copied_at: time, char_count: text.length });
const file = (name, more = {}) => ({ path: `/f/${name}`, name, parent: "~", size: 5, modified_at: NOW - 5000, is_image: false, is_dir: false, ext: "txt", ...more });
const ok = { is: "Done" };

const CASES = {
  async clipboard_shortcut_twice(c) {
    await c.open(true);
    c.differ("first time", "Clipboard", "Clipboard", [c.seen.label, c.state.label]);
    await c.hide();
    await c.open(true);
    c.differ("second time", "", "Clipboard", [c.seen.label, c.state.label]);
  },
  async clipboard_shortcut_over_typed_text(c) {
    await c.open();
    await c.type("abc");
    await c.open(true);
    c.differ("text", ["Clipboard", "abc"], ["Clipboard", ""], [[c.seen.label, c.seen.query], [c.state.label, c.state.query]]);
  },
  async older_lists_come_last(c) {
    await c.open();
    await c.hide();
    await c.open();
    const older = Object.assign(Object.create(c.world), { apps: [app("Older")] });
    c.world.apps = [app("Newer")];
    await c.lists();
    await c.type("Older");
    await c.lists(0, older);
    c.differ("the old app is back", true, false, c.titles().map((t) => t.includes("Older")));
  },
  async clips_come_after_one_is_deleted(c) {
    const [gone, kept] = [clip("1", "gone"), clip("2", "kept")];
    await c.open(true);
    await c.rows("clipboard", [gone, kept]);
    await c.hide();
    await c.open();
    await c.run("Show Clipboard History");
    await c.key("Backspace", { meta: true });
    await c.old_gets("delete_clipboard", null);
    await c.ours_get("DeleteClipboard", ok);
    await c.rows("clipboard", [kept]);
    await c.rows("clipboard", [gone, kept], 0);
    c.differ("clips", ["gone", "kept"], ["kept"], c.titles());
  },
  async screenshots_come_after_leaving(c) {
    await c.open();
    await c.run("Find Screenshots");
    await c.chip();
    await c.run("Find Files");
    await c.rows("files", [file("wanted.txt")]);
    await c.old_gets("search_screenshots", [file("shot.png")], 0);
    await c.ours_get("LoadScreenshots", { is: "Files", lists: { files: [file("shot.png")] } });
    c.differ("files", ["shot.png"], ["wanted.txt"], c.titles());
  },
  async old_search_fails_late(c) {
    await c.open();
    await c.type("abc");
    await c.type("abcd");
    await c.rows("files", new Error("gone"), 0);
    c.differ("error", "gone", "", [c.seen.error, c.state.error]);
  },
  async enter_before_the_files_come(c) {
    await c.open();
    await c.run("Find Files");
    await c.rows("files", [file("early.txt")]);
    await c.type("late");
    c.differ("rows stay while loading", ["early.txt"], ["early.txt"], c.titles());
    await c.key("Enter");
    c.differ("opened", 1, 0, [c.called("open_file"), c.asked("OpenFile")]);
    await c.ours_get("SearchFiles", { is: "Files", lists: { files: [file("late.txt")] } });
    await c.tell({ is: "Key", key: "Enter" });
    same("opened after the answer", "/f/late.txt", c.requests.find((r) => r.is === "OpenFile").path);
  },
  async list_grows_above_the_chosen_row(c) {
    c.world.snippets = [snippet("1", "quokka one"), snippet("2", "quokka two")];
    await c.lists_again();
    await c.type("quokka");
    await c.key("ArrowDown");
    await c.rows("files", [file("quokka.txt")]);
    const chosen = [c.seen.rows[c.seen.selected].title, c.state.rows[c.state.selected][0]];
    c.differ("chosen row", "quokka one", "quokka two", chosen);
  },
  async list_grows_before_anyone_chose(c) {
    c.world.snippets = [snippet("1", "quokka one")];
    await c.lists_again();
    await c.type("quokka");
    await c.rows("files", [file("quokka.txt")]);
    c.differ("chosen row", "quokka.txt", "quokka.txt", [c.seen.rows[c.seen.selected].title, c.state.rows[c.state.selected][0]]);
  },
  async down_in_an_empty_list(c) {
    await c.open();
    await c.type("zzqx");
    await c.key("ArrowDown");
    await c.rows("files", [file("zzqx.txt")]);
    c.differ("chosen row", -1, 0, [c.seen.selected, c.state.selected]);
  },
  async control_u_keeps_the_row_number(c) {
    await c.open();
    await c.type("s");
    await c.key("ArrowDown");
    await c.key("u", { ctrl: true });
    c.differ("chosen row", 1, 0, [c.seen.selected, c.state.selected]);
  },
  async messages_overlap(c) {
    await c.open();
    await c.run("1+1");
    await c.old_gets("write_text", null);
    await c.ours_get("CopyText", ok);
    await c.wait(1000);
    await c.run("2+2");
    await c.old_gets("write_text", null);
    await c.ours_get("CopyText", ok);
    await c.wait(200);
    c.differ("message", "", "= 4 copied", [c.seen.message, c.state.message]);
    await c.wait(900);
    same("message is gone in time", "", c.state.message);
  },
  async snippet_run_twice(c) {
    c.world.snippets = [snippet("1", "Greeting")];
    await c.lists_again();
    await c.type("Greeting");
    for (let i = 0; i < 2; i++) {
      await c.key("Enter");
      await c.old_gets("execute_snippet", null);
      await c.ours_get("CopyText", ok);
      await c.wait(100);
    }
    await c.wait(2000);
    c.differ("pasted", 2, 1, [c.called("hide_and_paste"), c.asked("Paste")]);
  },
  async opened_again_before_the_paste(c) {
    c.world.snippets = [snippet("1", "Greeting")];
    await c.lists_again();
    await c.run("Greeting");
    await c.old_gets("execute_snippet", null);
    await c.ours_get("CopyText", ok);
    await c.hide();
    await c.open();
    await c.wait(2000);
    c.differ("closed the panel under its user", 1, 0, [c.called("hide_and_paste"), c.asked("Paste")]);
  },
  async enter_while_a_delete_waits(c) {
    c.world.snippets = [snippet("1", "Greeting")];
    await c.lists_again();
    await c.type("Greeting");
    await c.key("Delete", { meta: true });
    await c.key("Enter");
    c.differ("deleted", 0, 0, [c.called("delete_snippet"), c.asked("DeleteSnippet")]);
    c.differ("copied", 1, 1, [c.called("execute_snippet"), c.asked("CopyText")]);
  },
  async escape_in_a_filter(c) {
    await c.open();
    await c.run("Find Files");
    await c.key("Escape");
    c.differ("closed", 1, 1, [c.called("hide_palette"), c.asked("Hide")]);
    c.differ("filter until the panel is gone", "Files", "Files", [c.seen.label, c.state.label]);
  },
  async hidden_while_a_delete_waits(c) {
    c.world.snippets = [snippet("1", "Greeting")];
    await c.lists_again();
    await c.type("Greeting");
    await c.key("Delete", { meta: true });
    await c.hide();
    await c.open();
    await c.type("Greeting");
    await c.key("Delete", { meta: true });
    c.differ("deleted", 1, 0, [c.called("delete_snippet"), c.asked("DeleteSnippet")]);
  },
  async hidden_while_a_menu_is_open(c) {
    await c.open();
    await c.type("quokka");
    await c.rows("files", [file("quokka.txt")]);
    await c.both(() => c.old.mouse("contextmenu", c.old.rowAt(0)), { is: "RightClicked", row: 0 });
    await c.hide();
    await c.open();
    c.differ("menu", true, false, [c.seen.menu, c.state.menu]);
  },
  async only_the_text_of_a_snippet_changes(c) {
    c.world.snippets = [snippet("1", "Greeting", { text: "first" })];
    await c.lists_again();
    c.world.snippets = [snippet("1", "Greeting", { text: "second" })];
    await c.open();
    await c.lists();
    await c.type("Greeting");
    await c.key("e", { meta: true });
    c.differ("the form offers", "first", "second", [c.old.view()[2], c.state.view[3]]);
  },
  async a_settings_pane_does_not_open(c) {
    await c.open();
    await c.run("Bluetooth");
    await c.old_gets("open_url", new Error("no"));
    await c.ours_get("OpenPane", new Error("no"));
    c.differ("recently used", ["cmd:settings:com.apple.BluetoothSettings"], [], [c.old.recents().map(([k]) => k), c.state.recents.map(([k]) => k)]);
    c.differ("logged as a success", true, false, [c.events.old.at(-1).data.success, c.events.ours.at(-1).data.success]);
  },
  async a_restart_is_declined(c) {
    await c.open();
    await c.run("Restart");
    await c.old_gets("plugin:dialog|message", "No");
    await c.ours_get("Confirm", { is: "Declined" });
    c.differ("restarted", 0, 0, [c.called("system_restart"), c.asked("System")]);
    c.differ("recently used", 1, 0, [c.old.recents().length, c.state.recents.length]);
    c.differ("logged as", "executed", "cancelled", [c.events.old.at(-1).data.outcome, c.events.ours.at(-1).data.outcome]);
  },
  async an_app_fails_after_the_panel_has_gone(c) {
    c.world.apps = [app("Broken")];
    await c.lists_again();
    await c.run("Broken");
    await c.hide();
    await c.old_gets("execute_app", new Error("no such app"));
    await c.ours_get("RunApp", new Error("no such app"));
    await c.wait(10_000);
    await c.open();
    c.differ("error", "", "no such app", [c.seen.error, c.state.error]);
    await c.wait(6000);
    same("error is gone in time", "", c.state.error);
    c.differ("recently used", 0, 0, [c.old.recents().length, c.state.recents.length]);
  },
  async sums_and_files_fill_the_recent_ones(c) {
    c.world.apps = [app("Used")];
    await c.lists_again();
    await c.run("Used");
    await c.old_gets("execute_app", null);
    await c.ours_get("RunApp", ok);
    for (let i = 0; i < 24; i++) {
      await c.wait(1200);
      await c.run(`1+${i}`);
      await c.old_gets("write_text", null);
      await c.ours_get("CopyText", ok);
    }
    const has = (keys) => keys.some(([k]) => k === "app:/Applications/Used.app");
    c.differ("the app is still a recent one", false, true, [has(c.old.recents()), has(c.state.recents)]);
  },
  async a_webview_without_prompt(c) {
    c.world.quicklinks = [quicklink("1", "Quokka", "https://example.com/{q}?in={place}")];
    await c.lists_again();
    c.old.answers = [];
    await c.run("Quokka");
    c.differ("opened or asked", [0, "cancelled"], ["placeholder", "q"], [[c.called("execute_quicklink"), c.events.old.at(-1).data.outcome], c.state.view]);
    await c.tell({ is: "Answered", text: "a b" });
    await c.tell({ is: "Answered", text: "ünï" });
    const { url, answers } = c.requests.at(-1);
    same("opened", ["https://example.com/{q}?in={place}", { q: "a b", place: "ünï" }], [url, answers]);
  },
  async a_clip_is_logged_with_its_text(c) {
    await c.open(true);
    await c.rows("clipboard", [clip("1", "a secret")]);
    await c.key("Enter");
    await c.old_gets("execute_clipboard", null);
    await c.ours_get("CopyText", ok);
    const logged = (args) => [args.kind, args.data.kind, args.data.name];
    c.differ("logged as", ["execute", "clipboard", "a secret"], ["execute", "clipboard", "Clipboard entry"], [logged(c.events.old.at(-1)), logged(c.events.ours.at(-1))]);
  },
  async no_clip_matches(c) {
    await c.open(true);
    await c.rows("clipboard", [clip("1", "hello")]);
    await c.type("zzqx");
    c.differ("empty text", "Clipboard is empty", "No matches", [c.seen.empty[0], c.state.empty[0]]);
  },
  async no_update(c) {
    c.manual = true;
    await c.open();
    await c.run("Check for Updates");
    await c.old_gets("plugin:updater|check", null);
    await c.ours_get("CheckUpdates", { is: "UpToDate", version: "9.9.9" });
    const text = "You're up to date (v9.9.9).";
    c.differ("error and message", [text, ""], ["", text], [[c.seen.error, c.seen.message], [c.state.error, c.state.message]]);
  },
  async opened_again_after_a_use(c) {
    c.world.apps = [app("Zebra")];
    await c.lists_again();
    await c.run("Zebra");
    await c.hide();
    await c.old_gets("execute_app", null);
    await c.ours_get("RunApp", ok);
    await c.open();
    const first = c.titles().map((t) => t[0]);
    c.differ("first row before the lists come", "About This Mac", "Zebra", first);
  },
  async scores_come_after_the_lists(c) {
    c.world.apps = [app("Zebra")];
    c.world.settings.recommend = true;
    c.scores = { "app:Zebra": 0.9 };
    await c.lists_again();
    await c.ours_get("LoadUsage", { is: "Usage", scores: [{ key: "app:Zebra", score: 0.9 }] });
    c.differ("first row", "About This Mac", "Zebra", c.titles().map((t) => t[0]));
  },
  async a_filter_forgets_the_other_scores(c) {
    c.world.apps = [app("Zebra")];
    c.world.snippets = [snippet("1", "Greeting")];
    c.world.settings.recommend = true;
    c.scores = { "app:Zebra": 0.9, "snippet:Greeting": 0.5 };
    await c.lists_again();
    await c.ours_get("LoadUsage", { is: "Usage", scores: Object.entries(c.scores).map(([key, score]) => ({ key, score })) });
    await c.run("Search Snippets");
    await c.chip();
    c.differ("first rows", ["Greeting"], ["Zebra"], c.titles().map((t) => t.slice(0, 1)));
  },
  async saved_but_the_lists_do_not_come(c) {
    await c.open();
    await c.lists();
    await c.key("n", { meta: true });
    await c.old.type("Mine", document.querySelector("#form-name"));
    await c.old.type("text", document.querySelector("#form-text"));
    await c.old.key("Enter", { meta: true }, document.querySelector("#form-name"));
    await c.old_gets("create_snippet", {});
    await c.tell({ is: "Saved" });
    await c.old_gets("list_palette", new Error("disk"));
    await c.ours_get("LoadLists", new Error("disk"));
    c.differ("view and error", ["create", ""], ["palette", "disk"], [[c.seen.view[0], c.seen.error], [c.state.view[0], c.state.error]]);
  },
  async typing_among_screenshots(c) {
    await c.open();
    await c.run("Find Screenshots");
    await c.type("a");
    await c.type("ab");
    c.differ("asked for the same list", 4, 1, [c.called("search_screenshots"), c.asked("LoadScreenshots")]);
  },
  async a_long_clip_ends_inside_an_emoji(c) {
    await c.open(true);
    await c.rows("clipboard", [clip("1", `${"a".repeat(76)}😀 and more`)]);
    c.differ("title", `${"a".repeat(76)}\ud83d…`, `${"a".repeat(76)}…`, c.titles().map((t) => t[0]));
  },
  async clipboard_after_another_view(c) {
    await c.open(true);
    await c.rows("clipboard", [clip("1", "hello")]);
    await c.key(",", { meta: true });
    await c.back();
    await c.run("Show Clipboard History");
    c.differ("rows before the answer", [], ["hello"], c.titles());
  },
  async the_same_error_again(c) {
    await c.open();
    for (const text of ["abc", "abd"]) {
      await c.type(text);
      await c.rows("files", new Error("no"));
      await c.wait(4000);
    }
    c.differ("error", "", "no", [c.seen.error, c.state.error]);
  },
  async a_sum_cannot_be_copied(c) {
    await c.open();
    await c.run("1+1");
    await c.old_gets("write_text", new Error("denied"));
    await c.ours_get("CopyText", new Error("denied"));
    c.differ("error", "Error: clipboard write failed: denied", "denied", [c.seen.error, c.state.error]);
  },
};

export async function special(ours, commands) {
  const failures = [];
  for (const [name, run] of Object.entries(CASES)) {
    const c = new Case(ours, commands);
    try {
      await c.start();
      await run(c);
    } catch (e) {
      failures.push(`${name}: ${e instanceof Difference ? e.message : e.stack}`);
    }
    await c.old.unmount();
  }
  return { count: Object.keys(CASES).length, failures };
}
