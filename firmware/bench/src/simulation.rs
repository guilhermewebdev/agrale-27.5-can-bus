//! The bench step: pure function `(topology, state, controls, dt) -> state`.
//!
//! Each step solves the circuit repeatedly until the non-linear devices (diodes, transistors, PROFET switches,
//! comparator, op amp) stop changing state; then the protections accumulate heating, and the ESP32 reads its pin
//! voltages and runs one firmware cycle (the result applies on the next step).

use crate::circuit::{voltage, Matrix, Node};
use crate::controls::{Controls, Regulator, Turn};
use crate::topology::{Command, Device, Kind, LoadKind, Protection, Topology};
use application::cycle::{cycle, Diagnostics, State as LogicState};
use board::outputs::{translate, BoardOutputs};
use board::RawInputs;
use domain::params::Params;
use domain::values::Instant;

/// Dynamic state of one device.
#[derive(Clone, Copy, Debug, Default, PartialEq)]
pub struct DeviceState {
    /// Conducting (diode, transistor, PROFET on, comparator pulling low, regulator active).
    pub on: bool,
    /// Protection tripped (blown fuse, PROFET off due to overcurrent).
    pub tripped: bool,
    /// Accumulated protection heating.
    pub heat: f64,
    /// Protection and NE555 timer (ms).
    pub timer_ms: f64,
    /// Op amp saturated: 1 high, −1 low.
    pub saturated: i8,
    /// NE555 output high.
    pub high: bool,
    /// PROFET limiting current (short on its output).
    pub limiting: bool,
    /// Current through the device at the end of the step (A).
    pub current: f64,
}

#[derive(Clone, Debug, Default)]
pub struct Esp {
    pub powered_at: Option<u64>,
    pub logic: LogicState,
    pub outputs: BoardOutputs,
    pub diag: Option<Diagnostics>,
    stator_before: bool,
}

#[derive(Clone, Debug)]
pub struct State {
    pub t_ms: u64,
    pub v: Vec<f64>,
    pub devices: Vec<DeviceState>,
    pub esp: Esp,
    pub engine_running: bool,
    stator_phase: bool,
}

impl State {
    pub fn initial(t: &Topology) -> Self {
        State { t_ms: 0, v: vec![0.0; t.n], devices: vec![DeviceState::default(); t.devices.len()], esp: Esp::default(),
                engine_running: false, stator_phase: false }
    }
}

const R_SWITCH: f64 = 0.02;
const R_SHORT: f64 = 0.01;
/// Logic input threshold (MOSFET gates, PROFET IN).
const VTH: f64 = 1.6;

fn closed(cmd: Command, c: &Controls, engine: bool) -> bool {
    match cmd {
        Command::Ignition => c.ignition,
        Command::IgnitionNc => !c.ignition,
        Command::Horn => c.horn,
        Command::FrontBrake => c.front_brake,
        Command::RearBrake => c.rear_brake,
        Command::KillSwitch => c.kill_switch,
        Command::Oil => !engine || c.oil_failure,
        Command::HighBeam => c.high_beam,
        Command::LowBeam => !c.high_beam,
        Command::LeftTurn => c.turn == Turn::Left,
        Command::RightTurn => c.turn == Turn::Right,
        Command::Gear(g) => c.gear == g,
    }
}

/// Engine thermometer (same model as simulacao/simular.py).
fn ntc_ohms(t_c: f64) -> f64 {
    127.0 * (5000.0 * (1.0 / (t_c + 273.15) - 1.0 / 286.15)).exp()
}

/// PROFET current sense ratio (load current / IS current), from the LTspice run of the official BTS7008-1EPP model.
const K_ILIS: f64 = 14_300.0;

/// Outputs driven by the ESP32 (GPIO -> level).
fn gpio_outputs(o: &BoardOutputs) -> [(&'static str, bool); 4] {
    [("GPIO11", o.gpio_hazard), ("GPIO12", o.gpio_flash_normal), ("GPIO13", o.gpio_brake), ("GPIO14", o.gpio_fan)]
}

struct Context<'a> {
    topo: &'a Topology,
    c: &'a Controls,
    engine: bool,
    stator_phase: bool,
    esp_powered: bool,
    outputs: &'a BoardOutputs,
}

