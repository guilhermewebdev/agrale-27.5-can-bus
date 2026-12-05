//! Anti-corruption layer of the rear board: translates the hardware (millivolts, contacts, pulses, 74HC595) to the
//! domain and back, with pure functions. Component values from kicad/gerar_kicad.py.
#![cfg_attr(not(test), no_std)]

pub mod conversion;
pub mod outputs;

use application::cycle::Reading;
use domain::signaling::Requests;

/// What the hardware layer reads on the pins, uninterpreted.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct RawInputs {
    /// mV on the ADC pins: ADC_NTC (GPIO1), NTC_RAW (GPIO4), ADC_COMB (GPIO2), ADC_VBAT (GPIO5).
    pub adc_ntc_mv: u16,
    pub ntc_raw_mv: u16,
    pub adc_fuel_mv: u16,
    pub adc_vbat_mv: u16,
    /// Turn switches current sense (SETA_SENSE, GPIO6).
    pub adc_turn_mv: u16,
    /// Stator pulses (GPIO8) since the last reading.
    pub stator_pulses: u16,
    /// Logic level of the input GPIOs (gerar_kicad.py `entrada`). Commands that switch 12 V (turn signals, brake,
    /// horn): the 2N7002 conducts and the pin goes to 0 when active. Sensors that close to ground (neutral, oil):
    /// the gate gets no voltage, the 2N7002 is off and the pull-up takes the pin to 1 when active.
    pub gpio_left_turn: bool,
    pub gpio_right_turn: bool,
    pub gpio_front_brake: bool,
    pub gpio_horn: bool,
    pub gpio_neutral: bool,
    pub gpio_oil: bool,
}

pub fn interpret(b: &RawInputs) -> Reading {
    Reading {
        thermometer: conversion::thermometer(b.adc_ntc_mv, b.ntc_raw_mv),
        battery: conversion::battery(b.adc_vbat_mv),
        fuel_sender: conversion::fuel_sender(b.adc_fuel_mv),
        stator_pulses: b.stator_pulses,
        turn_sense: domain::values::Voltage(b.adc_turn_mv as u32),
        requests: Requests {
            left_turn: !b.gpio_left_turn,
            right_turn: !b.gpio_right_turn,
            front_brake: !b.gpio_front_brake,
            horn: !b.gpio_horn,
        },
        neutral: b.gpio_neutral,
        no_oil_pressure: b.gpio_oil,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn input_polarity() {
        // nothing active: idle 12 V commands leave the pin at 1; open ground sensors leave it at 0
        let idle = RawInputs {
            gpio_left_turn: true, gpio_right_turn: true, gpio_front_brake: true, gpio_horn: true,
            gpio_neutral: false, gpio_oil: false, ..Default::default()
        };
        let r = interpret(&idle);
        assert_eq!(r.requests, Requests::default());
        assert!(!r.neutral && !r.no_oil_pressure);
        let r = interpret(&RawInputs { gpio_left_turn: false, gpio_neutral: true, ..idle });
        assert!(r.requests.left_turn && r.neutral);
    }
}
