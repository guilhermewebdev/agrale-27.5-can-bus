//! Power: battery voltage with and without the engine running -> charging, faulty regulator and overvoltage cutoff.

use crate::debounce::Debounce;
use crate::params::PowerRules;
use crate::values::{Instant, Voltage};

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct PowerState {
    pub not_charging: bool,
    pub overvoltage: bool,
    /// Strong, lasting overvoltage: cut non-essential loads.
    pub cutoff: bool,
    /// Battery steady enough to write settings to flash.
    pub write_safe: bool,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Battery {
    not_charging: Debounce,
    overvoltage: Debounce,
    cutoff_debounce: Debounce,
    cutoff: bool,
    write_safe: Debounce,
}

impl Battery {
    #[must_use]
    pub fn with(self, v: Voltage, running: bool, now: Instant, r: &PowerRules) -> (Self, PowerState) {
        let (nc, not_charging) = self.not_charging.with(running && v < r.not_charging, now, r.not_charging_after);
        let (ov, overvoltage) = self.overvoltage.with(v > r.overvoltage, now, r.overvoltage_after);
        let (cd, cut_now) = self.cutoff_debounce.with(v > r.cutoff, now, r.cutoff_after);
        // latches and only releases when the voltage is back to normal
        let cutoff = cut_now || (self.cutoff && v >= r.overvoltage);
        let (ws, write_safe) = self.write_safe.with(v >= r.write_safe, now, r.write_safe_after);
        let b = Battery { not_charging: nc, overvoltage: ov, cutoff_debounce: cd, cutoff, write_safe: ws };
        (b, PowerState { not_charging, overvoltage, cutoff, write_safe })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::params::Params;

    /// Applies a sequence of (mV, running, instant) and returns the states.
    fn run(steps: &[(u32, bool, u32)]) -> std::vec::Vec<PowerState> {
        let r = Params::default().power;
        steps
            .iter()
            .scan(Battery::default(), |b, &(mv, running, t)| {
                let (nb, s) = b.with(Voltage(mv), running, Instant(t), &r);
                *b = nb;
                Some(s)
            })
            .collect()
    }

    #[test]
    fn not_charging_only_while_running_and_after_wait() {
        let s = run(&[(12_300, false, 0), (12_300, false, 60_000), (12_300, true, 61_000), (12_300, true, 76_000),
                      (14_200, true, 77_000)]);
        let flags: std::vec::Vec<bool> = s.iter().map(|s| s.not_charging).collect();
        assert_eq!(flags, [false, false, false, true, false]);
    }

    #[test]
    fn overvoltage_cutoff_latches_until_voltage_drops() {
        let s = run(&[(17_000, true, 0), (17_000, true, 2_999), (17_000, true, 3_000), (16_000, true, 4_000),
                      (14_400, true, 5_000)]);
        let flags: std::vec::Vec<bool> = s.iter().map(|s| s.cutoff).collect();
        assert_eq!(flags, [false, false, true, true, false]);
    }

    #[test]
    fn flash_writes_wait_for_a_steady_battery_and_stop_on_a_sag() {
        let s = run(&[(12_600, false, 0), (12_600, false, 1_999), (12_600, false, 2_000), (9_500, false, 2_100),
                      (12_600, false, 2_200), (12_600, false, 4_200)]);
        let flags: std::vec::Vec<bool> = s.iter().map(|s| s.write_safe).collect();
        assert_eq!(flags, [false, false, true, false, false, true]);
    }

    #[test]
    fn short_spike_does_not_cut() {
        let s = run(&[(20_000, true, 0), (14_000, true, 1_000), (20_000, true, 2_000), (20_000, true, 4_000)]);
        assert!(s.iter().all(|s| !s.cutoff));
    }
}