fn stamp(x: &Context, devs: &[DeviceState], v: &[f64]) -> Matrix {
    let mut m = Matrix::new(x.topo.n);
    let tv = |n: Node| voltage(v, n);
    for (d, s) in x.topo.devices.iter().zip(devs) {
        match d.kind {
            Kind::Load { .. } if x.c.burnt.contains(&d.name) => {}
            Kind::Resistor { a, b, r } | Kind::Load { a, b, r, .. } => m.conductance(a, b, 1.0 / r),
            Kind::Fuse { a, b, r, ptc, .. } => {
                if !s.tripped {
                    m.conductance(a, b, 1.0 / r)
                } else if ptc {
                    m.conductance(a, b, 1.0 / 300.0)
                }
            }
            Kind::Diode { a, k, vf } if s.on => m.source(a, k, vf, 0.05),
            Kind::Nmos { s: src, d: drn, ron, .. } | Kind::Pmos { s: src, d: drn, ron, .. } if s.on => {
                m.conductance(drn, src, 1.0 / ron)
            }
            Kind::Profet { vs, out, limit_a, .. } if s.on && s.limiting => m.current(vs, out, limit_a),
            Kind::Profet { vs, out, ron, sense, .. } if s.on => {
                m.conductance(vs, out, 1.0 / ron);
                // IS: mirror of the load current of the previous step (BTS7008: ~1/14 300, from the official model)
                if sense.is_some() {
                    m.current(vs, sense, s.current.max(0.0) / K_ILIS);
                }
            }
            Kind::Regulator { output, v: vr, .. } if s.on => m.source(output, None, vr, 0.05),
            Kind::Ne555 { vcc, out, cmos, .. } if s.on => {
                let high = if cmos { tv(vcc) - 0.05 } else { (tv(vcc) - 1.7).max(0.0) };
                m.source(out, None, if s.high { high } else { 0.1 }, if cmos { 50.0 } else { 10.0 })
            }
            Kind::Ne555 { vcc, out, cmos: true, .. } if tv(vcc) > 2.0 => m.source(out, None, 0.0, 50.0),   // in RESET: low
            Kind::Comparator { out, .. } if s.on => m.conductance(out, None, 1.0 / 20.0),
            Kind::Supervisor { reset, .. } if s.on => m.conductance(reset, None, 1.0 / 20.0),
            Kind::OpAmp { plus, minus, out, vdd } => match s.saturated {
                1 => m.source(out, None, tv(vdd) - 0.02, 20.0),
                -1 => m.source(out, None, 0.0, 20.0),
                _ => m.amplifier(plus, minus, out, 2e4, 20.0),
            },
            Kind::ShiftRegister { vcc, outputs, byte } if x.esp_powered && tv(vcc) > 2.0 => {
                let b = x.outputs.shift_bytes[byte];
                for (k, q) in outputs.iter().enumerate() {
                    if q.is_some() {
                        m.source(*q, None, if b >> k & 1 == 1 { tv(vcc) } else { 0.0 }, 50.0);
                    }
                }
            }
            Kind::Switch { a, b, command } if closed(command, x.c, x.engine) => m.conductance(a, b, 1.0 / R_SWITCH),
            Kind::Ntc { a, b } if !x.c.temp_sensor_loose => m.conductance(a, b, 1.0 / ntc_ohms(x.c.temperature_c)),
            Kind::FuelSender { a, b } => m.conductance(a, b, 1.0 / x.c.fuel_ohms.max(0.5)),
            Kind::Battery { p, m: n } => m.source(p, n, x.c.battery_v, 0.02),
            Kind::Charger { p, m: n } if x.engine && x.c.regulator != Regulator::NotCharging => {
                m.source(p, n, if x.c.regulator == Regulator::Shorted { 17.5 } else { 14.2 }, 0.005)
            }
            Kind::Stator { phase } if x.engine => m.source(phase, None, if x.stator_phase { 14.0 } else { 0.0 }, 2.0),
            Kind::Cdi { kill } => m.source(kill, None, 5.0, 5e3),
            _ => {}
        }
    }
    if x.esp_powered {
        for (g, level) in gpio_outputs(x.outputs) {
            if let Some(&node) = x.topo.esp32.gpio.get(g) {
                m.source(node, None, if level { 3.3 } else { 0.0 }, 30.0);
            }
        }
    }
    for net in &x.c.shorts {
        m.conductance(x.topo.node(net), None, 1.0 / R_SHORT);
    }
    m
}

