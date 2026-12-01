# Lista de compras

Tudo o que falta comprar para montar o sistema, para fechar **um pedido só** (AliExpress ou equivalente) e economizar frete.
As placas (PCB com as peças SMD) vão num pedido separado da JLCPCB, que vem de qualquer forma em outro envio.

**Já em mãos:** 2 placas ESP32-PICO-KIT V4.1, mostrador de combustível eletrônico de 52 mm, sensor de combustível de 200 mm,
sensor de marcha de 7 fios, punhos da Crosser 150, farol, setas, buzina, ventoinha e sensores originais.

## Pedido único

### Peças da moto

| Item | Qtd. | Observação |
|---|---|---|
| Termostato de motor de popa Yamaha **2T, 50 °C**: **6E5-12411-30** (= Sierra 18-3540, Hidea, Parsun) | 1 | no mesmo pedido do AliExpress (também se acha no Mercado Livre, ~R$ 76). ~21 × 28 × 33 mm; medir a peça antes de tornear o assento |
| alternativa equivalente: Yamaha **4T, 60 °C**: **66M-12411-01** (= Honda 19300-ZW9-003, Sierra 18-3541) | — | só se sair mais fácil; mesmo tamanho e preço (~R$ 70 no Mercado Livre). A faixa boa para 2 tempos é 50–65 °C (o original da Agrale seria ~55 °C, a confirmar) |
| Anel O-ring para fechar as duas metades da carcaça, EPDM | 2 | medida final no desenho da carcaça; o termostato já tem a borracha de vedação moldada (a junta 688-12414 é da tampa do motor de popa e **não** serve) |
| **Mostrador de marcha** que lê **um fio por posição** (N, 1–6) ligado à massa | 1 | **não** o de sensores magnéticos na alavanca. Conferir que a entrada N aceita 12 V |
| **Luz de alerta**: sinaleiro LED vermelho 12 V, 12 mm, IP67, **alto brilho** | 1 (+1 reserva) | liso ou com "!" |

### Conectores Deutsch DT (vedados, contatos tamanho 16)

Cada par = plugue **DT06** (lado do chicote) + receptáculo **DT04** (lado do componente ou da caixa), **com as travas (wedgelock)**:
W2S/W2P, W3S/W3P, W4S/W4P, W6S/W6P, W8S/W8P, W12S/W12P. Os kits do AliExpress costumam vir com travas e contatos.

| Tamanho | Pares | Dos quais DT04 **com flange** (parede das caixas) |
|---|---|---|
| 2 vias | 15 | 3 (J8 luz de posição, J13 e J14 setas dianteiras) |
| 3 vias | 6 | 3 (J5 tronco, J7 farol, J9 punho esquerdo) |
| 4 vias | 3 | 1 (J11 punho direito) |
| 6 vias | 5 | 2 (J2 caixa traseira, J10 punho esquerdo) |
| 8 vias (DT06-08SA / DT04-08PA) | 1 | — (sensor de marcha) |
| 12 vias (DT06-12S(A) / DT04-12PA) | 3 | 2 (J1 caixa traseira, J4 caixa da frente) |
| **DTP 2 vias** 25 A (DTP06-2S / DTP04-2P) | 1 | 1 (J3, cabo da bateria) |

| Contatos e acessórios | Qtd. | Observação |
|---|---|---|
| Contato fêmea (soquete) tamanho 16, 0462-201-16141 | 150 | 134 cavidades + reserva |
| Contato macho (pino) tamanho 16, 0460-202-16141 | 150 | idem |
| Contatos DTP tamanho 12 (macho e fêmea) | 4 de cada | J3 |
| Tampão de cavidade **114017** | 10 | 7 cavidades vazias + reserva |
| Alicate de crimpar Deutsch (tipo HDT-48-00) | 1 | se ainda não tiver |

### Rede CAN

