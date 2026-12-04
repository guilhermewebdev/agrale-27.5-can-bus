//! Cooling: engine temperature -> fan and warnings.

use crate::params::CoolingRules;
use crate::values::Temperature;

/// Thermometer reading: a value, or the sensor is open (unplugged, broken wire).
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum ThermometerReading {
    Value(Temperature),
    Open,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct CoolingState {
    pub fan: bool,
    pub sensor_open: bool,
    pub overheating: bool,
}

/// The only state is the fan (hysteresis depends on how it was).
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Cooling {
    fan: bool,
}

/// Pure hysteresis: on at `fan_on`, off at `fan_off`, unchanged in between.
pub fn fan(was_on: bool, t: Temperature, r: &CoolingRules) -> bool {
    if t >= r.fan_on {
        true
    } else if t <= r.fan_off {
        false
    } else {
        was_on
    }
}

impl Cooling {
    #[must_use]
    pub fn with(self, reading: ThermometerReading, r: &CoolingRules) -> (Self, CoolingState) {
        let s = match reading {
            // without knowing the temperature the fan stays on: protects the engine
            ThermometerReading::Open => CoolingState { fan: true, sensor_open: true, overheating: false },
            ThermometerReading::Value(t) => {
                CoolingState { fan: fan(self.fan, t, r), sensor_open: false, overheating: t >= r.overheating }
            }
        };
        (Cooling { fan: s.fan }, s)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn rules() -> CoolingRules {
        CoolingRules { fan_on: Temperature(98), fan_off: Temperature(94), overheating: Temperature(110) }
    }

    #[test]
    fn fan_with_hysteresis() {
        let seq = [(90, false), (97, false), (98, true), (95, true), (94, false), (96, false)];
        seq.iter().fold(Cooling::default(), |c, &(deg, expected)| {
            let (c, s) = c.with(ThermometerReading::Value(Temperature(deg)), &rules());
            assert_eq!(s.fan, expected, "{deg} °C");
            c
        });
    }

    #[test]
    fn open_sensor_turns_fan_on_and_warns() {
        let (_, s) = Cooling::default().with(ThermometerReading::Open, &rules());
        assert!(s.fan && s.sensor_open);
    }

    #[test]
    fn overheating() {
        let hot = |deg| Cooling::default().with(ThermometerReading::Value(Temperature(deg)), &rules()).1.overheating;
        assert!(!hot(109));
        assert!(hot(110));
    }
}
