# Lista de compras

Tudo o que falta comprar para montar o sistema, para fechar **um pedido só** (AliExpress ou equivalente) e economizar frete.
As duas PCBs de quatro camadas vão em cotação separada. A lista de montagem atende soldagem local ou orçamento de montagem SMT.

**Já em mãos:** 2 placas ESP32-PICO-KIT V4.1 (servem para começar o firmware na bancada; nas caixas vai o módulo ESP32-S3-WROOM-1U, de antena externa, montado pela JLCPCB), mostrador de combustível eletrônico de 52 mm, sensor de combustível de 200 mm,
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
As caixas não usam Deutsch: o chicote entra por prensa-cabo e encaixa nos Molex da placa (abaixo).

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

### Conectores das placas e dos rabichos

| Conector na placa e carcaça do rabicho | Qtd. | Onde |
|---|---:|---|
| Mini-Fit Jr. 12 vias 5569-12A2 + 39-01-2120 | 2 | J1 e J4 |
| Mini-Fit Jr. 6 vias 5569-06A2 + 39-01-2060 | 2 | J2 e J10 |
| Mini-Fit Jr. 4 vias 5569-04A2 + 39-01-2040 | 4 | J5, J7, J9 e J11 |
| Mini-Fit Jr. 2 vias 5569-02A2 + 39-01-2020 | 3 | J8, J13 e J14 |
| Micro-Fit 3.0 6 vias 43045-0600 + 43025-0600 | 2 | J6 e J12 (só o rabicho interno do M12 da rede CAN) |
| Terminais Mini-Fit Jr. | conforme o pino | fio de 0,5 a 1,3 mm² (16–24 AWG) conforme o terminal; HCS (16 AWG) nos pinos de potência |
| Terminais Micro-Fit 43030-0007, 20–24 AWG | 8 | rabichos dos M12 (fio fino) |
| Contrapartes dos conectores da moto e prensa-cabos | medir na moto | farol, posição, punhos e setas; conferir trava, chave e tamanho do inserto |

O [guia de montagem](chicote-montagem/GUIA.md) descreve os rabichos, a vedação e como selecionar a isolação. A compra de pares Deutsch para os componentes depende de quais conectores existentes precisam de substituição.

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

### Placas: componentes específicos

| Item | Onde |
|---|---|
| Infineon BTS7008-1EPP / BTS7004-1EPP (PROFET+2) | traseira: setas, freio, buzina, ACC e ventoinha (BTS7008); ignição e alimentação da frente (BTS7004); frente: faróis (BTS7008). A Wire Guard BTG7007A saiu em 2026-12-06 (sem estoque na JLCPCB) |
| PTC Littelfuse 1812L050/30PR, 0,5 A / 30 V | traseira: AUX |
| TI LMR16006YQ5, indutor 10 µH, SS14 e capacitores do conversor | ambas as placas |
| LED verde 0603 | uma unidade por caixa (andar de cima) |
| Barra de pinos **torneada** macho 2,54 mm, 2 fileiras, reta (2×19) | andar de baixo da traseira (interligação) |
| Barra **torneada fêmea** 2,54 mm, 2 fileiras (2×19), perfil baixo | andar de cima da traseira |
| **Ilhós de silicone M3 × 10** (amortecedor de controladora de drone, furo de 4,2 mm na placa) | uma por furo, no andar de baixo (traseira 4, frente 6) |
| **Ilhós de silicone M3 × 4,5** | uma por furo comum, no andar de cima |
| Espaçador rígido M3 × 8 mm (latão ou náilon) | um por furo, do fundo da caixa até a ilhós de baixo |
| Tubo ou espaçador liso M3 × 4 mm (náilon) | um por furo comum, entre as cabeças das duas ilhós |
| Parafuso M3 × 30 (conferir com as peças compradas) + porca M3 autotravante | um por furo, atravessando o fundo da caixa |
| **Caixa de alumínio fundido 1590BB2** (~120 × 94 × 38 mm por fora, 33,5 mm por dentro), de preferência com junta de vedação | 2 (uma por caixa) |
| **Antena 2,4 GHz com conector SMA** + **cabinho U.FL (IPEX1) → SMA fêmea de painel**, ~10 cm | 2 de cada (uma por caixa) |

Use a BOM gerada para referências, quantidades e códigos. Confira o código exato dos componentes de potência antes da compra.

Componentes agrupados das entradas (redes de resistores e MOSFET duplo):

| Componente | Frente | Traseira | Fornecedores |
|---|---:|---:|---|
| YAGEO YC164-FR-0710KL, 4 × 10 kΩ isolados, ±1%, 4 × 0603 (passo 0,8 mm, solda à mão) | 4 | 2 | LCSC, DigiKey ou Mouser (conferir o código no pedido) |
| Nexperia 2N7002BKS,115, MOSFET N duplo, SOT-363 | 2 | 1 | [LCSC C68181](https://www.lcsc.com/product-detail/C68181.html) · [DigiKey, fita cortada](https://www.digikey.com/en/products/detail/nexperia-usa-inc/2N7002BKS-115/2405956) |

Os resistores de limpeza de 3,3 kΩ permanecem discretos. A dianteira mantém também um 2N7002 simples porque tem cinco entradas. Confira o estoque e o lote mínimo no pedido.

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

## Cotação das placas

O gerador exporta `gerbers-e-furacao.zip`, `bom-jlcpcb.csv` e `cpl-jlcpcb.csv` em `kicad/fabricacao` e `kicad/frente/fabricacao` após a validação das placas. Use o ZIP para cotar a PCB ou stencil. Para cotar montagem, envie também BOM e CPL e confirme as peças marcadas para montagem manual. Antes de encomendar, revise a proteção contra sobretensão na linha dos PROFETs e a primeira gravação do ESP32-S3 virgem. A simulação e os limites de datasheet são gerados em `simulacao/RESULTADOS.md`.

## Fora da lista

- Alumínio para a carcaça do termostato: compra local, conforme o desenho de torno.
