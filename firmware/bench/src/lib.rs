//! Virtual bench: the bike's whole electrical system in simulation, built from the same sources as KiCad.
//!
//! - [`netlist`]: components and connections exported from dados/chicote.json and both box tables (build.rs);
//! - [`circuit`]: nodal analysis (conductance matrix) solved on every iteration;
//! - [`topology`]: every component becomes a device with an electrical model (immutable, built once);
//! - [`controls`]: what a person does on the bike (key, handlebar switches, engine) and the faults one can inject;
//! - [`simulation`]: the pure step `(topology, state, controls, dt) -> state`; the ESP32 runs the real firmware
//!   (crates `application` and `board`) reading the voltages on its pins.

pub mod circuit;
pub mod controls;
pub mod netlist;
pub mod simulation;
pub mod topology;

pub use controls::{Controls, Regulator, Turn};
pub use simulation::{Bench, State};
pub use topology::Topology;
