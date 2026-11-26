# Versão com rede CAN (branch `rede-can`)

Duas caixas, cada uma com uma placa ESP32-PICO-D4 (o mesmo modelo nas duas), ligadas por uma rede CAN.
No KiCad é um projeto só (`kicad/agrale`) com três folhas: Chicote, Caixa traseira e Caixa da frente; as peças da frente usam a série 200 (U202 = ESP32 da frente).
As placas são `kicad/agrale.kicad_pcb` (traseira) e `kicad/frente/frente.kicad_pcb` (frente).


- **Caixa traseira** (perto da bateria, a caixa atual): alimentação geral, ignição, ventoinha, sensores do motor e
  do tanque, luzes da rabeta (setas e freio).
- **Caixa da frente** (atrás do farol): farol, posição, setas dianteiras, painel, mostrador de combustível e
  leitura dos comandos dos punhos.

Objetivo: o mínimo de fios pela articulação do guidão. Antes eram 13 fios (~9 mm de feixe); agora são 5.

| Fio pela articulação | Bitola | Para quê |
|---|---|---|
| FRENTE_12V | 1,5 mm² | Alimentação da caixa da frente (fusível F3 15 A na caixa traseira, depois da ignição) |
| GND | 1,5 mm² | Retorno da frente (emenda de terra) |
| CAN_H / CAN_L | 0,5 mm², par trançado | Rede CAN entre as duas caixas |
| CDI_CORTE | 0,5 mm² | Corta-corrente do punho direito direto no CDI: desligar o motor não depende de eletrônica |

## Quem faz o quê

| Função | Caixa | Como |
|---|---|---|
| Ignição (chave principal U3), fusíveis, bateria | traseira | como antes |
| Ventoinha (PWM) + comparador de reserva a ~105 °C | traseira | como antes; o comparador continua independente do ESP32 |
| Termômetro, sensor de combustível, ajuste (trimpot), tensão da bateria, temperatura da caixa | traseira | leituras do ESP32 de trás, enviadas pela rede |
| Sensores de neutro e de óleo | traseira | entradas do ESP32 de trás (antes acendiam a luz do painel direto) |
| Setas traseiras E/D, luz de freio | traseira | chaves PROFET comandadas pelo ESP32 de trás |
| Luz de freio pelo pedal traseiro | traseira | interruptor ligado direto na lâmpada, como antes (funciona sem eletrônica) |
| Farol baixo / alto, posição | frente | chaves PROFET; o farol baixo fica **ligado por padrão** no hardware |
| Setas dianteiras E/D | frente | chaves PROFET; o ESP32 da frente faz o pisca e avisa a traseira a cada troca |
| Luzes do painel: reserva, óleo, neutro | frente | registrador 74HC595 + transistores |
| Indicadores de farol alto, posição e setas | frente | ligados nas mesmas saídas das lâmpadas (como antes) |
| Mostrador de combustível | frente | escada de 8 degraus (sensor virtual 0–190 Ω) por um 74HC595 |
| Comandos: seletor de farol, setas, freio dianteiro | frente | entradas do ESP32 da frente (o punho chaveia 12 V, com corrente de limpeza nos contatos) |
| Buzina | frente | botão liga direto a buzina (sem eletrônica), alimentado pelo ACC_F |
| ACC_F (punhos, buzina, painel, mostrador) | frente | chave PROFET ligada por padrão, funciona como fusível eletrônico |

## Se algo falhar

| Falha | Comportamento |
|---|---|
| Rede CAN cai ou rompe | Cada caixa segue sozinha. Frente: farol baixo (ou alto, pelo seletor) e setas dianteiras funcionam; luzes do painel que dependem de trás apagam e a de reserva pisca avisando. Trás: setas traseiras e freio pelo manete param; freio pelo pedal funciona |
| ESP32 da frente trava | Farol baixo liga sozinho (hardware). Buzina funciona. Painel e setas dianteiras param |
| ESP32 de trás trava | Ventoinha liga pelo comparador acima de ~105 °C. Ignição, freio pelo pedal e buzina funcionam. Setas traseiras param |
| Corta-corrente | Fio direto no CDI, nunca passa pela rede |

## Rede CAN

- Transceptor **TJA1051T/3** em cada caixa (qualificação automotiva, aguenta curto do barramento com a bateria;
  alimentado em 5 V, lógica em 3,3 V pelo pino VIO). O controlador CAN (TWAI) já está dentro do ESP32.
- Terminação dividida nas duas pontas: 2 × 60,4 Ω com 4,7 nF ao terra no meio. Protetor de surto NUP2105L.
- 500 kbit/s. Par trançado de 0,5 mm² (~1 volta a cada 3 cm), cores laranja/preto (CAN_H) e laranja/marrom (CAN_L).
- Mensagens (firmware, a escrever):

| ID | De | Conteúdo | Período |
|---|---|---|---|
| 0x100 | trás | motor rodando, neutro, óleo, reserva, temperatura da água, combustível (0–100 %), tensão da bateria, avisos | 100 ms |
| 0x200 | frente | seletor de farol, setas E/D, freio dianteiro, pisca aceso agora (sincroniza as setas traseiras) | 50 ms e a cada mudança |
| 0x7xx | ambas | diagnóstico (lâmpada queimada, temperatura das caixas, versão do firmware) | 1 s |

Cada caixa considera a rede perdida se ficar 300 ms sem mensagem da outra e entra no comportamento de falha acima.

## Pinos do ESP32

Mesmos 19 sinais disponíveis na placa (GPIO6–11, 16 e 17 não existem no PICO-D4).

| GPIO | Traseira | Frente |
|---|---|---|
| 0 | CAL (botão, BOOT) | CAL (botão, BOOT) |
| 4 | SETA_TE_CTL | SETA_E_CTL |
| 13 | SETA_TD_CTL | SETA_D_CTL |
| 14 | FREIO_CTL | POSICAO_CTL |
| 15 | TEMP_CAIXA | — |
| 18 | ENT_NEUTRO | 595_CLK |
| 19 | ENT_OLEO | 595_LATCH |
| 21 | CAN_TX | CAN_TX |
| 22 | CAN_RX | CAN_RX |
| 23 | — | 595_DADOS |
| 25 | — | ALTO_CTL |
| 26 | FAN_CTL | BAIXO_CTL (desliga o farol baixo) |
| 27 | — | ENT_SETA_D |
| 32 | ADC_COMB | ENT_ALTO |
| 33 | NTC_RAW | ENT_SETA_E |
| 34 | ADC_NTC | SETA_IS (corrente das setas) |
| 35 | ADC_SET | ADC_VBAT_F |
| 36 | ADC_VBAT | TEMP_CAIXA_F |
| 39 | SETA_SENSE (corrente das setas) | ENT_FREIO_D |

## Pendências desta versão

- Firmware das duas placas (não começado).
- Placa ESP32 real: medidas e posição dos pinos (footprint provisório nas duas caixas).
- Mostrador: se for do tipo térmico, a escada vira 1 transistor com PWM (ver a discussão na branch principal).
- Caixa da frente: vedação e fixação atrás do farol (ela gira com o guidão).
