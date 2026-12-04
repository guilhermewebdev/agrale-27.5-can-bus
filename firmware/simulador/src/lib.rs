//! Adaptador de PC: a "protoboard virtual" da caixa traseira.
//!
//! [`Moto`] é o mundo físico (valor imutável; cenários criam versões novas com `..`). [`Chicote`], [`Cargas`] e
//! [`RelogioSimulado`] implementam as portas da aplicação: gera os milivolts e níveis de pino com as fórmulas físicas dos componentes (não com as
//! tabelas do firmware, para que um erro de conversão apareça), passa pela camada anticorrupção da placa e
//! guarda o que cada saída fez.

use aplicacao::ciclo::{Comandos, Diagnostico, Estado, Leitura};
use aplicacao::portas::{executar, Atuadores, Relogio, Sensores};
use dominio::parametros::Parametros;
use dominio::valores::Instante;
use placa::saidas::{traduzir, SaidasPlaca};
use placa::LeiturasBrutas;

/// Estado físico da moto.
#[derive(Clone, Copy, Debug)]
pub struct Moto {
    pub vbat: f64,
    pub rpm: f64,
    pub temperatura_c: f64,
    /// Termômetro desligado / fio partido.
    pub sensor_aberto: bool,
    /// Resistência da boia (Ω).
    pub boia_ohms: f64,
    /// Chave de seta no punho (a frente pisca com o NE555 e a traseira acompanha a lâmpada da frente).
    pub chave_seta_e: bool,
    pub chave_seta_d: bool,
    pub freio_dianteiro: bool,
    pub botao_buzina: bool,
    pub neutro: bool,
    pub oleo_sem_pressao: bool,
}

impl Default for Moto {
    /// Ignição recém-ligada, motor parado, em neutro.
    fn default() -> Self {
        Moto {
            vbat: 12.6,
            rpm: 0.0,
            temperatura_c: 25.0,
            sensor_aberto: false,
            boia_ohms: 150.0,
            chave_seta_e: false,
            chave_seta_d: false,
            freio_dianteiro: false,
            botao_buzina: false,
            neutro: true,
            oleo_sem_pressao: true,
        }
    }
}

impl Moto {
    /// Motor em funcionamento normal, em marcha.
    pub fn rodando() -> Self {
        Moto { vbat: 14.2, rpm: 4000.0, temperatura_c: 85.0, neutro: false, oleo_sem_pressao: false, ..Moto::default() }
    }
}

/// Pulsos do estator por volta do virabrequim.
pub const PULSOS_POR_VOLTA: f64 = 6.0;
/// Pisca da frente (NE555): ciclos por minuto, como em simulacao/simular.py.
pub const PISCA_POR_MINUTO: f64 = 91.0;

/// Lâmpada da seta da frente acesa neste instante (o pisca começa aceso ao ligar a chave).
pub fn pisca_frente(chave: bool, desde_ms: u32) -> bool {
    let periodo = 60_000.0 / PISCA_POR_MINUTO;
    chave && (desde_ms as f64 % periodo) < periodo / 2.0
}

/// Pinos e ADC como a ESP32 os veria, a partir da física (função pura).
pub fn pinos(m: &Moto, desde_seta_ms: u32, pulsos: u16) -> LeiturasBrutas {
    let mv = |v: f64| (v * 1000.0).clamp(0.0, 3300.0) as u16;
    let (raw, amp) = if m.sensor_aberto {
        (3.3, 3.3)
    } else {
        let r = 127.0 * (5000.0 * (1.0 / (m.temperatura_c + 273.15) - 1.0 / 286.15)).exp();
        let v = 3.3 * r / (220.0 + r);
        (v, (16.0 * v).min(3.3))
    };
    LeiturasBrutas {
        adc_ntc_mv: mv(amp),
        ntc_raw_mv: mv(raw),
        adc_comb_mv: mv(3.3 * (33.0 + m.boia_ohms) / (503.0 + m.boia_ohms)),
        // a ESP32 lê no máximo ~3,1 V
        adc_vbat_mv: mv((m.vbat * 18.0 / 118.0).min(3.1)),
        pulsos_estator: pulsos,
        // comandos de 12 V: pino em 0 quando ativo; sensores de massa: pino em 1 quando ativo
        gpio_seta_e: !pisca_frente(m.chave_seta_e, desde_seta_ms),
        gpio_seta_d: !pisca_frente(m.chave_seta_d, desde_seta_ms),
        gpio_freio_d: !m.freio_dianteiro,
        gpio_buzina: !m.botao_buzina,
        gpio_neutro: m.neutro,
        gpio_oleo: m.oleo_sem_pressao,
    }
}

