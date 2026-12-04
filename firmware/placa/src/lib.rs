//! Camada anticorrupção da placa traseira: traduz o hardware (milivolts, contatos, pulsos, 74HC595) para o
//! domínio e de volta, com funções puras. Valores dos componentes de kicad/gerar_kicad.py.
#![cfg_attr(not(test), no_std)]

pub mod conversao;
pub mod saidas;

use aplicacao::ciclo::Leitura;
use dominio::sinalizacao::Pedidos;

/// O que a camada de hardware lê nos pinos, sem interpretação.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct LeiturasBrutas {
    /// mV nos pinos do ADC: ADC_NTC (GPIO1), NTC_RAW (GPIO4), ADC_COMB (GPIO2), ADC_VBAT (GPIO5).
    pub adc_ntc_mv: u16,
    pub ntc_raw_mv: u16,
    pub adc_comb_mv: u16,
    pub adc_vbat_mv: u16,
    /// Pulsos do estator (GPIO8) desde a última leitura.
    pub pulsos_estator: u16,
    /// Nível lógico dos GPIO de entrada (gerar_kicad.py `entrada`). Comandos que ligam 12 V (setas, freio,
    /// buzina): o 2N7002 conduz e o pino vai a 0 quando ativo. Sensores que fecham para a massa (neutro, óleo):
    /// a porta fica sem tensão, o 2N7002 corta e o pull-up leva o pino a 1 quando ativo.
    pub gpio_seta_e: bool,
    pub gpio_seta_d: bool,
    pub gpio_freio_d: bool,
    pub gpio_buzina: bool,
    pub gpio_neutro: bool,
    pub gpio_oleo: bool,
}

pub fn interpretar(b: &LeiturasBrutas) -> Leitura {
    Leitura {
        termometro: conversao::termometro(b.adc_ntc_mv, b.ntc_raw_mv),
        bateria: conversao::bateria(b.adc_vbat_mv),
        boia: conversao::boia(b.adc_comb_mv),
        pulsos_estator: b.pulsos_estator,
        pedidos: Pedidos {
            seta_esquerda: !b.gpio_seta_e,
            seta_direita: !b.gpio_seta_d,
            freio_dianteiro: !b.gpio_freio_d,
            buzina: !b.gpio_buzina,
        },
        neutro: b.gpio_neutro,
        oleo_sem_pressao: b.gpio_oleo,
    }
}

#[cfg(test)]
mod testes {
    use super::*;

    #[test]
    fn polaridade_das_entradas() {
        // nada acionado: comandos de 12 V em repouso deixam o pino em 1; sensores de massa abertos deixam em 0
        let repouso = LeiturasBrutas {
            gpio_seta_e: true, gpio_seta_d: true, gpio_freio_d: true, gpio_buzina: true,
            gpio_neutro: false, gpio_oleo: false, ..Default::default()
        };
        let l = interpretar(&repouso);
        assert_eq!(l.pedidos, Pedidos::default());
        assert!(!l.neutro && !l.oleo_sem_pressao);
        let l = interpretar(&LeiturasBrutas { gpio_seta_e: false, gpio_neutro: true, ..repouso });
        assert!(l.pedidos.seta_esquerda && l.neutro);
    }
}
