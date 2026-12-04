//! Painel: luzes de óleo, neutro, alerta e reserva.

use crate::parametros::RegrasPainel;
use crate::tempo::Confirmacao;
use crate::valores::{Duracao, Instante};

/// Motivos da luz de alerta (também servem de diagnóstico, por exemplo pelo Bluetooth no futuro).
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Avisos {
    pub sensor_temperatura_aberto: bool,
    pub temperatura_alta: bool,
    pub sem_carga: bool,
    pub tensao_alta: bool,
    pub corte_sobretensao: bool,
    pub oleo_com_motor_girando: bool,
}

impl Avisos {
    pub fn algum(&self) -> bool {
        self.sensor_temperatura_aberto || self.sem_carga || self.tensao_alta || self.grave()
    }
    /// Graves: a luz pisca em vez de ficar acesa.
    pub fn grave(&self) -> bool {
        self.temperatura_alta || self.corte_sobretensao || self.oleo_com_motor_girando
    }
}

/// O que o painel precisa saber neste ciclo.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Situacao {
    pub avisos: Avisos,
    pub oleo_sem_pressao: bool,
    pub neutro: bool,
    pub reserva: bool,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Luzes {
    pub oleo: bool,
    pub neutro: bool,
    pub alerta: bool,
    pub reserva: bool,
}

/// Fase do pisca: função pura do instante (todas as luzes piscando juntas ficam sincronizadas).
pub fn fase_pisca(agora: Instante, meio: Duracao) -> bool {
    (agora.0 / meio.0.max(1)) % 2 == 0
}

/// Luzes a partir da situação; `em_teste` = primeiros segundos depois de ligar (todas acesas).
pub fn luzes(s: &Situacao, em_teste: bool, agora: Instante, r: &RegrasPainel) -> Luzes {
    let alerta = if s.avisos.grave() { fase_pisca(agora, r.pisca_alerta) } else { s.avisos.algum() };
    Luzes {
        oleo: em_teste || s.oleo_sem_pressao,
        neutro: em_teste || s.neutro,
        alerta: em_teste || alerta,
        reserva: em_teste || s.reserva,
    }
}

/// Estado do óleo: sem pressão é normal com o motor parado; girando por um tempo vira aviso grave.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Oleo(Confirmacao);

impl Oleo {
    #[must_use]
    pub fn com(self, sem_pressao: bool, girando: bool, agora: Instante, r: &RegrasPainel) -> (Self, bool) {
        let (c, critico) = self.0.com(sem_pressao && girando, agora, r.oleo_apos);
        (Oleo(c), critico)
    }
}

#[cfg(test)]
mod testes {
    use super::*;
    use crate::parametros::Parametros;

    fn r() -> RegrasPainel {
        Parametros::default().painel
    }

    #[test]
    fn teste_das_lampadas() {
        let s = Situacao::default();
        let l = luzes(&s, true, Instante(0), &r());
        assert!(l.oleo && l.neutro && l.alerta && l.reserva);
        assert_eq!(luzes(&s, false, Instante(0), &r()), Luzes::default());
    }

    #[test]
    fn alerta_grave_pisca_e_leve_fica_aceso() {
        let leve = Situacao { avisos: Avisos { sem_carga: true, ..Default::default() }, ..Default::default() };
        assert!(luzes(&leve, false, Instante(10_000), &r()).alerta);
        assert!(luzes(&leve, false, Instante(10_500), &r()).alerta);
        let grave = Situacao { avisos: Avisos { temperatura_alta: true, ..Default::default() }, ..Default::default() };
        assert_ne!(luzes(&grave, false, Instante(10_000), &r()).alerta, luzes(&grave, false, Instante(10_500), &r()).alerta);
    }

    #[test]
    fn oleo_parado_nao_e_aviso() {
        let passos = [(false, 0, false), (false, 60_000, false), (true, 61_000, false), (true, 64_000, true)];
        passos.iter().fold(Oleo::default(), |o, &(girando, ms, esperado)| {
            let (o, c) = o.com(true, girando, Instante(ms), &r());
            assert_eq!(c, esperado, "t={ms}");
            o
        });
    }
}
