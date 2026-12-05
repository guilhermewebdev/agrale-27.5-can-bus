//! Scenarios with the whole bike: harness (dados/chicote.json) + front box + rear box (KiCad tables) + ESP32
//! running the firmware. Each test operates the controls like a person would and checks lamps, currents and
//! protections. Lamp and net names are the harness data names.

use bench::{Bench, Regulator, Turn};

const WARNING_LAMP: &str = "Luz de alerta vermelha (12 mm)";
const MAIN_FUSE: &str = "Fusível principal 25A";

/// Ignition on for 3.5 s (bulb check over), engine stopped, in neutral.
fn powered() -> Bench {
    let mut b = Bench::new();
    b.controls.ignition = true;
    b.run(3_500);
    b
}

/// Engine running, warm, in second gear.
fn running() -> Bench {
    let mut b = powered();
    b.controls.engine = true;
    b.controls.rpm = 4_000.0;
    b.controls.temperature_c = 85.0;
    b.controls.gear = 2;
    b.run(1_000);
    b
}

/// How many times a load turned on during `ms`.
fn flashes(b: &mut Bench, name: &str, ms: u32) -> usize {
    let (mut rises, mut before) = (0, b.is_on(name));
    b.run_with(ms, |b| {
        let on = b.is_on(name);
        rises += (on && !before) as usize;
        before = on;
    });
    rises
}

fn main_fuse_ok(b: &Bench) -> bool {
    b.tripped().iter().all(|(_, n)| n != MAIN_FUSE)
}

#[test]
fn whole_network_is_modeled() {
    let b = Bench::new();
    let expected = ["Sensor de presença", "Bobina de força", "Bobina de faísca", "Vela"];
    for u in &b.topo.unmodeled {
        assert!(expected.iter().any(|e| u.contains(e)), "component without an electrical model: {u}");
    }
    for net in bench::netlist::HARNESS_NETS {
        assert!(b.topo.nodes.contains_key(*net), "harness net missing from the simulation: {net}");
    }
}

#[test]
fn every_gpio_the_firmware_uses_is_wired_on_the_board() {
    // the ESP32 adapter talks to these pins; each must reach a net of the rear box table (which verificar.py checks
    // against the KiCad netlist), otherwise the firmware would drive or read a pin that goes nowhere
    let b = Bench::new();
    for g in ["GPIO1", "GPIO2", "GPIO4", "GPIO5", "GPIO8", "GPIO9", "GPIO6", "GPIO10", "GPIO11", "GPIO12", "GPIO13", "GPIO14",
              "GPIO15", "GPIO16", "GPIO17", "GPIO18", "GPIO21", "GPIO39", "GPIO40"] {
        assert!(b.topo.esp32.gpio.contains_key(g), "{g} is used by the firmware but not wired on the board");
    }
}

#[test]
fn key_off_nothing_lights_and_battery_barely_drains() {
    let mut b = Bench::new();
    b.run(1_000);
    let lit: Vec<String> = b.loads().into_iter().filter(|l| l.on).map(|l| l.name).collect();
    assert!(lit.is_empty(), "{lit:?}");
    assert!(b.diag().is_none(), "ESP32 off");
    let drain = b.current("Bateria");
    assert!(drain < 0.005, "key-off drain: {:.1} mA", drain * 1e3);
}

#[test]
fn ignition_turns_lighting_on_and_checks_dashboard_bulbs() {
    let mut b = Bench::new();
    b.controls.ignition = true;
    b.run(1_000);
    for lamp in ["Farol baixo", "Luz de posição", "Lanterna", "Luz de placa 1", "Luz de placa 2", "Iluminação do painel",
                 "Ind. reserva", "Ind. óleo", "Ind. neutro", WARNING_LAMP] {
        assert!(b.is_on(lamp), "{lamp} off during the bulb check");
    }
    assert!(!b.is_on("Farol alto"));
    b.run(2_500);
    assert!(!b.is_on("Ind. reserva") && !b.is_on(WARNING_LAMP), "bulb check finished");
    assert!(b.is_on("Ind. óleo") && b.is_on("Ind. neutro"), "engine stopped in neutral");
    assert!(b.is_on("Mostrador de marcha N"));
}

