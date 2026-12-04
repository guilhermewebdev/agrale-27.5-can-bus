//! Objetos de valor: grandezas com unidade explícita, para não misturar milivolts com milissegundos.

/// Temperatura em graus Celsius.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub struct Temperatura(pub i16);

/// Tensão em milivolts.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub struct Tensao(pub u32);

impl Tensao {
    pub const fn volts(v: u32) -> Self {
        Tensao(v * 1000)
    }
}

/// Resistência em ohms.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub struct Resistencia(pub u32);

/// Duração em milissegundos.
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord)]
pub struct Duracao(pub u32);

impl Duracao {
    pub const fn segundos(s: u32) -> Self {
        Duracao(s * 1000)
    }
}

/// Instante em milissegundos desde que a placa ligou (o contador pode dar a volta: as contas usam wrapping).
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub struct Instante(pub u32);

impl Instante {
    pub fn desde(self, antes: Instante) -> Duracao {
        Duracao(self.0.wrapping_sub(antes.0))
    }
}

#[cfg(test)]
mod testes {
    use super::*;

    #[test]
    fn desde_aguenta_a_volta_do_contador() {
        assert_eq!(Instante(5).desde(Instante(u32::MAX - 4)), Duracao(10));
    }
}
