//! Motor: sabe se está girando pelos pulsos do estator (sem sensor de rotação dedicado).

use crate::parametros::RegrasMotor;
use crate::valores::Instante;

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Motor {
    ultimo_pulso: Option<Instante>,
}

impl Motor {
    /// Novo estado com os pulsos contados neste ciclo, e se o motor está girando.
    #[must_use]
    pub fn com_pulsos(self, pulsos: u16, agora: Instante, r: &RegrasMotor) -> (Self, bool) {
        let m = if pulsos > 0 { Motor { ultimo_pulso: Some(agora) } } else { self };
        let girando = m.ultimo_pulso.is_some_and(|t| agora.desde(t) < r.parado_apos);
        (m, girando)
    }
}

#[cfg(test)]
mod testes {
    use super::*;
    use crate::valores::Duracao;

    #[test]
    fn para_quando_os_pulsos_somem() {
        let r = RegrasMotor { parado_apos: Duracao(500) };
        let (m, g) = Motor::default().com_pulsos(0, Instante(0), &r);
        assert!(!g);
        let (m, g) = m.com_pulsos(3, Instante(100), &r);
        assert!(g);
        let (m, g) = m.com_pulsos(0, Instante(599), &r);
        assert!(g);
        let (_, g) = m.com_pulsos(0, Instante(600), &r);
        assert!(!g);
    }
}