| Item | Qtd. | Observação |
|---|---|---|
| Conector **M12 código A, 5 pinos**, de painel (fixação por rosca na parede da caixa) | 2 | J6 (traseira) e J12 (frente); um macho e um fêmea, ou conforme o cabo |
| **Cabo M12 5 pinos pronto, blindado, PUR** (tipo CANopen/DeviceNet/NMEA 2000), macho–fêmea | 1 | **~2 m** (medir o caminho caixa traseira → caixa da frente pela coluna de direção) |

### Placas: peças que não vêm montadas da JLCPCB

| Item | Qtd. | Observação |
|---|---|---|
| Módulo **buck 5 V** com entrada ≥ 40 V (ex.: LM2596**HV**, "4,5–60 V") | 2 (+1) | provisório; medir o módulo comprado para o footprint |
| Barra de pinos **fêmea** 1 × 17, passo 2,54 mm (ou barras de 40 cortadas) | 4 | a ESP32 encaixa nelas |
| Capacitor eletrolítico **470 µF 50 V 105 °C baixa ESR**, radial 10 mm, passo 5 mm | 2 (+1) | |
| Botão táctil 6 × 6 mm THT | 2 | botão CAL |
| Porta-fusível mini (ATM) de placa **Keystone 3568** | 4 | ou pedir na JLCPCB (LCSC C5249699) |
| Fusível mini (ATM) **10 A** | 2 (+2) | F2, F6 |
| Fusível mini (ATM) **15 A** | 1 (+2) | F3 (alimentação da caixa da frente) |
| Fusível mini (ATM) **5 A** | 1 (+2) | F7 (AUX: sensor de presença e botão de ignição) |

### Chicote

| Item | Qtd. | Observação |
|---|---|---|
| Porta-fusível de lâmina **em linha, vedado** (ATO/ATC) | 1 | fusível principal (25 A), a menos de 15 cm do + da bateria |
| Fusível ATO/ATC **25 A** | 2 | |
| Fio automotivo (GXL/TXL; ou PVC 105 °C longe do motor) **0,5 mm²** (20 AWG) | ~60 m em várias cores | kit de 10 cores; a cor exata de cada fio está na montagem do chicote |
| Fio **0,75 mm²** (18 AWG) | ~25 m (preto + 3–4 cores) | |
| Fio **1,0 mm²** (16 AWG) | ~5 m | |
| Fio **1,5 mm²** (14 AWG) | ~20 m (preto, amarelo e outras) | inclui os rabichos J1 |
| Fio **2,5 mm²** (12 AWG) vermelho e preto | ~3 m de cada | bateria e J3 |
| Termorretrátil **com cola 3:1**, sortido | 1 kit | emendas e conectores |
| Luva de emenda sem isolamento (0,5–1,5 / 1,5–2,5 / 4–6 mm²) | 1 kit | 13 emendas |
| Terminal olhal (M6 e M8), sortido | 1 kit | bateria, massa do motor, barra de terra |
| **Barra de terra** de 12 pontos | 1 | presa no quadro |
| Resistor 10 kΩ 0,5 W axial (de fio) | 2 | ramal do sinal do estator |
| Conduíte corrugado (espiral) 7–10 mm e 13 mm | ~3 m de cada | |

> **Os comprimentos dos fios ainda não foram medidos na moto**: as quantidades acima são estimativas com folga
> (cerca de 90 fios). Medir o caminho de cada ramal antes de cortar.

## Pedido separado: placas (JLCPCB)

- **PCB das duas caixas com as peças SMD montadas** (lista e posicionamento em `kicad/fabricacao` e
  `kicad/frente/fabricacao`, gerados pelo `gerar.py`).
- **Ainda não dá para pedir:**
  - falta exportar os Gerbers e a furação;
  - faltam os códigos LCSC da maioria das peças;
  - falta confirmar a tensão máxima na entrada das chaves PROFET.

## Fora da lista

- Alumínio para a carcaça do termostato: compra local, conforme o desenho de torno.
- Caixas (invólucros) das placas: definir depois da placa final, com a vedação e a fixação da caixa da frente atrás do farol.
