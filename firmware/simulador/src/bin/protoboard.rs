//! Protoboard virtual: roda um passeio roteirizado e mostra o painel e as cargas a cada mudança.
//! Uso: cargo run -p simulador --bin protoboard

use simulador::{linha, Moto, Sessao};

fn main() {
    let rodando = Moto::rodando();
    // (início em s, descrição, estado da moto)
    let roteiro: Vec<(u32, &str, Moto)> = vec![
        (0, "liga a ignição", Moto::default()),
        (3, "dá partida", Moto { rpm: 1400.0, vbat: 13.8, oleo_sem_pressao: false, ..Moto::default() }),
        (6, "engata e sai", rodando),
        (10, "seta à esquerda", Moto { chave_seta_e: true, ..rodando }),
        (13, "freia na esquina", Moto { freio_dianteiro: true, ..rodando }),
        (15, "buzina", Moto { botao_buzina: true, ..rodando }),
        (16, "trânsito parado, motor esquenta", Moto { rpm: 1200.0, temperatura_c: 99.0, ..rodando }),
        (22, "volta a andar e esfria", Moto { temperatura_c: 90.0, ..rodando }),
        (26, "regulador em curto", Moto { vbat: 17.5, botao_buzina: true, ..rodando }),
        (32, "regulador volta", rodando),
        (34, "combustível na reserva", Moto { boia_ohms: 25.0, ..rodando }),
        (47, "fio do termômetro solta", Moto { sensor_aberto: true, boia_ohms: 25.0, ..rodando }),
        (50, "fim", Moto { sensor_aberto: true, boia_ohms: 25.0, ..rodando }),
    ];
    let mut s = Sessao::nova(roteiro[0].2);
    let mut anterior = String::new();
    for par in roteiro.windows(2) {
        let (ini, nome, moto) = par[0];
        println!("── {nome}");
        s.moto(moto);
        while s.chicote.agora_ms < par[1].0 * 1000 {
            let c = s.passo();
            let l = linha(s.chicote.agora_ms, &c, &s.diag.unwrap());
            // só imprime quando muda algo além do relógio
            let sem_tempo = l[9..].to_string();
            if sem_tempo != anterior {
                println!("{l}");
                anterior = sem_tempo;
            }
        }
        let _ = ini;
    }
}
