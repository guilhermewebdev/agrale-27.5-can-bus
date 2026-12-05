//! End-to-end scenarios: simulated bike -> pins -> board -> application -> domain -> outputs.

use simulator::{rising_edges, Bike, Session};

/// Session already past the bulb check.
fn powered(b: Bike) -> Session {
    let mut s = Session::new(b);
    s.run(3_000);
    s
}

#[test]
fn bulb_check_at_power_up_then_off() {
    let mut s = Session::new(Bike::running());
    let c = s.step();
    assert!(c.lamps.oil && c.lamps.neutral && c.lamps.warning && c.lamps.reserve);
    s.run(3_000);
    let c = s.commands();
    assert!(!c.lamps.oil && !c.lamps.neutral && !c.lamps.warning && !c.lamps.reserve);
}

#[test]
fn ignition_on_engine_stopped_oil_and_neutral_lit_without_warning() {
    let c = powered(Bike::default()).commands();
    assert!(c.lamps.oil && c.lamps.neutral);
    assert!(!c.lamps.warning, "no oil pressure with the engine stopped is normal");
}

#[test]
fn turn_switch_gesture_toggles_hazard_lights() {
    let mut s = powered(Bike::running());
    for _ in 0..2 {
        for (l, r) in [(true, false), (false, true)] {
            s.set_bike(Bike { left_switch: l, right_switch: r, ..Bike::running() });
            s.run(300);
            s.set_bike(Bike::running());
            s.run(100);
        }
    }
    let c = s.commands();
    assert!(c.signals.hazard && c.signals.left_turn && c.signals.right_turn);
    assert!(s.outputs().gpio_hazard);
}

#[test]
fn burnt_turn_lamp_switches_the_flasher_to_double_rate() {
    let mut s = powered(Bike::running());
    s.set_bike(Bike { left_switch: true, ..Bike::running() });
    s.run(2_000);
    assert!(s.outputs().gpio_flash_normal, "both lamps fine: normal rate");
    s.set_bike(Bike { left_switch: true, turn_lamps_ok: 1, ..Bike::running() });
    s.run(2_000);
    assert!(!s.outputs().gpio_flash_normal, "one lamp out: fast flash (the dashboard indicator shows it)");
}

#[test]
fn front_brake_lights_brake_lamp() {
    let mut s = powered(Bike::running());
    s.set_bike(Bike { front_brake: true, ..Bike::running() });
    assert!(s.step().signals.brake);
}

#[test]
fn warming_engine_turns_fan_on_and_off() {
    let mut s = powered(Bike::running());
    assert!(!s.commands().fan);
    for t in [90.0, 95.0, 99.0] {
        s.set_bike(Bike { temperature_c: t, ..Bike::running() });
        s.run(100);
    }
    assert!(s.commands().fan, "99 °C turns it on");
    s.set_bike(Bike { temperature_c: 96.0, ..Bike::running() });
    s.run(100);
    assert!(s.commands().fan, "hysteresis: still on at 96 °C");
    s.set_bike(Bike { temperature_c: 92.0, ..Bike::running() });
    s.run(100);
    assert!(!s.commands().fan);
}

#[test]
fn overheating_blinks_warning() {
    let mut s = powered(Bike { temperature_c: 115.0, ..Bike::running() });
    let seq = s.run(5_000);
    assert!(rising_edges(&seq, |c| c.lamps.warning) >= 4);
    assert!(seq.iter().all(|c| c.fan));
}

#[test]
fn broken_thermometer_wire_turns_fan_and_warning_on() {
    let mut s = powered(Bike { sensor_open: true, ..Bike::running() });
    let c = s.step();
    assert!(c.fan && c.lamps.warning);
    assert_eq!(s.diag.unwrap().temperature, None);
}

#[test]
fn stator_not_charging_lights_warning_after_15_s() {
    let mut s = powered(Bike::running());
    s.set_bike(Bike { battery_v: 12.2, ..Bike::running() });
    s.run(14_000);
    assert!(!s.commands().lamps.warning);
    s.run(2_000);
    assert!(s.commands().lamps.warning);
    assert!(s.diag.unwrap().warnings.not_charging);
}

#[test]
fn low_battery_with_engine_stopped_is_not_a_warning() {
    let mut s = powered(Bike { battery_v: 12.0, ..Bike::default() });
    s.run(30_000);
    assert!(!s.commands().lamps.warning);
}

#[test]
fn shorted_regulator_cuts_horn_and_keeps_safety_loads() {
    let mut s = powered(Bike { battery_v: 17.5, horn_button: true, front_brake: true, ..Bike::running() });
    assert!(s.commands().signals.horn, "before confirmation the horn works");
    s.run(3_500);
    let c = s.commands();
    assert!(s.diag.unwrap().warnings.overvoltage_cutoff);
    assert!(!c.signals.horn && c.signals.brake);
    // back to normal when the regulator stops overcharging
    s.set_bike(Bike { battery_v: 14.2, horn_button: true, ..Bike::running() });
    s.run(100);
    assert!(s.commands().signals.horn);
}

#[test]
fn no_oil_pressure_while_running_blinks_warning() {
    let mut s = powered(Bike { no_oil_pressure: true, ..Bike::running() });
    let seq = s.run(6_000);
    assert!(s.diag.unwrap().warnings.no_oil_pressure_running);
    assert!(rising_edges(&seq, |c| c.lamps.warning) >= 2);
}

#[test]
fn reserve_lights_only_after_10_s_low() {
    let mut s = powered(Bike::running());
    s.set_bike(Bike { fuel_ohms: 25.0, ..Bike::running() });
    s.run(9_000);
    assert!(!s.commands().lamps.reserve);
    s.run(2_000);
    assert!(s.commands().lamps.reserve);
}

#[test]
fn fuel_gauge_follows_sender() {
    let s = powered(Bike { fuel_ohms: 180.0, ..Bike::running() });
    assert!(s.commands().fuel_level_pct >= 98);
    assert_eq!(s.loads.outputs.shift_bytes[1], 0, "full: no ladder step shorted");
    let s = powered(Bike { fuel_ohms: 10.0, ..Bike::running() });
    assert!(s.commands().fuel_level_pct <= 2);
    assert_eq!(s.loads.outputs.shift_bytes[1], 1, "empty: step 0 shorted");
}

#[test]
fn simulation_is_deterministic() {
    let run = || {
        let mut s = Session::new(Bike { right_switch: true, temperature_c: 100.0, ..Bike::running() });
        s.run(20_000)
    };
    assert_eq!(run(), run());
}