/// New conduction state of a device for the given voltages (pure).
fn conduction(d: &Device, s: DeviceState, v: &[f64]) -> DeviceState {
    let tv = |n: Node| voltage(v, n);
    let mut n = s;
    match d.kind {
        Kind::Diode { a, k, vf } => {
            let vd = tv(a) - tv(k);
            // conducting: stays on only while current is forward (−20 µA margin); off: turns on above the drop
            n.on = if s.on { vd > vf - 1e-6 } else { vd > vf + 1e-4 };
        }
        Kind::Nmos { g, s: src, .. } => n.on = tv(g) - tv(src) > VTH,
        Kind::Pmos { g, s: src, .. } => n.on = tv(src) - tv(g) > VTH,
        Kind::Profet { vs, out, inp, gnd, ron, limit_a, .. } => {
            n.on = !s.tripped && tv(inp) - tv(gnd) > VTH && tv(vs) > 4.5;
            // only decide from a solution where the switch was already on (when turning on, the output is at 0 V);
            // limiting: stays while the requested drop exceeds what the limit would give
            let resistive_a = (tv(vs) - tv(out)) / ron;
            n.limiting = n.on && s.on && if s.limiting { tv(vs) - tv(out) > limit_a * ron } else { resistive_a > limit_a };
        }
        Kind::Regulator { input, min_input, .. } => n.on = tv(input) > min_input,
        Kind::Ne555 { vcc, reset, cmos, .. } => n.on = tv(vcc) > if cmos { 2.0 } else { 4.5 } && tv(reset) > 1.1,
        Kind::Comparator { plus, minus, vcc, .. } => n.on = tv(vcc) > 2.0 && tv(plus) < tv(minus),
        Kind::Supervisor { vdd, threshold, .. } => n.on = tv(vdd) < threshold,
        Kind::OpAmp { plus, minus, out, vdd } => {
            let target = 2e4 * (tv(plus) - tv(minus));
            n.saturated = match s.saturated {
                0 if tv(out) > tv(vdd) => 1,
                0 if tv(out) < 0.0 => -1,
                1 if target < tv(vdd) => 0,
                -1 if target > 0.0 => 0,
                sat => sat,
            };
        }
        _ => {}
    }
    n
}

/// Current through the device (A), from the first terminal to the second.
fn current(d: &Device, s: &DeviceState, v: &[f64], c: &Controls, engine: bool) -> f64 {
    let tv = |n: Node| voltage(v, n);
    match d.kind {
        Kind::Load { .. } if c.burnt.contains(&d.name) => 0.0,
        Kind::Resistor { a, b, r } | Kind::Load { a, b, r, .. } => (tv(a) - tv(b)) / r,
        Kind::Fuse { a, b, r, ptc, .. } => {
            if !s.tripped { (tv(a) - tv(b)) / r } else if ptc { (tv(a) - tv(b)) / 300.0 } else { 0.0 }
        }
        Kind::Diode { a, k, vf } if s.on => (tv(a) - tv(k) - vf) / 0.05,
        Kind::Nmos { s: src, d: drn, ron, .. } | Kind::Pmos { s: src, d: drn, ron, .. } if s.on => {
            (tv(drn) - tv(src)) / ron
        }
        Kind::Profet { limit_a, .. } if s.on && s.limiting => limit_a,
        Kind::Profet { vs, out, ron, .. } if s.on => (tv(vs) - tv(out)) / ron,
        Kind::Switch { a, b, command } if closed(command, c, engine) => (tv(a) - tv(b)) / R_SWITCH,
        Kind::Battery { p, m } => -(tv(p) - tv(m) - c.battery_v) / 0.02,
        _ => 0.0,
    }
}

