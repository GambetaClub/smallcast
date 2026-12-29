use std::{env, fs, path::Path};

fn main() {
    let source = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../../../desktop/src-tauri/src");
    println!("cargo:rerun-if-changed={}", source.display());

    // lib.rs needs all of Tauri, so the checks its backup thread makes before a sync are cut out of it unchanged.
    let lib = fs::read_to_string(source.join("lib.rs")).unwrap();
    let start = lib.find("if !cfg.enabled || cfg.remote").unwrap();
    let end = start + lib[start..].find("let result = backup::sync(").unwrap();
    let due = format!("fn due(cfg: &BackupConfig) -> bool {{ for _ in 0..1 {{ {} return true; }} false }}", &lib[start..end]);
    fs::write(Path::new(&env::var("OUT_DIR").unwrap()).join("due.rs"), due).unwrap();
}
