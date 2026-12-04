//! Domínio da caixa traseira: as regras do sistema elétrico da moto.
//!
//! Estilo funcional: cada contexto é um valor imutável (`Copy`) com uma função pura de transição
//! `(estado, entrada, instante, regras) -> (novo_estado, saída)`. Nada aqui lê hardware, relógio ou guarda estado
//! escondido; o mesmo estado e as mesmas entradas dão sempre o mesmo resultado, o que torna tudo testável e
//! reproduzível. Sem alocação e sem `std` (roda na ESP32 e no PC).
#![cfg_attr(not(test), no_std)]

pub mod arrefecimento;
pub mod combustivel;
pub mod energia;
pub mod motor;
pub mod painel;
pub mod parametros;
pub mod sinalizacao;
pub mod tempo;
pub mod valores;
