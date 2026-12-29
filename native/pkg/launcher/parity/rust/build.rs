use std::{env, fs, path::Path};

// commands.rs needs all of Tauri, so the functions wanted here are cut out of it unchanged.
fn cut(source: &Path, file: &str, from: &str, last: &str) {
    let text = fs::read_to_string(source.join(file)).unwrap();
    let lines: Vec<&str> = text.lines().filter(|l| *l != "#[tauri::command]").collect();
    let find = |want: &str| lines.iter().position(|l| l.starts_with(want)).unwrap_or_else(|| panic!("{file} has no `{want}`"));
    let end = find(last) + lines[find(last)..].iter().position(|l| *l == "}").unwrap();
    fs::write(Path::new(&env::var("OUT_DIR").unwrap()).join(file), lines[find(from)..=end].join("\n")).unwrap();
}

fn main() {
    let source = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../../../desktop/src-tauri/src");
    println!("cargo:rerun-if-changed={}", source.display());
    cut(&source, "commands.rs", "// The palette mixes four sources", "pub async fn list_palette(");
}
