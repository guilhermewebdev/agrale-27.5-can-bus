//! Minimal C ABI (no dependencies) for the breadboard page to drive the whole-bike bench in WebAssembly.
//! State lives here; the page sets controls, advances time and reads results as numbers or as a JSON snapshot.

use bench::{Bench, Regulator, Turn};
use std::cell::RefCell;
use std::fmt::Write;

thread_local! {
    static BENCH: RefCell<Bench> = RefCell::new(Bench::new());
    static TEXT: RefCell<String> = const { RefCell::new(String::new()) };
    static INPUT: RefCell<Vec<u8>> = const { RefCell::new(Vec::new()) };
}

/// Control ids: 0 battery V, 1 ignition, 2 engine, 3 rpm, 4 regulator (0 normal, 1 not charging, 2 shorted),
/// 5 high beam, 6 turn (0 off, 1 left, 2 right), 7 horn, 8 front brake, 9 rear brake, 10 kill switch, 11 gear,
/// 12 oil failure, 13 temperature °C, 14 temperature sensor loose, 15 fuel sender Ω, 16 replace fuses.
#[no_mangle]
pub extern "C" fn set_control(id: u32, value: f64) {
    BENCH.with(|b| {
        let c = &mut b.borrow_mut().controls;
        let on = value != 0.0;
        match id {
            0 => c.battery_v = value,
            1 => c.ignition = on,
            2 => c.engine = on,
            3 => c.rpm = value,
            4 => c.regulator = [Regulator::Normal, Regulator::NotCharging, Regulator::Shorted][(value as usize).min(2)],
            5 => c.high_beam = on,
            6 => c.turn = [Turn::Off, Turn::Left, Turn::Right][(value as usize).min(2)],
            7 => c.horn = on,
            8 => c.front_brake = on,
            9 => c.rear_brake = on,
            10 => c.kill_switch = on,
            11 => c.gear = value as u8,
            12 => c.oil_failure = on,
            13 => c.temperature_c = value,
            14 => c.temp_sensor_loose = on,
            15 => c.fuel_ohms = value,
            16 => c.replace_fuses = on,
            _ => {}
        }
    });
}

/// Buffer for the page to write a net name into (UTF-8), before `toggle_short`.
#[no_mangle]
pub extern "C" fn input_buffer(len: u32) -> *mut u8 {
    INPUT.with(|i| {
        let mut i = i.borrow_mut();
        i.resize(len as usize, 0);
        i.as_mut_ptr()
    })
}

/// Toggles a short to ground on the net written in the input buffer.
#[no_mangle]
pub extern "C" fn toggle_short() {
    let net = INPUT.with(|i| String::from_utf8_lossy(&i.borrow()).into_owned());
    BENCH.with(|b| {
        let shorts = &mut b.borrow_mut().controls.shorts;
        if let Some(k) = shorts.iter().position(|s| *s == net) {
            shorts.remove(k);
        } else {
            shorts.push(net);
        }
    });
}

/// Advances `ms` of simulated time.
#[no_mangle]
pub extern "C" fn run(ms: u32) {
    BENCH.with(|b| b.borrow_mut().run(ms));
}

fn json_str(s: &str) -> String {
    let mut o = String::from("\"");
    for ch in s.chars() {
        match ch {
            '"' => o.push_str("\\\""),
            '\\' => o.push_str("\\\\"),
            c => o.push(c),
        }
    }
    o.push('"');
    o
}

/// Builds a JSON snapshot (loads, harness net voltages, tripped protections, firmware diagnostics) and returns its
/// length; read it with `text_ptr`.
#[no_mangle]
pub extern "C" fn snapshot() -> u32 {
    let json = BENCH.with(|b| {
        let b = b.borrow();
        let mut o = String::new();
        let _ = write!(o, "{{\"t_ms\":{},\"engine\":{},", b.state.t_ms, b.state.engine_running);
        o.push_str("\"loads\":[");
        for (k, l) in b.loads().iter().enumerate() {
            let _ = write!(o, "{}{{\"name\":{},\"kind\":\"{:?}\",\"a\":{:.3},\"v\":{:.2},\"on\":{}}}",
                           if k > 0 { "," } else { "" }, json_str(&l.name), l.kind, l.current, l.voltage, l.on);
        }
        o.push_str("],\"nets\":{");
        for (k, net) in bench::netlist::HARNESS_NETS.iter().enumerate() {
            let _ = write!(o, "{}{}:{:.2}", if k > 0 { "," } else { "" }, json_str(net), b.voltage(net));
        }
        o.push_str("},\"tripped\":[");
        for (k, (board, name)) in b.tripped().iter().enumerate() {
            let _ = write!(o, "{}{}", if k > 0 { "," } else { "" }, json_str(&format!("{board}: {name}")));
        }
        o.push_str("],\"shorts\":[");
        for (k, s) in b.controls.shorts.iter().enumerate() {
            let _ = write!(o, "{}{}", if k > 0 { "," } else { "" }, json_str(s));
        }
        o.push_str("],\"firmware\":");
        match b.diag() {
            None => o.push_str("null"),
            Some(d) => {
                let w = d.warnings;
                let _ = write!(o, "{{\"temperature\":{},\"battery_mv\":{},\"engine_running\":{},\"warnings\":{{\
                    \"temp_sensor_open\":{},\"overheating\":{},\"not_charging\":{},\"overvoltage\":{},\
                    \"overvoltage_cutoff\":{},\"no_oil_pressure_running\":{}}},\"shift_bytes\":[{},{}]}}",
                    d.temperature.map_or("null".into(), |t| t.0.to_string()), d.battery.0, d.engine_running,
                    w.temp_sensor_open, w.overheating, w.not_charging, w.overvoltage, w.overvoltage_cutoff,
                    w.no_oil_pressure_running, b.state.esp.outputs.shift_bytes[0], b.state.esp.outputs.shift_bytes[1]);
            }
        }
        o.push('}');
        o
    });
    TEXT.with(|t| {
        *t.borrow_mut() = json;
        t.borrow().len() as u32
    })
}

#[no_mangle]
pub extern "C" fn text_ptr() -> *const u8 {
    TEXT.with(|t| t.borrow().as_ptr())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn controls_run_and_snapshot() {
        set_control(1, 1.0);
        run(3_000);
        let n = snapshot();
        let json = TEXT.with(|t| t.borrow().clone());
        assert_eq!(n as usize, json.len());
        assert!(json.contains("\"name\":\"Farol baixo\""), "{json}");
        assert!(json.contains("\"firmware\":{"));
        INPUT.with(|i| *i.borrow_mut() = b"ACC".to_vec());
        toggle_short();
        snapshot();
        assert!(TEXT.with(|t| t.borrow().contains("\"shorts\":[\"ACC\"]")));
    }
}
