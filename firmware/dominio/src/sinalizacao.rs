//! Sinalização: setas e freio traseiros acompanham a frente; buzina pelo botão.

/// Pedidos que chegam da frente e dos punhos.
#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Pedidos {
    /// Setas da frente acesas: o pisca NE555 da frente dá o ritmo, a traseira só acompanha (ficam sincronizadas).
    pub seta_esquerda: bool,
    pub seta_direita: bool,
    /// Manete do freio dianteiro (o pedal traseiro liga a lâmpada direto, sem eletrônica).
    pub freio_dianteiro: bool,
    pub buzina: bool,
}

#[derive(Clone, Copy, Debug, Default, PartialEq, Eq)]
pub struct Sinais {
    pub seta_esquerda: bool,
    pub seta_direita: bool,
    pub freio: bool,
    pub buzina: bool,
}

/// `corte`: sobretensão confirmada; setas e freio são de segurança e continuam, a buzina para.
pub fn sinais(p: Pedidos, corte: bool) -> Sinais {
    Sinais {
        seta_esquerda: p.seta_esquerda,
        seta_direita: p.seta_direita,
        freio: p.freio_dianteiro,
        buzina: p.buzina && !corte,
    }
}

#[cfg(test)]
mod testes {
    use super::*;

    #[test]
    fn corte_so_tira_a_buzina() {
        let p = Pedidos { seta_esquerda: true, seta_direita: false, freio_dianteiro: true, buzina: true };
        let s = sinais(p, true);
        assert!(s.seta_esquerda && s.freio && !s.buzina);
        assert!(sinais(p, false).buzina);
    }
}