#[test]
fn high_beam_switch_swaps_headlight_and_lights_indicator() {
    let mut b = powered();
    b.controls.high_beam = true;
    b.run(100);
    assert!(b.is_on("Farol alto") && !b.is_on("Farol baixo") && b.is_on("Ind. farol alto"));
    b.controls.high_beam = false;
    b.run(100);
    assert!(!b.is_on("Farol alto") && b.is_on("Farol baixo"));
}

#[test]
fn front_and_rear_turn_signals_flash_together() {
    let mut b = powered();
    b.controls.turn = Turn::Left;
    let (mut together, mut steps, mut front_rises, mut before) = (0, 0, 0, false);
    b.run_with(10_000, |b| {
        let (front, rear) = (b.is_on("Seta dianteira esquerda"), b.is_on("Seta traseira esquerda"));
        together += (front == rear) as usize;
        steps += 1;
        front_rises += (front && !before) as usize;
        before = front;
        assert!(!b.is_on("Seta dianteira direita") && !b.is_on("Seta traseira direita"));
    });
    assert!((13..=17).contains(&front_rises), "{front_rises} flashes in 10 s (expected ~15, 90 per minute)");
    // the rear is driven in hardware by the front turn signal output: same instant, every step
    assert_eq!(together, steps, "front and rear must flash simultaneously ({together}/{steps})");
    assert!(flashes(&mut b, "Ind. seta esquerda", 4_000) >= 5, "dashboard indicator flashes too");
}

#[test]
fn front_brake_through_firmware_rear_brake_direct() {
    let mut b = powered();
    b.controls.front_brake = true;
    b.run(60);
    assert!(b.is_on("Luz de freio"), "lever: rear box reads FREIO_D and drives U5");
    b.controls.front_brake = false;
    b.run(60);
    assert!(!b.is_on("Luz de freio"));
    b.controls.rear_brake = true;
    b.run(20);
    assert!(b.is_on("Luz de freio"), "pedal: switches the lamp straight from ACC");
}

#[test]
fn horn() {
    let mut b = powered();
    b.controls.horn = true;
    b.run(60);
    let h = b.load("Buzina");
    assert!(h.on && h.current > 3.0, "{h:?}");
}

#[test]
fn gear_display_and_neutral_lamp() {
    let mut b = powered();
    b.controls.gear = 2;
    b.run(100);
    assert!(b.is_on("Mostrador de marcha 2ª") && !b.is_on("Mostrador de marcha N") && !b.is_on("Ind. neutro"));
}

#[test]
fn engine_charges_battery_and_turns_oil_lamp_off() {
    let b = running();
    assert!(b.state.engine_running);
    assert!(b.voltage("BAT+") > 13.5, "{:.2} V", b.voltage("BAT+"));
    assert!(!b.is_on("Ind. óleo"));
    let d = b.diag().unwrap();
    assert!(d.engine_running, "firmware sees the stator");
    assert_eq!(d.temperature.map(|t| t.0), Some(85));
}

#[test]
fn kill_switch_and_key_stop_the_engine() {
    let mut b = running();
    b.controls.kill_switch = true;
    b.run(100);
    assert!(!b.state.engine_running, "kill switch grounds the CDI kill line");
    let mut b = running();
    b.controls.ignition = false;
    b.run(100);
    assert!(!b.state.engine_running, "the NC pole of the ignition button grounds the CDI kill line");
    assert!(b.loads().iter().all(|l| !l.on));
}

