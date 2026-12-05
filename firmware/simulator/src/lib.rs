//! PC adapter: the rear box "text breadboard".
//!
//! [`Bike`] is the physical world (an immutable value; scenarios build new versions with `..`). [`Harness`],
//! [`Loads`] and [`SimClock`] implement the application ports: they produce the pin millivolts and logic levels
//! from the component physics (not from the firmware tables, so a conversion bug shows up), go through the board
//! anti-corruption layer and record what each output did.

use application::cycle::{Commands, Diagnostics, Reading, State};
use application::ports::{run_cycle, Actuators, Clock, Sensors};
use board::outputs::{translate, BoardOutputs};
use board::RawInputs;
use domain::params::Params;
use domain::values::Instant;

/// Physical state of the bike.
#[derive(Clone, Copy, Debug)]
pub struct Bike {
    pub battery_v: f64,
    pub rpm: f64,
    pub temperature_c: f64,
    /// Thermometer unplugged / broken wire.
    pub sensor_open: bool,
    /// Fuel sender resistance (Ω).
    pub fuel_ohms: f64,
    /// Handlebar turn switch (the rear box TLC555 flashes all four lamps, in hardware).
    pub left_switch: bool,
    pub right_switch: bool,
    /// Turn lamps of each side that light (2 = front and rear fine, 1 = one burnt).
    pub turn_lamps_ok: u8,
    pub front_brake: bool,
    pub horn_button: bool,
    pub neutral: bool,
    pub no_oil_pressure: bool,
}

impl Default for Bike {
    /// Ignition just turned on, engine stopped, in neutral.
    fn default() -> Self {
        Bike {
            battery_v: 12.6,
            rpm: 0.0,
            temperature_c: 25.0,
            sensor_open: false,
            fuel_ohms: 150.0,
            left_switch: false,
            right_switch: false,
            turn_lamps_ok: 2,
            front_brake: false,
            horn_button: false,
            neutral: true,
            no_oil_pressure: true,
        }
    }
}

impl Bike {
    /// Engine running normally, in gear.
    pub fn running() -> Self {
        Bike { battery_v: 14.2, rpm: 4000.0, temperature_c: 85.0, neutral: false, no_oil_pressure: false, ..Bike::default() }
    }
}

/// Stator pulses per crankshaft revolution.
pub const PULSES_PER_REV: f64 = 6.0;
/// Turn flasher (TLC555 of the rear box): cycles per minute.
pub const FLASHES_PER_MINUTE: f64 = 91.0;

/// Turn lamps lit at this instant (the flasher starts lit when the switch closes).
pub fn flasher(switch: bool, since_ms: u32) -> bool {
    let period = 60_000.0 / FLASHES_PER_MINUTE;
    switch && (since_ms as f64 % period) < period / 2.0
}

/// Pins and ADC as the ESP32 would see them, from the physics (pure).
pub fn pins(b: &Bike, since_turn_ms: u32, pulses: u16) -> RawInputs {
    let mv = |v: f64| (v * 1000.0).clamp(0.0, 3300.0) as u16;
    let (raw, amp) = if b.sensor_open {
        (3.3, 3.3)
    } else {
        let r = 127.0 * (5000.0 * (1.0 / (b.temperature_c + 273.15) - 1.0 / 286.15)).exp();
        let v = 3.3 * r / (220.0 + r);
        (v, (16.0 * v).min(3.3))
    };
    RawInputs {
        adc_ntc_mv: mv(amp),
        ntc_raw_mv: mv(raw),
        adc_fuel_mv: mv(3.3 * (33.0 + b.fuel_ohms) / (503.0 + b.fuel_ohms)),
        // the ESP32 reads at most ~3.1 V
        adc_vbat_mv: mv((b.battery_v * 18.0 / 118.0).min(3.1)),
        // current sense of the turn switches: ~0.59 V per 10 W lamp lit (LTspice, BTS7008 model, 10 kΩ)
        adc_turn_mv: if flasher(b.left_switch ^ b.right_switch, since_turn_ms) { mv(0.59 * b.turn_lamps_ok as f64) } else { 0 },
        stator_pulses: pulses,
        // 12 V commands: pin at 0 when active; ground sensors: pin at 1 when active (the switch itself is read)
        gpio_left_turn: !b.left_switch,
        gpio_right_turn: !b.right_switch,
        gpio_front_brake: !b.front_brake,
        gpio_horn: !b.horn_button,
        gpio_neutral: b.neutral,
        gpio_oil: b.no_oil_pressure,
    }
}

