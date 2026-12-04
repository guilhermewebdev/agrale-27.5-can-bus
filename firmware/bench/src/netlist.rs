//! Components and connections exported from the project sources (see export_netlist.py).

/// One component of the harness or of a box, with the net of each pin.
#[derive(Debug)]
pub struct Component {
    /// "harness", "rear" or "front".
    pub board: &'static str,
    pub reference: &'static str,
    pub lib: &'static str,
    pub value: &'static str,
    pub pins: &'static [(&'static str, Option<&'static str>)],
    /// Values already interpreted by the exporter (ohms, NE555 times, Wire Guard rated current…).
    pub extra: &'static [(&'static str, f64)],
}

impl Component {
    pub fn pin(&self, p: &str) -> Option<&'static str> {
        self.pins.iter().find(|(n, _)| *n == p).and_then(|(_, r)| *r)
    }

    pub fn extra(&self, k: &str) -> Option<f64> {
        self.extra.iter().find(|(n, _)| *n == k).map(|(_, v)| *v)
    }
}

include!(concat!(env!("OUT_DIR"), "/netlist.rs"));
