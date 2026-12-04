//! Combustível: resistência da boia -> nível (0–100 %) e reserva.

use crate::parametros::RegrasCombustivel;
use crate::tempo::Confirmacao;
use crate::valores::{Instante, Resistencia};

#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct EstadoCombustivel {
    pub nivel_pct: u8,
    pub reserva: bool,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Tanque {
    entra: Confirmacao,
    sai: Confirmacao,
    reserva: bool,
}

/// Nível em % pela resistência, interpolando entre vazio e cheio (funciona com a boia nos dois sentidos).
pub fn nivel_pct(boia: Resistencia, r: &RegrasCombustivel) -> u8 {
    let (v, c, x) = (r.vazio.0 as i64, r.cheio.0 as i64, boia.0 as i64);
    if v == c {
        return 0;
    }
    ((x - v) * 100 / (c - v)).clamp(0, 100) as u8
}

impl Tanque {
    #[must_use]
    pub fn com(self, boia: Resistencia, agora: Instante, r: &RegrasCombustivel) -> (Self, EstadoCombustivel) {
        let nivel = nivel_pct(boia, r);
        let baixo = nivel < r.reserva_pct;
        let (entra, entrou) = self.entra.com(baixo, agora, r.reserva_apos);
        let (sai, saiu) = self.sai.com(!baixo, agora, r.reserva_apos);
        let reserva = entrou || (self.reserva && !saiu);
        (Tanque { entra, sai, reserva }, EstadoCombustivel { nivel_pct: nivel, reserva })
    }
}

#[cfg(test)]
mod testes {
    use super::*;
    use crate::parametros::Parametros;

    #[test]
    fn nivel_nos_dois_sentidos_da_boia() {
        let r = Parametros::default().combustivel;
        assert_eq!(nivel_pct(Resistencia(10), &r), 0);
        assert_eq!(nivel_pct(Resistencia(95), &r), 50);
        assert_eq!(nivel_pct(Resistencia(500), &r), 100);
        let inv = RegrasCombustivel { vazio: Resistencia(180), cheio: Resistencia(10), ..r };
        assert_eq!(nivel_pct(Resistencia(10), &inv), 100);
        assert_eq!(nivel_pct(Resistencia(180), &inv), 0);
    }

    #[test]
    fn reserva_ignora_balanco_curto() {
        let r = Parametros::default().combustivel; // reserva_apos 10 s
        let (baixo, medio) = (Resistencia(20), Resistencia(100));
        let passos = [(baixo, 0, false), (medio, 5_000, false), (baixo, 6_000, false), (baixo, 16_000, true),
                      (medio, 20_000, true), (medio, 30_000, false)];
        passos.iter().fold(Tanque::default(), |t, &(b, ms, esperado)| {
            let (t, e) = t.com(b, Instante(ms), &r);
            assert_eq!(e.reserva, esperado, "t={ms}");
            t
        });
    }
}
