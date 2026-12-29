#![allow(dead_code)]

#[path = "../../../../../../desktop/src-tauri/src/types.rs"]
mod types;

macro_rules! entry {
    ($module:ident, $name:ident) => {
        mod $module {
            #[derive(serde::Serialize, Clone)]
            pub struct $name {}
        }
    };
}
entry!(agents, AgentEntry);
entry!(vite_ports, VitePortEntry);
entry!(docker_ps, DockerEntry);
entry!(clipboard, ClipboardEntry);
entry!(files, FileEntry);
entry!(skills, SkillEntry);

mod apps {
    use std::sync::Mutex;

    #[derive(serde::Serialize, serde::Deserialize, Clone)]
    pub struct AppEntry {
        pub name: String,
        pub path: String,
    }
    pub static INSTALLED: Mutex<Vec<AppEntry>> = Mutex::new(Vec::new());

    pub fn list_apps() -> Vec<AppEntry> {
        INSTALLED.lock().unwrap().clone()
    }
}

mod commands {
    use crate::{
        agents::{self, AgentEntry},
        apps::{self, AppEntry},
        clipboard::ClipboardEntry,
        docker_ps::{self, DockerEntry},
        files::FileEntry,
        skills::SkillEntry,
        types::{Quicklink, Snippet},
        vite_ports::{self, VitePortEntry},
    };
    use std::sync::{RwLock, RwLockReadGuard};

    #[derive(serde::Deserialize)]
    pub struct Store {
        pub snippets: Vec<Snippet>,
        pub quicklinks: Vec<Quicklink>,
    }
    impl Store {
        fn load_snippets(&self) -> Result<Vec<Snippet>, String> {
            Ok(self.snippets.clone())
        }
        fn load_quicklinks(&self) -> Result<Vec<Quicklink>, String> {
            Ok(self.quicklinks.clone())
        }
    }
    pub struct StoreState<'r>(pub &'r RwLock<Store>);
    impl StoreState<'_> {
        fn read(&self) -> RwLockReadGuard<'_, Store> {
            self.0.read().unwrap()
        }
    }

    include!(concat!(env!("OUT_DIR"), "/commands.rs"));
}

use serde_json::{json, Value};
use std::{future::Future, io::BufRead, pin::pin, sync::RwLock, task};

fn main() {
    for line in std::io::stdin().lock().lines() {
        let op: Value = serde_json::from_str(&line.unwrap()).unwrap();
        println!("{}", answer(op));
    }
}

fn answer(op: Value) -> Value {
    *apps::INSTALLED.lock().unwrap() = serde_json::from_value(op["apps"].clone()).unwrap();
    let store = RwLock::new(serde_json::from_value(op).unwrap());
    let list = pin!(commands::list_palette(commands::StoreState(&store)));
    match list.poll(&mut task::Context::from_waker(task::Waker::noop())) {
        task::Poll::Ready(list) => json!(list.ok().unwrap()),
        task::Poll::Pending => unreachable!("list_palette waits for nothing"),
    }
}
