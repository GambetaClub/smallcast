use std::io::Write;
use std::os::unix::ffi::OsStrExt;
use std::os::unix::{fs::MetadataExt, process::CommandExt};
use std::{env, fs, process, thread, time::Duration};

unsafe fn device(fd: i32) -> u64 {
    let mut info: libc::stat = std::mem::zeroed();
    libc::fstat(fd, &mut info);
    info.st_rdev as u64
}

fn full_has(args: &[String], wanted: &serde_json::Value) -> bool {
    wanted.as_array().unwrap().iter().all(|w| args[1].contains(w.as_str().unwrap()))
}

// Plays every program under test: what to answer comes from the scene, and each call is written to its log.
fn main() {
    let args: Vec<String> = env::args_os().map(|a| String::from_utf8_lossy(a.as_bytes()).into_owned()).collect();
    if args[0] == "lingerer" {
        return thread::sleep(Duration::from_secs(args[1].parse().unwrap()));
    }
    let program = args[0].rsplit('/').next().unwrap();
    let scene = env::var("STANDIN_SCENE").unwrap();
    let call = serde_json::json!({
        "call": std::iter::once(program).chain(args[1..].iter().map(String::as_str)).collect::<Vec<_>>(),
        "pid": process::id(),
        "path": env::var("PATH").ok(),
        "prompt": env::var("GIT_TERMINAL_PROMPT").ok(),
        "locale": env::var("LC_ALL").ok(),
        "stdin_is_null": unsafe { device(0) } == fs::metadata("/dev/null").unwrap().rdev(),
    });
    let mut log = fs::OpenOptions::new().append(true).create(true).open(format!("{scene}/log")).unwrap();
    log.write_all(format!("{call}\n").as_bytes()).unwrap();

    let replies: serde_json::Value = serde_json::from_slice(&fs::read(format!("{scene}/replies.json")).unwrap()).unwrap();
    let full = std::iter::once(program).chain(args[1..].iter().map(String::as_str)).collect::<Vec<_>>().join("\u{1f}");
    let reply = replies
        .get(&full)
        .or_else(|| replies.get(program))
        .map(|reply| match reply["rules"].as_array() {
            Some(rules) => rules.iter().find(|r| full_has(&args, &r["has"])).cloned().unwrap_or_default(),
            None => reply.clone(),
        })
        .unwrap_or(serde_json::json!({ "code": 1 }));

    if let Some(seconds) = reply["child"].as_u64() {
        let child = process::Command::new(env::current_exe().unwrap()).arg0("lingerer").arg(seconds.to_string()).spawn().unwrap();
        log.write_all(format!("{}\n", serde_json::json!({ "child": child.id() })).as_bytes()).unwrap();
    }
    let bytes = |key: &str| -> Vec<u8> {
        reply[key].as_str().map(|path| fs::read(path).unwrap()).unwrap_or_default()
    };
    while reply["forever"] == true {
        if std::io::stdout().write_all(&[b'x'; 65536]).is_err() {
            return;
        }
    }
    if reply["close_out"] == true {
        let _ = std::io::stdout().write_all(&bytes("out"));
        let _ = std::io::stdout().flush();
        unsafe { libc::close(1) };
    }
    let noise = vec![b'x'; reply["noise"].as_u64().unwrap_or(0) as usize];
    let err = thread::spawn(move || std::io::stderr().write_all(&noise));
    let _ = std::io::stderr().write_all(&bytes("err"));
    let _ = std::io::stdout().write_all(&bytes("out"));
    let _ = std::io::stdout().flush();
    let _ = err.join();
    thread::sleep(Duration::from_millis(reply["sleep_ms"].as_u64().unwrap_or(0)));
    if reply["code"] == "signal" {
        unsafe { libc::raise(libc::SIGKILL) };
    }
    process::exit(reply["code"].as_i64().unwrap_or(0) as i32);
}
