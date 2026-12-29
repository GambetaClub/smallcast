#![allow(dead_code)]

extern crate self as tauri;

pub struct AppHandle;

pub trait Manager {
    fn get_webview_window(&self, _: &str) -> Option<&Self> {
        None
    }
    fn hide(&self) -> Result<(), ()> {
        Ok(())
    }
}

impl Manager for AppHandle {}

#[path = "../../../../../../desktop/src-tauri/src/files.rs"]
mod files;
#[path = "../../../../../../desktop/src-tauri/src/git.rs"]
mod git;
#[path = "../../../../../../desktop/src-tauri/src/proc.rs"]
mod proc;
#[path = "../../../../../../desktop/src-tauri/src/system.rs"]
mod system;
#[path = "../../../../../../desktop/src-tauri/src/vite_ports.rs"]
mod vite_ports;

mod actions {
    use std::collections::HashMap;

    pub enum OpenIn {
        DefaultBrowser,
        Chrome,
        Safari,
    }

    include!(concat!(env!("OUT_DIR"), "/actions.rs"));

    pub fn open(url: &str, args: &HashMap<String, String>, open_in: OpenIn) -> Result<(), String> {
        open_url(&substitute_placeholders(url, args), open_in)
    }
}

mod commands {
    use crate::files::{self, FileEntry, FileSearchOpts};
    use crate::AppHandle;
    use std::sync::RwLock;

    pub struct Config {
        pub screenshot_dirs: Vec<String>,
    }
    pub struct Store {
        pub config: Config,
    }
    pub struct StoreState<'r>(pub &'r RwLock<Store>);

    impl StoreState<'_> {
        fn read(&self) -> std::sync::RwLockReadGuard<'_, Store> {
            self.0.read().unwrap()
        }
    }

    include!(concat!(env!("OUT_DIR"), "/commands.rs"));
}

use serde_json::{json, Value};
use std::{future::Future, pin::pin, sync::RwLock, task};

fn main() {
    let op: Value = serde_json::from_str(&std::env::args().nth(1).unwrap()).unwrap();
    println!("{}", run(&op).unwrap_or_else(|why| json!({ "error": why })));
}

fn finished<T>(work: impl Future<Output = T>) -> T {
    match pin!(work).poll(&mut task::Context::from_waker(task::Waker::noop())) {
        task::Poll::Ready(r) => r,
        task::Poll::Pending => unreachable!(),
    }
}

fn run(op: &Value) -> Result<Value, String> {
    let text = |key: &str| op[key].as_str().unwrap_or_default().to_string();
    let texts = |key: &str| -> Vec<String> { serde_json::from_value(op[key].clone()).unwrap() };
    let done = |r: Result<(), String>| r.map(|()| Value::Null);
    match op["op"].as_str().unwrap() {
        "files" => Ok(json!(files::search(files::FileSearchOpts {
            query: Some(text("query")),
            extensions: texts("extensions"),
            category: Some(text("category")),
            roots: texts("roots"),
            sort_by_mtime: op["newest"] == true,
            limit: op["limit"].as_u64().map(|n| n as usize),
            folders: op["folders"] == true,
        }))),
        "screenshots" => {
            let store = RwLock::new(commands::Store { config: commands::Config { screenshot_dirs: texts("dirs") } });
            finished(commands::search_screenshots(None, commands::StoreState(&store))).map(|v| json!(v))
        }
        "settings" => done(vite_ports::open_url(&format!("{}{}", text("prefix"), text("pane")))),
        "quicklink" => done(actions::open(
            &text("url"),
            &serde_json::from_value(op["answers"].clone()).unwrap(),
            match text("browser").as_str() {
                "chrome" => actions::OpenIn::Chrome,
                "safari" => actions::OpenIn::Safari,
                _ => actions::OpenIn::DefaultBrowser,
            },
        )),
        "app" => done(finished(commands::execute_app(text("path"), AppHandle))),
        "open_file" => done(files::open_in_default_app(&text("path"))),
        "reveal" => done(files::reveal_in_finder(&text("path"))),
        "lock" => done(system::lock_screen()),
        "sleep" => done(system::sleep_now()),
        "empty_trash" => done(system::empty_trash()),
        "restart" => done(system::restart()),
        "shut_down" => done(system::shut_down()),
        "log_out" => done(system::log_out()),
        other => panic!("no operation {other}"),
    }
}