/// Protections and timers after the step is solved (pure).
fn update(d: &Device, s: DeviceState, v: &[f64], dt_ms: f64, replace_fuses: bool) -> DeviceState {
    let tv = |n: Node| voltage(v, n);
    let dt = dt_ms / 1000.0;
    let i = s.current.abs();
    let mut n = s;
    match d.kind {
        Kind::Fuse { a, b, rated_a, ptc, .. } => {
            if !s.tripped {
                n.heat = if i > 1.35 * rated_a { s.heat + dt * (i / rated_a).powi(2) } else { (s.heat - dt).max(0.0) };
                if n.heat > if ptc { 1.0 } else { 10.0 } {
                    n.tripped = true;
                    n.heat = 0.0;
                }
            } else if ptc {
                // the PTC cools down and resets once the voltage across it is gone (load switched off)
                n.timer_ms = if (tv(a) - tv(b)).abs() < 0.5 { s.timer_ms + dt_ms } else { 0.0 };
                if n.timer_ms > 1000.0 {
                    n = DeviceState::default();
                }
            } else if replace_fuses {
                n = DeviceState::default();
            }
        }
        Kind::Profet { inp, gnd, protection, .. } => match protection {
            Protection::Thermal => {
                if s.tripped {
                    n.timer_ms = s.timer_ms - dt_ms;
                    if n.timer_ms <= 0.0 {
                        n.tripped = false;
                    }
                } else if s.on && s.limiting {
                    // while limiting the chip heats up within a few ms (less than one step): shut down and cool
                    n.tripped = true;
                    n.on = false;
                    n.limiting = false;
                    n.timer_ms = 200.0;
                }
            }
            Protection::WireGuard { rated_a } => {
                if s.tripped {
                    n.timer_ms = if tv(inp) - tv(gnd) < 0.8 { s.timer_ms + dt_ms } else { 0.0 };
                    if n.timer_ms > 100.0 {
                        n.tripped = false;
                        n.heat = 0.0;
                    }
                } else if s.on {
                    n.heat = if i > rated_a { s.heat + dt * ((i / rated_a).powi(2) - 1.0) } else { (s.heat - dt * 0.5).max(0.0) };
                    if s.limiting || n.heat > 1.0 {
                        n.tripped = true;
                        n.on = false;
                        n.limiting = false;
                        n.timer_ms = 0.0;
                    }
                }
            }
        },
        Kind::Ne555 { speed, high_ms, low_ms, fast_high_ms, fast_low_ms, .. } => {
            if !s.on {
                n.high = true; // powered up or released from RESET with the timing capacitor discharged: starts high
                n.timer_ms = 0.0;
            } else {
                n.timer_ms = s.timer_ms + dt_ms;
                let fast = tv(speed) < 1.0;
                let end = match (s.high, fast) {
                    (true, false) => high_ms,
                    (false, false) => low_ms,
                    (true, true) => fast_high_ms,
                    (false, true) => fast_low_ms,
                };
                if n.timer_ms >= end {
                    n.timer_ms -= end;
                    n.high = !s.high;
                }
            }
        }
        _ => {}
    }
    n
}

/// ESP32 pin readings from the circuit voltages.
fn read_pins(topo: &Topology, v: &[f64]) -> RawInputs {
    let tv = |g: &str| topo.esp32.gpio.get(g).map_or(0.0, |&n| voltage(v, n));
    let adc = |g: &str| (tv(g) * 1000.0).clamp(0.0, 3300.0) as u16;
    let digital = |g: &str| tv(g) > 1.65;
    RawInputs {
        adc_ntc_mv: adc("GPIO1"),
        ntc_raw_mv: adc("GPIO4"),
        adc_fuel_mv: adc("GPIO2"),
        adc_vbat_mv: adc("GPIO5"),
        adc_turn_mv: adc("GPIO6"),
        stator_pulses: 0,
        gpio_left_turn: digital("GPIO15"),
        gpio_right_turn: digital("GPIO16"),
        gpio_front_brake: digital("GPIO39"),
        gpio_horn: digital("GPIO40"),
        gpio_neutral: digital("GPIO9"),
        gpio_oil: digital("GPIO10"),
    }
}

/// One bench step.
pub fn step(topo: &Topology, s: &State, c: &Controls, dt_ms: u32, p: &Params) -> State {
    // engine: runs if started and the CDI kill line is not grounded
    let kill_ok = topo.devices.iter().find_map(|d| match d.kind {
        Kind::Cdi { kill } => Some(voltage(&s.v, kill) > 1.0),
        _ => None,
    });
    let engine = c.engine && kill_ok.unwrap_or(true) && (s.engine_running || s.t_ms > 0);
    let stator_phase = engine && !s.stator_phase;
    let esp_powered = voltage(&s.v, topo.esp32.vcc) > 3.0 && (topo.esp32.en.is_none() || voltage(&s.v, topo.esp32.en) > 2.0);
    let x = Context { topo, c, engine, stator_phase, esp_powered, outputs: &s.esp.outputs };

    // iterate until the conduction states settle
    let mut devs = s.devices.clone();
    let mut v = s.v.clone();
    for _ in 0..30 {
        v = stamp(&x, &devs, &v).solve();
        let next: Vec<DeviceState> = topo.devices.iter().zip(&devs).map(|(d, ds)| conduction(d, *ds, &v)).collect();
        if next == devs {
            break;
        }
        devs = next;
    }
    let devs: Vec<DeviceState> = topo
        .devices
        .iter()
        .zip(devs)
        .map(|(d, ds)| {
            let ds = DeviceState { current: current(d, &ds, &v, c, engine), ..ds };
            update(d, ds, &v, dt_ms as f64, c.replace_fuses)
        })
        .collect();

    // ESP32: powered by the board +3V3; when off it loses all state
    let t_ms = s.t_ms + dt_ms as u64;
    let esp = if voltage(&v, topo.esp32.vcc) > 3.0 && (topo.esp32.en.is_none() || voltage(&v, topo.esp32.en) > 2.0) {
        let since = s.esp.powered_at.unwrap_or(t_ms);
        let mut raw = read_pins(topo, &v);
        let stator = topo.esp32.gpio.get("GPIO8").is_some_and(|&n| voltage(&v, n) > 1.65);
        if stator != s.esp.stator_before {
            raw.stator_pulses = ((c.rpm / 60.0 * 6.0 * dt_ms as f64 / 1000.0).round() as u16).max(1);
        }
        let reading = board::interpret(&raw);
        let (logic, commands, diag) = cycle(s.esp.logic, &reading, Instant((t_ms - since) as u32), p);
        Esp { powered_at: Some(since), logic, outputs: translate(&commands, true), diag: Some(diag), stator_before: stator }
    } else {
        Esp::default()
    };
    State { t_ms, v, devices: devs, esp, engine_running: engine, stator_phase }
}