/// Adaptador de entrada: a moto vista pelos pinos.
pub struct Chicote {
    pub moto: Moto,
    pub agora_ms: u32,
    pub passo_ms: u32,
    seta_desde: Option<u32>,
    resto_pulsos: f64,
}

impl Sensores for Chicote {
    fn ler(&mut self) -> Leitura {
        let seta = self.moto.chave_seta_e || self.moto.chave_seta_d;
        let desde = match (seta, self.seta_desde) {
            (false, _) => {
                self.seta_desde = None;
                0
            }
            (true, None) => {
                self.seta_desde = Some(self.agora_ms);
                0
            }
            (true, Some(t)) => self.agora_ms - t,
        };
        self.resto_pulsos += self.moto.rpm / 60.0 * PULSOS_POR_VOLTA * self.passo_ms as f64 / 1000.0;
        let pulsos = self.resto_pulsos.floor();
        self.resto_pulsos -= pulsos;
        placa::interpretar(&pinos(&self.moto, desde, pulsos as u16))
    }
}

/// Adaptador de saída: guarda o que foi comandado e como ficaram os pinos e os 74HC595.
#[derive(Default)]
pub struct Cargas {
    pub comandos: Comandos,
    pub saidas: SaidasPlaca,
    /// Marcador do painel mostra cheio com resistência alta.
    pub mostrador_cheio_alto: bool,
}

impl Atuadores for Cargas {
    fn aplicar(&mut self, c: &Comandos) {
        self.comandos = *c;
        self.saidas = traduzir(c, self.mostrador_cheio_alto);
    }
}

pub struct RelogioSimulado(pub u32);

impl Relogio for RelogioSimulado {
    fn agora(&self) -> Instante {
        Instante(self.0)
    }
}

/// Uma ligação da ignição: chicote, cargas, estado da lógica e parâmetros.
pub struct Sessao {
    pub chicote: Chicote,
    pub cargas: Cargas,
    pub estado: Estado,
    pub p: Parametros,
    pub diag: Option<Diagnostico>,
}

impl Sessao {
    pub fn nova(moto: Moto) -> Self {
        Sessao::com_parametros(moto, Parametros::default())
    }

    pub fn com_parametros(moto: Moto, p: Parametros) -> Self {
        Sessao {
            chicote: Chicote { moto, agora_ms: 0, passo_ms: 10, seta_desde: None, resto_pulsos: 0.0 },
            cargas: Cargas { mostrador_cheio_alto: true, ..Default::default() },
            estado: Estado::default(),
            p,
            diag: None,
        }
    }

    pub fn moto(&mut self, m: Moto) {
        self.chicote.moto = m;
    }

    pub fn comandos(&self) -> Comandos {
        self.cargas.comandos
    }

    /// Um ciclo pela casca da aplicação.
    pub fn passo(&mut self) -> Comandos {
        self.chicote.agora_ms += self.chicote.passo_ms;
        let relogio = RelogioSimulado(self.chicote.agora_ms);
        let (e, d) = executar(self.estado, &self.p, &mut self.chicote, &mut self.cargas, &relogio);
        self.estado = e;
        self.diag = Some(d);
        self.cargas.comandos
    }

    /// Roda por `ms` e devolve a sequência de comandos (um por ciclo).
    pub fn rodar(&mut self, ms: u32) -> Vec<Comandos> {
        (0..ms / self.chicote.passo_ms).map(|_| self.passo()).collect()
    }
}

/// Quantas vezes uma saída acendeu (bordas de subida) numa sequência de comandos.
pub fn acendimentos(seq: &[Comandos], saida: impl Fn(&Comandos) -> bool) -> usize {
    seq.windows(2).filter(|w| !saida(&w[0]) && saida(&w[1])).count()
}

/// Uma linha legível do painel e das cargas, para o modo protoboard.
pub fn linha(t_ms: u32, c: &Comandos, d: &Diagnostico) -> String {
    let o = |b: bool, ch: &'static str| if b { ch } else { "·" };
    let s = &c.sinais;
    let l = &c.luzes;
    let temp = d.temperatura.map_or("aberto".to_string(), |t| format!("{:>3}°C", t.0));
    format!(
        "{:>6.1}s  seta[{}{}] freio[{}] buzina[{}] ventoinha[{}] | óleo[{}] neutro[{}] alerta[{}] reserva[{}] | comb {:>3}% | {} {:>4.1} V{}",
        t_ms as f64 / 1000.0,
        o(s.seta_esquerda, "E"), o(s.seta_direita, "D"), o(s.freio, "#"), o(s.buzina, "B"), o(c.ventoinha, "V"),
        o(l.oleo, "O"), o(l.neutro, "N"), o(l.alerta, "!"), o(l.reserva, "R"),
        c.nivel_pct, temp, d.bateria.0 as f64 / 1000.0,
        if d.motor_girando { " girando" } else { "" }
    )
}
