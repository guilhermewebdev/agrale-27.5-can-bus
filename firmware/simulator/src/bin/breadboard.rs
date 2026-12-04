//! Text breadboard: runs a scripted ride and prints the dashboard and loads on every change.
//! Usage: cargo run -p simulator --bin breadboard

use simulator::{line, Bike, Session};

fn main() {
    let running = Bike::running();
    // (start in s, description, bike state)
    let script: Vec<(u32, &str, Bike)> = vec![
        (0, "ignition on", Bike::default()),
        (3, "engine start", Bike { rpm: 1400.0, battery_v: 13.8, no_oil_pressure: false, ..Bike::default() }),
        (6, "in gear, riding", running),
        (10, "left turn signal", Bike { left_switch: true, ..running }),
        (13, "braking at the corner", Bike { front_brake: true, ..running }),
        (15, "horn", Bike { horn_button: true, ..running }),
        (16, "stuck in traffic, engine warms up", Bike { rpm: 1200.0, temperature_c: 99.0, ..running }),
        (22, "riding again, cooling down", Bike { temperature_c: 90.0, ..running }),
        (26, "shorted regulator", Bike { battery_v: 17.5, horn_button: true, ..running }),
        (32, "regulator back to normal", running),
        (34, "fuel in reserve", Bike { fuel_ohms: 25.0, ..running }),
        (47, "thermometer wire comes loose", Bike { sensor_open: true, fuel_ohms: 25.0, ..running }),
        (50, "end", Bike { sensor_open: true, fuel_ohms: 25.0, ..running }),
    ];
    let mut s = Session::new(script[0].2);
    let mut previous = String::new();
    for pair in script.windows(2) {
        let (_, name, bike) = pair[0];
        println!("── {name}");
        s.set_bike(bike);
        while s.harness.now_ms < pair[1].0 * 1000 {
            let c = s.step();
            let l = line(s.harness.now_ms, &c, &s.diag.unwrap());
            // print only when something besides the clock changes
            let without_time = l[9..].to_string();
            if without_time != previous {
                println!("{l}");
                previous = without_time;
            }
        }
    }
}
