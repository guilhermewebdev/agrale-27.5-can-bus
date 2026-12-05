//! Value objects: quantities with explicit units, so millivolts never get mixed with milliseconds.

/// Temperature in degrees Celsius.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub struct Temperature(pub i16);

/// Voltage in millivolts.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq, PartialOrd, Ord)]
pub struct Voltage(pub u32);

/// Resistance in ohms.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub struct Resistance(pub u32);

/// Duration in milliseconds.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub struct Duration(pub u32);

impl Duration {
    pub const fn secs(s: u32) -> Self {
        Duration(s * 1000)
    }
}

/// Milliseconds since the board powered up (the counter may wrap: arithmetic is wrapping).
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Instant(pub u32);

impl Instant {
    pub fn since(self, earlier: Instant) -> Duration {
        Duration(self.0.wrapping_sub(earlier.0))
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn since_survives_counter_wrap() {
        assert_eq!(Instant(5).since(Instant(u32::MAX - 4)), Duration(10));
    }
}
