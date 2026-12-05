//! The use case: one rear box cycle, as a pure function.

use domain::cooling::{Cooling, ThermometerReading};
use domain::engine::Engine;
use domain::fuel::Tank;
use domain::panel::{self, Lamps, Oil, Situation, Warnings};
use domain::params::Params;
use domain::power::Battery;
use domain::signaling::{self, Requests, Signals, Turns};
use domain::values::{Instant, Resistance, Temperature, Voltage};

/// Everything the box knows about the world this cycle, in domain values.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Reading {
    pub thermometer: ThermometerReading,
    pub battery: Voltage,
    pub fuel_sender: Resistance,
    pub stator_pulses: u16,
    pub requests: Requests,
    /// Turn switches current sense (SETA_SENSE, shared IS resistor).
    pub turn_sense: Voltage,
    pub neutral: bool,
    pub no_oil_pressure: bool,
}

/// Decisions of the cycle.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Commands {
    pub signals: Signals,
    pub fan: bool,
    pub lamps: Lamps,
    /// Level for the dashboard fuel gauge (0–100 %).
    pub fuel_level_pct: u8,
}

/// For display and logging (Bluetooth, simulator terminal); commands nothing.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Diagnostics {
    pub warnings: Warnings,
    pub temperature: Option<Temperature>,
    pub battery: Voltage,
    pub engine_running: bool,
    /// The shell may persist settings to flash only while this is true (battery steady, see `PowerRules::write_safe`).
    pub write_safe: bool,
}

/// State of every context between cycles (an immutable value; each cycle returns a new one).
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct State {
    powered_at: Option<Instant>,
    engine: Engine,
    cooling: Cooling,
    battery: Battery,
    tank: Tank,
    oil: Oil,
    turns: Turns,
}

#[must_use]
pub fn cycle(s: State, r: &Reading, now: Instant, p: &Params) -> (State, Commands, Diagnostics) {
    let powered_at = s.powered_at.unwrap_or(now);
    let (engine, running) = s.engine.with_pulses(r.stator_pulses, now, &p.engine);
    let (cooling, cool) = s.cooling.with(r.thermometer, &p.cooling);
    let (battery, power) = s.battery.with(r.battery, running, now, &p.power);
    let (tank, fuel) = s.tank.with(r.fuel_sender, now, &p.fuel);
    let (oil, oil_critical) = s.oil.with(r.no_oil_pressure, running, now, &p.panel);
    let (turns, hazard, lamp_out) = s.turns.with(r.requests, r.turn_sense, now, &p.signaling);

    let warnings = Warnings {
        temp_sensor_open: cool.sensor_open,
        overheating: cool.overheating,
        not_charging: power.not_charging,
        overvoltage: power.overvoltage,
        overvoltage_cutoff: power.cutoff,
        no_oil_pressure_running: oil_critical,
    };
    let situation = Situation { warnings, no_oil_pressure: r.no_oil_pressure, neutral: r.neutral, reserve: fuel.reserve };
    let testing = now.since(powered_at) < p.panel.lamp_test;

    let commands = Commands {
        signals: signaling::signals(r.requests, hazard, lamp_out, power.cutoff),
        fan: cool.fan,
        lamps: panel::lamps(&situation, testing, now, &p.panel),
        fuel_level_pct: fuel.level_pct,
    };
    let temperature = match r.thermometer {
        ThermometerReading::Value(t) => Some(t),
        ThermometerReading::Open => None,
    };
    let diag = Diagnostics { warnings, temperature, battery: r.battery, engine_running: running, write_safe: power.write_safe };
    let next = State { powered_at: Some(powered_at), engine, cooling, battery, tank, oil, turns };
    (next, commands, diag)
}

#[cfg(test)]
mod tests {
    use super::*;

    fn normal() -> Reading {
        Reading {
            thermometer: ThermometerReading::Value(Temperature(85)),
            battery: Voltage(14_200),
            fuel_sender: Resistance(120),
            stator_pulses: 10,
            requests: Requests::default(),
            turn_sense: Voltage(0),
            neutral: false,
            no_oil_pressure: false,
        }
    }

    #[test]
    fn is_pure_same_input_same_output() {
        let p = Params::default();
        assert_eq!(cycle(State::default(), &normal(), Instant(5_000), &p),
                   cycle(State::default(), &normal(), Instant(5_000), &p));
    }

    #[test]
    fn bulb_check_only_at_start() {
        let p = Params::default();
        let (s, c, _) = cycle(State::default(), &normal(), Instant(1_000), &p);
        assert!(c.lamps.warning && c.lamps.oil);
        let (_, c, _) = cycle(s, &normal(), Instant(3_100), &p);
        assert_eq!(c.lamps, Lamps::default());
    }
}
