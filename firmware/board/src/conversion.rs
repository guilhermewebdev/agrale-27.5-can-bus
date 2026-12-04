//! ADC readings -> domain values, integers only (a table instead of a logarithm).

use domain::cooling::ThermometerReading;
use domain::values::{Resistance, Temperature, Voltage};

/// NTC_RAW above this: thermometer unplugged or broken wire (with a cold engine it sits near 1.2 V).
pub const NTC_OPEN_MV: u16 = 2800;

/// ADC_NTC (mV) -> °C. Low-resistance thermometer (~127 Ω at 13 °C, B ≈ 5000) fed by R1 (220 Ω, 3.3 V) and
/// amplified 16× by U9. Same model as simulacao/simular.py. Below ~55 °C the amplifier saturates.
const NTC_TABLE: [(u16, i16); 17] = [
    (3067, 55), (2470, 60), (1997, 65), (1622, 70), (1323, 75), (1085, 80), (893, 85), (739, 90), (615, 95),
    (513, 100), (431, 105), (363, 110), (307, 115), (261, 120), (223, 125), (191, 130), (164, 135),
];

pub fn temperature(mv: u16) -> Temperature {
    let t = &NTC_TABLE;
    let c = t
        .windows(2)
        .find(|pair| mv >= pair[1].0)
        .map(|pair| {
            let ((m0, c0), (m1, c1)) = (pair[0], pair[1]);
            let m = mv.min(m0);
            c0 + ((m0 - m) as i32 * (c1 - c0) as i32 / (m0 - m1) as i32) as i16
        })
        .unwrap_or(t[t.len() - 1].1);
    Temperature(c)
}

pub fn thermometer(adc_ntc_mv: u16, ntc_raw_mv: u16) -> ThermometerReading {
    if ntc_raw_mv >= NTC_OPEN_MV {
        ThermometerReading::Open
    } else {
        ThermometerReading::Value(temperature(adc_ntc_mv))
    }
}

/// ADC_VBAT -> battery: divider R71 100k / R72 18k.
pub fn battery(mv: u16) -> Voltage {
    Voltage(mv as u32 * 118 / 18)
}

/// ADC_COMB -> fuel sender: R20 470 Ω from 3.3 V and R22 33 Ω in series with the sender.
/// V = 3.3 · (33 + R) / (503 + R)  =>  R = (503·V − 108.9) / (3.3 − V)
pub fn fuel_sender(mv: u16) -> Resistance {
    let v = mv.min(3299) as i64;
    Resistance(((v * 503 - 108_900) / (3300 - v)).clamp(0, 1000) as u32)
}

#[cfg(test)]
mod tests {
    use super::*;

    /// Physical model (floating point) to check the integer table.
    fn adc_ntc(c: f64) -> u16 {
        let r = 127.0 * (5000.0 * (1.0 / (c + 273.15) - 1.0 / 286.15)).exp();
        ((16.0 * 3.3 * r / (220.0 + r)).min(3.3) * 1000.0) as u16
    }

    #[test]
    fn temperature_matches_physical_model() {
        for c in 56..135 {
            let read = temperature(adc_ntc(c as f64)).0;
            assert!((read - c).abs() <= 1, "{c} °C read as {read}");
        }
    }

    #[test]
    fn temperature_saturates_at_ends() {
        assert_eq!(temperature(3300), Temperature(55));
        assert_eq!(temperature(0), Temperature(135));
    }

    #[test]
    fn open_sensor() {
        assert_eq!(thermometer(3300, 3300), ThermometerReading::Open);
    }

    #[test]
    fn battery_and_fuel_sender() {
        assert_eq!(battery(2169).0 / 100, 142); // 14.2 V
        for r in [0u32, 10, 95, 180, 300] {
            let mv = (3300.0 * (33.0 + r as f64) / (503.0 + r as f64)) as u16;
            assert!(fuel_sender(mv).0.abs_diff(r) <= 2, "{r} Ω read as {:?}", fuel_sender(mv));
        }
    }
}
