//! Debounce in time: a condition only counts after holding continuously for a while (filters noise and sloshing).

use crate::values::{Duration, Instant};

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Debounce {
    since: Option<Instant>,
}

impl Debounce {
    /// New state, and whether the condition has held for at least `wait`.
    #[must_use]
    pub fn with(self, condition: bool, now: Instant, wait: Duration) -> (Self, bool) {
        match (condition, self.since) {
            (false, _) => (Debounce { since: None }, false),
            (true, None) => (Debounce { since: Some(now) }, wait.0 == 0),
            (true, Some(t)) => (self, now.since(t) >= wait),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn confirms_only_after_wait_and_resets_when_gone() {
        let wait = Duration(100);
        let steps = [(true, 0, false), (true, 99, false), (true, 100, true), (false, 150, false),
                     (true, 160, false), (true, 260, true)];
        steps.iter().fold(Debounce::default(), |d, &(cond, t, expected)| {
            let (d, held) = d.with(cond, Instant(t), wait);
            assert_eq!(held, expected, "t={t}");
            d
        });
    }
}
