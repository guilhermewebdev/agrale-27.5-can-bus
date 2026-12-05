//! Signaling. The four turn signals flash in hardware (TLC555 of the rear box, same instant, first flash immediate,
//! works with the ESP32 off); the firmware only adds:
//! - hazard lights, toggled by a gesture on the turn switch (left, right, left, right within a few seconds);
//! - the fast flash when a turn lamp is out: each switch feeds the front and rear lamp of one side, so one burnt
//!   lamp halves the sensed current. Res. CONTRAN 970/2022, Annex XVII, 2.3.10: the dashboard indicator must go out,
//!   stay lit or "change its frequency notably" on a lamp failure; 2.3.11 lets the other lamps flash at another rate.
//!
//! Brake light from the front lever (the rear pedal switches the lamp directly); horn from the button.

use crate::params::SignalingRules;
use crate::values::{Instant, Voltage};

/// Requests from the handlebar switches (read through the front box).
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Requests {
    /// Turn switch position (the hardware flashes the lamps by itself).
    pub left_turn: bool,
    pub right_turn: bool,
    /// Front brake lever (the rear pedal switches the lamp directly, without electronics).
    pub front_brake: bool,
    pub horn: bool,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Signals {
    /// Side requested (switch or hazard); for the display only, the hardware does the flashing.
    pub left_turn: bool,
    pub right_turn: bool,
    /// Hazard lights: the ESP32 forces both sides through the same flasher (GPIO11).
    pub hazard: bool,
    /// A turn lamp is out: the flasher runs at double rate (GPIO12 low).
    pub fast_flash: bool,
    pub brake: bool,
    pub horn: bool,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
enum Side {
    #[default]
    None,
    Left,
    Right,
}

/// Turn signal context between cycles.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Turns {
    hazard: bool,
    /// Side the switch was at in the previous cycle.
    side: Side,
    /// Gesture in progress: last side activated, how many alternating activations and when the first one came.
    last_tap: Side,
    taps: u8,
    first_tap: Option<Instant>,
    /// Lamp check window: highest current sense seen while one side flashes.
    window_start: Option<Instant>,
    peak: Voltage,
    lamp_out: bool,
}

impl Turns {
    /// `sense`: voltage on the shared IS resistor of the two turn switches (SETA_SENSE).
    #[must_use]
    pub fn with(self, r: Requests, sense: Voltage, now: Instant, p: &SignalingRules) -> (Turns, bool, bool) {
        let mut t = self;
        let side = match (r.left_turn, r.right_turn) {
            (true, false) => Side::Left,
            (false, true) => Side::Right,
            _ => Side::None,
        };
        // gesture: count activations of alternating sides; enough of them inside the window toggles the hazard lights
        if side != Side::None && side != self.side {
            let fresh = t.first_tap.map_or(true, |f| now.since(f) > p.gesture_window);
            if fresh || side == t.last_tap {
                t.taps = 1;
                t.first_tap = Some(now);
            } else {
                t.taps += 1;
            }
            t.last_tap = side;
            if p.hazard_gesture && t.taps >= p.gesture_taps {
                t.hazard = !t.hazard;
                t.taps = 0;
                t.first_tap = None;
                t.last_tap = Side::None;
            }
        }
        t.side = side;
        // lamp check: only while exactly one side flashes (with the hazard on both sides add up on the same resistor)
        if side != Side::None && !t.hazard {
            let start = *t.window_start.get_or_insert(now);
            t.peak = t.peak.max(sense);
            if now.since(start) >= p.lamp_window {
                t.lamp_out = t.peak < p.lamp_min;
                t.window_start = Some(now);
                t.peak = Voltage(0);
            }
        } else {
            t.window_start = None;
            t.peak = Voltage(0);
        }
        (t, t.hazard, t.lamp_out)
    }
}

/// `cutoff`: confirmed overvoltage; turn signals and brake are safety items and stay, the horn stops.
pub fn signals(r: Requests, hazard: bool, lamp_out: bool, cutoff: bool) -> Signals {
    Signals {
        left_turn: r.left_turn || hazard,
        right_turn: r.right_turn || hazard,
        hazard,
        fast_flash: lamp_out,
        brake: r.front_brake,
        horn: r.horn && !cutoff,
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::params::Params;

    fn p() -> SignalingRules {
        Params::default().signaling
    }

    /// Runs the switch through `seq` (side, ms held), 50 ms cycles, with `sense` on the IS resistor.
    fn run(mut t: Turns, seq: &[(Requests, u32)], sense: Voltage, now: &mut u32) -> Turns {
        for &(r, ms) in seq {
            for _ in 0..ms / 50 {
                t = t.with(r, sense, Instant(*now), &p()).0;
                *now += 50;
            }
        }
        t
    }

    const L: Requests = Requests { left_turn: true, right_turn: false, front_brake: false, horn: false };
    const R: Requests = Requests { left_turn: false, right_turn: true, front_brake: false, horn: false };
    const OFF: Requests = Requests { left_turn: false, right_turn: false, front_brake: false, horn: false };
    const OK: Voltage = Voltage(1_180);

    #[test]
    fn cutoff_only_removes_the_horn() {
        let r = Requests { left_turn: true, right_turn: false, front_brake: true, horn: true };
        let s = signals(r, false, false, true);
        assert!(s.left_turn && s.brake && !s.horn);
        assert!(signals(r, false, false, false).horn);
    }

    #[test]
    fn left_right_left_right_toggles_the_hazard_lights() {
        let mut now = 0;
        let gesture = [(L, 300), (OFF, 100), (R, 300), (OFF, 100), (L, 300), (OFF, 100), (R, 300), (OFF, 200)];
        let t = run(Turns::default(), &gesture, OK, &mut now);
        assert!(t.hazard, "gesture turns the hazard lights on");
        assert!(signals(OFF, t.hazard, false, false).left_turn && signals(OFF, t.hazard, false, false).right_turn);
        let t = run(t, &gesture, OK, &mut now);
        assert!(!t.hazard, "the same gesture turns them off");
    }

    #[test]
    fn normal_turning_does_not_trigger_the_hazard_lights() {
        let mut now = 0;
        // left for a while, then right for a while: a normal ride
        let t = run(Turns::default(), &[(L, 4_000), (OFF, 2_000), (R, 4_000), (OFF, 2_000), (L, 3_000)], OK, &mut now);
        assert!(!t.hazard);
        // a slow gesture (beyond the window) does not count either
        let t = run(t, &[(OFF, 500), (L, 1_500), (R, 1_500), (L, 1_500), (R, 1_500)], OK, &mut now);
        assert!(!t.hazard);
    }

    #[test]
    fn a_burnt_lamp_turns_the_fast_flash_on_and_a_good_one_off() {
        let mut now = 0;
        let t = run(Turns::default(), &[(L, 2_000)], Voltage(590), &mut now);
        assert!(t.lamp_out, "half the current: one of the two lamps of the side is out");
        let t = run(t, &[(OFF, 1_000), (L, 2_000)], OK, &mut now);
        assert!(!t.lamp_out, "lamp replaced: back to the normal rate");
    }

    #[test]
    fn lamp_check_waits_for_a_whole_flash_and_skips_the_hazard_lights() {
        let mut now = 0;
        // the IS reads 0 in the dark half of the flash: one window covers at least one lit half
        let mut t = Turns::default();
        for k in 0..60u32 {
            let lit = (k * 50) % 660 < 330;
            t = t.with(L, if lit { OK } else { Voltage(0) }, Instant(now), &p()).0;
            now += 50;
        }
        assert!(!t.lamp_out);
        let t = Turns { hazard: true, ..Turns::default() };
        let t = run(t, &[(OFF, 3_000)], Voltage(0), &mut now);
        assert!(!t.lamp_out);
    }
}
