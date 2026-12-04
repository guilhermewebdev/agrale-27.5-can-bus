//! Comandos -> pinos e bytes da cadeia de 74HC595.

use aplicacao::ciclo::Comandos;

/// Estado dos pinos de saída da ESP32 e bytes dos registradores de deslocamento.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct SaidasPlaca {
    /// GPIO11/12: setas traseiras; GPIO13: freio; GPIO14: ventoinha.
    pub gpio_seta_te: bool,
    pub gpio_seta_td: bool,
    pub gpio_freio: bool,
    pub gpio_ventoinha: bool,
    /// Ordem de envio: `[U13, U12]` (o primeiro byte enviado termina no U13). Bit 0 = QA … bit 7 = QH.
    /// U12: ESC0..ESC7, liga o transistor de um degrau da escada (curto do degrau para baixo).
    /// U13: QA buzina, QB óleo, QC neutro, QD alerta, QE reserva.
    pub bytes_595: [u8; 2],
}

/// Degraus da escada do mostrador: 0 = 0 Ω … 8 = nenhum transistor ligado (resistência máxima, ~190 Ω).
pub const DEGRAUS: u8 = 8;

/// Nível (%) -> degrau. `cheio_resistencia_alta`: o marcador do painel mostra cheio com resistência alta.
pub fn degrau(nivel_pct: u8, cheio_resistencia_alta: bool) -> u8 {
    let d = ((nivel_pct.min(100) as u16 * DEGRAUS as u16 + 50) / 100) as u8;
    if cheio_resistencia_alta { d } else { DEGRAUS - d }
}

pub fn traduzir(c: &Comandos, cheio_resistencia_alta: bool) -> SaidasPlaca {
    let d = degrau(c.nivel_pct, cheio_resistencia_alta);
    let escada = if d < DEGRAUS { 1u8 << d } else { 0 };
    let l = &c.luzes;
    let painel = c.sinais.buzina as u8
        | (l.oleo as u8) << 1
        | (l.neutro as u8) << 2
        | (l.alerta as u8) << 3
        | (l.reserva as u8) << 4;
    SaidasPlaca {
        gpio_seta_te: c.sinais.seta_esquerda,
        gpio_seta_td: c.sinais.seta_direita,
        gpio_freio: c.sinais.freio,
        gpio_ventoinha: c.ventoinha,
        bytes_595: [painel, escada],
    }
}

#[cfg(test)]
mod testes {
    use super::*;
    use dominio::painel::Luzes;
    use dominio::sinalizacao::Sinais;

    #[test]
    fn bits_do_painel_e_da_escada() {
        let c = Comandos {
            sinais: Sinais { buzina: true, ..Default::default() },
            luzes: Luzes { alerta: true, reserva: true, ..Default::default() },
            nivel_pct: 50,
            ..Default::default()
        };
        let s = traduzir(&c, true);
        assert_eq!(s.bytes_595, [0b1_1001, 1 << 4]);
    }

    #[test]
    fn degrau_nas_pontas_e_invertido() {
        assert_eq!(degrau(0, true), 0);
        assert_eq!(degrau(100, true), 8);
        assert_eq!(degrau(100, false), 0);
        assert_eq!(traduzir(&Comandos { nivel_pct: 100, ..Default::default() }, true).bytes_595[1], 0);
    }
}
