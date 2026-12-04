//! Arrefecimento: temperatura do motor -> ventoinha e avisos.

use crate::parametros::RegrasArrefecimento;
use crate::valores::Temperatura;

/// Leitura do termômetro: valor ou sensor aberto (desligado, fio partido).
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum LeituraTermometro {
    Valor(Temperatura),
    Aberto,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct EstadoArrefecimento {
    pub ventoinha: bool,
    pub sensor_aberto: bool,
    pub temperatura_alta: bool,
}

/// O único estado é a ventoinha (a histerese depende de como ela estava).
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Arrefecimento {
    ventoinha: bool,
}

/// Histerese pura: liga em `liga`, desliga em `desliga`, entre os dois mantém.
pub fn ventoinha(estava: bool, t: Temperatura, r: &RegrasArrefecimento) -> bool {
    if t >= r.liga {
        true
    } else if t <= r.desliga {
        false
    } else {
        estava
    }
}

impl Arrefecimento {
    #[must_use]
    pub fn com(self, leitura: LeituraTermometro, r: &RegrasArrefecimento) -> (Self, EstadoArrefecimento) {
        let e = match leitura {
            // sem saber a temperatura, a ventoinha fica ligada: protege o motor
            LeituraTermometro::Aberto => EstadoArrefecimento { ventoinha: true, sensor_aberto: true, temperatura_alta: false },
            LeituraTermometro::Valor(t) => EstadoArrefecimento {
                ventoinha: ventoinha(self.ventoinha, t, r),
                sensor_aberto: false,
                temperatura_alta: t >= r.alta,
            },
        };
        (Arrefecimento { ventoinha: e.ventoinha }, e)
    }
}

#[cfg(test)]
mod testes {
    use super::*;

    fn r() -> RegrasArrefecimento {
        RegrasArrefecimento { liga: Temperatura(98), desliga: Temperatura(94), alta: Temperatura(110) }
    }

    #[test]
    fn ventoinha_com_histerese() {
        // (temperatura, ventoinha esperada) em sequência
        let seq = [(90, false), (97, false), (98, true), (95, true), (94, false), (96, false)];
        seq.iter().fold(Arrefecimento::default(), |a, &(c, esperado)| {
            let (a, e) = a.com(LeituraTermometro::Valor(Temperatura(c)), &r());
            assert_eq!(e.ventoinha, esperado, "{c} °C");
            a
        });
    }

    #[test]
    fn sensor_aberto_liga_ventoinha_e_avisa() {
        let (_, e) = Arrefecimento::default().com(LeituraTermometro::Aberto, &r());
        assert!(e.ventoinha && e.sensor_aberto);
    }

    #[test]
    fn temperatura_alta() {
        let alta = |c| Arrefecimento::default().com(LeituraTermometro::Valor(Temperatura(c)), &r()).1.temperatura_alta;
        assert!(!alta(109));
        assert!(alta(110));
    }
}
