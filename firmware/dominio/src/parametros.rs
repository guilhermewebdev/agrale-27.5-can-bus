//! Parâmetros ajustáveis de todos os contextos (sem trimpot: ficam no firmware e, no futuro, no Bluetooth).

use crate::valores::{Duracao, Resistencia, Temperatura, Tensao};

#[derive(Clone, Copy, Debug)]
pub struct RegrasMotor {
    /// Sem pulsos do estator por esse tempo: motor parado.
    pub parado_apos: Duracao,
}

#[derive(Clone, Copy, Debug)]
pub struct RegrasArrefecimento {
    /// Liga e desliga a ventoinha (histerese). O comparador U8 da placa liga sozinho por volta de 99 °C, de reserva.
    pub liga: Temperatura,
    pub desliga: Temperatura,
    /// Acende o alerta piscando.
    pub alta: Temperatura,
}

#[derive(Clone, Copy, Debug)]
pub struct RegrasEnergia {
    /// Abaixo disso com o motor girando, por `sem_carga_apos`: o estator/regulador não está carregando.
    pub sem_carga: Tensao,
    pub sem_carga_apos: Duracao,
    /// Acima disso por `alta_apos`: regulador com defeito (alerta).
    pub alta: Tensao,
    pub alta_apos: Duracao,
    /// Acima disso por `corte_apos`: corta as cargas não essenciais. Volta abaixo de `alta`.
    pub corte: Tensao,
    pub corte_apos: Duracao,
}

#[derive(Clone, Copy, Debug)]
pub struct RegrasCombustivel {
    /// Resistência da boia com o tanque vazio e cheio (o sentido depende da boia instalada).
    pub vazio: Resistencia,
    pub cheio: Resistencia,
    /// Nível (0–100 %) abaixo do qual acende a reserva, depois de `reserva_apos` (o combustível balança).
    pub reserva_pct: u8,
    pub reserva_apos: Duracao,
}

#[derive(Clone, Copy, Debug)]
pub struct RegrasPainel {
    /// Todas as luzes acesas ao ligar a ignição (teste das lâmpadas).
    pub teste_luzes: Duracao,
    /// Meio período do pisca do alerta grave.
    pub pisca_alerta: Duracao,
    /// Óleo sem pressão com o motor girando por esse tempo: alerta grave.
    pub oleo_apos: Duracao,
}

#[derive(Clone, Copy, Debug)]
pub struct Parametros {
    pub motor: RegrasMotor,
    pub arrefecimento: RegrasArrefecimento,
    pub energia: RegrasEnergia,
    pub combustivel: RegrasCombustivel,
    pub painel: RegrasPainel,
}

impl Default for Parametros {
    fn default() -> Self {
        Parametros {
            motor: RegrasMotor { parado_apos: Duracao(500) },
            arrefecimento: RegrasArrefecimento {
                liga: Temperatura(98),
                desliga: Temperatura(94),
                alta: Temperatura(110),
            },
            energia: RegrasEnergia {
                sem_carga: Tensao(12_800),
                sem_carga_apos: Duracao::segundos(15),
                alta: Tensao(15_500),
                alta_apos: Duracao::segundos(5),
                corte: Tensao(16_500),
                corte_apos: Duracao::segundos(3),
            },
            combustivel: RegrasCombustivel {
                vazio: Resistencia(10),
                cheio: Resistencia(180),
                reserva_pct: 15,
                reserva_apos: Duracao::segundos(10),
            },
            painel: RegrasPainel {
                teste_luzes: Duracao::segundos(2),
                pisca_alerta: Duracao(500),
                oleo_apos: Duracao::segundos(3),
            },
        }
    }
}