/// The shell: topology, current state, controls and firmware parameters, with ready-made queries.
pub struct Bench {
    pub topo: Topology,
    pub state: State,
    pub controls: Controls,
    pub params: Params,
    pub step_ms: u32,
}

/// A load (lamp, fan, horn, indicator) and how it is doing.
#[derive(Clone, Debug)]
pub struct Load {
    pub name: String,
    pub kind: LoadKind,
    pub current: f64,
    pub voltage: f64,
    pub on: bool,
}

impl Default for Bench {
    fn default() -> Self {
        Bench::new()
    }
}

impl Bench {
    pub fn new() -> Self {
        let topo = Topology::build();
        let state = State::initial(&topo);
        Bench { topo, state, controls: Controls::default(), params: Params::default(), step_ms: 20 }
    }

    pub fn step(&mut self) {
        self.state = step(&self.topo, &self.state, &self.controls, self.step_ms, &self.params);
        self.controls.replace_fuses = false;
    }

    /// Runs for `ms`, calling `f` after each step.
    pub fn run_with(&mut self, ms: u32, mut f: impl FnMut(&Bench)) {
        for _ in 0..ms / self.step_ms {
            self.step();
            f(self);
        }
    }

    pub fn run(&mut self, ms: u32) {
        self.run_with(ms, |_| {});
    }

    pub fn voltage(&self, net: &str) -> f64 {
        assert!(self.topo.nodes.contains_key(net), "unknown net: {net}");
        voltage(&self.state.v, self.topo.node(net))
    }

    pub fn loads(&self) -> Vec<Load> {
        self.topo
            .devices
            .iter()
            .zip(&self.state.devices)
            .filter_map(|(d, s)| match d.kind {
                Kind::Load { a, b, kind, .. } => {
                    let u = (voltage(&self.state.v, a) - voltage(&self.state.v, b)).abs();
                    let threshold = if kind == LoadKind::Gauge { 1.0 } else { 6.0 };
                    Some(Load { name: d.name.clone(), kind, current: s.current.abs(), voltage: u, on: u > threshold })
                }
                _ => None,
            })
            .collect()
    }

    /// Load by exact name (lamps and indicators use the harness names).
    pub fn load(&self, name: &str) -> Load {
        self.loads().into_iter().find(|l| l.name == name).unwrap_or_else(|| panic!("unknown load: {name}"))
    }

    pub fn is_on(&self, name: &str) -> bool {
        self.load(name).on
    }

    /// Devices with a tripped protection: (board, name).
    pub fn tripped(&self) -> Vec<(&'static str, String)> {
        self.topo
            .devices
            .iter()
            .zip(&self.state.devices)
            .filter(|(_, s)| s.tripped)
            .map(|(d, _)| (d.board, d.name.clone()))
            .collect()
    }

    pub fn current(&self, name: &str) -> f64 {
        self.topo
            .devices
            .iter()
            .zip(&self.state.devices)
            .find(|(d, _)| d.name == name)
            .map(|(_, s)| s.current)
            .unwrap_or_else(|| panic!("unknown device: {name}"))
    }

    pub fn diag(&self) -> Option<Diagnostics> {
        self.state.esp.diag
    }
}
