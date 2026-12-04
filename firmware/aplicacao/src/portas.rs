//! Portas (interfaces) que os adaptadores implementam.

use crate::ciclo::{ciclo, Comandos, Diagnostico, Estado, Leitura};
use dominio::parametros::Parametros;
use dominio::valores::Instante;

/// Sensores e entradas, já traduzidos para valores do domínio.
pub trait Sensores {
    fn ler(&mut self) -> Leitura;
}

/// Cargas e luzes.
pub trait Atuadores {
    fn aplicar(&mut self, c: &Comandos);
}

pub trait Relogio {
    fn agora(&self) -> Instante;
}

/// A casca: um ciclo com efeitos. Lê, decide (puro) e aplica; devolve o novo estado para o próximo ciclo.
pub fn executar(estado: Estado, p: &Parametros, s: &mut impl Sensores, a: &mut impl Atuadores,
                r: &impl Relogio) -> (Estado, Diagnostico) {
    let (novo, comandos, diag) = ciclo(estado, &s.ler(), r.agora(), p);
    a.aplicar(&comandos);
    (novo, diag)
}
