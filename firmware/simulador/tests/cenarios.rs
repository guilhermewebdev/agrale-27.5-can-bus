//! Cenários de ponta a ponta: moto simulada -> pinos -> placa -> aplicação -> domínio -> saídas.

use simulador::{acendimentos, Moto, Sessao, PISCA_POR_MINUTO};

/// Sessão já passada do teste das lâmpadas.
fn ligada(m: Moto) -> Sessao {
    let mut s = Sessao::nova(m);
    s.rodar(3_000);
    s
}

#[test]
fn teste_das_lampadas_ao_ligar_e_apaga_depois() {
    let mut s = Sessao::nova(Moto::rodando());
    let c = s.passo();
    assert!(c.luzes.oleo && c.luzes.neutro && c.luzes.alerta && c.luzes.reserva);
    s.rodar(3_000);
    let c = s.comandos();
    assert!(!c.luzes.oleo && !c.luzes.neutro && !c.luzes.alerta && !c.luzes.reserva);
}

#[test]
fn ignicao_ligada_motor_parado_oleo_e_neutro_acesos_sem_alerta() {
    let s = ligada(Moto::default());
    let c = s.comandos();
    assert!(c.luzes.oleo && c.luzes.neutro);
    assert!(!c.luzes.alerta, "óleo sem pressão com motor parado é normal");
}

#[test]
fn seta_traseira_acompanha_o_pisca_da_frente() {
    let mut s = ligada(Moto::rodando());
    s.moto(Moto { chave_seta_e: true, ..Moto::rodando() });
    let seq = s.rodar(10_000);
    let piscadas = acendimentos(&seq, |c| c.sinais.seta_esquerda);
    let esperado = (PISCA_POR_MINUTO / 6.0).round() as usize;
    assert!(piscadas.abs_diff(esperado) <= 1, "{piscadas} piscadas em 10 s, esperado ~{esperado}");
    assert!(seq.iter().all(|c| !c.sinais.seta_direita));
}

#[test]
fn freio_dianteiro_acende_a_luz_de_freio() {
    let mut s = ligada(Moto::rodando());
    s.moto(Moto { freio_dianteiro: true, ..Moto::rodando() });
    assert!(s.passo().sinais.freio);
}

#[test]
fn motor_esquentando_liga_e_desliga_a_ventoinha() {
    let mut s = ligada(Moto::rodando());
    assert!(!s.comandos().ventoinha);
    for t in [90.0, 95.0, 99.0] {
        s.moto(Moto { temperatura_c: t, ..Moto::rodando() });
        s.rodar(100);
    }
    assert!(s.comandos().ventoinha, "99 °C liga");
    s.moto(Moto { temperatura_c: 96.0, ..Moto::rodando() });
    s.rodar(100);
    assert!(s.comandos().ventoinha, "histerese: 96 °C continua ligada");
    s.moto(Moto { temperatura_c: 92.0, ..Moto::rodando() });
    s.rodar(100);
    assert!(!s.comandos().ventoinha);
}

#[test]
fn superaquecimento_pisca_o_alerta() {
    let mut s = ligada(Moto { temperatura_c: 115.0, ..Moto::rodando() });
    let seq = s.rodar(5_000);
    assert!(acendimentos(&seq, |c| c.luzes.alerta) >= 4);
    assert!(seq.iter().all(|c| c.ventoinha));
}

#[test]
fn fio_do_termometro_partido_liga_ventoinha_e_alerta() {
    let mut s = ligada(Moto { sensor_aberto: true, ..Moto::rodando() });
    let c = s.passo();
    assert!(c.ventoinha && c.luzes.alerta);
    assert_eq!(s.diag.unwrap().temperatura, None);
}

#[test]
fn estator_sem_carga_acende_alerta_depois_de_15_s() {
    let mut s = ligada(Moto::rodando());
    s.moto(Moto { vbat: 12.2, ..Moto::rodando() });
    s.rodar(14_000);
    assert!(!s.comandos().luzes.alerta);
    s.rodar(2_000);
    assert!(s.comandos().luzes.alerta);
    assert!(s.diag.unwrap().avisos.sem_carga);
}

#[test]
fn bateria_baixa_com_motor_parado_nao_e_alerta() {
    let mut s = ligada(Moto { vbat: 12.0, ..Moto::default() });
    s.rodar(30_000);
    assert!(!s.comandos().luzes.alerta);
}

#[test]
fn regulador_em_curto_corta_a_buzina_e_mantem_seguranca() {
    let mut s = ligada(Moto { vbat: 17.5, botao_buzina: true, freio_dianteiro: true, ..Moto::rodando() });
    assert!(s.comandos().sinais.buzina, "antes da confirmação a buzina funciona");
    s.rodar(3_500);
    let c = s.comandos();
    let d = s.diag.unwrap();
    assert!(d.avisos.corte_sobretensao);
    assert!(!c.sinais.buzina && c.sinais.freio);
    // volta ao normal quando o regulador para de sobrecarregar
    s.moto(Moto { vbat: 14.2, botao_buzina: true, ..Moto::rodando() });
    s.rodar(100);
    assert!(s.comandos().sinais.buzina);
}

#[test]
fn oleo_sem_pressao_com_motor_girando_pisca_o_alerta() {
    let mut s = ligada(Moto { oleo_sem_pressao: true, ..Moto::rodando() });
    let seq = s.rodar(6_000);
    assert!(s.diag.unwrap().avisos.oleo_com_motor_girando);
    assert!(acendimentos(&seq, |c| c.luzes.alerta) >= 2);
}

#[test]
fn reserva_acende_so_depois_de_10_s_baixa() {
    let mut s = ligada(Moto::rodando());
    s.moto(Moto { boia_ohms: 25.0, ..Moto::rodando() });
    s.rodar(9_000);
    assert!(!s.comandos().luzes.reserva);
    s.rodar(2_000);
    assert!(s.comandos().luzes.reserva);
}

#[test]
fn marcador_de_combustivel_acompanha_a_boia() {
    let s = ligada(Moto { boia_ohms: 180.0, ..Moto::rodando() });
    assert!(s.comandos().nivel_pct >= 98);
    assert_eq!(s.cargas.saidas.bytes_595[1], 0, "cheio: nenhum degrau em curto");
    let s = ligada(Moto { boia_ohms: 10.0, ..Moto::rodando() });
    assert!(s.comandos().nivel_pct <= 2);
    assert_eq!(s.cargas.saidas.bytes_595[1], 1, "vazio: degrau 0 em curto");
}

#[test]
fn simulacao_e_deterministica() {
    let rodar = || {
        let mut s = Sessao::nova(Moto { chave_seta_d: true, temperatura_c: 100.0, ..Moto::rodando() });
        s.rodar(20_000)
    };
    assert_eq!(rodar(), rodar());
}
