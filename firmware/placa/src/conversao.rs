//! Leituras do ADC -> valores do domínio, só com inteiros (tabela no lugar de logaritmo).

use dominio::arrefecimento::LeituraTermometro;
use dominio::valores::{Resistencia, Temperatura, Tensao};

/// NTC_RAW acima disso: termômetro desligado ou fio partido (com o motor frio fica perto de 1,2 V).
pub const NTC_ABERTO_MV: u16 = 2800;

/// ADC_NTC (mV) -> °C. Termômetro de baixa resistência (~127 Ω a 13 °C, B ≈ 5000) alimentado por R1 (220 Ω, 3,3 V)
/// e amplificado 16× por U9. Mesmo modelo de simulacao/simular.py. Abaixo de ~55 °C o amplificador satura.
const TABELA_NTC: [(u16, i16); 17] = [
    (3067, 55), (2470, 60), (1997, 65), (1622, 70), (1323, 75), (1085, 80), (893, 85), (739, 90), (615, 95),
    (513, 100), (431, 105), (363, 110), (307, 115), (261, 120), (223, 125), (191, 130), (164, 135),
];

pub fn temperatura(mv: u16) -> Temperatura {
    let t = &TABELA_NTC;
    let c = t
        .windows(2)
        .find(|par| mv >= par[1].0)
        .map(|par| {
            let ((m0, c0), (m1, c1)) = (par[0], par[1]);
            let m = mv.min(m0);
            c0 + ((m0 - m) as i32 * (c1 - c0) as i32 / (m0 - m1) as i32) as i16
        })
        .unwrap_or(t[t.len() - 1].1);
    Temperatura(c)
}

pub fn termometro(adc_ntc_mv: u16, ntc_raw_mv: u16) -> LeituraTermometro {
    if ntc_raw_mv >= NTC_ABERTO_MV {
        LeituraTermometro::Aberto
    } else {
        LeituraTermometro::Valor(temperatura(adc_ntc_mv))
    }
}

/// ADC_VBAT -> bateria: divisor R71 100k / R72 18k.
pub fn bateria(mv: u16) -> Tensao {
    Tensao(mv as u32 * 118 / 18)
}

/// ADC_COMB -> boia: R20 470 Ω do 3,3 V e R22 33 Ω em série com a boia.
/// V = 3,3 · (33 + R) / (503 + R)  =>  R = (503·V − 108,9) / (3,3 − V)
pub fn boia(mv: u16) -> Resistencia {
    let v = mv.min(3299) as i64;
    Resistencia(((v * 503 - 108_900) / (3300 - v)).clamp(0, 1000) as u32)
}

#[cfg(test)]
mod testes {
    use super::*;

    /// Modelo físico (com ponto flutuante) para conferir a tabela inteira.
    fn adc_ntc(c: f64) -> u16 {
        let r = 127.0 * (5000.0 * (1.0 / (c + 273.15) - 1.0 / 286.15)).exp();
        ((16.0 * 3.3 * r / (220.0 + r)).min(3.3) * 1000.0) as u16
    }

    #[test]
    fn temperatura_bate_com_o_modelo_fisico() {
        for c in 56..135 {
            let lida = temperatura(adc_ntc(c as f64)).0;
            assert!((lida - c).abs() <= 1, "{c} °C lido como {lida}");
        }
    }

    #[test]
    fn temperatura_satura_nas_pontas() {
        assert_eq!(temperatura(3300), Temperatura(55));
        assert_eq!(temperatura(0), Temperatura(135));
    }

    #[test]
    fn sensor_aberto() {
        assert_eq!(termometro(3300, 3300), LeituraTermometro::Aberto);
    }

    #[test]
    fn bateria_e_boia() {
        assert_eq!(bateria(2169).0 / 100, 142); // 14,2 V
        for r in [0u32, 10, 95, 180, 300] {
            let mv = (3300.0 * (33.0 + r as f64) / (503.0 + r as f64)) as u16;
            assert!(boia(mv).0.abs_diff(r) <= 2, "{r} Ω lido como {:?}", boia(mv));
        }
    }
}
