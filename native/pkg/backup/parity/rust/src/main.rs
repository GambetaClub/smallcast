#![allow(dead_code)]

#[path = "../../../../../../desktop/src-tauri/src/backup.rs"]
mod backup;
#[path = "../../../../../../desktop/src-tauri/src/proc.rs"]
mod proc;
#[path = "../../../../../../desktop/src-tauri/src/store.rs"]
mod store;
#[path = "../../../../../../desktop/src-tauri/src/types.rs"]
mod types;

use serde_json::{json, Value};
use types::BackupConfig;

include!(concat!(env!("OUT_DIR"), "/due.rs"));

fn main() {
    let op: Value = serde_json::from_str(&std::env::args().nth(1).unwrap()).unwrap();
    let c: BackupConfig = serde_json::from_value(op["config"].clone()).unwrap();
    let done = match op["op"].as_str().unwrap() {
        "init" => backup::init(&c.remote, &c.branch, c.include_analytics).map(|()| Value::Null),
        "sync" => backup::sync(&c.branch, c.include_analytics).map(|()| Value::Null),
        "pull" => backup::pull(&c.branch).map(|()| Value::Null),
        "force" => backup::force_push(&c.branch).map(|()| Value::Null),
        "status" => Ok(json!(backup::status(&c.branch, c.last_synced_ms, c.last_error.clone()))),
        "due" => Ok(json!(due(&c))),
        other => panic!("no operation {other}"),
    };
    println!("{}", done.unwrap_or_else(|why| json!({ "error": why })));
}
