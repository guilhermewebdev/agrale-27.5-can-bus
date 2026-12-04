//! Aplicação: o caso de uso da caixa traseira e as portas para o mundo externo.
//!
//! "Núcleo funcional, casca imperativa": [`ciclo::ciclo`] é uma função pura que junta os contextos do domínio
//! (`(estado, leitura, instante, parâmetros) -> (novo estado, comandos, diagnóstico)`). Os efeitos (ler sensores,
//! ligar saídas, saber a hora) ficam nas [`portas`], implementadas pelos adaptadores (ESP32, simulador); a única
//! função com efeitos aqui é [`portas::executar`], que liga as portas ao núcleo.
#![cfg_attr(not(test), no_std)]

pub mod ciclo;
pub mod portas;