/// Input adapter: the bike as seen by the pins.
pub struct Harness {
    pub bike: Bike,
    pub now_ms: u32,
    pub step_ms: u32,
    turn_since: Option<u32>,
    pulse_rest: f64,
}

impl Sensors for Harness {
    fn read(&mut self) -> Reading {
        let turning = self.bike.left_switch || self.bike.right_switch;
        let since = match (turning, self.turn_since) {
            (false, _) => {
                self.turn_since = None;
                0
            }
            (true, None) => {
                self.turn_since = Some(self.now_ms);
                0
            }
            (true, Some(t)) => self.now_ms - t,
        };
        self.pulse_rest += self.bike.rpm / 60.0 * PULSES_PER_REV * self.step_ms as f64 / 1000.0;
        let pulses = self.pulse_rest.floor();
        self.pulse_rest -= pulses;
        board::interpret(&pins(&self.bike, since, pulses as u16))
    }
}

/// Output adapter: records what was commanded and how the pins and the 74HC595 ended up.
#[derive(Default)]
pub struct Loads {
    pub commands: Commands,
    pub outputs: BoardOutputs,
    /// The dashboard gauge reads full with high resistance.
    pub gauge_full_is_high: bool,
}

impl Actuators for Loads {
    fn apply(&mut self, c: &Commands) {
        self.commands = *c;
        self.outputs = translate(c, self.gauge_full_is_high);
    }
}

pub struct SimClock(pub u32);

impl Clock for SimClock {
    fn now(&self) -> Instant {
        Instant(self.0)
    }
}

/// One ignition-on session: harness, loads, logic state and parameters.
pub struct Session {
    pub harness: Harness,
    pub loads: Loads,
    pub state: State,
    pub params: Params,
    pub diag: Option<Diagnostics>,
}

impl Session {
    pub fn new(bike: Bike) -> Self {
        Session::with_params(bike, Params::default())
    }

    pub fn with_params(bike: Bike, params: Params) -> Self {
        Session {
            harness: Harness { bike, now_ms: 0, step_ms: 10, turn_since: None, pulse_rest: 0.0 },
            loads: Loads { gauge_full_is_high: true, ..Default::default() },
            state: State::default(),
            params,
            diag: None,
        }
    }

    pub fn set_bike(&mut self, b: Bike) {
        self.harness.bike = b;
    }

    pub fn commands(&self) -> Commands {
        self.loads.commands
    }

    pub fn outputs(&self) -> BoardOutputs {
        self.loads.outputs
    }

    /// One cycle through the application shell.
    pub fn step(&mut self) -> Commands {
        self.harness.now_ms += self.harness.step_ms;
        let clock = SimClock(self.harness.now_ms);
        let (s, d) = run_cycle(self.state, &self.params, &mut self.harness, &mut self.loads, &clock);
        self.state = s;
        self.diag = Some(d);
        self.loads.commands
    }

    /// Runs for `ms` and returns the command sequence (one per cycle).
    pub fn run(&mut self, ms: u32) -> Vec<Commands> {
        (0..ms / self.harness.step_ms).map(|_| self.step()).collect()
    }
}

/// How many times an output turned on (rising edges) in a command sequence.
pub fn rising_edges(seq: &[Commands], output: impl Fn(&Commands) -> bool) -> usize {
    seq.windows(2).filter(|w| !output(&w[0]) && output(&w[1])).count()
}

/// One readable line of dashboard and loads, for the text breadboard.
pub fn line(t_ms: u32, c: &Commands, d: &Diagnostics) -> String {
    let o = |b: bool, ch: &'static str| if b { ch } else { "·" };
    let s = &c.signals;
    let l = &c.lamps;
    let temp = d.temperature.map_or("open".to_string(), |t| format!("{:>3}°C", t.0));
    format!(
        "{:>6.1}s  turn[{}{}] brake[{}] horn[{}] fan[{}] | oil[{}] neutral[{}] warning[{}] reserve[{}] | fuel {:>3}% | {} {:>4.1} V{}",
        t_ms as f64 / 1000.0,
        o(s.left_turn, "L"), o(s.right_turn, "R"), o(s.brake, "#"), o(s.horn, "H"), o(c.fan, "F"),
        o(l.oil, "O"), o(l.neutral, "N"), o(l.warning, "!"), o(l.reserve, "R"),
        c.fuel_level_pct, temp, d.battery.0 as f64 / 1000.0,
        if d.engine_running { " running" } else { "" }
    )
}
