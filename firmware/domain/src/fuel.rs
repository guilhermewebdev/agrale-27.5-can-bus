//! Fuel: sender resistance -> level (0–100 %) and reserve.

use crate::debounce::Debounce;
use crate::params::FuelRules;
use crate::values::{Instant, Resistance};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct FuelState {
    pub level_pct: u8,
    pub reserve: bool,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Tank {
    enter: Debounce,
    leave: Debounce,
    reserve: bool,
}

/// Level in % from the resistance, interpolating between empty and full (works with either sender direction).
pub fn level_pct(sender: Resistance, r: &FuelRules) -> u8 {
    let (e, f, x) = (r.empty.0 as i64, r.full.0 as i64, sender.0 as i64);
    if e == f {
        return 0;
    }
    ((x - e) * 100 / (f - e)).clamp(0, 100) as u8
}

impl Tank {
    #[must_use]
    pub fn with(self, sender: Resistance, now: Instant, r: &FuelRules) -> (Self, FuelState) {
        let level = level_pct(sender, r);
        let low = level < r.reserve_pct;
        let (enter, entered) = self.enter.with(low, now, r.reserve_after);
        let (leave, left) = self.leave.with(!low, now, r.reserve_after);
        let reserve = entered || (self.reserve && !left);
        (Tank { enter, leave, reserve }, FuelState { level_pct: level, reserve })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::params::Params;

    #[test]
    fn level_with_either_sender_direction() {
        let r = Params::default().fuel;
        assert_eq!(level_pct(Resistance(10), &r), 0);
        assert_eq!(level_pct(Resistance(95), &r), 50);
        assert_eq!(level_pct(Resistance(500), &r), 100);
        let inverted = FuelRules { empty: Resistance(180), full: Resistance(10), ..r };
        assert_eq!(level_pct(Resistance(10), &inverted), 100);
        assert_eq!(level_pct(Resistance(180), &inverted), 0);
    }

    #[test]
    fn reserve_ignores_short_sloshing() {
        let r = Params::default().fuel; // reserve_after 10 s
        let (low, mid) = (Resistance(20), Resistance(100));
        let steps = [(low, 0, false), (mid, 5_000, false), (low, 6_000, false), (low, 16_000, true),
                     (mid, 20_000, true), (mid, 30_000, false)];
        steps.iter().fold(Tank::default(), |t, &(s, ms, expected)| {
            let (t, f) = t.with(s, Instant(ms), &r);
            assert_eq!(f.reserve, expected, "t={ms}");
            t
        });
    }
}
