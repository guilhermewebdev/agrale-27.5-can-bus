//! Commands -> output pins and the 74HC595 chain bytes.

use application::cycle::Commands;

/// ESP32 output pin states and shift register bytes.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct BoardOutputs {
    /// GPIO11: hazard lights (forces both turn sides through the hardware flasher); GPIO12: flasher at the normal
    /// rate (low = double rate, a turn lamp is out; pulled up when the ESP32 is off). GPIO13: brake; GPIO14: fan.
    /// The turn signals themselves flash in hardware (TLC555), not here.
    pub gpio_hazard: bool,
    pub gpio_flash_normal: bool,
    pub gpio_brake: bool,
    pub gpio_fan: bool,
    /// Send order: `[U13, U12]` (the first byte sent ends up in U13). Bit 0 = QA … bit 7 = QH.
    /// U12: ESC0..ESC7, turns on one ladder step transistor (shorts that step and everything below).
    /// U13: QA horn, QB oil, QC neutral, QD warning, QE reserve.
    pub shift_bytes: [u8; 2],
}

/// Fuel gauge ladder steps: 0 = 0 Ω … 8 = no transistor on (maximum resistance, ~190 Ω).
pub const STEPS: u8 = 8;

/// Level (%) -> step. `full_is_high`: the dashboard gauge reads full with high resistance.
pub fn step(level_pct: u8, full_is_high: bool) -> u8 {
    let s = ((level_pct.min(100) as u16 * STEPS as u16 + 50) / 100) as u8;
    if full_is_high { s } else { STEPS - s }
}

pub fn translate(c: &Commands, full_is_high: bool) -> BoardOutputs {
    let s = step(c.fuel_level_pct, full_is_high);
    let ladder = if s < STEPS { 1u8 << s } else { 0 };
    let l = &c.lamps;
    let panel = c.signals.horn as u8
        | (l.oil as u8) << 1
        | (l.neutral as u8) << 2
        | (l.warning as u8) << 3
        | (l.reserve as u8) << 4;
    BoardOutputs {
        gpio_hazard: c.signals.hazard,
        gpio_flash_normal: !c.signals.fast_flash,
        gpio_brake: c.signals.brake,
        gpio_fan: c.fan,
        shift_bytes: [panel, ladder],
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use domain::panel::Lamps;
    use domain::signaling::Signals;

    #[test]
    fn panel_and_ladder_bits() {
        let c = Commands {
            signals: Signals { horn: true, ..Default::default() },
            lamps: Lamps { warning: true, reserve: true, ..Default::default() },
            fuel_level_pct: 50,
            ..Default::default()
        };
        assert_eq!(translate(&c, true).shift_bytes, [0b1_1001, 1 << 4]);
    }

    #[test]
    fn step_at_ends_and_inverted() {
        assert_eq!(step(0, true), 0);
        assert_eq!(step(100, true), 8);
        assert_eq!(step(100, false), 0);
        assert_eq!(translate(&Commands { fuel_level_pct: 100, ..Default::default() }, true).shift_bytes[1], 0);
    }
}
