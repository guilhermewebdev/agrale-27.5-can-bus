//! What a person does on the bike, and the faults that can be injected on the bench.

#[derive(Clone, Copy, Debug, PartialEq, Eq, Default)]
pub enum Turn {
    #[default]
    Off,
    Left,
    Right,
}

/// Regulator/rectifier with the engine running.
#[derive(Clone, Copy, Debug, PartialEq, Eq, Default)]
pub enum Regulator {
    #[default]
    Normal,
    /// Not charging (burnt stator or regulator).
    NotCharging,
    /// Shorted regulator: the battery climbs to ~17.5 V.
    Shorted,
}

#[derive(Clone, Debug, PartialEq)]
pub struct Controls {
    /// Battery open-circuit voltage.
    pub battery_v: f64,
    pub ignition: bool,
    /// Wanting the engine on (started); it only runs if the CDI is not killed.
    pub engine: bool,
    pub rpm: f64,
    pub regulator: Regulator,
    pub high_beam: bool,
    pub turn: Turn,
    pub horn: bool,
    pub front_brake: bool,
    pub rear_brake: bool,
    /// Right handlebar kill switch in the off position.
    pub kill_switch: bool,
    /// 0 = neutral, 1–6 = gear.
    pub gear: u8,
    /// No oil pressure even with the engine running.
    pub oil_failure: bool,
    pub temperature_c: f64,
    /// Temperature sensor wire loose.
    pub temp_sensor_loose: bool,
    /// Fuel sender resistance (Ω).
    pub fuel_ohms: f64,
    /// Harness nets shorted to ground.
    pub shorts: Vec<String>,
    /// Burnt lamps (by name): open filament.
    pub burnt: Vec<String>,
    /// Replace blown fuses this step (the 25 A main fuse never resets by itself).
    pub replace_fuses: bool,
}

impl Default for Controls {
    /// Bike parked, key off, in neutral, cold engine, half tank.
    fn default() -> Self {
        Controls {
            battery_v: 12.7,
            ignition: false,
            engine: false,
            rpm: 0.0,
            regulator: Regulator::Normal,
            high_beam: false,
            turn: Turn::Off,
            horn: false,
            front_brake: false,
            rear_brake: false,
            kill_switch: false,
            gear: 0,
            oil_failure: false,
            temperature_c: 25.0,
            temp_sensor_loose: false,
            fuel_ohms: 100.0,
            shorts: Vec::new(),
            burnt: Vec::new(),
            replace_fuses: false,
        }
    }
}
