//! Application: the rear box use case and the ports to the outside world.
//!
//! "Functional core, imperative shell": [`cycle::cycle`] is a pure function that combines the domain contexts
//! (`(state, reading, instant, params) -> (new state, commands, diagnostics)`). Effects (reading sensors, driving
//! outputs, knowing the time) live behind the [`ports`], implemented by the adapters (ESP32, simulator); the only
//! effectful function here is [`ports::run_cycle`], which wires the ports to the core.
#![cfg_attr(not(test), no_std)]

pub mod cycle;
pub mod ports;
