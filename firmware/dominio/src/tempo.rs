//! Confirmação no tempo: uma condição só vale depois de durar um tempo seguido (filtro contra ruído e balanço).

use crate::valores::{Duracao, Instante};

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Confirmacao {
    desde: Option<Instante>,
}

impl Confirmacao {
    /// Novo estado e se a condição está valendo há pelo menos `espera`.
    #[must_use]
    pub fn com(self, condicao: bool, agora: Instante, espera: Duracao) -> (Self, bool) {
        match (condicao, self.desde) {
            (false, _) => (Confirmacao { desde: None }, false),
            (true, None) => (Confirmacao { desde: Some(agora) }, espera.0 == 0),
            (true, Some(t)) => (self, agora.desde(t) >= espera),
        }
    }
}

#[cfg(test)]
mod testes {
    use super::*;

    #[test]
    fn so_confirma_depois_da_espera_e_zera_quando_some() {
        let e = Duracao(100);
        let passos = [(true, 0, false), (true, 99, false), (true, 100, true), (false, 150, false),
                      (true, 160, false), (true, 260, true)];
        passos.iter().fold(Confirmacao::default(), |c, &(cond, t, esperado)| {
            let (c, v) = c.com(cond, Instante(t), e);
            assert_eq!(v, esperado, "t={t}");
            c
        });
    }
}
