# Lista de compras

Tudo o que falta comprar para montar o sistema, para fechar **um pedido só** (AliExpress ou equivalente) e economizar frete.
As placas (PCB com as peças SMD) vão num pedido separado da JLCPCB, que vem de qualquer forma em outro envio.

**Já em mãos:** 2 placas ESP32-PICO-KIT V4.1 (servem para começar o firmware na bancada; nas caixas vai o módulo ESP32-S3-WROOM-1 montado pela JLCPCB), mostrador de combustível eletrônico de 52 mm, sensor de combustível de 200 mm,
sensor de marcha de 7 fios, punhos da Crosser 150, farol, setas, buzina, ventoinha e sensores originais.

## Pedido único

### Peças da moto

| Item | Qtd. | Observação |
|---|---|---|
| Termostato de motor de popa Yamaha **2T, 50 °C**: **6E5-12411-30** (= Sierra 18-3540, Hidea, Parsun) | 1 | no mesmo pedido do AliExpress (também se acha no Mercado Livre, ~R$ 76). ~21 × 28 × 33 mm; medir a peça antes de tornear o assento |
| **Kit sortido de O-rings de EPDM** (métrico, espessura 2–3 mm) | 1 | para fechar as duas metades da carcaça; a medida exata sai do desenho refeito com o termostato na mão. O termostato já tem a borracha de vedação moldada (a junta 688-12414 **não** serve) |
| **Mostrador de marcha** que lê **um fio por posição** (N, 1–6) ligado à massa | 1 | **não** o de sensores magnéticos na alavanca. Conferir que a entrada N aceita 12 V |
| **Luz de alerta**: sinaleiro LED vermelho 12 V, 12 mm, IP67, **alto brilho** | 1 (+1 reserva) | liso ou com "!" |

### Conectores Deutsch DT (entre o chicote e os componentes; contatos tamanho 16)

Cada par = plugue **DT06** (lado do chicote) + receptáculo **DT04** (lado do componente), **com as travas (wedgelock)**:
W2S/W2P, W3S/W3P, W4S/W4P, W6S/W6P, W8S/W8P, W12S/W12P. Os kits do AliExpress costumam vir com travas e contatos.
As caixas não usam Deutsch: o chicote entra por prensa-cabo e encaixa nos Mini-Fit da placa (abaixo).

| Tamanho | Pares |
|---|---|
| 2 vias | 12 |
| 3 vias | 3 |
| 4 vias | 2 |
| 6 vias | 3 |
| 8 vias (DT06-08SA / DT04-08PA) | 1 (sensor de marcha) |
| 12 vias (DT06-12SA / DT04-12PA) | 1 (mostrador de marcha) |

| Contatos e acessórios | Qtd. | Observação |
|---|---|---|
| Contato fêmea (soquete) tamanho 16, 0462-201-16141 | 100 | 79 cavidades + reserva |
| Contato macho (pino) tamanho 16, 0460-202-16141 | 100 | idem |
| Tampão de cavidade **114017** | 10 | 7 cavidades vazias + reserva |
| Alicate de crimpar Deutsch (tipo HDT-48-00) | 1 | se ainda não tiver |

### Entrada do chicote nas caixas (Molex Mini-Fit Jr. + prensa-cabos)

Os conectores de placa (Mini-Fit Jr. de ângulo reto com pinos de fixação, 5569-xxA2) vão na placa: montagem manual ou THT
da JLCPCB. No chicote vai o **plugue** com **terminais HCS** (aceitam 16–24 AWG; nos fios de 1,5 mm² usar 16 AWG no trecho do conector).

| Item | Qtd. | Observação |
|---|---|---|
| Conector de placa Mini-Fit Jr. **12 vias** ângulo reto com pinos (5569-12A2) + plugue 39-01-2120 | 2 | J1 (traseira), J4 (frente) |
| Mini-Fit Jr. **6 vias** (5569-06A2) + plugue 39-01-2060 | 4 | J2, J6 (traseira); J10, J12 (frente) |
| Mini-Fit Jr. **4 vias** (5569-04A2) + plugue 39-01-2040 | 4 | J5, J7, J9, J11 (frente) |
| Mini-Fit Jr. **2 vias** (5569-02A2) + plugue 39-01-2020 | 3 | J8, J13, J14 (frente) |
| Terminal fêmea Mini-Fit **HCS** (16–20 AWG) | 100 | 70 vias + reserva |
| Alicate para terminais Mini-Fit (Molex 63819-0900 ou genérico compatível) | 1 | |
| **Prensa-cabo com inserto de vários furos** (furos de ~2,5–3 mm para fio GXL), IP68 | ~3 na traseira, ~5 na frente | ex.: M25 com 12 furos (J1, J4, punho esquerdo), M20 com 4–6 furos (J2, tronco J5, farol, punho direito), M16 com 2 furos (cabo da bateria J3, setas); fio solto num prensa-cabo comum **não veda** |

### Rede CAN

| Item | Qtd. | Observação |
|---|---|---|
| Conector **M12 código A, 5 pinos**, de painel (fixação por rosca na parede da caixa) | 2 | J6 (traseira) e J12 (frente); um macho e um fêmea, ou conforme o cabo |
| **Cabo M12 5 pinos pronto, blindado, PUR** (tipo CANopen/DeviceNet/NMEA 2000), macho–fêmea | 1 | **~2 m** (medir o caminho caixa traseira → caixa da frente pela coluna de direção) |

### Ferramentas de gravação e diagnóstico (uma vez)

| Item | Qtd. | Observação |
|---|---|---|
| **Cabo USB-C** comum (de celular), de preferência com dados | 1 | grava e alimenta a placa pelo USB-C vertical; sem adaptador nem botão |
| Placa de desenvolvimento **ESP32-S3** (ex.: ESP32-S3-DevKitC-1) | 1 | firmware na bancada com o mesmo chip das caixas |
| Adaptador **USB-CAN** (tipo CANable / candleLight) | 1 | opcional: diagnóstico e atualização pela rede CAN na oficina (o normal é pelo Bluetooth) |
| **"T" M12 código A 5 pinos** (padrão CANopen/DeviceNet) + cabo M12 curto até o adaptador | 1 | opcional, junto com o adaptador USB-CAN |

### Placas: peças que não vêm montadas da JLCPCB

| Item | Qtd. | Observação |
|---|---|---|
| Módulo **buck 5 V** com entrada ≥ 40 V (ex.: LM2596**HV**, "4,5–60 V") | 2 (+1) | provisório; medir o módulo comprado para o footprint |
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
| Fio **1,0–1,3 mm²** (16 AWG) | ~8 m | inclui as pontas de 16 AWG nos Mini-Fit (ventoinha, FRENTE_12V, GND da frente) |
| Fio **1,5 mm²** (14 AWG) | ~20 m (preto, amarelo e outras) | ventoinha, alimentação da frente e terras grossos |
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
