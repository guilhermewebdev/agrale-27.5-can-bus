//! Dashboard: oil, neutral, warning and reserve lamps.

use crate::debounce::Debounce;
use crate::params::PanelRules;
use crate::values::{Duration, Instant};

/// Reasons for the warning lamp (also diagnostics, e.g. over Bluetooth in the future).
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Warnings {
    pub temp_sensor_open: bool,
    pub overheating: bool,
    pub not_charging: bool,
    pub overvoltage: bool,
    pub overvoltage_cutoff: bool,
    pub no_oil_pressure_running: bool,
}

impl Warnings {
    pub fn any(&self) -> bool {
        self.temp_sensor_open || self.not_charging || self.overvoltage || self.serious()
    }
    /// Serious: the lamp blinks instead of staying on.
    pub fn serious(&self) -> bool {
        self.overheating || self.overvoltage_cutoff || self.no_oil_pressure_running
    }
}

/// What the dashboard needs to know this cycle.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Situation {
    pub warnings: Warnings,
    pub no_oil_pressure: bool,
    pub neutral: bool,
    pub reserve: bool,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Lamps {
    pub oil: bool,
    pub neutral: bool,
    pub warning: bool,
    pub reserve: bool,
}

/// Blink phase: a pure function of the instant (every blinking lamp stays in sync).
pub fn blink_phase(now: Instant, half: Duration) -> bool {
    (now.0 / half.0.max(1)) % 2 == 0
}

/// Lamps from the situation; `testing` = first seconds after power-up (all lamps on).
pub fn lamps(s: &Situation, testing: bool, now: Instant, r: &PanelRules) -> Lamps {
    let warning = if s.warnings.serious() { blink_phase(now, r.warning_blink) } else { s.warnings.any() };
    Lamps {
        oil: testing || s.no_oil_pressure,
        neutral: testing || s.neutral,
        warning: testing || warning,
        reserve: testing || s.reserve,
    }
}

/// Oil state: no pressure is normal with the engine stopped; running for a while it becomes a serious warning.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Oil(Debounce);

impl Oil {
    #[must_use]
    pub fn with(self, no_pressure: bool, running: bool, now: Instant, r: &PanelRules) -> (Self, bool) {
        let (d, critical) = self.0.with(no_pressure && running, now, r.oil_after);
        (Oil(d), critical)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::params::Params;

    fn r() -> PanelRules {
        Params::default().panel
    }

    #[test]
    fn bulb_check() {
        let s = Situation::default();
        let l = lamps(&s, true, Instant(0), &r());
        assert!(l.oil && l.neutral && l.warning && l.reserve);
        assert_eq!(lamps(&s, false, Instant(0), &r()), Lamps::default());
    }

    #[test]
    fn serious_warning_blinks_and_mild_stays_on() {
        let mild = Situation { warnings: Warnings { not_charging: true, ..Default::default() }, ..Default::default() };
        assert!(lamps(&mild, false, Instant(10_000), &r()).warning);
        assert!(lamps(&mild, false, Instant(10_500), &r()).warning);
        let serious = Situation { warnings: Warnings { overheating: true, ..Default::default() }, ..Default::default() };
        assert_ne!(lamps(&serious, false, Instant(10_000), &r()).warning,
                   lamps(&serious, false, Instant(10_500), &r()).warning);
    }

    #[test]
    fn no_oil_pressure_while_stopped_is_not_a_warning() {
        let steps = [(false, 0, false), (false, 60_000, false), (true, 61_000, false), (true, 64_000, true)];
        steps.iter().fold(Oil::default(), |o, &(running, ms, expected)| {
            let (o, critical) = o.with(true, running, Instant(ms), &r());
            assert_eq!(critical, expected, "t={ms}");
            o
        });
    }
}
