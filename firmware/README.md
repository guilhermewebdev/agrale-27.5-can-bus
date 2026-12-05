# Firmware da caixa traseira (Rust)

Código 100% em inglês. Arquitetura em camadas (DDD + hexagonal) com núcleo funcional e casca imperativa:

| crate | papel | efeitos |
|---|---|---|
| `domain` | regras por contexto: `engine`, `cooling`, `power`, `fuel`, `signaling`, `panel`; objetos de valor (`Temperature`, `Voltage`, `Resistance`, `Duration`, `Instant`) | nenhum (`no_std`) |
| `application` | caso de uso `cycle` (junta os contextos) e portas `Sensors`, `Actuators`, `Clock` | só `ports::run_cycle` |
| `board` | camada anticorrupção: milivolts/pinos da placa → domínio; comandos → GPIO e bytes dos 74HC595 | nenhum (`no_std`) |
| `simulator` | adaptador de PC: moto simplificada, cenários da lógica, protoboard em texto | sim |
| `bench` | bancada virtual: chicote inteiro (`dados/chicote.json`) + caixas da frente e de trás (tabelas do KiCad) + ESP32 rodando o firmware, em simulação elétrica nodal | sim |
| `web` | a bancada em WebAssembly para a protoboard visual local | sim |
| `rear-esp32` (futuro) | adaptador da ESP32-S3 (esp-idf-hal), implementa as mesmas portas | sim |

Cada contexto do domínio é um valor imutável (`Copy`) com uma transição pura
`(state, input, instant, rules) -> (new_state, output)`. A bancada segue a mesma ideia: `step(topology, state,
controls, dt) -> state`.

## Bancada (`bench`)

A rede é exportada na compilação por `bench/export_netlist.py` direto das fontes (sem KiCad), então qualquer
mudança no chicote ou nas placas entra na simulação. Cada peça tem um modelo: resistores e redes resistivas, lâmpadas
pela potência, chaves PROFET (limitação de corrente, desligamento térmico, Wire Guard com I²t e trava), MOSFETs,
diodos, TLC555 (pisca, com RESET e pisca rápido), amplificador e comparador, reguladores, 74HC595, fusíveis e PTCs, bateria, regulador/retificador,
estator e CDI. Dá para provocar curtos em qualquer rede do chicote, falhas do regulador, sensor solto etc.

Os limites de corrente das PROFET em `bench/src/topology.rs` são **provisórios** até a conferência no datasheet; os
três testes de seletividade em curto ficam `#[ignore]` até lá.

## Protoboard visual (local, sem serviço externo)

```sh
firmware/web/build_page.sh        # gera firmware/web/dist/breadboard.html (abre direto no navegador, file://)
```

A página roda a bancada inteira em WebAssembly: chave, motor, punhos, marchas, temperatura, boia, falhas do
regulador e do óleo; lâmpadas acesas por região com tensão e corrente; tensões de todas as redes do chicote (clique
numa rede para provocar um curto com a massa); diagnóstico do firmware e proteções desarmadas.

## Testes

```sh
cd firmware
docker build -t agrale-rust .
docker run --rm -u "$(id -u):$(id -g)" -v "$PWD/..:/r" -w /r/firmware -e CARGO_HOME=/r/firmware/.cargo-cache agrale-rust cargo test --release
docker run ... agrale-rust cargo run -p simulator --bin breadboard     # passeio roteirizado em texto
docker run ... agrale-rust cargo run --release -p bench --example explore
```
