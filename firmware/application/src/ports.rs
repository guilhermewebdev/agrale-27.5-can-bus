//! Ports (interfaces) implemented by the adapters.

use crate::cycle::{cycle, Commands, Diagnostics, Reading, State};
use domain::params::Params;
use domain::values::Instant;

/// Sensors and inputs, already translated into domain values.
pub trait Sensors {
    fn read(&mut self) -> Reading;
}

/// Loads and lamps.
pub trait Actuators {
    fn apply(&mut self, c: &Commands);
}

pub trait Clock {
    fn now(&self) -> Instant;
}

/// The shell: one effectful cycle. Read, decide (pure) and apply; returns the new state for the next cycle.
pub fn run_cycle(state: State, p: &Params, s: &mut impl Sensors, a: &mut impl Actuators,
                 clock: &impl Clock) -> (State, Diagnostics) {
    let (next, commands, diag) = cycle(state, &s.read(), clock.now(), p);
    a.apply(&commands);
    (next, diag)
}
