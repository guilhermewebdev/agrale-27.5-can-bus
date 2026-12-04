//! Energia: tensão da bateria com e sem o motor girando -> carga, regulador com defeito e corte por sobretensão.

use crate::parametros::RegrasEnergia;
use crate::tempo::Confirmacao;
use crate::valores::{Instante, Tensao};

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct EstadoEnergia {
    pub sem_carga: bool,
    pub tensao_alta: bool,
    /// Sobretensão forte e demorada: cortar as cargas não essenciais.
    pub corte: bool,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Bateria {
    sem_carga: Confirmacao,
    alta: Confirmacao,
    corte_conf: Confirmacao,
    corte: bool,
}

impl Bateria {
    #[must_use]
    pub fn com(self, v: Tensao, girando: bool, agora: Instante, r: &RegrasEnergia) -> (Self, EstadoEnergia) {
        let (sem_carga_c, sem_carga) = self.sem_carga.com(girando && v < r.sem_carga, agora, r.sem_carga_apos);
        let (alta_c, tensao_alta) = self.alta.com(v > r.alta, agora, r.alta_apos);
        let (corte_c, cortar) = self.corte_conf.com(v > r.corte, agora, r.corte_apos);
        // trava no corte e só solta quando a tensão volta ao normal
        let corte = cortar || (self.corte && v >= r.alta);
        let b = Bateria { sem_carga: sem_carga_c, alta: alta_c, corte_conf: corte_c, corte };
        (b, EstadoEnergia { sem_carga, tensao_alta, corte })
    }
}

#[cfg(test)]
mod testes {
    use super::*;
    use crate::parametros::Parametros;

    /// Aplica uma sequência (mV, girando, instante) e devolve os estados.
    fn seq(passos: &[(u32, bool, u32)]) -> std::vec::Vec<EstadoEnergia> {
        let r = Parametros::default().energia;
        passos
            .iter()
            .scan(Bateria::default(), |b, &(mv, g, t)| {
                let (nb, e) = b.com(Tensao(mv), g, Instante(t), &r);
                *b = nb;
                Some(e)
            })
            .collect()
    }

    #[test]
    fn sem_carga_so_com_motor_girando_e_depois_da_espera() {
        let e = seq(&[(12_300, false, 0), (12_300, false, 60_000), (12_300, true, 61_000), (12_300, true, 76_000),
                      (14_200, true, 77_000)]);
        let s: std::vec::Vec<bool> = e.iter().map(|e| e.sem_carga).collect();
        assert_eq!(s, [false, false, false, true, false]);
    }

    #[test]
    fn corte_por_sobretensao_trava_ate_a_tensao_baixar() {
        let e = seq(&[(17_000, true, 0), (17_000, true, 2_999), (17_000, true, 3_000), (16_000, true, 4_000),
                      (14_400, true, 5_000)]);
        let s: std::vec::Vec<bool> = e.iter().map(|e| e.corte).collect();
        assert_eq!(s, [false, false, true, true, false]);
    }

    #[test]
    fn pico_curto_nao_corta() {
        let e = seq(&[(20_000, true, 0), (14_000, true, 1_000), (20_000, true, 2_000), (20_000, true, 4_000)]);
        assert!(e.iter().all(|e| !e.corte));
    }
}