#[test]
fn fan_follows_engine_temperature() {
    let mut b = running();
    assert!(!b.is_on("Ventoinha do radiador"));
    b.controls.temperature_c = 100.0;
    b.run(200);
    let fan = b.load("Ventoinha do radiador");
    assert!(fan.on && fan.current > 2.0, "{fan:?}");
    b.controls.temperature_c = 90.0;
    b.run(200);
    assert!(!b.is_on("Ventoinha do radiador"));
}

#[test]
fn loose_temperature_sensor_turns_fan_and_warning_on() {
    let mut b = running();
    b.controls.temp_sensor_loose = true;
    b.run(200);
    assert!(b.is_on("Ventoinha do radiador") && b.is_on(WARNING_LAMP));
}

#[test]
fn fuel_gauge_and_reserve() {
    let mut b = running();
    b.controls.fuel_ohms = 180.0;
    b.run(200);
    let full = b.load("Mostrador de combustível").current;
    b.controls.fuel_ohms = 12.0;
    b.run(9_000);
    let empty = b.load("Mostrador de combustível").current;
    assert!(empty > full * 1.3, "gauge moves: full {full:.3} A, empty {empty:.3} A");
    assert!(!b.is_on("Ind. reserva"), "reserve waits 10 s");
    b.run(2_000);
    assert!(b.is_on("Ind. reserva"));
}

#[test]
fn shorted_regulator_cuts_horn_and_blinks_warning() {
    let mut b = running();
    b.controls.regulator = Regulator::Shorted;
    b.controls.horn = true;
    b.run(4_000);
    assert!(b.voltage("BAT+") > 16.5);
    assert!(!b.is_on("Buzina"), "overvoltage cutoff");
    assert!(flashes(&mut b, WARNING_LAMP, 3_000) >= 2, "serious warning blinks");
    assert!(b.is_on("Farol baixo"), "lighting stays on");
}

#[test]
fn stator_not_charging_lights_warning() {
    let mut b = running();
    b.controls.regulator = Regulator::NotCharging;
    b.controls.battery_v = 12.3;
    b.run(16_000);
    assert!(b.is_on(WARNING_LAMP));
    assert!(b.diag().unwrap().warnings.not_charging);
}

#[test]
fn short_on_dashboard_reserve_wire_only_heats_the_ptc() {
    let mut b = Bench::new();
    b.controls.ignition = true;
    b.controls.shorts = vec!["RESERVA".into()];
    b.run(1_500); // the bulb check turns the shorted reserve lamp on
    assert!(b.tripped().iter().any(|(_, n)| n == "F34"), "{:?}", b.tripped());
    assert!(b.is_on("Farol baixo"));
}

#[test]
fn short_on_battery_cable_blows_main_fuse() {
    let mut b = powered();
    b.controls.shorts = vec!["BAT+".into()];
    b.run(1_000);
    assert!(!main_fuse_ok(&b));
    b.controls.shorts.clear();
    b.run(200);
    assert!(b.loads().iter().all(|l| !l.on), "without the fuse nothing turns on");
    b.controls.replace_fuses = true;
    b.controls.ignition = false;
    b.run(200);
    b.controls.ignition = true;
    b.run(500);
    assert!(b.is_on("Farol baixo"));
}

// Selectivity on output shorts: the switch closest to the short must act first. With the PROVISIONAL limits in
// topology.rs the upstream switch (Wire Guard U22/U23, 50 A) trips before the downstream one (BTS7008, 69 A) and
// takes the whole branch down. The real answer depends on the datasheet limits (PROTECOES.md, coordination plan).

#[test]
fn first_flash_is_immediate() {
    let mut b = powered();
    b.controls.turn = Turn::Right;
    b.run(50);
    assert!(b.is_on("Seta dianteira direita") && b.is_on("Seta traseira direita"), "lit 50 ms after the switch");
}

