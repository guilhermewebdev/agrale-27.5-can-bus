//! Topology: every netlist component becomes a device with an electrical model. Built once and immutable.

use crate::circuit::Node;
use crate::netlist::{Component, COMPONENTS, ESP32_GPIO};
use std::collections::HashMap;

/// Switches and sensors driven by the [`crate::Controls`].
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Command {
    Ignition,
    /// Second pole of the ignition button (normally closed): grounds the CDI kill line with the ignition off.
    IgnitionNc,
    Horn,
    FrontBrake,
    RearBrake,
    KillSwitch,
    /// Oil pressure switch (closed = no pressure).
    Oil,
    HighBeam,
    LowBeam,
    LeftTurn,
    RightTurn,
    /// Gear sensor: closes the pin of the gear (0 = neutral) to ground.
    Gear(u8),
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum LoadKind {
    Lamp,
    Indicator,
    Fan,
    Horn,
    Gauge,
}

/// Switch current limits. PROVISIONAL: check each part's datasheet (item 1 of the protection coordination plan
/// in PROTECOES.md). Selectivity between switches in series depends only on these.
pub const LIMIT_BTS7008_A: f64 = 69.0;
pub const LIMIT_BTS7004_A: f64 = 100.0;
pub const LIMIT_BTG7007_A: f64 = 50.0;

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Protection {
    /// PROFET+2: limits current on a short, shuts down on temperature within a few ms and restarts by itself
    /// after cooling.
    Thermal,
    /// PROFET Wire Guard: I²t curve from the rated current plus shutdown at the overcurrent limit; stays off until
    /// IN is low for 100 ms.
    WireGuard { rated_a: f64 },
}

#[derive(Clone, Debug, PartialEq)]
pub enum Kind {
    Resistor { a: Node, b: Node, r: f64 },
    Load { a: Node, b: Node, r: f64, kind: LoadKind },
    Fuse { a: Node, b: Node, r: f64, rated_a: f64, ptc: bool },
    Diode { a: Node, k: Node, vf: f64 },
    Nmos { g: Node, s: Node, d: Node, ron: f64 },
    Pmos { g: Node, s: Node, d: Node, ron: f64 },
    /// `sense`: IS pin (current mirror: load current / K_ILIS into the sense resistor), when used.
    Profet { vs: Node, out: Node, inp: Node, gnd: Node, sense: Node, ron: f64, limit_a: f64, protection: Protection },
    Regulator { input: Node, output: Node, v: f64, min_input: f64 },
    /// 555 astable. `reset`: stopped (output low, capacitor discharged) while below ~1.1 V; released, it starts high.
    /// `speed`: gate of the MOSFET that keeps the slow capacitor in (low = fast times). `cmos`: rail-to-rail output.
    Ne555 { vcc: Node, out: Node, reset: Node, speed: Node, high_ms: f64, low_ms: f64, fast_high_ms: f64, fast_low_ms: f64, cmos: bool },
    Comparator { plus: Node, minus: Node, out: Node, vcc: Node },
    /// Voltage supervisor with an open-drain, active-low reset (MCP120): pulls `reset` low while `vdd` < `threshold`.
    Supervisor { vdd: Node, reset: Node, threshold: f64 },
    OpAmp { plus: Node, minus: Node, out: Node, vdd: Node },
    ShiftRegister { vcc: Node, outputs: [Node; 8], byte: usize },
    Switch { a: Node, b: Node, command: Command },
    Ntc { a: Node, b: Node },
    FuelSender { a: Node, b: Node },
    Battery { p: Node, m: Node },
    Charger { p: Node, m: Node },
    Stator { phase: Node },
    /// CDI kill input: pulled up internally; grounded = the engine does not run.
    Cdi { kill: Node },
}

#[derive(Clone, Debug)]
pub struct Device {
    pub reference: &'static str,
    pub board: &'static str,
    pub name: String,
    pub kind: Kind,
}

/// The ESP32: GPIO -> node.
#[derive(Clone, Debug, Default)]
pub struct Esp32 {
    pub vcc: Node,
    /// Chip enable: the chip runs only while EN is high.
    pub en: Node,
    pub gpio: HashMap<&'static str, Node>,
}

#[derive(Debug)]
pub struct Topology {
    pub devices: Vec<Device>,
    /// Net -> node (every net, including nets merged by shorts).
    pub nodes: HashMap<String, Node>,
    pub n: usize,
    pub esp32: Esp32,
    /// Components without a model (not electrical or out of scope: CDI internals, coils, spark plug, alarm…).
    pub unmodeled: Vec<String>,
}

fn root(parent: &mut HashMap<String, String>, x: &str) -> String {
    let p = parent.get(x).cloned().unwrap_or_else(|| x.to_string());
    if p == x {
        return p;
    }
    let r = root(parent, &p);
    parent.insert(x.to_string(), r.clone());
    r
}

/// Negligible-resistance links (ferrite bead, supply inductor, 0 Ω, ground tie) become one node.
fn is_short(c: &Component) -> bool {
    match c.lib {
        "Device:FerriteBead" => true,
        "Device:L" => c.board != "harness",
        "Device:R" => c.extra("ohms") == Some(0.0),
        l => l.ends_with("NetTie_2"),
    }
}

fn lamp_watts(value: &str) -> f64 {
    let v = value.to_lowercase();
    if v.starts_with("ind.") {
        1.7
    } else if v.contains("farol") {
        35.0
    } else if v.contains("seta") {
        10.0
    } else if v.contains("freio") {
        21.0
    } else {
        5.0 // position, tail and plate lamps
    }
}

impl Topology {
    pub fn build() -> Self {
        // nodes: nets joined by shorts become one; GND is the reference
        let mut parent: HashMap<String, String> = HashMap::new();
        for c in COMPONENTS.iter().filter(|c| is_short(c)) {
            let nets: Vec<&str> = c.pins.iter().filter_map(|(_, r)| *r).collect();
            for w in nets.windows(2) {
                let (a, b) = (root(&mut parent, w[0]), root(&mut parent, w[1]));
                if a != b {
                    // GND always stays the root
                    if b == "GND" { parent.insert(a, b) } else { parent.insert(b, a) };
                }
            }
        }
        let mut nodes: HashMap<String, Node> = HashMap::new();
        let mut index: HashMap<String, usize> = HashMap::new();
        let all = COMPONENTS.iter().flat_map(|c| c.pins.iter().filter_map(|(_, r)| *r));
        for net in all.chain(ESP32_GPIO.iter().map(|(_, r)| *r)) {
            let k = root(&mut parent, net);
            let node = if k == "GND" {
                None
            } else {
                let n = index.len();
                Some(*index.entry(k).or_insert(n))
            };
            nodes.insert(net.to_string(), node);
        }
        let mut t = Topology { devices: vec![], n: index.len(), nodes, esp32: Esp32::default(), unmodeled: vec![] };
        let nodes = t.nodes.clone();
        for c in COMPONENTS {
            if !is_short(c) {
                t.model(&nodes, c);
            }
        }
        t.esp32.vcc = t.node("rear.+3V3");
        t.esp32.en = t.node("rear.ESP_EN");
        t.esp32.gpio = ESP32_GPIO.iter().map(|(g, r)| (*g, t.node(r))).collect();
        t
    }

    /// Node of a net (GND = None). Unknown net: GND (should not happen; the tests check it).
    pub fn node(&self, net: &str) -> Node {
        self.nodes.get(net).copied().flatten()
    }

    fn add(&mut self, c: &Component, name: impl Into<String>, kind: Kind) {
        self.devices.push(Device { reference: c.reference, board: c.board, name: name.into(), kind });
    }

    fn model(&mut self, nodes: &HashMap<String, Node>, c: &Component) {
        // a pin without a net is unconnected: the whole branch is left out
        let p = |n: &str| c.pin(n).map(|r| nodes.get(r).copied().flatten());
        let lib = c.lib;
        let in_box = c.board != "harness";
        let fet_ron = |l: &str| if l.contains("AO3400") { 0.04 } else if l.contains("DMP3099") { 0.1 } else { 2.0 };
        match lib {
            "Device:R" | "Device:Thermistor_NTC" if in_box => {
                if let (Some(a), Some(b)) = (p("1"), p("2")) {
                    self.add(c, c.reference, Kind::Resistor { a, b, r: c.extra("ohms").unwrap_or(10e3) });
                }
            }
            "Agrale:YC164" => {
                // 4-resistor array: pin k to pin 9 − k
                for k in 1..=4 {
                    if let (Some(a), Some(b)) = (p(&k.to_string()), p(&(9 - k).to_string())) {
                        self.add(c, format!("{}.{k}", c.reference), Kind::Resistor { a, b, r: 10e3 });
                    }
                }
            }
            "Device:Polyfuse" if in_box => {
                if let (Some(a), Some(b)) = (p("1"), p("2")) {
                    let (r, rated_a) = (c.extra("ohms").unwrap_or(1.0), c.extra("hold_a").unwrap_or(0.5));
                    self.add(c, c.reference, Kind::Fuse { a, b, r, rated_a, ptc: true });
                }
            }
            "Device:D" | "Device:D_Schottky" | "Device:LED" if in_box => {
                if let (Some(k), Some(a)) = (p("1"), p("2")) {
                    let vf = match lib { "Device:D_Schottky" => 0.35, "Device:LED" => 2.0, _ => 0.75 };
                    self.add(c, c.reference, Kind::Diode { a, k, vf });
                }
            }
            l if l.starts_with("Transistor_FET:") => {
                if let (Some(g), Some(s), Some(d)) = (p("1"), p("2"), p("3")) {
                    let ron = fet_ron(l);
                    let kind = if l.contains("DMP3099") { Kind::Pmos { g, s, d, ron } } else { Kind::Nmos { g, s, d, ron } };
                    self.add(c, c.reference, kind);
                }
            }
            "Agrale:2N7002BKS" => {
                // SOT-363 dual: 1 S1, 2 G1, 6 D1; 4 S2, 5 G2, 3 D2
                for (k, (gp, sp, dp)) in [("2", "1", "6"), ("5", "4", "3")].iter().enumerate() {
                    if let (Some(g), Some(s), Some(d)) = (p(gp), p(sp), p(dp)) {
                        self.add(c, format!("{}.{}", c.reference, k + 1), Kind::Nmos { g, s, d, ron: 2.0 });
                    }
                }
            }
            l if l.starts_with("Agrale:BTS700") || l.starts_with("Agrale:BTG7007") => {
                if let (Some(vs), Some(out), Some(inp), Some(gnd)) = (p("15"), p("8"), p("2"), p("1")) {
                    let (ron, limit_a, protection) = if l.contains("BTG7007") {
                        (0.007, LIMIT_BTG7007_A, Protection::WireGuard { rated_a: c.extra("rated_a").unwrap_or(7.0) })
                    } else if l.contains("BTS7004") {
                        (0.004, LIMIT_BTS7004_A, Protection::Thermal)
                    } else {
                        (0.008, LIMIT_BTS7008_A, Protection::Thermal)
                    };
                    let sense = p("4").flatten();
                    self.add(c, c.reference, Kind::Profet { vs, out, inp, gnd, sense, ron, limit_a, protection });
                    // body diode: current from the output back to the supply
                    self.add(c, format!("{} (body diode)", c.reference), Kind::Diode { a: out, k: vs, vf: 0.7 });
                }
            }
            "Regulator_Switching:LMR16006YQ5" => {
                if let (Some(input), Some(output)) = (p("5"), p("3")) {
                    self.add(c, c.reference, Kind::Regulator { input, output, v: 5.0, min_input: 6.0 });
                }
            }
            "Regulator_Linear:AP2112K-3.3" => {
                if let (Some(input), Some(output)) = (p("1"), p("5")) {
                    self.add(c, c.reference, Kind::Regulator { input, output, v: 3.3, min_input: 3.6 });
                }
            }
            "Timer:NE555D" | "Timer:TLC555xD" => {
                if let (Some(vcc), Some(out)) = (p("8"), p("3")) {
                    let (high_ms, low_ms) = (c.extra("high_ms").unwrap_or(330.0), c.extra("low_ms").unwrap_or(330.0));
                    let (fast_high_ms, fast_low_ms) = (c.extra("fast_high_ms").unwrap_or(high_ms), c.extra("fast_low_ms").unwrap_or(low_ms));
                    // RESET tied to VCC (or missing) never stops it; no speed MOSFET: always the normal times
                    let reset = p("4").unwrap_or(vcc);
                    let speed = p("speed").unwrap_or(vcc);
                    self.add(c, c.reference, Kind::Ne555 { vcc, out, reset, speed, high_ms, low_ms, fast_high_ms, fast_low_ms,
                                                           cmos: lib == "Timer:TLC555xD" });
                }
            }
            "Comparator:LMV331" => {
                if let (Some(plus), Some(minus), Some(out), Some(vcc)) = (p("1"), p("3"), p("4"), p("5")) {
                    self.add(c, c.reference, Kind::Comparator { plus, minus, out, vcc });
                }
            }
            "Power_Supervisor:MCP120-xxxxTT" => {
                if let (Some(reset), Some(vdd)) = (p("1"), p("2")) {
                    // trip voltage from the part number suffix: MCP120-315 -> 3.15 V nominal (3.08 V typical)
                    let threshold = if c.value.ends_with("315") { 3.08 } else { 2.93 };
                    self.add(c, c.reference, Kind::Supervisor { vdd, reset, threshold });
                }
            }
            "Amplifier_Operational:MCP6001-OT" => {
                if let (Some(out), Some(plus), Some(minus), Some(vdd)) = (p("1"), p("3"), p("4"), p("5")) {
                    self.add(c, c.reference, Kind::OpAmp { plus, minus, out, vdd });
                }
            }
            "74xx:74HC595" => {
                let q = ["15", "1", "2", "3", "4", "5", "6", "7"].map(|n| p(n).flatten());
                // the first chip in the chain (data straight from the ESP32) receives the last byte sent
                let byte = if c.pin("14") == Some("rear.SR_DADOS") { 1 } else { 0 };
                if let Some(vcc) = p("16") {
                    self.add(c, c.reference, Kind::ShiftRegister { vcc, outputs: q, byte });
                }
            }
            "RF_Module:ESP32-S3-WROOM-1" => {} // modeled separately (Esp32)
            _ if !in_box => self.model_harness(nodes, c),
            "Device:L" => {}
            _ => self.unmodeled.push(format!("{}:{} {}", c.board, c.reference, c.lib)),
        }
    }

    fn model_harness(&mut self, nodes: &HashMap<String, Node>, c: &Component) {
        let p = |n: &str| c.pin(n).map(|r| nodes.get(r).copied().flatten());
        let v = c.value;
        let load = |t: &mut Self, r: f64, kind: LoadKind| {
            if let (Some(a), Some(b)) = (p("1"), p("2")) {
                t.add(c, v, Kind::Load { a, b, r, kind });
            }
        };
        let switch = |t: &mut Self, a: &str, b: &str, command: Command| {
            if let (Some(x), Some(y)) = (p(a), p(b)) {
                t.add(c, format!("{v} ({command:?})"), Kind::Switch { a: x, b: y, command });
            }
        };
        let two = || match (p("1"), p("2")) {
            (Some(a), Some(b)) => Some((a, b)),
            _ => None,
        };
        match (c.lib, v) {
            ("Device:Lamp", _) => {
                let kind = if v.starts_with("Ind.") { LoadKind::Indicator } else { LoadKind::Lamp };
                load(self, 12.8 * 12.8 / lamp_watts(v), kind);
            }
            ("Device:LED", _) => load(self, 600.0, LoadKind::Indicator),
            ("Device:Buzzer", _) => load(self, 3.3, LoadKind::Horn),
            ("Device:Fan", _) | ("Motor:Fan", _) => load(self, 12.8 * 12.8 / 35.0, LoadKind::Fan),
            ("Device:Battery", _) => {
                if let Some((p, m)) = two() {
                    self.add(c, v, Kind::Battery { p, m });
                }
            }
            ("Device:Fuse", _) => {
                if let Some((a, b)) = two() {
                    let rated_a = v.rsplit(' ').next().and_then(|s| s.trim_end_matches('A').parse().ok()).unwrap_or(25.0);
                    self.add(c, v, Kind::Fuse { a, b, r: 0.003, rated_a, ptc: false });
                }
            }
            ("Device:Thermistor_NTC", _) => {
                if let Some((a, b)) = two() {
                    self.add(c, v, Kind::Ntc { a, b });
                }
            }
            ("Device:R_Variable", _) => {
                if let Some((a, b)) = two() {
                    self.add(c, v, Kind::FuelSender { a, b });
                }
            }
            ("Device:R", _) => {
                if let Some((a, b)) = two() {
                    self.add(c, v, Kind::Resistor { a, b, r: 10e3 });
                }
            }
            (_, "Botão da buzina") => switch(self, "1", "2", Command::Horn),
            (_, "Interruptor do freio dianteiro") => switch(self, "1", "2", Command::FrontBrake),
            (_, "Interruptor do freio traseiro") => switch(self, "1", "2", Command::RearBrake),
            (_, "Corta-corrente") => switch(self, "1", "2", Command::KillSwitch),
            (_, "Sensor do óleo") => switch(self, "1", "2", Command::Oil),
            (_, x) if x.starts_with("Polo 1") => switch(self, "1", "2", Command::Ignition),
            (_, x) if x.starts_with("Polo 2") => switch(self, "1", "2", Command::IgnitionNc),
            (_, "Seletor de farol") => {
                switch(self, "1", "2", Command::HighBeam);
                switch(self, "1", "3", Command::LowBeam);
            }
            (_, "Comando de seta") => {
                switch(self, "1", "2", Command::LeftTurn);
                switch(self, "1", "3", Command::RightTurn);
            }
            (_, "Sensor de marcha") => {
                for g in 0..7u8 {
                    switch(self, &(g + 1).to_string(), "8", Command::Gear(g));
                }
            }
            (_, "Mostrador de marcha") => {
                // one LED with resistor per gear, from +12 V to the gear pin (lit when the sensor grounds it)
                for (k, gear) in ["N", "1ª", "2ª", "3ª", "4ª", "5ª", "6ª"].iter().enumerate() {
                    if let (Some(a), Some(b)) = (p("1"), p(&(k + 3).to_string())) {
                        let name = format!("Mostrador de marcha {gear}");
                        self.add(c, name, Kind::Load { a, b, r: 1e3, kind: LoadKind::Indicator });
                    }
                }
            }
            (_, "Mostrador de combustível") => {
                if let Some((a, b)) = two() {
                    self.add(c, v, Kind::Load { a, b, r: 120.0, kind: LoadKind::Gauge });
                }
            }
            (_, "Regulador/retificador") => {
                if let (Some(pp), Some(m)) = (p("3"), p("2")) {
                    self.add(c, v, Kind::Charger { p: pp, m });
                }
            }
            (_, "Estator") => {
                if let Some(phase) = p("2") {
                    self.add(c, v, Kind::Stator { phase });
                }
            }
            (_, "CDI") => {
                if let Some(kill) = p("3") {
                    self.add(c, v, Kind::Cdi { kill });
                }
            }
            _ => self.unmodeled.push(format!("harness:{} {} ({})", c.reference, c.lib, v)),
        }
    }
}
