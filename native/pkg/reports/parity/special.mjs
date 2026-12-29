import { LOG } from "./sessions.mjs";

const SUMMARY = {
  log_path: LOG, total_events: 9, opens: 5, executes: 4, no_results: 0, success_rate: 1, top_queries: [], top_items: [], kind_breakdown: [],
  daily_opens: [{ day: "2026-02-28", count: 2 }, { day: "2026-03-01", count: 3 }], avg_dwell_ms: 900, first_event_ts: 1e12, last_event_ts: 1e12,
};

const answer = (ok, delay = 25) => [{ delay, ok }];
const failure = (delay = 25) => [{ delay, error: "it broke" }];
const run = (events, replies = {}, confirm = "Delete") => ({
  log_path: LOG, confirm,
  events: events.map(([at, does, what]) => ({ at, do: does, what })),
  replies: { analytics_summary: answer(SUMMARY), analytics_clear: answer(null), ...replies },
});
const glance = (screen, replies) => run([[0, "open", screen], [100, "shot"]], replies);
const summary = (changes) => glance("analytics", { analytics_summary: answer({ ...SUMMARY, ...changes }) });

const names = ({ calls }) => calls.map(([, call]) => call).join(" ");
const times = ({ calls }) => calls.map(([at, call]) => `${at} ${call}`).join(", ");
const near = (label, after = 1) => ({ shots }) => shots.at(-1).texts.slice(shots.at(-1).texts.indexOf(label)).slice(0, after + 1).join(" | ");
const starting = (start) => ({ shots }) => shots.at(-1).texts.find((t) => t.startsWith(start));
const body = ({ shots }) => shots.at(-1).texts.slice(2).join(" | ");

export const SPECIAL = [
  ["Clear log waits for the answer to its question",
    run([[0, "open", "analytics"], [100, "clear", "Clear log"], [200, "shot"]], {}, "tauri"), names,
    "analytics_summary confirm analytics_clear analytics_summary", "analytics_summary confirm"],
  ["reopened analytics does not load twice at once",
    run([[0, "open", "analytics"], [100, "close"], [200, "open", "analytics"], [2500, "shot"]], { analytics_summary: answer(SUMMARY, 1000) }), times,
    "0 analytics_summary, 100 close, 200 analytics_summary", "0 analytics_summary, 100 close, 1000 analytics_summary"],
  ["a failure after closing is not shown",
    run([[0, "open", "analytics"], [100, "close"], [900, "shot"]], { analytics_summary: failure(500) }), times,
    "0 analytics_summary, 100 close, 500 error", "0 analytics_summary, 100 close"],
  ["nothing is loaded after closing",
    run([[0, "open", "analytics"], [100, "clear", "Clear log"], [200, "close"], [900, "shot"]], { analytics_clear: answer(null, 500) }), times,
    "0 analytics_summary, 100 confirm, 100 analytics_clear, 200 close, 600 analytics_summary",
    "0 analytics_summary, 100 confirm, 100 analytics_clear, 200 close"],
  ["Refresh does not load the log while it is being cleared",
    run([[0, "open", "analytics"], [100, "clear", "Clear log"], [200, "click", "Refresh"], [900, "shot"]], { analytics_clear: answer(null, 500) }), times,
    "0 analytics_summary, 100 confirm, 100 analytics_clear, 200 analytics_summary, 600 analytics_summary",
    "0 analytics_summary, 100 confirm, 100 analytics_clear, 600 analytics_summary"],
  ["a first load that fails says so", glance("analytics", { analytics_summary: failure() }), body, "", "Nothing to show: it broke | Refresh"],
  ["seconds carry into minutes", summary({ avg_dwell_ms: 119_600 }), near("avg dwell"), "avg dwell | 1m 60s", "avg dwell | 2m"],
  ["seconds carry into minutes", summary({ avg_dwell_ms: 59_960 }), near("avg dwell"), "avg dwell | 60.0 s", "avg dwell | 1m"],
  ["one day", summary({ daily_opens: [{ day: "2026-03-01", count: 3 }] }), starting("Opens"), "Opens — last 1 days", "Opens — last 1 day"],
  ["days without opens are missing from the summary",
    summary({ daily_opens: [{ day: "2026-01-01", count: 2 }, { day: "2026-03-01", count: 3 }] }), starting("Opens"),
    "Opens — last 2 days", "Opens — last 2 days with opens"],
  ["a time stamp no calendar holds", summary({ last_event_ts: 2 ** 53 }), near("last event"), "last event | Invalid Date", "last event | —"],
];
