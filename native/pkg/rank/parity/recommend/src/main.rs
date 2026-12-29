#[allow(dead_code)]
#[path = "../../../../../../desktop/src-tauri/src/recommend.rs"]
mod recommend;

#[allow(dead_code)]
mod store {
    pub struct Store;
    impl Store {
        pub fn root_dir() -> Result<std::path::PathBuf, String> {
            Err("the reference never touches disk".into())
        }
    }
}

mod analytics {
    pub fn log_path() -> Option<std::path::PathBuf> {
        None
    }
}

use serde_json::{json, Map, Value};
use std::io::BufRead;

fn main() {
    for line in std::io::stdin().lock().lines() {
        let case: Value = serde_json::from_str(&line.unwrap()).unwrap();
        let mut state = recommend::train_from_jsonl(case["log"].as_str().unwrap()).unwrap();
        state.trained_at_ms = case["now_ms"].as_u64().unwrap() as u128;
        let inputs: Vec<recommend::ScoreInput> = state
            .items
            .iter()
            .map(|(key, stats)| recommend::ScoreInput { key: key.clone(), kind: stats.kind.clone() })
            .collect();
        let now = case["score_at_ms"].as_u64().unwrap() as u128;
        let scores: Map<String, Value> = recommend::score_items_at(&state, &inputs, now)
            .into_iter()
            .map(|s| (s.key, json!(s.score)))
            .collect();
        let saved = serde_json::to_string_pretty(&state).unwrap();
        println!("{}", json!({ "state": state, "scores": scores, "saved": saved }));
    }
}
