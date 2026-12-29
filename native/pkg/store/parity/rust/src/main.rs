#![allow(dead_code)]

extern crate self as tauri;
extern crate self as tauri_plugin_clipboard_manager;

pub struct AppHandle;

pub trait ClipboardExt {
    fn clipboard(&self) -> &Self {
        self
    }
    fn read_text(&self) -> Result<String, ()> {
        Err(())
    }
}

impl ClipboardExt for AppHandle {}

#[path = "../../../../../../desktop/src-tauri/src/types.rs"]
mod types;

#[path = "../../../../../../desktop/src-tauri/src/store.rs"]
mod store;

#[path = "../../../../../../desktop/src-tauri/src/skills.rs"]
mod skills;

mod clipboard {
    include!(concat!(env!("SMALLCAST"), "/clipboard.rs"));

    pub fn seen(text: String) {
        record(text)
    }
}

mod analytics {
    include!(concat!(env!("SMALLCAST"), "/analytics.rs"));

    pub fn append(events: &[AnalyticsEvent]) {
        flush_batch(events)
    }
}

mod commands {
    use crate::skills::{self, SkillEntry};
    use crate::store::Store;
    use crate::types::*;
    use chrono::Utc;
    use parking_lot::RwLock;
    use uuid::Uuid;

    pub type StoreState<'r> = &'r RwLock<Store>;

    include!(concat!(env!("OUT_DIR"), "/commands.rs"));
}

use parking_lot::RwLock;
use serde_json::{json, Value};

fn main() {
    let ops: Vec<Value> =
        serde_json::from_str(&std::fs::read_to_string(std::env::args().nth(1).unwrap()).unwrap()).unwrap();
    let mut store = None;
    for op in &ops {
        let result = run(&mut store, op).unwrap_or_else(|why| {
            eprintln!("{why}");
            json!({ "error": true })
        });
        println!("{result}");
    }
}

fn run(slot: &mut Option<RwLock<store::Store>>, op: &Value) -> Result<Value, String> {
    let name = op["op"].as_str().unwrap();
    let text = |key: &str| op[key].as_str().unwrap().to_string();
    match name {
        "append" => {
            let events: Vec<_> = op["events"].as_array().unwrap().iter().map(event).collect();
            analytics::append(&events);
            return Ok(Value::Null);
        }
        "recent" => return Ok(json!(analytics::tail(op["limit"].as_u64().unwrap() as usize))),
        "summary" => {
            let mut summary = json!(analytics::summarize());
            summary.as_object_mut().unwrap().remove("log_path");
            return Ok(summary);
        }
        "clear_events" => return analytics::clear().map(|_| Value::Null),
        "skills" => return Ok(json!(commands::list_skills())),
        "skill_body" => return commands::read_skill(text("path")).map(Value::String),
        "clip_record" => clipboard::seen(text("text")),
        "clip_clear" => clipboard::clear(),
        "clip_delete" => {
            let ids = clipboard::list().into_iter().map(|e| e.id).collect();
            clipboard::delete(&nth(ids, op));
        }
        "clip_entries" => return Ok(json!(clipboard::list())),
        _ => {}
    }
    if name.starts_with("clip_") {
        return Ok(Value::Null);
    }
    if slot.is_none() {
        *slot = Some(RwLock::new(store::Store::load().map_err(|e| e.to_string())?));
    }
    run_store(slot.as_ref().unwrap(), name, op)
}

fn run_store(store: commands::StoreState, name: &str, op: &Value) -> Result<Value, String> {
    let mut input = op.clone();
    if op.get("nth").is_some() {
        let kind = if name.ends_with("snippet") { "snippets" } else { "quicklinks" };
        let items = items(store)?;
        let ids = items[kind].as_array().unwrap().iter().map(|x| x["id"].as_str().unwrap().to_string());
        input["id"] = nth(ids.collect(), op).into();
    }
    let id = input["id"].as_str().unwrap_or_default().to_string();
    match name {
        "config" => Ok(json!(store.read().config)),
        "set_config" => {
            set_config(&mut store.write().config, op);
            store.read().save_config().map_err(|e| e.to_string())?;
            Ok(json!(store.read().config))
        }
        "items" => items(store),
        "create_snippet" => commands::create_snippet(parse(input), store).map(|x| json!(x)),
        "create_quicklink" => commands::create_quicklink(parse(input), store).map(|x| json!(x)),
        "update_snippet" => commands::update_snippet(parse(input), store).map(|x| json!(x)),
        "update_quicklink" => commands::update_quicklink(parse(input), store).map(|x| json!(x)),
        "delete_snippet" => commands::delete_snippet(id, store).map(|_| Value::Null),
        "delete_quicklink" => commands::delete_quicklink(id, store).map(|_| Value::Null),
        "import" => commands::import_from_file(op["path"].as_str().unwrap().into(), store).map(|x| json!(x)),
        _ => panic!("unknown op {name}"),
    }
}

fn items(store: commands::StoreState) -> Result<Value, String> {
    let mut out = json!({ "snippets": [], "quicklinks": [] });
    for item in commands::list_items(store)? {
        match item {
            types::Item::Snippet(x) => out["snippets"].as_array_mut().unwrap().push(json!(x)),
            types::Item::Quicklink(x) => out["quicklinks"].as_array_mut().unwrap().push(json!(x)),
        }
    }
    Ok(out)
}

fn set_config(c: &mut types::Config, op: &Value) {
    if let Some(v) = op["enable_recommendations"].as_bool() {
        c.enable_recommendations = v;
    }
    if let Some(v) = op["remote"].as_str() {
        c.backup.remote = v.into();
    }
    if let Some(v) = op.get("last_synced_ms") {
        c.backup.last_synced_ms = v.as_u64();
    }
    if let Some(v) = op.get("last_error") {
        c.backup.last_error = v.as_str().map(Into::into);
    }
    if let Some(v) = op["screenshot_dirs"].as_array() {
        c.screenshot_dirs = v.iter().map(|r| r.as_str().unwrap().into()).collect();
    }
}

fn event(e: &Value) -> analytics::AnalyticsEvent {
    analytics::AnalyticsEvent {
        ts: e["ts"].as_u64().unwrap() as u128,
        session_id: e["session_id"].as_str().unwrap().into(),
        kind: e["kind"].as_str().unwrap().into(),
        data: e["data"].clone(),
    }
}

fn parse<T: serde::de::DeserializeOwned>(v: Value) -> T {
    serde_json::from_value(v).unwrap()
}

fn nth(ids: Vec<String>, op: &Value) -> String {
    ids.get(op["nth"].as_u64().unwrap() as usize).cloned().unwrap_or("missing".into())
}
