# Firmware da caixa traseira (Rust)

Arquitetura em camadas (DDD + hexagonal) com núcleo funcional e casca imperativa:

| crate | papel | efeitos |
|---|---|---|
| `dominio` | regras por contexto: `motor`, `arrefecimento`, `energia`, `combustivel`, `sinalizacao`, `painel`; objetos de valor (`Temperatura`, `Tensao`, `Resistencia`, `Duracao`, `Instante`) | nenhum (`no_std`) |
| `aplicacao` | caso de uso `ciclo` (junta os contextos) e portas `Sensores`, `Atuadores`, `Relogio` | só `portas::executar` |
| `placa` | camada anticorrupção: milivolts/pinos da placa → domínio; comandos → GPIO e bytes dos 74HC595 | nenhum (`no_std`) |
| `simulador` | adaptador de PC: moto física simulada, cenários de teste, protoboard virtual | sim |
| `traseira-esp32` (futuro) | adaptador da ESP32-S3 (esp-idf-hal), implementa as mesmas portas | sim |

Cada contexto é um valor imutável (`Copy`) com uma transição pura
`(estado, entrada, instante, regras) -> (novo_estado, saída)`; o mesmo estado e as mesmas entradas dão sempre o mesmo
resultado. Só os adaptadores leem sensores, ligam saídas e guardam o estado entre um ciclo e o próximo.
Parâmetros (temperaturas da ventoinha, limites da bateria, boia…) ficam em `dominio::parametros`, sem trimpot.

## Testes

- unidade em cada módulo do domínio, da aplicação e da placa (conversões conferidas contra o modelo físico);
- cenários de ponta a ponta em `simulador/tests/cenarios.rs` (moto → pinos → placa → aplicação → saídas):
  teste das lâmpadas, setas sincronizadas com o pisca da frente, ventoinha com histerese, superaquecimento, fio do
  termômetro partido, estator sem carga, regulador em curto (corte da buzina), óleo, reserva, marcador, determinismo.

```sh
cd firmware
docker run --rm -u "$(id -u):$(id -g)" -e CARGO_HOME=/w/.cargo-cache -v "$PWD:/w" -w /w rust:1-slim cargo test
docker run --rm -u "$(id -u):$(id -g)" -e CARGO_HOME=/w/.cargo-cache -v "$PWD:/w" -w /w rust:1-slim \
    cargo run -p simulador --bin protoboard     # passeio roteirizado com o painel a cada mudança
```
