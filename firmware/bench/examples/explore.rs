//! Prints the main voltages, lit loads and tripped protections at a few moments of a ride.
use bench::Bench;
use std::time::Instant;

fn show(b: &Bench, title: &str) {
    println!("== {title} (t={} ms)", b.state.t_ms);
    for net in ["BAT+", "CHAVE", "rear.IGN", "ACC", "FRENTE_12V", "ACC_F", "rear.+5V", "rear.+3V3", "CDI_CORTE"] {
        print!("{net}={:.2} ", b.voltage(net));
    }
    println!();
    let lit: Vec<String> = b.loads().iter().filter(|l| l.on).map(|l| format!("{} {:.2}A", l.name, l.current)).collect();
    println!("lit: {lit:?}");
    println!("tripped: {:?}", b.tripped());
    println!("diag: {:?}", b.diag());
}

fn main() {
    let mut b = Bench::new();
    println!("nodes {} | devices {} | unmodeled: {:?}", b.topo.n, b.topo.devices.len(), b.topo.unmodeled);
    b.run(200);
    show(&b, "key off");
    b.controls.ignition = true;
    let t0 = Instant::now();
    b.run(1000);
    println!("1 s simulated in {:?}", t0.elapsed());
    show(&b, "ignition 1 s");
    b.controls.engine = true;
    b.controls.rpm = 3000.0;
    b.controls.temperature_c = 85.0;
    b.run(2000);
    show(&b, "engine running");
}
