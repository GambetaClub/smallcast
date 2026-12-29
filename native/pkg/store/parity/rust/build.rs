use std::{env, fs, path::Path};

// commands.rs needs all of Tauri, so its storage functions are cut out of it unchanged.
const ITEMS: [&str; 18] = [
    "fn now(",
    "fn new_id(",
    "pub fn list_items(",
    "pub struct NewSnippet ",
    "pub fn create_snippet(",
    "pub struct UpdateSnippet ",
    "pub fn update_snippet(",
    "pub fn delete_snippet(",
    "pub struct NewQuicklink ",
    "pub fn create_quicklink(",
    "pub struct UpdateQuicklink ",
    "pub fn update_quicklink(",
    "pub fn delete_quicklink(",
    "pub struct ImportSummary ",
    "pub fn import_from_file(",
    "fn normalize_raycast_url(",
    "pub fn list_skills(",
    "pub fn read_skill(",
];

fn main() {
    let source = Path::new(env!("CARGO_MANIFEST_DIR")).join("../../../../../desktop/src-tauri/src");
    println!("cargo:rerun-if-changed={}", source.display());
    println!("cargo:rustc-env=SMALLCAST={}", source.display());
    let commands = fs::read_to_string(source.join("commands.rs")).unwrap();
    let lines: Vec<&str> = commands.lines().collect();
    let mut out = String::new();
    for item in ITEMS {
        let at = lines.iter().position(|l| l.starts_with(item)).unwrap_or_else(|| panic!("no `{item}`"));
        let end = at + lines[at..].iter().position(|l| *l == "}").unwrap();
        if lines[at - 1].starts_with("#[derive") {
            out += lines[at - 1];
            out += "\n";
        }
        out += &lines[at..=end].join("\n");
        out += "\n";
    }
    fs::write(Path::new(&env::var("OUT_DIR").unwrap()).join("commands.rs"), out).unwrap();
}
