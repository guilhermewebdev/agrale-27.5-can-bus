//! Engine: knows it is running from the stator pulses (no dedicated speed sensor).

use crate::params::EngineRules;
use crate::values::Instant;

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Engine {
    last_pulse: Option<Instant>,
}

impl Engine {
    /// New state with the pulses counted this cycle, and whether the engine is running.
    #[must_use]
    pub fn with_pulses(self, pulses: u16, now: Instant, r: &EngineRules) -> (Self, bool) {
        let e = if pulses > 0 { Engine { last_pulse: Some(now) } } else { self };
        let running = e.last_pulse.is_some_and(|t| now.since(t) < r.stopped_after);
        (e, running)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::values::Duration;

    #[test]
    fn stops_when_pulses_vanish() {
        let r = EngineRules { stopped_after: Duration(500) };
        let (e, running) = Engine::default().with_pulses(0, Instant(0), &r);
        assert!(!running);
        let (e, running) = e.with_pulses(3, Instant(100), &r);
        assert!(running);
        let (e, running) = e.with_pulses(0, Instant(599), &r);
        assert!(running);
        let (_, running) = e.with_pulses(0, Instant(600), &r);
        assert!(!running);
    }
}