#[test]
fn hazard_lights_by_gesture_flash_all_four_together() {
    let mut b = powered();
    for _ in 0..2 {
        for t in [Turn::Left, Turn::Right] {
            b.controls.turn = t;
            b.run(300);
            b.controls.turn = Turn::Off;
            b.run(150);
        }
    }
    let lamps = ["Seta dianteira esquerda", "Seta traseira esquerda", "Seta dianteira direita", "Seta traseira direita"];
    let (mut steps, mut together, mut rises, mut before) = (0, 0, 0, false);
    b.run_with(4_000, |b| {
        let on: Vec<bool> = lamps.iter().map(|l| b.is_on(l)).collect();
        together += on.iter().all(|&x| x == on[0]) as usize;
        steps += 1;
        rises += (on[0] && !before) as usize;
        before = on[0];
    });
    assert_eq!(together, steps, "the four turn signals flash at the same instant");
    assert!((5..=7).contains(&rises), "{rises} flashes in 4 s (90 per minute)");
}

#[test]
fn burnt_turn_lamp_doubles_the_flash_rate() {
    let mut b = powered();
    b.controls.turn = Turn::Left;
    let normal = flashes(&mut b, "Seta traseira esquerda", 4_000);
    b.controls.burnt = vec!["Seta dianteira esquerda".into()];
    b.run(2_500); // a whole lamp check window
    let fast = flashes(&mut b, "Seta traseira esquerda", 4_000);
    assert!((5..=7).contains(&normal), "{normal} flashes in 4 s with both lamps");
    assert!(fast >= 2 * normal - 1, "{fast} flashes in 4 s with one lamp out (normal {normal})");
    assert!(flashes(&mut b, "Ind. seta esquerda", 4_000) >= 2 * normal - 1, "the dashboard indicator shows it");
}

#[test]
#[ignore = "selectivity depends on datasheet current limits (provisional values in topology.rs)"]
fn short_on_rear_turn_signal_only_switches_that_signal_off() {
    let mut b = powered();
    b.controls.turn = Turn::Left;
    b.controls.shorts = vec!["SETA_E".into()];
    b.run(3_000);
    assert!(main_fuse_ok(&b));
    assert!(b.is_on("Farol baixo") && b.is_on("Lanterna"), "{:?}", b.tripped());
    assert!(flashes(&mut b, "Seta dianteira esquerda", 3_000) >= 3, "front turn signal keeps working");
}

#[test]
#[ignore = "selectivity depends on datasheet current limits (provisional values in topology.rs)"]
fn short_on_headlight_is_handled_by_the_front_box() {
    let mut b = powered();
    b.controls.shorts = vec!["FAROL_BAIXO".into()];
    b.run(2_000);
    assert!(b.tripped().iter().all(|(_, n)| n != MAIN_FUSE && n != "U23"), "{:?}", b.tripped());
    assert!(b.is_on("Luz de posição") && b.is_on("Lanterna"));
}

#[test]
fn short_on_acc_trips_wire_guard_and_key_resets_it() {
    let mut b = powered();
    b.controls.shorts = vec!["ACC".into()];
    b.run(500);
    assert!(b.tripped().iter().any(|(board, n)| *board == "rear" && n == "U22"), "{:?}", b.tripped());
    assert!(main_fuse_ok(&b));
    // remove the short: stays off until the key is cycled
    b.controls.shorts.clear();
    b.run(500);
    assert!(!b.is_on("Lanterna"));
    b.controls.ignition = false;
    b.run(500);
    b.controls.ignition = true;
    b.run(500);
    assert!(b.is_on("Lanterna"));
}

#[test]
#[ignore = "selectivity depends on datasheet current limits (provisional values in topology.rs)"]
fn short_on_acc_keeps_the_front_box_alive() {
    let mut b = powered();
    b.controls.shorts = vec!["ACC".into()];
    b.run(500);
    assert!(b.is_on("Farol baixo"), "the front has its own Wire Guard (U23): {:?}", b.tripped());
}
