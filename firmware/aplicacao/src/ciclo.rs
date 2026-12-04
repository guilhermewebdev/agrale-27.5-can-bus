//! O caso de uso: um ciclo da caixa traseira, como função pura.

use dominio::arrefecimento::{Arrefecimento, LeituraTermometro};
use dominio::combustivel::Tanque;
use dominio::energia::Bateria;
use dominio::motor::Motor;
use dominio::painel::{self, Avisos, Luzes, Oleo, Situacao};
use dominio::parametros::Parametros;
use dominio::sinalizacao::{self, Pedidos, Sinais};
use dominio::valores::{Instante, Resistencia, Temperatura, Tensao};

/// Tudo o que a caixa sabe do mundo neste ciclo, em valores do domínio.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Leitura {
    pub termometro: LeituraTermometro,
    pub bateria: Tensao,
    pub boia: Resistencia,
    pub pulsos_estator: u16,
    pub pedidos: Pedidos,
    pub neutro: bool,
    pub oleo_sem_pressao: bool,
}

/// Decisões do ciclo.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Comandos {
    pub sinais: Sinais,
    pub ventoinha: bool,
    pub luzes: Luzes,
    /// Nível para o marcador de combustível do painel (0–100 %).
    pub nivel_pct: u8,
}

/// Para mostrar e registrar (Bluetooth, terminal do simulador); não comanda nada.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Diagnostico {
    pub avisos: Avisos,
    pub temperatura: Option<Temperatura>,
    pub bateria: Tensao,
    pub motor_girando: bool,
}

/// Estado de todos os contextos entre um ciclo e o próximo (valor imutável; cada ciclo devolve um novo).
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Estado {
    ligou: Option<Instante>,
    motor: Motor,
    arrefecimento: Arrefecimento,
    bateria: Bateria,
    tanque: Tanque,
    oleo: Oleo,
}

#[must_use]
pub fn ciclo(e: Estado, l: &Leitura, agora: Instante, p: &Parametros) -> (Estado, Comandos, Diagnostico) {
    let ligou = e.ligou.unwrap_or(agora);
    let (motor, girando) = e.motor.com_pulsos(l.pulsos_estator, agora, &p.motor);
    let (arrefecimento, arref) = e.arrefecimento.com(l.termometro, &p.arrefecimento);
    let (bateria, energia) = e.bateria.com(l.bateria, girando, agora, &p.energia);
    let (tanque, comb) = e.tanque.com(l.boia, agora, &p.combustivel);
    let (oleo, oleo_critico) = e.oleo.com(l.oleo_sem_pressao, girando, agora, &p.painel);

    let avisos = Avisos {
        sensor_temperatura_aberto: arref.sensor_aberto,
        temperatura_alta: arref.temperatura_alta,
        sem_carga: energia.sem_carga,
        tensao_alta: energia.tensao_alta,
        corte_sobretensao: energia.corte,
        oleo_com_motor_girando: oleo_critico,
    };
    let situacao = Situacao { avisos, oleo_sem_pressao: l.oleo_sem_pressao, neutro: l.neutro, reserva: comb.reserva };
    let em_teste = agora.desde(ligou) < p.painel.teste_luzes;

    let comandos = Comandos {
        sinais: sinalizacao::sinais(l.pedidos, energia.corte),
        ventoinha: arref.ventoinha,
        luzes: painel::luzes(&situacao, em_teste, agora, &p.painel),
        nivel_pct: comb.nivel_pct,
    };
    let temperatura = match l.termometro {
        LeituraTermometro::Valor(t) => Some(t),
        LeituraTermometro::Aberto => None,
    };
    let diag = Diagnostico { avisos, temperatura, bateria: l.bateria, motor_girando: girando };
    let novo = Estado { ligou: Some(ligou), motor, arrefecimento, bateria, tanque, oleo };
    (novo, comandos, diag)
}

#[cfg(test)]
mod testes {
    use super::*;

    fn normal() -> Leitura {
        Leitura {
            termometro: LeituraTermometro::Valor(Temperatura(85)),
            bateria: Tensao(14_200),
            boia: Resistencia(120),
            pulsos_estator: 10,
            pedidos: Pedidos::default(),
            neutro: false,
            oleo_sem_pressao: false,
        }
    }

    #[test]
    fn e_pura_mesma_entrada_mesmo_resultado() {
        let p = Parametros::default();
        let a = ciclo(Estado::default(), &normal(), Instante(5_000), &p);
        let b = ciclo(Estado::default(), &normal(), Instante(5_000), &p);
        assert_eq!(a, b);
    }

    #[test]
    fn teste_das_luzes_so_no_comeco() {
        let p = Parametros::default();
        let (e, c, _) = ciclo(Estado::default(), &normal(), Instante(1_000), &p);
        assert!(c.luzes.alerta && c.luzes.oleo);
        let (_, c, _) = ciclo(e, &normal(), Instante(3_100), &p);
        assert_eq!(c.luzes, Luzes::default());
    }
}
