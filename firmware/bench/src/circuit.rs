//! Nodal analysis: each node is a net (GND is the reference). Sources enter as Norton equivalents (conductance +
//! current), so the matrix only holds node voltages.

/// Circuit node; `None` is GND.
pub type Node = Option<usize>;

/// Minimum conductance from each node to GND: keeps the matrix solvable with floating nets.
const G_MIN: f64 = 1e-9;

pub struct Matrix {
    n: usize,
    g: Vec<f64>,
    i: Vec<f64>,
}

impl Matrix {
    pub fn new(n: usize) -> Self {
        let mut m = Matrix { n, g: vec![0.0; n * n], i: vec![0.0; n] };
        for k in 0..n {
            m.g[k * n + k] = G_MIN;
        }
        m
    }

    fn add(&mut self, a: usize, b: usize, v: f64) {
        self.g[a * self.n + b] += v;
    }

    /// Conductance between two nodes.
    pub fn conductance(&mut self, a: Node, b: Node, g: f64) {
        if let Some(a) = a {
            self.add(a, a, g);
        }
        if let Some(b) = b {
            self.add(b, b, g);
        }
        if let (Some(a), Some(b)) = (a, b) {
            self.add(a, b, -g);
            self.add(b, a, -g);
        }
    }

    /// Voltage source `v` with resistance `r`, positive at `p`. Also a conducting diode (v = forward drop).
    /// Current leaving `p` through the element towards `m`: (Vp − Vm − v) / r.
    pub fn source(&mut self, p: Node, m: Node, v: f64, r: f64) {
        let g = 1.0 / r;
        self.conductance(p, m, g);
        if let Some(p) = p {
            self.i[p] += g * v;
        }
        if let Some(m) = m {
            self.i[m] -= g * v;
        }
    }

    /// Current source: `i` flows from `a` to `b` through the element.
    pub fn current(&mut self, a: Node, b: Node, i: f64) {
        if let Some(a) = a {
            self.i[a] -= i;
        }
        if let Some(b) = b {
            self.i[b] += i;
        }
    }

    /// Controlled source (op amp): output with resistance `ro` to GND and voltage a·(V+ − V−).
    pub fn amplifier(&mut self, plus: Node, minus: Node, out: Node, a: f64, ro: f64) {
        let Some(o) = out else { return };
        self.add(o, o, 1.0 / ro);
        if let Some(p) = plus {
            self.add(o, p, -a / ro);
        }
        if let Some(m) = minus {
            self.add(o, m, a / ro);
        }
    }

    /// Gaussian elimination with partial pivoting. Returns each node voltage.
    pub fn solve(mut self) -> Vec<f64> {
        let n = self.n;
        for c in 0..n {
            let piv = (c..n).max_by(|&a, &b| self.g[a * n + c].abs().total_cmp(&self.g[b * n + c].abs())).unwrap();
            if piv != c {
                for k in 0..n {
                    self.g.swap(c * n + k, piv * n + k);
                }
                self.i.swap(c, piv);
            }
            let d = self.g[c * n + c];
            if d.abs() < 1e-300 {
                continue;
            }
            for l in c + 1..n {
                let f = self.g[l * n + c] / d;
                if f != 0.0 {
                    for k in c..n {
                        self.g[l * n + k] -= f * self.g[c * n + k];
                    }
                    self.i[l] -= f * self.i[c];
                }
            }
        }
        let mut v = vec![0.0; n];
        for l in (0..n).rev() {
            let s: f64 = (l + 1..n).map(|k| self.g[l * n + k] * v[k]).sum();
            let d = self.g[l * n + l];
            v[l] = if d.abs() < 1e-300 { 0.0 } else { (self.i[l] - s) / d };
        }
        v
    }
}

/// Node voltage in a solution.
pub fn voltage(v: &[f64], n: Node) -> f64 {
    n.map_or(0.0, |k| v[k])
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn divider_and_source() {
        // 12 V with 0.1 Ω, 10k/4.7k divider
        let mut m = Matrix::new(2);
        m.source(Some(0), None, 12.0, 0.1);
        m.conductance(Some(0), Some(1), 1.0 / 10e3);
        m.conductance(Some(1), None, 1.0 / 4.7e3);
        let v = m.solve();
        assert!((v[0] - 12.0).abs() < 1e-3);
        assert!((v[1] - 12.0 * 4.7 / 14.7).abs() < 1e-3);
    }

    #[test]
    fn non_inverting_amplifier_gain_16() {
        // 0.1 V on +, 15k/1k feedback
        let mut m = Matrix::new(3);
        m.source(Some(0), None, 0.1, 1.0);
        m.amplifier(Some(0), Some(2), Some(1), 1e5, 10.0);
        m.conductance(Some(1), Some(2), 1.0 / 15e3);
        m.conductance(Some(2), None, 1.0 / 1e3);
        let v = m.solve();
        assert!((v[1] - 1.6).abs() < 1e-3, "{}", v[1]);
    }
}
