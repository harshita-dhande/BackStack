// src-tauri/src/main.rs
#![cfg_attr(
  all(not(debug_assertions), target_os = "windows"),
  windows_subsystem = "windows"
)]

use tauri::{
  api::process::{Command, CommandEvent},
  CustomMenuItem, Manager, SystemTray, SystemTrayEvent, SystemTrayMenu, SystemTrayMenuItem, WindowEvent
};
use std::sync::{Arc, Mutex};
use std::thread;
use std::time::Duration;

struct BackendProcess {
  child: Arc<Mutex<Option<tauri::api::process::CommandChild>>>,
}

fn check_backend_health() -> bool {
  let client = reqwest::blocking::Client::builder()
    .timeout(Duration::from_millis(500))
    .build();

  if let Ok(c) = client {
    if let Ok(resp) = c.get("http://localhost:8000/api/health").send() {
      return resp.status().is_success();
    }
  }
  false
}

#[tauri::command]
fn send_native_notification(app: tauri::AppHandle, title: String, body: String) {
  let identifier = app.config().tauri.bundle.identifier.clone();
  let _ = tauri::api::notification::Notification::new(identifier)
    .title(title)
    .body(body)
    .show();
}

fn main() {
  // System Tray configuration
  let open = CustomMenuItem::new("open".to_string(), "Open Dashboard");
  let pause = CustomMenuItem::new("pause".to_string(), "Pause Monitoring");
  let quit = CustomMenuItem::new("quit".to_string(), "Quit");
  
  let tray_menu = SystemTrayMenu::new()
    .add_item(open)
    .add_item(pause)
    .add_native_item(SystemTrayMenuItem::Separator)
    .add_item(quit);
    
  let system_tray = SystemTray::new().with_menu(tray_menu);

  // Thread-safe storage for the backend sidecar process handle
  let child_process = Arc::new(Mutex::new(None));
  let child_process_clone = child_process.clone();

  tauri::Builder::default()
    .invoke_handler(tauri::generate_handler![send_native_notification])
    .manage(BackendProcess { child: child_process.clone() })
    .system_tray(system_tray)
    .on_system_tray_event(|app, event| match event {
      SystemTrayEvent::LeftClick { .. } => {
        let window = app.get_window("main").unwrap();
        window.show().unwrap();
        window.set_focus().unwrap();
      }
      SystemTrayEvent::MenuItemClick { id, .. } => {
        let window = app.get_window("main").unwrap();
        match id.as_str() {
          "open" => {
            window.show().unwrap();
            window.set_focus().unwrap();
          }
          "pause" => {
            // Emit a frontend event so the React app toggles the monitoring state
            window.emit("pause-monitoring", {}).unwrap();
          }
          "quit" => {
            app.exit(0);
          }
          _ => {}
        }
      }
      _ => {}
    })
    .setup(move |app| {
      let window = app.get_window("main").unwrap();
      
      // 1. Spawn the Python sidecar backend
      let (mut rx, child) = Command::new_sidecar("posture-backend")
        .expect("Failed to initialize backend sidecar command")
        .spawn()
        .expect("Failed to spawn backend sidecar process");

      // Store child process handle so we can terminate it on quit
      *child_process_clone.lock().unwrap() = Some(child);

      // Listen for backend logs/events (helps in debugging)
      thread::spawn(move || {
        while let Some(event) = rx.blocking_recv() {
          match event {
            CommandEvent::Stdout(line) => println!("[Backend STDOUT] {}", line),
            CommandEvent::Stderr(line) => eprintln!("[Backend STDERR] {}", line),
            _ => {}
          }
        }
      });

      // 2. Poll health check in background and show window when backend is ready
      thread::spawn(move || {
        println!("Checking backend health...");
        let mut attempts = 0;
        loop {
          if check_backend_health() {
            println!("Backend is healthy! Showing main window.");
            window.show().unwrap();
            window.set_focus().unwrap();
            break;
          }
          attempts += 1;
          if attempts > 180 {
            eprintln!("Backend failed to start after 90 seconds.");
            break;
          }
          thread::sleep(Duration::from_millis(500));
        }
      });

      Ok(())
    })
    .on_window_event(|event| match event.event() {
      // Intercept close button to hide window to tray instead of quitting the application
      WindowEvent::CloseRequested { api, .. } => {
        event.window().hide().unwrap();
        api.prevent_close();
      }
      _ => {}
    })
    .on_page_load(|window, _| {
      // Once the page is loaded, request health check trigger
      let _ = window.emit("backend-init", {});
    })
    .build(tauri::generate_context!())
    .expect("Error while building tauri application")
    .run(move |app_handle, event| match event {
      tauri::RunEvent::Exit => {
        // Kill the backend sidecar child process when the Tauri shell exits
        let state = app_handle.state::<BackendProcess>();
        let mut lock = state.child.lock().unwrap();
        if let Some(child) = lock.take() {
          println!("Terminating backend sidecar process...");
          let _ = child.kill();
        }
      }
      _ => {}
    });
}
