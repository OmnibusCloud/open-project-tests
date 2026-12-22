use std::{fs, net::TcpListener, process::Command, thread};

#[test]
fn reads() { assert!(fs::read_to_string("Cargo.toml").unwrap().contains("rust-sample")); }

#[test]
fn looks() { assert!(std::path::Path::new("Cargo.toml").exists()); }

#[test]
fn writes() { fs::write(std::env::temp_dir().join("rust-sample.txt"), "x").unwrap(); }

#[test]
fn a_server() { TcpListener::bind("127.0.0.1:0").unwrap(); }

#[test]
fn a_process() { assert!(Command::new("true").status().unwrap().success()); }

#[test]
fn a_thread() { assert_eq!(thread::spawn(|| 1).join().unwrap(), 1); }

#[test]
fn clean() { assert_eq!(rust_sample::pick(1), "one"); }
