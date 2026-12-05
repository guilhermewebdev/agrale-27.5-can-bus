//! Tunable parameters of every context (no trimmers: they live in the firmware and, later, over Bluetooth).

use crate::values::{Duration, Resistance, Temperature, Voltage};

#[derive(Clone, Copy, Debug)]
pub struct EngineRules {
    /// No stator pulses for this long: engine stopped.
    pub stopped_after: Duration,
}

#[derive(Clone, Copy, Debug)]
pub struct CoolingRules {
    /// Fan on and off thresholds (hysteresis). The board comparator U8 also turns it on near 99 °C, as a backup.
    pub fan_on: Temperature,
    pub fan_off: Temperature,
    /// Lights the warning lamp, blinking.
    pub overheating: Temperature,
}

#[derive(Clone, Copy, Debug)]
pub struct PowerRules {
    /// Below this with the engine running, for `not_charging_after`: stator/regulator is not charging.
    pub not_charging: Voltage,
    pub not_charging_after: Duration,
    /// Above this for `overvoltage_after`: faulty regulator (warning).
    pub overvoltage: Voltage,
    pub overvoltage_after: Duration,
    /// Above this for `cutoff_after`: cut non-essential loads. Released below `overvoltage`.
    pub cutoff: Voltage,
    pub cutoff_after: Duration,
    /// Settings may be written to flash only after the battery has stayed at or above this for `write_safe_after`:
    /// a write cut short by a sagging supply (cranking, flat battery) can leave the flash corrupted.
    pub write_safe: Voltage,
    pub write_safe_after: Duration,
}

#[derive(Clone, Copy, Debug)]
pub struct FuelRules {
    /// Sender resistance with the tank empty and full (the direction depends on the installed sender).
    pub empty: Resistance,
    pub full: Resistance,
    /// Level (0–100 %) below which the reserve lamp lights, after `reserve_after` (fuel sloshes).
    pub reserve_pct: u8,
    pub reserve_after: Duration,
}

#[derive(Clone, Copy, Debug)]
pub struct PanelRules {
    /// Every lamp on when the ignition turns on (bulb check).
    pub lamp_test: Duration,
    /// Half period of the serious-warning blink.
    pub warning_blink: Duration,
    /// No oil pressure with the engine running for this long: serious warning.
    pub oil_after: Duration,
}

#[derive(Clone, Copy, Debug)]
pub struct SignalingRules {
    /// Hazard lights by a gesture on the turn switch (the bike has no hazard button). Note: Res. CONTRAN 970/2022,
    /// Annex XVII, 2.12.3 asks for a "distinct control" for the hazard lights (optional on motorcycles).
    pub hazard_gesture: bool,
    /// Alternating activations (left, right, left, right…) within `gesture_window` that toggle the hazard lights.
    pub gesture_taps: u8,
    pub gesture_window: Duration,
    /// Current sense (SETA_SENSE) below this through a whole `lamp_window` while one side flashes: a lamp is out.
    /// Two 10 W lamps per side read ~1.18 V (LTspice, official BTS7008 model, 10 kΩ RSENSE); one lamp ~0.59 V.
    /// LED lamps draw much less: lower it (or turn it off with 0) when fitting them.
    pub lamp_min: Voltage,
    pub lamp_window: Duration,
}

#[derive(Clone, Copy, Debug)]
pub struct Params {
    pub engine: EngineRules,
    pub cooling: CoolingRules,
    pub power: PowerRules,
    pub fuel: FuelRules,
    pub panel: PanelRules,
    pub signaling: SignalingRules,
}

impl Default for Params {
    fn default() -> Self {
        Params {
            engine: EngineRules { stopped_after: Duration(500) },
            cooling: CoolingRules { fan_on: Temperature(98), fan_off: Temperature(94), overheating: Temperature(110) },
            power: PowerRules {
                not_charging: Voltage(12_800),
                not_charging_after: Duration::secs(15),
                overvoltage: Voltage(15_500),
                overvoltage_after: Duration::secs(5),
                cutoff: Voltage(16_500),
                cutoff_after: Duration::secs(3),
                write_safe: Voltage(11_000),
                write_safe_after: Duration::secs(2),
            },
            fuel: FuelRules {
                empty: Resistance(10),
                full: Resistance(180),
                reserve_pct: 15,
                reserve_after: Duration::secs(10),
            },
            panel: PanelRules { lamp_test: Duration::secs(2), warning_blink: Duration(500), oil_after: Duration::secs(3) },
            signaling: SignalingRules {
                hazard_gesture: true,
                gesture_taps: 4,
                gesture_window: Duration::secs(3),
                lamp_min: Voltage(850),
                lamp_window: Duration(1_000),
            },
        }
    }
}
