//! Signaling: rear turn signals and brake light follow the front; horn from the button.

/// Requests coming from the front box and the handlebar switches.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Requests {
    /// Front turn signals lit: the front NE555 flasher sets the rhythm and drives the rear lamps in hardware too; the
    /// firmware only reads them (dashboard indicator, burnt bulb check).
    pub left_turn: bool,
    pub right_turn: bool,
    /// Front brake lever (the rear pedal switches the lamp directly, without electronics).
    pub front_brake: bool,
    pub horn: bool,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Signals {
    pub left_turn: bool,
    pub right_turn: bool,
    pub brake: bool,
    pub horn: bool,
}

/// `cutoff`: confirmed overvoltage; turn signals and brake are safety items and stay, the horn stops.
pub fn signals(r: Requests, cutoff: bool) -> Signals {
    Signals { left_turn: r.left_turn, right_turn: r.right_turn, brake: r.front_brake, horn: r.horn && !cutoff }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn cutoff_only_removes_the_horn() {
        let r = Requests { left_turn: true, right_turn: false, front_brake: true, horn: true };
        let s = signals(r, true);
        assert!(s.left_turn && s.brake && !s.horn);
        assert!(signals(r, false).horn);
    }
}
