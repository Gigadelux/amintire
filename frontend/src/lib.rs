//! Amintire desktop shell.
//!
//! Spawns the Python backend (FastAPI + MCP server) when the app starts and
//! tears it down when the app exits, so the MCP server is reachable exactly
//! while the app is open.
//!
//! * debug builds run `uv run python backend-src/main.py` from the repo root
//! * release builds run the PyInstaller sidecar bundled as `binaries/api`

use std::sync::Mutex;
use tauri::{Manager, RunEvent};

pub const API_PORT: u16 = 47821;

enum Backend {
    #[cfg(debug_assertions)]
    Dev(std::process::Child),
    #[cfg(not(debug_assertions))]
    Sidecar(tauri_plugin_shell::process::CommandChild),
}

struct BackendState(Mutex<Option<Backend>>);

#[tauri::command]
fn api_port() -> u16 {
    API_PORT
}

fn backend_args() -> Vec<String> {
    vec![
        "--port".into(),
        API_PORT.to_string(),
        "--watch-pid".into(),
        std::process::id().to_string(),
    ]
}

#[cfg(debug_assertions)]
fn spawn_backend(_app: &tauri::AppHandle) -> Result<Backend, String> {
    let root = std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
        .parent()
        .expect("repo root")
        .to_path_buf();
    let child = std::process::Command::new("uv")
        .current_dir(&root)
        .args(["run", "python", "backend-src/main.py"])
        .args(backend_args())
        .spawn()
        .map_err(|e| format!("failed to spawn dev backend (is `uv` installed?): {e}"))?;
    Ok(Backend::Dev(child))
}

#[cfg(not(debug_assertions))]
fn spawn_backend(app: &tauri::AppHandle) -> Result<Backend, String> {
    use tauri_plugin_shell::{process::CommandEvent, ShellExt};
    let (mut rx, child) = app
        .shell()
        .sidecar("api")
        .map_err(|e| e.to_string())?
        .args(backend_args())
        .spawn()
        .map_err(|e| format!("failed to spawn sidecar: {e}"))?;
    tauri::async_runtime::spawn(async move {
        while let Some(event) = rx.recv().await {
            match event {
                CommandEvent::Stdout(l) => println!("api: {}", String::from_utf8_lossy(&l)),
                CommandEvent::Stderr(l) => eprintln!("api: {}", String::from_utf8_lossy(&l)),
                CommandEvent::Terminated(s) => eprintln!("api terminated: {:?}", s),
                _ => {}
            }
        }
    });
    Ok(Backend::Sidecar(child))
}

fn stop_backend(app: &tauri::AppHandle) {
    let state = app.state::<BackendState>();
    let Some(backend) = state.0.lock().ok().and_then(|mut g| g.take()) else {
        return;
    };
    match backend {
        #[cfg(debug_assertions)]
        Backend::Dev(mut child) => {
            kill_tree(child.id());
            let _ = child.kill();
        }
        #[cfg(not(debug_assertions))]
        Backend::Sidecar(child) => {
            // PyInstaller one-file binaries run the real server as a child of
            // the bootloader; kill the children first so nothing is orphaned.
            kill_tree(child.pid());
            let _ = child.kill();
        }
    }
}

fn kill_tree(pid: u32) {
    #[cfg(unix)]
    {
        let _ = std::process::Command::new("pkill")
            .args(["-TERM", "-P", &pid.to_string()])
            .output();
    }
    #[cfg(windows)]
    {
        let _ = std::process::Command::new("taskkill")
            .args(["/F", "/T", "/PID", &pid.to_string()])
            .output();
    }
}

pub fn run() {
    tauri::Builder::default()
        .plugin(tauri_plugin_shell::init())
        .plugin(tauri_plugin_dialog::init())
        .plugin(tauri_plugin_opener::init())
        .manage(BackendState(Mutex::new(None)))
        .setup(|app| {
            let handle = app.handle().clone();
            match spawn_backend(&handle) {
                Ok(b) => {
                    *app.state::<BackendState>().0.lock().unwrap() = Some(b);
                }
                Err(e) => eprintln!("{e}"),
            }
            Ok(())
        })
        .invoke_handler(tauri::generate_handler![api_port])
        .build(tauri::generate_context!())
        .expect("error while building Amintire")
        .run(|app, event| {
            if let RunEvent::Exit = event {
                stop_backend(app);
            }
        });
}
