//! Rear box domain: the rules of the bike's electrical system.
//!
//! Functional style: each context is an immutable (`Copy`) value with a pure transition function
//! `(state, input, instant, rules) -> (new_state, output)`. Nothing here reads hardware or a clock, or keeps hidden
//! state; the same state and inputs always give the same result, so everything is testable and reproducible.
//! No allocation and no `std` (runs on the ESP32 and on the PC).
#![cfg_attr(not(test), no_std)]

pub mod cooling;
pub mod debounce;
pub mod engine;
pub mod fuel;
pub mod panel;
pub mod params;
pub mod power;
pub mod signaling;
pub mod values;
