//! Generates the electrical netlist (harness + boxes) from the Python sources whenever they change.
use std::{env, path::PathBuf, process::Command};

fn main() {
    let root = PathBuf::from(env::var("CARGO_MANIFEST_DIR").unwrap()).join("../..");
    for f in ["dados/chicote.json", "kicad/gerar_kicad.py", "kicad/gerar_frente.py", "kicad/gerar_pcb.py",
              "firmware/bench/export_netlist.py"] {
        println!("cargo:rerun-if-changed={}", root.join(f).display());
    }
    let out = PathBuf::from(env::var("OUT_DIR").unwrap()).join("netlist.rs");
    let status = Command::new("python3")
        .arg(root.join("firmware/bench/export_netlist.py"))
        .arg(&out)
        .status()
        .expect("python3 not found: the bench exports the netlist from the KiCad tables written in Python");
    assert!(status.success(), "export_netlist.py failed");
}
